"""Write the report: one Markdown file a marketer can read top to bottom."""

from __future__ import annotations

import csv
from pathlib import Path

from . import charts, headroom
from .stress import SCENARIOS

CHANNEL_NAME = {
    "google_search_brand": "Google Search, brand",
    "google_search_generic": "Google Search, generic",
    "google_pmax": "Performance Max",
    "meta": "Meta",
    "linkedin": "LinkedIn",
    "microsoft_search": "Microsoft Search",
    "meta_retargeting": "Meta retargeting",
    "linkedin_retargeting": "LinkedIn retargeting",
}
BRAND_SECTION = 9
DECISION = {
    "increase": "Increase",
    "decrease": "Decrease",
    "blocked": "Cannot rise",
    "borderline": "Borderline",
    "no evidence": "No evidence",
    "fixed": "Not moved",
}


def channel(name: str) -> str:
    return CHANNEL_NAME.get(name, name)


def eur(amount: float, digits: int = 0) -> str:
    sign = "-" if amount < 0 else ""
    return f"{sign}€{abs(amount):,.{digits}f}"


def pct(share: float, digits: int = 0) -> str:
    return f"{100 * share:.{digits}f}%"


def signed(share: float, digits: int = 1) -> str:
    return f"{100 * share:+.{digits}f}%"


def table(header: list[str], rows: list[list[str]]) -> list[str]:
    return [
        "| " + " | ".join(header) + " |",
        "|" + "---|" * len(header),
        *("| " + " | ".join(row) + " |" for row in rows),
        "",
    ]


def channel_rows(plan, held: dict | None = None) -> list[dict]:
    """Spend-weighted average and next-euro return of each channel.

    `held` are the channels whose spend is set by demand: a next-euro return
    read off their curve would mean nothing, so the report does not print it.
    """
    out = {}
    for i in plan.items:
        row = out.setdefault(i.channel, dict(spend=0.0, average=0.0, next=0.0, campaigns=0))
        row["spend"] += i.current
        row["average"] += i.average_return * i.current
        row["next"] += i.next_euro_return * i.current
        row["campaigns"] += 1
    rows = []
    for name, row in out.items():
        rows.append(
            dict(
                channel=name,
                label=channel(name),
                spend=row["spend"],
                campaigns=row["campaigns"],
                average=row["average"] / row["spend"],
                next=row["next"] / row["spend"],
                held=name in (held or {}),
            )
        )
    return sorted(rows, key=lambda r: -r["average"])


def _effect(plan, config: dict) -> str:
    """The expected effect of the plan, in one or two sentences."""
    net = (
        f"{signed(plan.gain / plan.value_now)} ({signed(plan.gain_low / plan.value_now)} to "
        f"{signed(plan.gain_high / plan.value_now)}), about {eur(plan.gain * 365)} a year"
    )
    if plan.hurdle is None or plan.kept <= 0:
        return f"- Expected effect with the same total spend: {net} of attributed contract value."
    return (
        f"- Expected effect: {signed(plan.value_change / plan.value_now)} attributed contract "
        f"value for {pct(plan.kept / plan.budget, 1)} less spend. Each euro kept was "
        f"returning {eur(-plan.value_change / plan.kept, 2)}, against the "
        f"{eur(plan.hurdle, 2)} a euro needs to pay back in "
        f"{config['payback']['max_months']} months. Counting the money kept at that rate, "
        f"the net gain is {net}."
    )


def _and(names: list[str]) -> str:
    """'A', 'A and B', 'A, B and C'."""
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _in_short(result: dict, by_channel: list[dict]) -> list[str]:
    plan, config = result["plan"], result["config"]
    count = {d: sum(i.decision == d for i in plan.items) for d in DECISION}
    moved = [i for i in plan.items if i.planned != i.current]
    lines = [
        f"- Of {len(plan.items)} campaigns, the data supports moving {len(moved)}: "
        f"{sum(i.planned > i.current for i in moved)} up and "
        f"{sum(i.planned < i.current for i in moved)} down. "
        + (
            f"{held} more should go down and "
            f"{'is' if held == 1 else 'are'} already at the lowest spend seen. "
            if (
                held := sum(i.decision == "decrease" and i.planned == i.current for i in plan.items)
            )
            else ""
        )
        + f"{count['no evidence']} show no evidence either way and {count['fixed']} are not "
        "moved on principle. "
        + (
            f"{eur(plan.moved + plan.kept)} a day is freed, "
            f"{pct((plan.moved + plan.kept) / plan.budget, 1)} of the budget: "
            f"{eur(plan.moved)} is re-spent and {eur(plan.kept)} is kept, "
            f"{eur(plan.kept * 365)} a year."
            if plan.hurdle is not None
            else f"{eur(plan.moved)} a day changes hands, "
            f"{pct(plan.moved / plan.budget, 1)} of the budget."
        ),
        *(
            [
                f"- {count['blocked']} more have the return to deserve a rise and no room to "
                "take it: "
                + "; ".join(
                    f"`{i.key}` {headroom.BRAKES[i.brake]}"
                    for i in plan.items
                    if i.decision == "blocked"
                )
                + ". There the lever is not the budget."
            ]
            if count["blocked"]
            else []
        ),
        _effect(plan, config)
        + " It is an optimistic estimate: section 8 scores it against the truth.",
    ]
    fixed = set(config["plan"]["fixed_channels"])
    movable = [r for r in by_channel if r["channel"] not in fixed]
    lines.append(
        "- The average return overstates what more budget would bring: across the channels "
        "the plan can move, by a factor of "
        f"{min(r['average'] / r['next'] for r in movable):.1f} to "
        f"{max(r['average'] / r['next'] for r in movable):.1f}."
    )
    top = by_channel[0]
    if top["channel"] in fixed:
        line = (
            f"- {top['label']} shows the best return, {eur(top['average'], 2)} per euro, and "
            "it is the figure to trust least. "
        )
        if result["holdouts"]:
            h = result["holdouts"][0]
            line += (
                f"When it was switched off in {h['market']} for {h['weeks']} weeks, about "
                f"{pct(h['clicks']['share'])} of its clicks ({pct(h['clicks']['low'])} to "
                f"{pct(h['clicks']['high'])}) arrived anyway through the organic result "
                f"(section {BRAND_SECTION})."
            )
        else:
            line += (
                "Its spend follows demand, so the figure says little about what the campaign "
                "causes. Only switching it off in one market would."
            )
        lines.append(line)
    same = next(r for r in result["payback"] if r["change"] == 0)
    smallest = min(result["payback"], key=lambda r: r["change"])
    failing = [
        channel(r["channel"]) for r in result["payback_by_channel"] if not r["average_pays_back"]
    ]
    limit = config["payback"]["max_months"]
    verdict = "inside" if same["pays_back"] else "beyond"
    lines.append(
        f"- Brand search and retargeting aside, the average euro pays back in "
        f"{same['average_months']:.0f} "
        f"months. The next euro "
        f"takes {same['months']:.0f} ({same['months_low']:.0f} to {same['months_high']:.0f}), "
        f"{verdict} the {limit}-month limit. "
        + (
            "That counts media alone, as if sales had room for the extra customers: "
            f"with sales and marketing costing "
            f"{eur(config['payback']['other_cost_per_media_euro'], 2)} per euro of media, it "
            f"would take {same['months_full_cost']:.0f}. "
            if config["payback"].get("other_cost_per_media_euro")
            else ""
        )
        + (
            "There is room to grow the total."
            if same["pays_back"]
            else "The case for growing the total budget is not there."
        )
        + (
            f" It fails with {pct(-smallest['change'])} less budget too, so by this test the "
            "budget is too large at the margin, and no channel clearly passes on its own. "
            + (
                f"{', '.join(failing)} "
                f"{'does' if len(failing) == 1 else 'do'} not pay back in time even on the "
                "average euro (section 5)."
                if failing
                else ""
            )
            if not smallest["pays_back"]
            else ""
        )
    )
    up = next((w for w in result["watch"] if w["decision"] == "increase"), None)
    if up:
        lines.append(
            "- The moves cannot be judged by lead counts: a step is smaller than the "
            "week-to-week noise. Section 6 says what to watch instead, and proposes three "
            "tests that would settle more, sooner."
        )
    truth = result["truth"]
    if truth:
        full = truth["full"]
        lines.append(
            f"- Scored against the true curves and the true value of a lead, the plan delivers "
            f"a net gain of {signed(full['realised'], 2)} and moves {full['right']} of "
            f"{full['moved']} campaigns in the right direction. Sorting campaigns by average "
            f"return and holding the total fixed delivers {signed(full['naive'], 2)}. Section "
            "8 says where the difference comes from, and what the curves do not add."
        )
    return lines


