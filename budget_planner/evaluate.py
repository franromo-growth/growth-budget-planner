"""Score a plan against curves that are known.

Used twice: on Tallybrook's data, whose true curves are in ground_truth.json,
and on the simulated companies of `stress.py`. Nothing here feeds the plan.
"""

from __future__ import annotations

from .plan import Item, Plan


def planner_value(item: Item) -> float:
    """The value of a lead as the planner sees it. Scores the curves alone."""
    return item.value_used


def true_lead_values(truth: dict, items: list[Item], incremental: bool = True):
    """What a lead of each campaign is truly worth, from the generator's parameters.

    Probability of winning by channel, market, company size and email type,
    times the contract value, averaged over the mix of leads the channel brings.
    With `incremental`, times the share of the campaign's leads that would be
    lost without it (below 1 for brand search, when the data says so).
    """
    campaigns = truth.get("response_curves", {}).get("campaigns", {})
    p = truth["parameters"]
    base, tiers = p["base_stage_rates"], p["tiers"]
    values = {}
    for item in items:
        channel = p["channel_funnel_modifiers"][item.channel]
        free = p["free_email_share_by_channel"][item.channel]
        total = 0.0
        for email, email_share in (("free", free), ("business", 1 - free)):
            for tier in tiers.values():
                win = 1.0
                for stage in ("mql", "demo", "opportunity", "won"):
                    rate = base[stage] * channel[stage] * p["email_funnel_modifiers"][email][stage]
                    if stage == "demo":
                        rate *= p["market_demo_modifiers"][item.market]
                    if stage == "won":
                        rate *= tier["won_modifier"]
                    win *= min(rate, 0.95)
                total += email_share * tier["lead_share"] * win * tier["acv_eur"]
        share = campaigns.get(item.key, {}).get("incremental_share", 1.0) if incremental else 1.0
        values[item.key] = total * share
    return lambda item: values[item.key]


def _credit(plan: Plan, spend_now: float) -> float:
    """What money no longer spent is worth: the return it had to reach to pay back."""
    return (plan.hurdle or 0.0) * (sum(i.current for i in plan.items) - spend_now)


def realised_gain(plan: Plan, true_leads, worth=planner_value) -> float:
    """Value a day the plan really adds. `true_leads(item, spend)` is leads a day.

    Money the plan frees and keeps counts at the hurdle: a euro saved is
    worth the value a euro had to bring to pay back in time.
    """
    return sum(
        worth(i) * (true_leads(i, i.planned) - true_leads(i, i.current)) for i in plan.items
    ) + _credit(plan, sum(i.planned for i in plan.items))


def true_value(plan: Plan, true_leads, worth=planner_value) -> float:
    return sum(worth(i) * true_leads(i, i.current) for i in plan.items)


def best_within_bounds(
    plan: Plan, true_leads, true_next_euro, config: dict, worth=planner_value
) -> float:
    """Gain of the best plan allowed the same step, bounds and fixed campaigns.

    A small amount at a time: from the campaign that loses least to the one
    that gains most, or, when the plan may keep money, out of a campaign
    that does not earn the hurdle. Until nothing improves.
    """
    step = config["plan"]["step"]
    spend = {i.key: i.current for i in plan.items}
    floor, ceiling = {}, {}
    for i in plan.items:
        if i.fixed:
            floor[i.key] = ceiling[i.key] = i.current
        else:
            floor[i.key] = min(i.current, max(i.current * (1 - step), i.low))
            ceiling[i.key] = max(i.current, min(i.current * (1 + step), i.high))
    unit = plan.budget / 1000
    hurdle = plan.hurdle

    def change(i: Item, by: float) -> float:
        """Value a day gained (or lost) by moving the campaign's spend by `by`."""
        return worth(i) * (true_leads(i, spend[i.key] + by) - true_leads(i, spend[i.key]))

    # Measured on the leads themselves, not on the slope: a campaign at its
    # ceiling has a slope of zero on one side only.
    for _ in range(3000):
        givers = [i for i in plan.items if spend[i.key] - unit >= floor[i.key]]
        takers = [i for i in plan.items if spend[i.key] + unit <= ceiling[i.key]]
        giver = max(givers, key=lambda i: change(i, -unit)) if givers else None
        others = [i for i in takers if i is not giver]
        taker = max(others, key=lambda i: change(i, unit)) if others else None
        options = []
        if giver and taker:
            options.append((change(taker, unit) + change(giver, -unit), giver, taker))
        if giver and hurdle is not None:
            options.append((change(giver, -unit) + hurdle * unit, giver, None))
        if not options:
            break
        gain, giver, taker = max(options, key=lambda o: o[0])
        if gain <= 1e-12:
            break
        spend[giver.key] -= unit
        if taker:
            spend[taker.key] += unit
    return sum(
        worth(i) * (true_leads(i, spend[i.key]) - true_leads(i, i.current)) for i in plan.items
    ) + _credit(plan, sum(spend.values()))


