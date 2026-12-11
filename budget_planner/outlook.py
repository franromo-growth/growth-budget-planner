"""Two questions that follow the plan: is the budget the right size, and how
will anyone know whether the moves worked."""

from __future__ import annotations

from .curves import Curve
from .plan import Plan, quantile


def payback(plan: Plan, median_days_to_win: float, config: dict) -> list[dict]:
    """Months for the next euro to come back, at three sizes of the whole budget.

    Every campaign is scaled alike, except the channels the plan holds fixed
    because their spend follows demand (brand search): a larger budget there
    is not spent, so they are left out. The next euro of the budget returns
    the spend-weighted mean of the campaigns' next-euro returns. A contract
    pays its annual value month by month, at the gross margin, after the time
    a lead takes to close. Beyond twelve months it is assumed to renew.
    """
    settings = config["payback"]
    wait = median_days_to_win / 30.4

    def months(value_per_euro: float) -> float:
        return wait + 12 / (value_per_euro * settings["gross_margin"])

    held = set(config["plan"]["fixed_channels"])
    items = [i for i in plan.items if i.channel not in held]
    out = []
    for change in settings["scenarios"]:
        spend = {i.key: i.current * (1 + change) for i in items}
        budget = sum(spend.values())
        outside = sum(s for i in items if not i.low <= (s := spend[i.key]) <= i.high)

        def marginal(curve_of, spend=spend, budget=budget) -> float:
            total = 0.0
            for i in items:
                curve, value = curve_of(i)
                total += value * curve.next_euro(spend[i.key]) * spend[i.key]
            return total / budget

        def value(curve_of, spend=spend) -> float:
            return sum(v * c.leads_per_day(spend[i.key]) for i in items for c, v in [curve_of(i)])

        point = marginal(lambda i: (i.curve, i.value_used))
        draws = []
        for d in range(len(items[0].draws)):
            draws.append(
                marginal(lambda i, d=d: (Curve(i.draws[d][0], i.draws[d][1]), i.draws[d][2]))
            )
        now = value(lambda i: (i.curve, i.value_used))
        out.append(
            dict(
                change=change,
                budget=budget,
                value=now,
                average_months=months(now / budget),
                next_euro=point,
                months=months(point),
                months_low=months(quantile(draws, 0.9)),
                months_high=months(quantile(draws, 0.1)),
                pays_back=months(point) <= settings["max_months"],
                months_full_cost=months(
                    point / (1 + settings.get("other_cost_per_media_euro", 0.0))
                ),
                outside_observed=outside / budget,
            )
        )
    return out


def watch(plan: Plan, config: dict) -> list[dict]:
    """What to expect after the moves, and how long it takes to see them.

    Lead counts are small and a step is 15%, so the change is slow to show.
    For each group (campaigns raised, campaigns lowered) this gives the leads
    expected over the watch period with their range, and two waits: the weeks
    after which the change is as likely seen as missed, and the weeks after
    which it is seen four times out of five.
    """
    weeks = config["check"]["weeks"]
    out = []
    for decision in ("increase", "decrease"):
        group = [i for i in plan.items if i.decision == decision and i.planned != i.current]
        if not group:
            continue
        before = sum(7 * i.curve.leads_per_day(i.current) for i in group)
        after = sum(7 * i.curve.leads_per_day(i.planned) for i in group)
        expected = after * weeks
        spread = 1.2816 * expected**0.5
        out.append(
            dict(
                decision=decision,
                campaigns=len(group),
                spend_before=sum(i.current for i in group),
                spend_after=sum(i.planned for i in group),
                leads_per_week_before=before,
                leads_per_week_after=after,
                expected=expected,
                low=max(0.0, expected - spread),
                high=expected + spread,
                # Equal stretches before and after the move, compared as counts.
                weeks_to_see=1.2816**2 * (after + before) / (after - before) ** 2,
                weeks_to_be_sure=2.1232**2 * (after + before) / (after - before) ** 2,
            )
        )
    return out