def _demand_notes(data, plan) -> list[str]:
    if not data.has_demand:
        return [
            "No demand index was available (`non_paid_weekly.csv` is missing), so a busy "
            "season with more spend and more leads is read as spend working. Treat the "
            "elasticities of search campaigns with that in mind.",
            "",
        ]
    return [
        "Demand moves with the calendar, and it moves leads whatever the budget. The fit "
        "takes it into account through a demand index: organic clicks on the brand name, "
        "week by week. “Leads follow demand” is how much of a swing in demand shows in leads "
        "at the same spend (1 means all of it)."
        + "".join(
            f" For {channel(name)} the figure sits at the limit the fit allows: its leads "
            "are too few to measure it."
            for name, (g, _) in plan.demand.items()
            if g >= 1.99
        ),
        "",
        "Where spend itself follows demand, as in search, more searches bring more spend and "
        "more leads together, and the elasticity is the least reliable of the table. A "
        "budget change decided on purpose, and watched as in section 6, is the only way to "
        "confirm it.",
        "",
    ]


def _brand_section(result: dict) -> list[str]:
    plan, config, truth = result["plan"], result["config"], result["truth"]
    fixed = set(config["demand"]["brand_channels"])
    brand = [i for i in plan.items if i.channel in fixed and i.current > 0]
    out = [f"## {BRAND_SECTION}. Brand search: what the holdout says", ""]
    if not brand:
        return []
    spend = sum(i.current for i in brand)
    average = sum(i.average_return * i.current for i in brand) / spend
    out += [
        f"Brand search returns {eur(average, 2)} per euro on attributed value, more than any "
        "other channel. That figure cannot be read as the others: people who search for the "
        "brand already know it, and many would arrive without the ad. The plan does not move "
        "brand for that reason. How many would arrive anyway is a question for a test.",
        "",
    ]
    if not result["holdouts"]:
        out += [
            "There is no such test in this data. The cheapest one is to switch brand search "
            "off in one market for six to eight weeks and compare organic clicks on the brand "
            "name, and leads with no paid source, with the other markets.",
            "",
        ]
        return out
    rows = []
    for h in result["holdouts"]:
        for label, cell in (("Clicks", h["clicks"]), ("Leads", h["leads"])):
            rows.append(
                [
                    f"{h['market']}, {h['weeks']} weeks from {h['start']}",
                    label,
                    f"{cell['withheld']:,.0f}",
                    f"{cell['gained']:+,.0f}",
                    f"{pct(cell['share'])} ({pct(cell['low'])} to {pct(cell['high'])})",
                ]
            )
    h = result["holdouts"][0]
    kept = 1 - h["clicks"]["share"]
    kept_high = 1 - h["clicks"]["low"]
    out += [
        "The data holds one: the brand campaign was switched off, and the organic result and "
        "the leads with no paid source can be compared with what the demand index predicts "
        "for those weeks.",
        "",
        *table(
            [
                "Holdout",
                "Measured in",
                "The campaign would have brought",
                "Arrived without it, above the usual",
                "Share that arrived anyway (80% range)",
            ],
            rows,
        ),
        f"- **In clicks the answer is clear.** About {pct(h['clicks']['share'])} of the clicks "
        "the campaign would have bought came through the organic result instead. Read the "
        f"other way, the campaign adds at most {pct(max(kept_high, 0.0))} of what it is "
        f"credited with, and {pct(max(kept, 0.0))} on the central estimate. If its leads behave "
        f"as its clicks did, "
        f"its return is {eur(average * max(kept, 0.0), 2)} per euro (up to "
        f"{eur(average * max(kept_high, 0.0), 2)}), against {eur(plan.reference, 2)} for "
        + (
            "a euro that pays back in time."
            if plan.hurdle is not None
            else "the next euro of the rest of the budget."
        ),
        "- **In leads the test cannot say.** A few dozen brand leads in one market are lost in "
        "the weekly noise of the leads with no paid source, as the range shows. A longer "
        "holdout, or a second market, would be needed to read it in leads.",
        "- **What follows.** There is no case for adding budget to brand search, whatever its "
        "average return says. Whether to cut it is a second question: the test ran in one "
        "market, and this data cannot say whether a competitor would take the place of the ad.",
        "",
    ]
    if truth and truth.get("brand"):
        out += [
            "Known truth: "
            f"{pct(1 - truth['brand']['incremental_share'])} of brand leads were built to "
            "arrive without the campaign.",
            "",
        ]
    return out