def naive_gain(
    plan: Plan, true_leads, config: dict, hold_fixed: bool = True, worth=planner_value
) -> float:
    """The common shortcut: take from the worst average return, give to the best.

    Same step and same bounds as the plan. With `hold_fixed` false, the
    campaigns the plan refuses to move (brand search above all) take part
    too, which is what the shortcut does when nobody stops it.
    """
    step = config["plan"]["step"]
    movable = sorted(
        (i for i in plan.items if not (hold_fixed and i.fixed)), key=lambda i: i.average_return
    )
    half = len(movable) // 2
    losers, winners = movable[:half], movable[-half:]
    release = {i.key: max(0.0, i.current - max(i.current * (1 - step), i.low)) for i in losers}
    room = {i.key: max(0.0, min(i.current * (1 + step), i.high) - i.current) for i in winners}
    moved = min(sum(release.values()), sum(room.values()))
    if moved <= 0:
        return 0.0
    gain = 0.0
    for i in losers:
        new = i.current - moved * release[i.key] / sum(release.values())
        gain += worth(i) * (true_leads(i, new) - true_leads(i, i.current))
    for i in winners:
        new = i.current + moved * room[i.key] / sum(room.values())
        gain += worth(i) * (true_leads(i, new) - true_leads(i, i.current))
    return gain


def moves_in_the_right_direction(
    plan: Plan, true_next_euro, worth=planner_value
) -> tuple[int, int]:
    """Of the campaigns the plan moves, how many truly sit on that side of its yardstick."""
    movable = [i for i in plan.items if not i.fixed]
    reference = plan.hurdle or sum(
        worth(i) * true_next_euro(i, i.current) * i.current for i in movable
    ) / sum(i.current for i in movable)
    moved = [i for i in plan.items if i.planned != i.current]
    right = sum(
        (worth(i) * true_next_euro(i, i.current) > reference) == (i.decision == "increase")
        for i in moved
    )
    return right, len(moved)


def power_truth(curves: dict, ceilings: dict | None = None):
    """`curves` maps campaign -> (a, b). Returns the two functions the scorers take.

    `ceilings` maps campaign -> the daily spend above which nothing more comes:
    the searches or the audience have run out, and the extra budget is not
    spent or buys repetitions.
    """
    ceilings = ceilings or {}

    def leads(item: Item, spend: float) -> float:
        a, b = curves[item.key]
        if item.key in ceilings:
            spend = min(spend, max(ceilings[item.key], item.current))
        return a * spend**b if spend > 0 else 0.0

    def next_euro(item: Item, spend: float) -> float:
        a, b = curves[item.key]
        if item.key in ceilings and spend >= max(ceilings[item.key], item.current):
            return 0.0
        return a * b * spend ** (b - 1) if spend > 0 else 0.0

    return leads, next_euro