def by_channel(plan: Plan, median_days_to_win: float, config: dict) -> list[dict]:
    """The payback test of the whole budget, channel by channel."""
    settings = config["payback"]
    wait = median_days_to_win / 30.4

    def months(value_per_euro: float) -> float:
        return wait + 12 / (value_per_euro * settings["gross_margin"])

    held = set(config["plan"]["fixed_channels"])
    channels: dict[str, list] = {}
    for i in plan.items:
        if i.channel not in held and i.current > 0:
            channels.setdefault(i.channel, []).append(i)
    out = []
    for channel, items in channels.items():
        spend = sum(i.current for i in items)
        average = sum(i.average_return * i.current for i in items) / spend
        next_euro = sum(i.next_euro_return * i.current for i in items) / spend
        draws = [
            sum(
                v * Curve(a, b).next_euro(i.current) * i.current
                for i in items
                for a, b, v in [i.draws[d]]
            )
            / spend
            for d in range(len(items[0].draws))
        ]
        low, high = months(quantile(draws, 0.9)), months(quantile(draws, 0.1))
        limit = settings["max_months"]
        out.append(
            dict(
                channel=channel,
                spend=spend,
                average_months=months(average),
                months=months(next_euro),
                months_low=low,
                months_high=high,
                average_pays_back=months(average) <= limit,
                pays_back=months(next_euro) <= limit,
                # Yes or no only when the whole range sits on one side of the limit.
                verdict="Yes" if high <= limit else "No" if low > limit else "Not established",
            )
        )
    return sorted(out, key=lambda r: r["months"])


def tests(plan: Plan, holdouts: list[dict], config: dict) -> list[dict]:
    """A few deliberate changes that would settle what the history cannot.

    The plan's steps are small and slow to read. A holdout or a larger move
    in one market answers a question in weeks.
    """
    out = []
    brand = set(config["demand"]["brand_channels"])
    tested = {h["market"] for h in holdouts}
    untested = [i for i in plan.items if i.channel in brand and i.market not in tested]
    if untested:
        pick = max(untested, key=lambda i: i.current)
        out.append(
            dict(
                kind="brand",
                campaign=pick.key,
                stake=365 * sum(i.current for i in plan.items if i.channel in brand),
                tested=sorted(tested),
            )
        )
    others = [i for i in plan.items if i.fixed and i.channel in config["plan"]["fixed_channels"]]
    others = [i for i in others if i.channel not in brand]
    if others:
        pick = max(others, key=lambda i: i.curve.leads_per_day(i.current))
        out.append(dict(kind="held", campaign=pick.key, stake=365 * sum(i.current for i in others)))
    settings = config["tests"]
    flagged = [
        i
        for i in plan.items
        if not i.fixed
        and not i.brake
        and i.current > 0
        and plan.demand.get(i.channel, (0, 0))[1] > config["plan"]["follows_demand"]
    ]
    if flagged:
        # The channel with most at stake, moved in its two largest markets
        # together so that the change is large enough to read.
        spend: dict[str, float] = {}
        for i in flagged:
            spend[i.channel] = spend.get(i.channel, 0.0) + i.current
        channel = max(spend, key=spend.get)
        group = sorted((i for i in flagged if i.channel == channel), key=lambda i: -i.current)
        picked = group[:2]
        to = {i.key: i.current * min(1 + settings["move"], i.room or 9.0) for i in picked}
        before = sum(7 * i.curve.leads_per_day(i.current) for i in picked)
        after = sum(7 * i.curve.leads_per_day(to[i.key]) for i in picked)
        out.append(
            dict(
                kind="move",
                channel=channel,
                campaigns=[i.key for i in picked],
                held=[i.key for i in group[2:]],
                spend_before=sum(i.current for i in picked),
                spend_after=sum(to.values()),
                leads_before=before,
                leads_after=after,
                weeks_to_be_sure=2.1232**2 * (after + before) / (after - before) ** 2,
                stake=365 * sum(i.current for i in group),
            )
        )
    return out