def _payback_by_channel(result: dict) -> list[str]:
    config = result["config"]["payback"]
    limit = config["max_months"]
    rows = result["payback_by_channel"]
    truth = (result["truth"] or {}).get("channel_next_euro")
    wait = result["data"].median_days_to_win / 30.4

    def true_months(name: str) -> str:
        return f"{wait + 12 / (truth[name] * config['gross_margin']):.0f} months"

    out = [
        "Scaling every campaign alike hides where the answer comes from. The same test "
        "channel by channel, at the current spend. The verdict is yes or no only when the "
        "whole 80% range lies on one side of the limit:",
        "",
        *table(
            [
                "Channel",
                "Spend a day",
                "Average euro pays back in",
                "Next euro pays back in (80% range)",
                f"Next euro inside {limit} months",
                *(["In truth"] if truth else []),
            ],
            [
                [
                    channel(r["channel"]),
                    eur(r["spend"]),
                    f"{r['average_months']:.0f} months",
                    f"{r['months']:.0f} months ({r['months_low']:.0f} to {r['months_high']:.0f})",
                    r["verdict"],
                    *([true_months(r["channel"])] if truth else []),
                ]
                for r in rows
            ],
        ),
    ]
    if truth:
        out += [
            "The last column is scored against the true curves and the true value of a lead, "
            "which the planner never reads.",
            "",
        ]
    total = sum(r["spend"] for r in rows)
    passing = [r for r in rows if r["verdict"] == "Yes"]
    open_ = [r for r in rows if r["verdict"] == "Not established"]
    failing = [r for r in rows if not r["average_pays_back"]]
    conclusion = (
        f"{len(passing)} of {len(rows)} channels clearly "
        f"{'passes' if len(passing) == 1 else 'pass'} at the margin."
    )
    flag = result["config"]["plan"]["follows_demand"]
    for r in open_:
        if not r["pays_back"]:
            continue
        conclusion += (
            f" {channel(r['channel'])}, {pct(r['spend'] / total)} of this budget, passes on "
            "its central estimate, with a range that crosses the limit"
            + (
                " and on the curve this report trusts least (section 2)"
                if result["plan"].demand.get(r["channel"], (0, 0))[1] > flag
                else ""
            )
            + ". The move proposed in section 6 is the way to settle it."
        )
    short = [channel(r["channel"]) for r in open_ if not r["pays_back"]]
    if short:
        conclusion += (
            f" {_and(short)} fail{'s' if len(short) == 1 else ''} on the central "
            "estimate, with a range that reaches the limit."
        )
    if truth:
        limit_return = 12 / ((limit - wait) * config["gross_margin"])
        truly = [channel(n) for n, v in truth.items() if v >= limit_return]
        conclusion += " In truth " + (
            f"{', '.join(truly)} pass{'es' if len(truly) == 1 else ''}."
            if truly
            else "none passes."
        )
    for r in failing:
        conclusion += (
            f" {channel(r['channel'])}, {pct(r['spend'] / total)} of this budget, does not pay "
            f"back in {limit} months even on its average euro."
        )
    out += [
        conclusion,
        "",
        "What follows, stated plainly. By this test the budget is too large at the margin. "
        + (
            "The plan in section 4 applies the same test campaign by campaign: it lowers the "
            "ones whose next euro does not pay back, raises only the ones whose next euro does "
            "and that have room, and keeps the difference. One step at a time, so it says "
            "where the cut starts and not where it ends."
            if result["plan"].hurdle is not None
            else "The plan in section 4 keeps the total fixed, so it moves money from "
            "campaigns that fail this test badly to campaigns that fail it less. Money freed "
            "from a channel that does not pay back should only be re-spent where the next "
            "euro does, and otherwise kept."
        )
        + (
            " And a channel that fails on its average euro is a decision for the business, "
            "not for a reallocation step: cut it, or defend it with evidence that a last-click "
            "table cannot give, such as a holdout by region. The verdict rests on the limit of "
            f"{limit} months, on contracts that renew, and on media cost alone. It also rests "
            "on last-click attribution, which is hardest on the channels that create demand "
            "for others to collect (section 10)."
            if failing
            else ""
        ),
        "",
    ]
    return out


def _tests_section(result: dict) -> list[str]:
    tests = result.get("tests")
    if not tests:
        return []
    out = [
        "### Tests worth running",
        "",
        "The plan's steps are small and slow to read. A few deliberate changes would settle "
        "more, and sooner, than the plan itself:",
        "",
    ]
    rows = []
    for t in tests:
        if t["kind"] == "brand":
            rows.append(
                [
                    "A second brand holdout",
                    f"Switch `{t['campaign']}` off for 8 weeks",
                    "Whether the result"
                    + (f" in {', '.join(t['tested'])}" if t["tested"] else "")
                    + " holds in another market, and whether a competitor takes the ad's place",
                    f"{eur(t['stake'])} a year of brand search spend",
                ]
            )
        elif t["kind"] == "held":
            rows.append(
                [
                    "A first retargeting holdout",
                    f"Exclude half of the audience of `{t['campaign']}` for 8 weeks",
                    "How many of its leads come back without the ad. Nothing in this data "
                    "measures it",
                    f"{eur(t['stake'])} a year of retargeting spend",
                ]
            )
        else:
            names = " and ".join(f"`{c}`" for c in t["campaigns"])
            rows.append(
                [
                    f"One larger move in {channel(t['channel'])}, whose spend follows demand",
                    f"Raise {names} together from {eur(t['spend_before'])} to "
                    f"{eur(t['spend_after'])} a day, and leave the markets of the channel the plan "
                    "does not move as they are, to compare",
                    f"The channel's elasticity. Leads should go from {t['leads_before']:.1f} "
                    f"to {t['leads_after']:.1f} a week, which takes about "
                    f"{t['weeks_to_be_sure']:.0f} weeks to read against those markets",
                    f"{eur(t['stake'])} a year of spend in the channel, whose payback "
                    "verdict rests on that curve",
                ]
            )
    out += table(["Test", "What to do", "What it settles", "What is at stake"], rows)
    return out


def _headroom_notes(data, config: dict) -> list[str]:
    if not data.has_delivery:
        return [
            "No delivery data was available (`delivery_weekly.csv` is missing), so nothing "
            "checks whether a larger budget would be spent. Before raising a search campaign, "
            "look at its impression share lost to budget; before raising a Meta or LinkedIn "
            "campaign, at its frequency and the share of the audience it already reaches.",
            "",
        ]
    limits = config["headroom"]
    return [
        "A good return is not enough to raise a budget: the platform must have somewhere to "
        "spend it. Each type of campaign answers that with its own figures, read over the "
        f"latest {config['data']['current_spend_weeks']} weeks, and a campaign that fails "
        "the test is marked “cannot rise” whatever its return.",
        "",
        f"- **Search.** A campaign can rise if it loses at least "
        f"{pct(limits['min_search_lost_to_budget'])} of its eligible impressions to budget, "
        "and only as far as buying them back. Impressions lost to rank need a better bid or "
        "a better ad, not more budget. A high share lost to budget has a second reading: "
        "the bids or the target may be too generous for the budget. Lowering them buys more "
        "clicks for the same money, and is worth trying before the budget is raised.",
        f"- **Meta and LinkedIn.** A campaign cannot rise once it has reached "
        f"{pct(limits['max_audience_reached'])} of its audience or shows "
        f"{limits['max_frequency']:g} times a week to each person. More budget would buy "
        "repetitions.",
        f"- **Any campaign.** One that spends under {pct(limits['min_budget_use'])} of the "
        "budget it has is not held back by its budget.",
        "",
    ]


