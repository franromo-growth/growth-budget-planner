"""From curves and values to a plan: which campaigns move, and how far.

The rule is the textbook one: money should go where the next euro returns
most. What this module adds is restraint. A campaign moves only when the data
says so with a stated probability; the rest stay where they are.

Every "return" here is value attributed by the CRM to the campaign's last
click, per euro spent. It is not incremental value.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from . import demand as demand_index
from . import headroom
from .curves import Curve, Weeks, fit, level, resample


@dataclass
class Item:
    """What the plan needs to know about one campaign."""

    key: str
    channel: str
    market: str
    weeks: Weeks
    current: float  # euros a day now
    low: float  # observed range of spend, euros a day
    high: float
    value: float  # value of one lead, before the channel ratio
    value_spread: float = 0.0
    fixed: str = ""  # reason the campaign is not moved, if any
    brake: str = ""  # what holds it back in its platform (a key of headroom.BRAKES)
    room: float | None = None  # spend it could reach, as a multiple of the current one
    delivery: dict | None = None  # the platform's figures behind `brake` and `room`
    # filled in by `decide`
    curve: Curve | None = None
    value_used: float = 0.0
    average_return: float = 0.0
    next_euro_return: float = 0.0
    next_euro_low: float = 0.0
    next_euro_high: float = 0.0
    probability_above: float = 0.5
    decision: str = "keep"
    planned: float = 0.0
    draws: list = field(default_factory=list)  # (a, b, value) per draw


@dataclass
class Plan:
    items: list[Item]
    elasticity: dict  # channel -> (point, low, high, campaigns)
    ratio: dict  # channel -> dict(used, steps=[(seen, predicted), ...])
    reference: float  # what a next euro is measured against (see `hurdle`)
    budget: float
    moved: float  # euros a day that change campaign
    # Value a day, planned minus current, less what the change in spend would
    # have to earn to pay back. With the total held fixed it is the plain value.
    gain: float
    gain_low: float
    gain_high: float
    gain_probability: float
    value_now: float
    # channel -> (how much leads follow demand at a given spend, how much spend follows it)
    demand: dict = field(default_factory=dict)
    hurdle: float | None = None  # return a euro needs to pay back in time, if that is the yardstick
    kept: float = 0.0  # euros a day freed and not re-spent
    value_change: float = 0.0  # value a day, planned minus current


def hurdle(config: dict, median_days_to_win: float) -> float | None:
    """Value per euro that pays a euro back within the limit, or None.

    A contract pays its annual value month by month, at the gross margin,
    after the time a lead takes to close. None when the plan is asked to
    hold the total fixed and compare campaigns with one another.
    """
    if config["plan"].get("yardstick", "budget") != "payback":
        return None
    settings = config["payback"]
    months = settings["max_months"] - median_days_to_win / 30.4
    return 12 / (months * settings["gross_margin"])


def quantile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * q
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def _value_per_day(curve: Curve, value: float, spend: float) -> float:
    return value * curve.leads_per_day(spend)


def decide(
    items: list[Item],
    seen: dict,
    config: dict,
    rng: random.Random,
    draws: int,
    hurdle: float | None = None,
) -> Plan:
    """`seen` maps channel -> [(MQLs, MQLs predicted), (deals won, deals predicted)].

    Each pair compares what happened with what the lead values predicted, for
    one step of the funnel. Their product is how much better or worse the
    channel's leads are than their profile says.
    """
    settings = config["plan"]
    channels: dict[str, list[Item]] = {}
    for item in items:
        channels.setdefault(item.channel, []).append(item)

    # Point estimates.
    prior = config["value"]["ratio_prior"]
    ratio = {}
    for channel in channels:
        steps = seen.get(channel, [])
        used = 1.0
        for count, predicted in steps:
            used *= (count + prior) / (predicted + prior)
        ratio[channel] = dict(used=used, steps=steps)
    elasticity_point, demand_point = {}, {}
    for channel, members in channels.items():
        b, g = fit([m.weeks for m in members])
        elasticity_point[channel] = b
        total = sum(m.current for m in members) or 1.0
        demand_point[channel] = (
            g,
            sum(demand_index.follows(m.weeks) * m.current for m in members) / total,
        )
        for m in members:
            m.curve = Curve(level(m.weeks, b, g), b)
            m.value_used = m.value * ratio[channel]["used"]
            if m.current > 0:
                m.average_return = _value_per_day(m.curve, m.value_used, m.current) / m.current
                m.next_euro_return = m.value_used * m.curve.next_euro(m.current)

    # Draws: every source of doubt the plan knows about, redrawn together.
    markets = sorted({item.market for item in items})
    spread = {
        market: sum(i.value_spread for i in items if i.market == market)
        / sum(1 for i in items if i.market == market)
        for market in markets
    }
    b_draws: dict[str, list] = {channel: [] for channel in channels}
    for item in items:
        item.draws = []
    for _ in range(draws):
        market_factor = {m: math.exp(rng.gauss(0.0, spread[m])) for m in markets}
        for channel, members in channels.items():
            redrawn = resample([m.weeks for m in members], rng)
            b, g = fit(redrawn, (elasticity_point[channel], demand_point[channel][0]))
            b_draws[channel].append(b)
            channel_ratio = 1.0
            for count, predicted in seen.get(channel, []):
                channel_ratio *= rng.gammavariate(count + prior, 1.0) / (predicted + prior)
            for m, weeks in zip(members, redrawn, strict=True):
                value = m.value * channel_ratio * market_factor[m.market]
                m.draws.append((level(weeks, b, g), b, value))
    elasticity = {
        channel: (
            elasticity_point[channel],
            quantile(b_draws[channel], 0.1),
            quantile(b_draws[channel], 0.9),
            len(channels[channel]),
        )
        for channel in channels
    }

    # The yardstick: the next-euro return of all the budget that can move.
    movable = [i for i in items if not i.fixed]

    def reference(pick) -> float:
        return sum(pick(i) * i.current for i in movable) / sum(i.current for i in movable)

    point_reference = hurdle if hurdle is not None else reference(lambda i: i.next_euro_return)
    above = dict.fromkeys((i.key for i in items), 0)
    for d in range(draws):

        def draw_return(i: Item, d=d) -> float:
            a, b, value = i.draws[d]
            return value * Curve(a, b).next_euro(i.current)

        ref = hurdle if hurdle is not None else reference(draw_return)
        for i in items:
            above[i.key] += draw_return(i) > ref
    for i in items:
        returns = [Curve(a, b).next_euro(i.current) * v for a, b, v in i.draws]
        i.next_euro_low, i.next_euro_high = quantile(returns, 0.1), quantile(returns, 0.9)
        i.probability_above = above[i.key] / draws
        edge = min(
            abs(i.probability_above - settings["evidence"]),
            abs(i.probability_above - (1 - settings["evidence"])),
        )
        if i.fixed:
            i.decision = "fixed"
        elif edge < settings["borderline"] - 1e-9:
            # Too close to the threshold: another set of draws could flip it.
            i.decision = "borderline"
        elif i.probability_above >= settings["evidence"]:
            # The return says raise it. The platform may say the money would not be spent.
            i.decision = "blocked" if i.brake else "increase"
        elif i.probability_above <= 1 - settings["evidence"]:
            i.decision = "decrease"
        else:
            i.decision = "no evidence"
        i.planned = i.current

    # One step, inside the spend each campaign has actually seen.
    step = settings["step"]
    room = {
        i.key: max(0.0, min(i.current * min(1 + step, i.room or 9.0), i.high) - i.current)
        for i in items
        if i.decision == "increase"
    }
    release = {
        i.key: max(0.0, i.current - max(i.current * (1 - step), i.low))
        for i in items
        if i.decision == "decrease"
    }
    moved = min(sum(room.values()), sum(release.values()))
    # Against a payback hurdle every campaign below it gives its full step,
    # and what the campaigns above it cannot take is kept. With the total
    # held fixed, only as much is freed as can be re-spent.
    freed = sum(release.values()) if hurdle is not None else moved
    for i in items:
        if i.key in room and moved > 0:
            i.planned = i.current + moved * room[i.key] / sum(room.values())
        if i.key in release and freed > 0:
            i.planned = i.current - freed * release[i.key] / sum(release.values())

    def total(spend_of, curve_of) -> float:
        return sum(_value_per_day(*curve_of(i), spend_of(i)) for i in items)

    def point_curve(i):
        return i.curve, i.value_used

    # Money freed and not re-spent must be worth what it would have earned at the hurdle.
    kept = sum(i.current - i.planned for i in items)
    credit = (hurdle or 0.0) * kept
    value_now = total(lambda i: i.current, point_curve)
    value_change = total(lambda i: i.planned, point_curve) - value_now
    gain = value_change + credit
    gains = []
    for d in range(draws):

        def curve_of(i, d=d):
            a, b, value = i.draws[d]
            return Curve(a, b), value

        gains.append(
            total(lambda i: i.planned, curve_of) - total(lambda i: i.current, curve_of) + credit
        )
    return Plan(
        items=items,
        elasticity=elasticity,
        ratio=ratio,
        reference=point_reference,
        budget=sum(i.current for i in items),
        moved=moved,
        gain=gain,
        gain_low=quantile(gains, 0.1),
        gain_high=quantile(gains, 0.9),
        gain_probability=sum(g > 0 for g in gains) / draws,
        value_now=value_now,
        demand=demand_point,
        hurdle=hurdle,
        kept=kept,
        value_change=value_change,
    )


def items_from(data, config: dict, leads: str = "crm") -> tuple[list[Item], dict]:
    """Turn the dataset into plan items. `leads` picks the CRM's count or the platform's."""
    settings = config["plan"]
    items, seen = [], {}
    for c in data.campaigns.values():
        fixed = ""
        if c.channel in settings["fixed_channels"]:
            fixed = settings["fixed_channels"][c.channel]
        elif c.current_spend <= 0:
            fixed = "not spending now"
        elif c.leads_per_week < settings["min_leads_per_week"]:
            fixed = (
                f"under {settings['min_leads_per_week']:g} lead a week: too little to fit a curve"
            )
        # A week with no spend says nothing about how leads respond to spend.
        weeks = [
            (w.spend, w.leads if leads == "crm" else w.platform_leads, w.demand)
            for w in c.weeks
            if w.spend > 0
        ]
        items.append(
            Item(
                c.campaign_id,
                c.channel,
                c.market,
                weeks,
                c.current_spend,
                c.low,
                c.high,
                c.value_per_lead,
                c.value_spread,
                fixed,
                *headroom.assess(c.delivery, config),
                c.delivery,
            )
        )
        mql, won = seen.get(c.channel, [(0, 0.0), (0, 0.0)])
        seen[c.channel] = [
            (mql[0] + c.mqls, mql[1] + c.expected_mqls),
            (won[0] + c.wins, won[1] + c.expected_wins_from_mqls),
        ]
    return items, seen
