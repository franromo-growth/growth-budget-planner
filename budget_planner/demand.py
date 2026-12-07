"""Demand that does not come from the ads, and what a brand holdout says.

Both read `non_paid_weekly.csv`: organic clicks on the brand name and leads
with no paid source, by market and week. The file is optional. Without it the
curves are fitted with no demand index and the report says so.
"""

from __future__ import annotations

import math


def _brand(data, config: dict) -> dict:
    """market -> its brand search campaign, if it has one."""
    return {
        c.market: c
        for c in data.campaigns.values()
        if c.channel in config["demand"]["brand_channels"] and c.weeks
    }


def _usable(data, config: dict) -> dict:
    """market -> {week: organic brand clicks}, without the weeks brand search was off.

    When the brand campaign is off, its clicks land on the organic result, and
    the organic series stops being a measure of demand.
    """
    brand = _brand(data, config)
    out: dict = {}
    for (market, week), (clicks, _) in data.non_paid.items():
        campaign = brand.get(market)
        if campaign and any(w.start == week and w.spend <= 0 for w in campaign.weeks):
            continue
        out.setdefault(market, {})[week] = clicks
    return out


def index(data, config: dict) -> dict:
    """Demand index by week, 1 on average: organic brand clicks, markets averaged."""
    by_week: dict = {}
    for series in _usable(data, config).values():
        mean = sum(series.values()) / len(series)
        if mean <= 0:
            continue
        for week, clicks in series.items():
            by_week.setdefault(week, []).append(clicks / mean)
    if not by_week:
        return {}
    raw = {week: sum(values) / len(values) for week, values in by_week.items()}
    mean = sum(raw.values()) / len(raw)
    return {week: value / mean for week, value in raw.items() if value > 0}


def follows(weeks: list) -> float:
    """Correlation between a campaign's weekly spend and the demand index, in logs."""
    pairs = [(math.log(w[0]), math.log(w[2])) for w in weeks if len(w) > 2 and w[0] > 0]
    if len(pairs) < 8:
        return 0.0
    mx = sum(x for x, _ in pairs) / len(pairs)
    mz = sum(z for _, z in pairs) / len(pairs)
    sxx = sum((x - mx) ** 2 for x, _ in pairs)
    szz = sum((z - mz) ** 2 for _, z in pairs)
    if sxx <= 0 or szz <= 0:
        return 0.0
    return sum((x - mx) * (z - mz) for x, z in pairs) / math.sqrt(sxx * szz)


def _recovered(off: list, on: list, paid_on: list) -> dict:
    """Share of what the campaign would have taken that arrived anyway.

    `off` and `on` are (non-paid count, demand index) for the weeks without
    and with the campaign; `paid_on` is (paid count, demand index) with it.
    Each count is taken as proportional to demand, with the scatter seen in
    the weeks the campaign ran.
    """
    rate = sum(n for n, _ in on) / sum(d for _, d in on)
    paid_rate = sum(n for n, _ in paid_on) / sum(d for _, d in paid_on)
    scatter = math.sqrt(sum((n - rate * d) ** 2 for n, d in on) / (len(on) - 1))
    demand = sum(d for _, d in off)
    gained = sum(n for n, _ in off) - rate * demand
    withheld = paid_rate * demand
    # Doubt in the weeks off, and in the baseline they are compared with.
    error = scatter * math.sqrt(len(off) + demand**2 / sum(d * d for _, d in on) * len(on))
    share = gained / withheld if withheld else 0.0
    return dict(
        gained=gained,
        withheld=withheld,
        share=share,
        low=share - 1.2816 * error / withheld if withheld else 0.0,
        high=share + 1.2816 * error / withheld if withheld else 0.0,
    )


def holdouts(data, config: dict, min_weeks: int = 4) -> list[dict]:
    """Stretches where a market's brand campaign was switched off, and what came back."""
    demand = index(data, config)
    out = []
    for market, campaign in _brand(data, config).items():
        weeks = campaign.weeks
        first = next((k for k, w in enumerate(weeks) if w.spend > 0), None)
        if first is None:
            continue
        runs, run = [], []
        for w in weeks[first:]:
            if w.spend <= 0:
                run.append(w)
            else:
                if len(run) >= min_weeks:
                    runs.append(run)
                run = []
        # A campaign still off at the end is paused, not a finished test.
        for run in runs:
            off_weeks = {w.start for w in run}
            every_off = {w.start for w in weeks if w.spend <= 0}
            on = [w for w in weeks if w.start not in every_off and w.start in demand]

            def non_paid(column: int, starts, market=market) -> list:
                return [
                    (data.non_paid[(market, s)][column], demand[s])
                    for s in starts
                    if (market, s) in data.non_paid and s in demand
                ]

            on_starts = [w.start for w in on]
            if len(on_starts) < 12 or not all(s in demand for s in off_weeks):
                continue
            off_starts = sorted(off_weeks)
            out.append(
                dict(
                    market=market,
                    campaign=campaign.campaign_id,
                    start=off_starts[0],
                    weeks=len(off_starts),
                    clicks=_recovered(
                        non_paid(0, off_starts),
                        non_paid(0, on_starts),
                        [(w.clicks, demand[w.start]) for w in on],
                    ),
                    leads=_recovered(
                        non_paid(1, off_starts),
                        non_paid(1, on_starts),
                        [(w.leads, demand[w.start]) for w in on],
                    ),
                )
            )
    return out