def _plan_rows(plan, tested: set, held: dict) -> list[list[str]]:
    order = {
        "increase": 0,
        "blocked": 1,
        "decrease": 2,
        "borderline": 3,
        "no evidence": 4,
        "fixed": 5,
    }
    rows = []
    for i in sorted(plan.items, key=lambda i: (order[i.decision], -i.next_euro_return)):
        change = eur(i.current)
        if i.planned != i.current:
            change = f"{eur(i.current)} → {eur(i.planned)}"
        elif i.decision in ("increase", "decrease"):
            change += ", already at the edge of what it has spent"
        rows.append(
            [
                f"`{i.key}`",
                eur(i.average_return, 2),
                "Not read"
                if i.channel in held
                else f"{eur(i.next_euro_return, 2)} "
                f"({i.next_euro_low:.2f} to {i.next_euro_high:.2f})",
                "" if i.channel in held else pct(i.probability_above),
                DECISION[i.decision]
                + (
                    ", on lost impressions"
                    if i.decision == "increase" and i.channel in tested
                    else ""
                ),
                change,
                headroom.reading(i.delivery)
                + (f": {headroom.BRAKES[i.brake]}" if i.brake and not i.fixed else ""),
            ]
        )
    return rows


def _planted(result: dict) -> list[str]:
    """The budget problems built into the data, next to what the planner did with them."""
    plan, truth = result["plan"], result["truth"]
    if not truth["split"]:
        return []
    right = sum(
        (row["decision"] == "increase") == row["truly_above"]
        for row in truth["split"]
        if row["decision"] in ("increase", "decrease")
    )
    judged = sum(row["decision"] in ("increase", "decrease") for row in truth["split"])
    out = [
        "Budget problems were built into the data, with sizes fixed before the planner "
        "was run on them.",
        "",
        "**One split copied to every market.** Every market spends the same share on each "
        "channel, although a lead does not cost the same everywhere. The campaigns where "
        "the cost was changed, and what the plan does with them:",
        "",
        *table(
            ["Campaign", "Planted cost of a lead", "Plan", "True next euro against the bar"],
            [
                [
                    f"`{row['key']}`",
                    signed(row["relative_cost"] - 1, 0),
                    DECISION[row["decision"]],
                    "Above" if row["truly_above"] else "Below",
                ]
                for row in truth["split"]
            ],
        ),
        f"Of the {judged} the plan would raise or lower, {right} go the way the truth says. "
        "A cheaper lead is not always a better euro: a channel whose leads close worst stays "
        "below the rest even where it is cheapest.",
        "",
    ]
    h = result["holdouts"][0] if result["holdouts"] else None
    rows = []
    if truth.get("brand") and h:
        rows.append(
            [
                "Brand search collects demand",
                f"{pct(1 - truth['brand']['incremental_share'])} of its leads arrive anyway",
                f"{pct(h['clicks']['share'])} of its clicks arrived anyway "
                f"({pct(h['clicks']['low'])} to {pct(h['clicks']['high'])})",
            ]
        )
    flagged = sorted(
        channel(name)
        for name, (_, follows) in plan.demand.items()
        if follows > result["config"]["plan"]["follows_demand"]
    )
    true_followers = sorted(
        channel(name) for name in plan.demand if name in (truth.get("spend_follows_demand") or [])
    )
    if true_followers:
        rows.append(
            [
                "Spend follows demand",
                ", ".join(true_followers),
                "Flagged: " + (", ".join(flagged) if flagged else "none"),
            ]
        )
    kinds = {
        "rank_limited": "A good return with no room, in search",
        "audience_exhausted": "Cheap leads with no room, in Meta",
    }
    for case in truth["no_room"]:
        i = case["item"]
        ceiling = truth["ceilings"].get(i.key)
        found = DECISION[i.decision]
        if i.brake:
            found += f": {headroom.BRAKES[i.brake]}"
        rows.append(
            [
                kinds[case["kind"]],
                f"`{i.key}` stops growing at {eur(ceiling)} a day and spends {eur(i.current)}",
                found,
            ]
        )
    if rows:
        out += table(["Planted problem", "Truth", "Found"], rows)
    blocked = [i for i in plan.items if i.decision == "blocked"]
    if blocked:
        step = result["config"]["plan"]["step"]
        tight = sum(
            truth["ceilings"].get(i.key, float("inf")) < i.current * (1 + step) for i in blocked
        )
        out += [
            f"The plan holds back {len(blocked)} campaigns whose return asked for a rise. In "
            f"truth {tight} of them had less room than one step."
            + (
                f" Made without the platforms' figures, the same plan delivers "
                f"{signed(truth['blind']['realised'], 2)} instead of "
                f"{signed(truth['full']['realised'], 2)}."
                if truth.get("blind")
                else ""
            ),
            "",
        ]
    return out


def _elasticity_note(plan, truth: dict, config: dict) -> list[str]:
    held = config["plan"]["fixed_channels"]
    movable = [n for n in plan.elasticity if n not in held]
    missed = [
        n
        for n in movable
        if not plan.elasticity[n][1] <= truth["elasticity"][n] <= plan.elasticity[n][2]
    ]
    found = sorted(movable, key=lambda n: plan.elasticity[n][0])
    true = sorted(movable, key=lambda n: truth["elasticity"][n])
    out = (
        "Every campaign of a channel shares its elasticity, so inside a channel the next euro "
        "is the average return times that one number, and the two rank the campaigns in the "
        "same order by construction. The curves can only change the order between channels, "
        "and that rests on these few numbers. "
    )
    if missed:
        out += f"The range misses the truth for {', '.join(channel(n) for n in missed)}. "
    out += (
        f"Estimated, {channel(found[0])} saturates fastest and {channel(found[-1])} slowest. "
        f"In truth it is {channel(true[0])} and {channel(true[-1])}."
        if (found[0], found[-1]) != (true[0], true[-1])
        else f"The order between channels is right at both ends: {channel(true[0])} saturates "
        f"fastest and {channel(true[-1])} slowest."
    )
    return [out, ""]


def _truth_section(result: dict) -> list[str]:
    plan, truth, config = result["plan"], result["truth"], result["config"]
    alone, full = truth["curves_only"], truth["full"]
    score_header = "Net gain" if plan.hurdle is not None else "With the same total spend"
    out = [
        "## 8. Checked against the truth, and where the method breaks",
        "",
        "Tallybrook is simulated, so the real curve of every campaign and the real value of "
        "its leads are known. The planner never reads them; they are used here only to score "
        "the plan.",
        "",
        *table(
            [
                "Channel",
                "Elasticity estimated",
                "80% range",
                "True elasticity",
                "Leads follow demand, estimated",
                "True",
            ],
            [
                [
                    channel(name),
                    f"{point:.2f}",
                    f"{low:.2f} to {high:.2f}",
                    f"{truth['elasticity'][name]:.2f}",
                    f"{plan.demand[name][0]:.2f}",
                    f"{truth['demand_exponent'][name]:.2f}"
                    if truth["demand_exponent"].get(name) is not None
                    else "",
                ]
                for name, (point, low, high, _) in plan.elasticity.items()
            ],
        ),
        *_elasticity_note(plan, truth, config),
        *_planted(result),
        *table(
            ["Channel", "Channel ratio used", "True channel ratio"],
            [
                [channel(name), f"{r['used']:.2f}", f"{truth['ratio'][name]:.2f}"]
                for name, r in plan.ratio.items()
            ],
        ),
        "The plan is scored twice. First on its curves alone, taking the planner's value of a "
        "lead as right. Then on everything, with the true value of a lead, counting for brand "
        "search and retargeting only the leads that would be lost without the campaign. In "
        "both, no campaign can spend past its true ceiling: the searches or the audience run "
        "out."
        + (
            " The figures are net gains, as in section 4: the value added or given up, plus "
            f"the money no longer spent counted at {eur(plan.hurdle, 2)} per euro. The "
            "shortcut holds the total fixed, so it cannot stop spending where money does "
            "not pay back."
            if plan.hurdle is not None
            else ""
        ),
        "",
        *table(
            [score_header, "Curves alone", "Curves and lead values"],
            [
                ["What the plan expects", signed(truth["predicted"], 2), ""],
                [
                    "What the plan really delivers",
                    signed(alone["realised"], 2),
                    signed(full["realised"], 2),
                ],
                [
                    "The best possible plan under the same limits",
                    signed(alone["best"], 2),
                    signed(full["best"], 2),
                ],
                [
                    "Sorting by average return, brand and retargeting held out",
                    signed(alone["naive"], 2),
                    signed(full["naive"], 2),
                ],
                [
                    "Sorting by average return, brand and retargeting included",
                    signed(alone["naive_with_brand"], 2),
                    signed(full["naive_with_brand"], 2),
                ],
                [
                    "Campaigns moved in the right direction",
                    f"{alone['right']} of {alone['moved']}",
                    f"{full['right']} of {full['moved']}",
                ],
            ],
        ),
        f"Brand search and retargeting aside, the next euro of the budget truly returns "
        f"{eur(truth['true_next_euro'], 2)}; "
        "the planner's estimate is "
        f"{eur(next(r for r in result['payback'] if r['change'] == 0)['next_euro'], 2)}.",
        "",
    ]
    notes = []
    if not full["inside"]:
        notes.append(
            "- **The delivered gain is outside the range stated in section 4.** The curves "
            "hold up; the value of a lead by channel is where the error is, as the second "
            "table shows."
        )
    if plan.hurdle is not None and full["naive"] < 0.9 * full["realised"]:
        notes.append(
            "- **The plan is ahead of the shortcut, and not because it ranks better.** Inside "
            "a channel the next euro ranks campaigns exactly as the average return does, and "
            "between channels the elasticities are too uncertain to reorder them well. The "
            "difference is the bar. The shortcut asks which campaign is better than another "
            "and moves money between them. The plan asks whether a euro pays back, and stops "
            "spending the ones that do not. That question needs a next-euro return, which is "
            "what the curves are for."
        )
    if full["naive"] >= 0.9 * full["realised"]:
        notes.append(
            "- **The shortcut does as well as the curves, and that is no accident.** Inside "
            "a channel the two rank campaigns identically, and between channels the "
            "elasticities are too uncertain to reorder them well. The curves do not give a "
            "better ranking. They turn an average return into a next-euro return, which is "
            "what the answer on the total budget in section 5 needs, and they say which "
            "campaigns the data cannot rank. The shortcut also moves every campaign, where "
            "the plan leaves the uncertain ones alone."
        )
    if truth["shortcut_expects"] > full["naive_with_brand"] and (
        full["naive_with_brand"] < full["naive"]
    ):
        notes.append(
            "- **Funding brand and retargeting looks best and is not.** On the fitted curves, "
            "letting the shortcut move money into them promises "
            f"{signed(truth['shortcut_expects'], 2)}. In truth it gives "
            f"{signed(full['naive_with_brand'], 2)}, less than leaving them out: they spend "
            "what the searches and the site's visitors allow, so the extra budget is not "
            "spent, and the campaigns that gave it up lose their leads. A table of spend and "
            "leads cannot show that, which is why the plan leaves them alone and section "
            f"{BRAND_SECTION} reads the holdout."
        )
    out += [*notes, ""] if notes else []
    versions = result["versions"]
    if versions:
        n = len(versions)

        def mean(pick) -> float:
            return sum(pick(v) for v in versions) / n

        def count(which: str) -> str:
            right = sum(v[which]["right"] for v in versions)
            return f"{right} of {sum(v[which]['moved'] for v in versions)}"

        out += [
            f"One dataset can be lucky. The same company generated {n} more times with other "
            "random numbers, planned and scored the same way, on average:",
            "",
            *table(
                [score_header, "Curves alone", "Curves and lead values"],
                [
                    ["What the plan expects", signed(mean(lambda v: v["predicted"]), 2), ""],
                    *(
                        [
                            label,
                            signed(mean(lambda v, k=key: v["curves_only"][k]), 2),
                            signed(mean(lambda v, k=key: v["full"][k]), 2),
                        ]
                        for label, key in (
                            ("What the plan really delivers", "realised"),
                            ("The best possible plan under the same limits", "best"),
                            ("Sorting by average return, brand and retargeting held out", "naive"),
                            (
                                "Sorting by average return, brand and retargeting included",
                                "naive_with_brand",
                            ),
                        )
                    ),
                    ["Campaigns moved in the right direction", count("curves_only"), count("full")],
                    [
                        "Delivered gain inside the stated range",
                        f"{sum(v['curves_only']['inside'] for v in versions)} of {n} versions",
                        f"{sum(v['full']['inside'] for v in versions)} of {n} versions",
                    ],
                ],
            ),
        ]
        if mean(lambda v: v["full"]["naive"]) > mean(lambda v: v["full"]["realised"]):
            out += [
                "Across these versions the shortcut is ahead of the plan. It moves every "
                "campaign one step; the plan moves only those with evidence, and here that "
                "caution costs gain.",
                "",
            ]
    out += [
        "Even that is the easy check: the data was generated with the same kind of curve the "
        "planner fits. So the method is rerun on simulated companies with the same campaigns "
        f"under harder rules, {config['stress']['runs']} companies per rule. These test the "
        "curves only; the value of a lead is taken as known.",
        "",
    ]
    return out


def _stress_notes(scores: dict) -> list[str]:
    def over(s: dict) -> float:
        return s["predicted"] / s["realised"]

    def share(s: dict) -> float:
        return s["right"] / s["moved"]

    by_over = sorted(scores, key=lambda k: over(scores[k]))
    by_share = sorted(scores, key=lambda k: share(scores[k]))
    by_error = max(scores, key=lambda k: scores[k]["elasticity_error"])
    return [
        f"- **The plan expects more than it delivers under every rule**: from "
        f"{over(scores[by_over[0]]):.2f} times ({SCENARIOS[by_over[0]].lower()}) to "
        f"{over(scores[by_over[-1]]):.2f} times ({SCENARIOS[by_over[-1]].lower()}). Money goes "
        "to the campaigns that look best, and some look best by luck.",
        f"- **The direction of the moves holds better than their promised size**: from "
        f"{pct(share(scores[by_share[0]]))} of moves in the right direction "
        f"({SCENARIOS[by_share[0]].lower()}) to {pct(share(scores[by_share[-1]]))} "
        f"({SCENARIOS[by_share[-1]].lower()}).",
        f"- **The curves are furthest off under the rule “{SCENARIOS[by_error].lower()}”** "
        f"(elasticity error {scores[by_error]['elasticity_error']:.2f}, against "
        f"{scores['ideal']['elasticity_error']:.2f} under ideal rules).",
        "- **Spend that follows demand is the case to worry about in a real account.** Weeks "
        "with more demand have more spend and more leads, and the method reads that as spend "
        "working. How large the error is depends on how much of the movement in spend was "
        "decided and how much followed demand. In these simulated companies the quarterly "
        "budget changes are larger than the swings in demand. Where budgets only follow "
        "demand, the curves would say nothing.",
        "",
    ]


def render(result: dict) -> str:
    plan, config, data = result["plan"], result["config"], result["data"]
    settings = config["plan"]
    flagged_channels = {
        name
        for name, (_, follows) in plan.demand.items()
        if follows > settings["follows_demand"] and name not in settings["fixed_channels"]
    }
    by_channel = channel_rows(plan, config["plan"]["fixed_channels"])
    weeks = max(len(c.weeks) for c in data.campaigns.values())
    out = [
        "# Tallybrook: where the next euro should go",
        "",
        f"Data up to {data.as_of}: {len(plan.items)} campaigns, {weeks} weeks, "
        f"{eur(plan.budget)} a day ({eur(plan.budget * 30.4)} a month). "
        "Generated by `python -m budget_planner`; do not edit by hand.",
        "",
        "Every return in this report is annual contract value that the CRM attributes to a "
        "campaign's last click, per euro of spend. It is attributed, not incremental: it does "
        "not say what would have happened without the ad.",
        "",
        "## In short",
        "",
        *_in_short(result, by_channel),
        "",
        "## 1. The average euro and the next euro",
        "",
        "The average return says what a campaign has done with all its budget. The next-euro "
        "return says what one more euro would do. Budgets should follow the second.",
        "",
        "![Average and next-euro return by channel](average_vs_next_euro.svg)",
        "",
        *table(
            ["Channel", "Campaigns", "Spend a day", "Average euro returns", "Next euro returns"],
            [
                [
                    r["label"],
                    str(r["campaigns"]),
                    eur(r["spend"]),
                    eur(r["average"], 2),
                    "Not read" if r["held"] else eur(r["next"], 2),
                ]
                for r in by_channel
            ],
        ),
        "“Not read”: the spend of brand search and retargeting is set by how many people "
        "search for the brand or visit the site, not by the budget. One more euro there "
        "would mostly not be spent, so a next-euro return read off their curve would mean "
        "nothing. Section 9 asks the question that does apply to them.",
        "",
        "## 2. How leads respond to spend",
        "",
        "For each channel, the elasticity: the percentage of extra leads that 1% more spend "
        "brings. At 1 the channel scales in proportion; near 0 it is saturated. One elasticity "
        "is shared by a channel's markets, because single campaigns are too noisy to estimate "
        "their own.",
        "",
        *table(
            [
                "Channel",
                "Elasticity",
                "80% range",
                "Campaigns behind it",
                *(["Leads follow demand", "Spend follows demand"] if data.has_demand else []),
            ],
            [
                [
                    channel(name),
                    f"{point:.2f}",
                    f"{low:.2f} to {high:.2f}",
                    str(n) + (" (nothing to borrow from)" if n == 1 else ""),
                    *(
                        [
                            f"{plan.demand[name][0]:.2f}",
                            "Yes: needs a test"
                            if plan.demand[name][1] > settings["follows_demand"]
                            else "No",
                        ]
                        if data.has_demand
                        else []
                    ),
                ]
                for name, (point, low, high, n) in plan.elasticity.items()
            ],
        ),
        *_demand_notes(data, plan),
    ]
    example = max(
        (i for i in plan.items if i.planned != i.current),
        key=lambda i: abs(i.planned - i.current),
        default=max(plan.items, key=lambda i: i.current),
    )
    out += [
        f"One campaign as an example. Each dot is a week, the line is the curve and the band "
        f"its 80% range: `{example.key}`.",
        "",
        "![Response curve](response_curve.svg)",
        "",
        "## 3. What a lead is worth, by channel",
        "",
        "A lead's value comes from `crm-to-bidding`, by market, company size and email type. "
        "That value does not know the channel, and channels differ: the same profile of lead "
        "closes more often from one channel than from another. So what happened is compared "
        "with what the lead values predicted, in two steps. Lead to MQL (a lead that "
        "marketing has qualified) has hundreds of records per channel and is measured well. "
        "MQL to won deal has a few dozen and is pulled towards 1 with the weight of "
        f"{config['value']['ratio_prior']} records. The ratio used is the product of the two.",
        "",
        *table(
            [
                "Channel",
                "MQLs seen",
                "MQLs predicted",
                "Deals won",
                "Deals predicted",
                "Ratio used",
            ],
            [
                [
                    channel(name),
                    f"{r['steps'][0][0]:,}",
                    f"{r['steps'][0][1]:,.0f}",
                    str(r["steps"][1][0]),
                    f"{r['steps'][1][1]:.1f}",
                    f"{r['used']:.2f}",
                ]
                for name, r in plan.ratio.items()
            ],
        ),
        "Only leads older than "
        f"{config['data']['mature_days']} days are counted, so that recent leads which have "
        "not had time to close do not drag the ratio down.",
        "",
        "`crm-to-bidding` prints a ratio per channel too, and its figures are not these. "
        "There it is a raw reading, value won over value predicted in one step. Here the "
        "gap is measured in two steps and the second, which rests on a few dozen deals, is "
        "pulled towards 1. The two agree on direction and differ in size, most where deals "
        "are few.",
        "",
        "## 4. The plan",
        "",
        (
            "The bar is the return a euro needs to pay back within "
            f"{config['payback']['max_months']} months: {eur(plan.reference, 2)} of contract "
            "value per euro (section 5 explains the sum). A campaign moves only if the "
            "probability that its next euro clears that bar is at least "
            if plan.hurdle is not None
            else "A campaign moves only if the probability that its next euro beats the next "
            f"euro of the movable budget as a whole ({eur(plan.reference, 2)}) is at least "
        )
        + f"{pct(settings['evidence'])}, or at most {pct(1 - settings['evidence'])}. A campaign "
        f"within {100 * settings['borderline']:.0f} points of either threshold is marked "
        "borderline and left alone: another set of draws could put it on the other side. A "
        f"move is one step of {pct(settings['step'])}, kept inside the spend the campaign has "
        "actually seen. "
        + (
            "Every campaign below the bar gives its step. The campaigns above it take what "
            "they have room for, and the rest is kept: the total can fall and never rises."
            if plan.hurdle is not None
            else "Total spend does not change."
        ),
        "",
        *_headroom_notes(data, config),
        *table(
            [
                "Campaign",
                "Average euro",
                "Next euro (80% range)",
                "Chance it clears the bar",
                "Decision",
                "Spend a day",
                "What its platform reports",
            ],
            _plan_rows(plan, flagged_channels, settings["fixed_channels"]),
        ),
    ]
    if any(i.decision == "increase" and i.channel in flagged_channels for i in plan.items):
        out += [
            "“Increase, on lost impressions”: the channel's spend follows demand (section 2), "
            "so its curve is the least reliable here, and brand search and retargeting are "
            "held fixed for that reason. These campaigns are not, because their platform "
            "shows impressions lost to budget: evidence of room that does not come from the "
            "curve. The rise rests on that evidence and is judged by whether the money was "
            "spent where the plan said. It is not a test of the curve, and the campaigns it "
            "moves stay out of the comparison in section 6.",
            "",
            "The demand index has a blind spot of its own. Organic clicks on the brand name "
            "are partly the work of Meta and LinkedIn. Holding them constant removes what "
            "those channels do through awareness, so the plan's direction, less LinkedIn and "
            "Meta and more search, is the one a last-click table always gives. Section 5 "
            "says what that means for the decision.",
            "",
        ]
    reasons = sorted({i.fixed for i in plan.items if i.fixed})
    out += ["Not moved:", "", *(f"- {reason.capitalize()}." for reason in reasons), ""]
    payback = config["payback"]
    for i in plan.items:
        if i.fixed and i.channel not in settings["fixed_channels"] and i.current > 0:
            months = data.median_days_to_win / 30.4 + 12 / (
                i.average_return * payback["gross_margin"]
            )
            out += [
                f"`{i.key}` is too small for a curve and large enough for a decision. It "
                f"spends {eur(i.current)} a day, {eur(i.current * 365)} a year, for under one "
                f"lead a week. Its average euro returns {eur(i.average_return, 2)}, which takes "
                f"{months:.0f} months to pay back against a limit of {payback['max_months']}. "
                "The plan does not move it. Someone should decide whether it stays.",
                "",
            ]
    out += [
        _effect(plan, config)[2:] + " Read it as an optimistic estimate. The range covers the "
        "curves, the value of a lead and the channel ratio, but it is computed on the same "
        "data that picked the campaigns, so luck in the picking is counted as gain. It does "
        "not cover attribution, or a curve of another shape. Section 8 measures how much the "
        "plan delivers of what it expects.",
        "",
        "How large this lever is depends on the account: how far the campaigns' next-euro "
        "returns are from the bar, how much of the budget is in the weak ones, and how far a "
        f"step may go. Here the next euro returns from "
        f"{eur(min(i.next_euro_return for i in plan.items if not i.fixed), 2)} to "
        f"{eur(max(i.next_euro_return for i in plan.items if not i.fixed), 2)}. Weigh the "
        "result against the other levers: what signal the bidder receives, whether "
        "conversions arrive, and whether the channels cause the sales they are credited with.",
        "",
        "The same plan as a file: `plan.csv`.",
        "",
        "## 5. Is the total budget the right size?",
        "",
        "Not a search for the best total, which would mean guessing far outside what has been "
        "observed. Three sizes are tested, every campaign scaled alike. Brand search and "
        "retargeting are left out: their spend follows demand and site traffic, a larger "
        "budget there would not be spent, and their return would flatter the answer. A "
        "contract pays its "
        "annual value month by month at a gross margin of "
        f"{pct(config['payback']['gross_margin'])}, "
        f"{data.median_days_to_win:.0f} days after the lead on the median, and is "
        "assumed to renew after twelve months.",
        "",
        *table(
            [
                "Budget without brand and retargeting",
                "A day",
                "Average euro pays back in",
                "Next euro pays back in (80% range)",
                f"Inside {config['payback']['max_months']} months",
                "Budget outside observed spend",
            ],
            [
                [
                    "Current" if r["change"] == 0 else signed(r["change"], 0),
                    eur(r["budget"]),
                    f"{r['average_months']:.0f} months",
                    f"{r['months']:.0f} months ({r['months_low']:.0f} to {r['months_high']:.0f})",
                    "Yes" if r["pays_back"] else "No",
                    pct(r["outside_observed"]),
                ]
                for r in result["payback"]
            ],
        ),
        "The last column is the share of the budget that would sit at a level its campaign has "
        "rarely or never run at. The higher it is, the more that row is an extrapolation.",
        "",
        *_payback_by_channel(result),
        "## 6. How to know whether it worked",
        "",
    ]
    watch_weeks = config["check"]["weeks"]
    if result["watch"]:
        out += table(
            [
                "Group",
                "Campaigns",
                "Spend a day",
                "Leads a week",
                f"Leads expected in {watch_weeks} weeks (80% range)",
                "Weeks until the change may show",
                "Weeks for a reliable read",
            ],
            [
                [
                    "Raised" if w["decision"] == "increase" else "Lowered",
                    str(w["campaigns"]),
                    f"{eur(w['spend_before'])} → {eur(w['spend_after'])}",
                    f"{w['leads_per_week_before']:.1f} → {w['leads_per_week_after']:.1f}",
                    f"{w['expected']:.0f} ({w['low']:.0f} to {w['high']:.0f})",
                    f"{w['weeks_to_see']:.0f}",
                    f"{w['weeks_to_be_sure']:.0f}",
                ]
                for w in result["watch"]
            ],
        )
        up = next((w for w in result["watch"] if w["decision"] == "increase"), None)
        out += [
            f"- **Do not judge the move by lead counts after {watch_weeks} weeks.** The change "
            "is smaller than the week-to-week noise. The last two columns compare equal "
            "stretches before and after the move: the first is the wait after which the change "
            "is as likely to be seen as missed, the second the wait after which it is seen four "
            "times out of five.",
        ]
        down = next((w for w in result["watch"] if w["decision"] == "decrease"), None)
        compare = (
            "Compare with the campaigns of the same channels that were left alone, or with what "
            "the curve expects for those weeks given the demand index, and not with the plain "
            "count of before: a raw before and after misreads any move made just ahead of a "
            "quiet season."
        )
        for w, name in ((down, "cuts"), (up, "increase")):
            if not w:
                continue
            change = abs(w["leads_per_week_after"] - w["leads_per_week_before"])
            if w["weeks_to_be_sure"] > 104:
                out.append(
                    f"- **The {name} cannot be judged by leads at all.** About {change:.1f} "
                    f"leads a week is at stake, and {w['weeks_to_be_sure']:.0f} weeks is longer "
                    "than anyone will wait. Judge it by whether the money went where the plan "
                    "said."
                )
            elif name == "cuts":
                out.append(
                    f"- **Undo the cuts** if, after {w['weeks_to_be_sure']:.0f} weeks, the "
                    f"lowered campaigns have lost clearly more than the {change:.1f} leads a "
                    f"week the curves expect. Then the curves were too flat. {compare} Earlier "
                    "than that, a bad stretch proves nothing."
                )
            else:
                out.append(
                    f"- **Undo the increase** if, after {w['weeks_to_be_sure']:.0f} weeks, the "
                    f"raised campaigns have not gained. {compare}"
                )
        out += [
            "- **Check that the money moved.** A campaign on a target cost or target return "
            "may not spend a higher budget, and a search campaign that already shows for nearly "
            "every search cannot. If spend does not follow the budget, the budget was not the "
            "lever. And money that is freed has to be kept: if it drifts back into other "
            "campaigns, the plan was not carried out.",
            "- **Take the next step only after rerunning this report** with the new weeks in.",
            "",
        ]
        out += _tests_section(result)
    else:
        out += ["No campaign moves, so there is nothing to watch.", ""]

    out += [
        "## 7. If the plan used the platforms' own lead counts",
        "",
        "Same method, same values, counting the leads each platform reports instead of the "
        "leads in the CRM.",
        "",
    ]
    counts = {}
    for c in data.campaigns.values():
        cell = counts.setdefault(c.channel, [0, 0])
        cell[0] += sum(w.platform_leads for w in c.weeks)
        cell[1] += sum(w.leads for w in c.weeks)
    other = {r["channel"]: r for r in channel_rows(result["by_platform"])}
    read = [r for r in by_channel if not r["held"]]
    out += table(
        ["Channel", "Leads reported", "Leads in the CRM", "Next euro, reported", "Next euro, CRM"],
        [
            [
                r["label"],
                f"{counts[r['channel']][0]:,}",
                f"{counts[r['channel']][1]:,}",
                "Not read" if r["held"] else eur(other[r["channel"]]["next"], 2),
                "Not read" if r["held"] else eur(r["next"], 2),
            ]
            for r in by_channel
        ],
    )
    crm = {i.key: i.decision for i in plan.items}
    flipped = [i.key for i in result["by_platform"].items if i.decision != crm[i.key]]
    most = max(read, key=lambda r: counts[r["channel"]][0] / counts[r["channel"]][1])
    over = counts[most["channel"]][0] / counts[most["channel"]][1] - 1
    out += [
        f"{most['label']} reports {pct(over)} more leads than the CRM holds, which lifts its "
        f"next-euro return from {eur(most['next'], 2)} to "
        f"{eur(other[most['channel']]['next'], 2)}. {len(flipped)} of {len(plan.items)} "
        "decisions change when the platforms' counts are used"
        + (": " + ", ".join(f"`{k}`" for k in flipped) + "." if flipped else "."),
        "",
    ]

    truth = result["truth"]
    section = 8
    if truth:
        out += _truth_section(result)
    else:
        out += [
            "## 8. Where the method breaks",
            "",
            "The method is rerun on simulated companies with the same campaigns as this data, "
            f"under four sets of rules, {config['stress']['runs']} companies per rule. The true "
            "curves are known there, so the plan can be scored.",
            "",
        ]
    out += table(
        [
            "Rules of the simulated company",
            "Elasticity error",
            "Moves in the right direction",
            "Plan expects",
            "Plan delivers",
            "Best possible",
        ],
        [
            [
                SCENARIOS[name],
                f"{s['elasticity_error']:.2f}",
                f"{s['right']} of {s['moved']}",
                signed(s["predicted"], 2),
                signed(s["realised"], 2),
                signed(s["best"], 2),
            ]
            for name, s in result["stress"].items()
        ],
    )
    out += _stress_notes(result["stress"])
    brand_section = _brand_section(result)
    out += brand_section
    out += [
        f"## {section + (2 if brand_section else 1)}. What this does not do",
        "",
        "- **It does not measure incrementality.** Only an experiment does: a holdout by "
        "region, or switching brand search off in one market. It reads such a test when the "
        "data holds one, for brand search only.",
        "- **It takes Performance Max at its word.** Unless brand terms are excluded, it "
        "collects brand searches and returning visitors like the campaigns this plan holds "
        "fixed. The data does not say whether they are excluded.",
        "- **It does not see effects between channels**, such as Meta or LinkedIn creating "
        "the demand that brand search collects.",
        "- **It does not know sales capacity.** More leads in a market are worth less if "
        "nobody can call them.",
        "- **It does not plan beyond one step.** Curves say little far from the spend they "
        "were fitted on.",
        "- **It does not measure a campaign's ceiling.** It reads what the platforms report: "
        "impression share, frequency, audience reached. Those are their own estimates.",
        "- **It does not touch any account.** It writes a report and a file.",
        "",
    ]
    return "\n".join(out)


def write(result: dict, out_dir: Path) -> None:
    plan = result["plan"]
    (out_dir / "report.md").write_text(render(result), encoding="utf-8")
    example = max(
        (i for i in plan.items if i.planned != i.current),
        key=lambda i: abs(i.planned - i.current),
        default=max(plan.items, key=lambda i: i.current),
    )
    held = result["config"]["plan"]["fixed_channels"]
    charts.write(plan, channel_rows(plan, held), example, out_dir)
    with (out_dir / "plan.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            [
                "campaign_id",
                "channel",
                "market",
                "decision",
                "reason_not_moved",
                "what_holds_it_back",
                "current_daily_spend_eur",
                "planned_daily_spend_eur",
                "daily_spend_freed_eur",
                "average_return",
                "next_euro_return",
                "next_euro_low",
                "next_euro_high",
                "probability_above_bar",
            ]
        )
        for i in plan.items:
            # No next-euro figures where spend is set by demand, as in the report.
            read = i.channel not in held
            writer.writerow(
                [
                    i.key,
                    i.channel,
                    i.market,
                    i.decision,
                    i.fixed,
                    headroom.BRAKES.get(i.brake, ""),
                    f"{i.current:.2f}",
                    f"{i.planned:.2f}",
                    f"{max(i.current - i.planned, 0.0):.2f}",
                    f"{i.average_return:.3f}",
                    f"{i.next_euro_return:.3f}" if read else "",
                    f"{i.next_euro_low:.3f}" if read else "",
                    f"{i.next_euro_high:.3f}" if read else "",
                    f"{i.probability_above:.3f}" if read else "",
                ]
            )
