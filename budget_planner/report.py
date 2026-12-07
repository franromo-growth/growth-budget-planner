"""Write the report: one Markdown file a marketer can read top to bottom."""

from __future__ import annotations

import csv
from pathlib import Path

from . import charts
from .stress import SCENARIOS

CHANNEL_NAME = {
    "google_search_brand": "Google Search, brand",
    "google_search_generic": "Google Search, generic",
    "google_pmax": "Performance Max",
    "meta": "Meta",
    "linkedin": "LinkedIn",
    "microsoft_search": "Microsoft Search",
}
DECISION = {
    "increase": "Increase",
    "decrease": "Decrease",
    "no evidence": "No evidence",
    "fixed": "Not moved",
}


def channel(name: str) -> str:
    return CHANNEL_NAME.get(name, name)


def eur(amount: float, digits: int = 0) -> str:
    return f"{amount:,.{digits}f} €"


def pct(share: float, digits: int = 0) -> str:
    return f"{100 * share:.{digits}f} %"


def signed(share: float, digits: int = 1) -> str:
    return f"{100 * share:+.{digits}f} %"


def table(header: list[str], rows: list[list[str]]) -> list[str]:
    return [
        "| " + " | ".join(header) + " |",
        "|" + "---|" * len(header),
        *("| " + " | ".join(row) + " |" for row in rows),
        "",
    ]


def channel_rows(plan) -> list[dict]:
    """Spend-weighted average and next-euro return of each channel."""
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
            )
        )
    return sorted(rows, key=lambda r: -r["average"])


def _in_short(result: dict, by_channel: list[dict]) -> list[str]:
    plan, config = result["plan"], result["config"]
    count = {d: sum(i.decision == d for i in plan.items) for d in DECISION}
    moved = [i for i in plan.items if i.planned != i.current]
    lines = [
        f"- Of {len(plan.items)} campaigns, the data supports moving {len(moved)}: "
        f"{sum(i.planned > i.current for i in moved)} up and "
        f"{sum(i.planned < i.current for i in moved)} down. "
        f"{count['no evidence']} show no evidence either way and {count['fixed']} are not "
        f"moved on principle. {eur(plan.moved)} a day changes hands, "
        f"{pct(plan.moved / plan.budget, 1)} of the budget.",
        f"- Expected effect with the same total spend: {signed(plan.gain / plan.value_now)} "
        f"attributed contract value ({signed(plan.gain_low / plan.value_now)} to "
        f"{signed(plan.gain_high / plan.value_now)}), about {eur(plan.gain * 365)} a year. "
        "It is a small, low-risk gain, not a transformation.",
    ]
    top = by_channel[0]
    lines.append(
        f"- {top['label']} has the best average return, {eur(top['average'], 2)} per euro, "
        f"but its next euro returns {eur(top['next'], 2)}: the average overstates what more "
        f"budget would bring by a factor of {top['average'] / top['next']:.1f}. Across "
        f"channels the factor runs from "
        f"{min(r['average'] / r['next'] for r in by_channel):.1f} to "
        f"{max(r['average'] / r['next'] for r in by_channel):.1f}."
    )
    same = next(r for r in result["payback"] if r["change"] == 0)
    limit = config["payback"]["max_months"]
    verdict = "inside" if same["pays_back"] else "beyond"
    lines.append(
        f"- The average euro pays back in {same['average_months']:.0f} months. The next euro "
        f"takes {same['months']:.0f} ({same['months_low']:.0f} to {same['months_high']:.0f}), "
        f"{verdict} the {limit}-month limit. "
        + (
            "There is room to grow the total."
            if same["pays_back"]
            else "The case for growing the total budget is not there."
        )
    )
    up = next((w for w in result["watch"] if w["decision"] == "increase"), None)
    if up:
        lines.append(
            f"- The moves are too small to judge quickly: the extra leads take about "
            f"{up['weeks_to_see']:.0f} weeks to stand out from chance. Section 6 says what to "
            "watch meanwhile and what would undo them."
        )
    worst = max(result["stress"].values(), key=lambda s: s["predicted"] - s["realised"])
    name = next(k for k, v in result["stress"].items() if v is worst)
    lines.append(
        f"- Where the method is weakest ({SCENARIOS[name].lower()}): it promised "
        f"{signed(worst['predicted'])} and delivered {signed(worst['realised'])}. The direction "
        "of the moves held; the size of the promise did not. Section 8."
    )
    return lines


def _plan_rows(plan) -> list[list[str]]:
    order = {"increase": 0, "decrease": 1, "no evidence": 2, "fixed": 3}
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
                f"{eur(i.next_euro_return, 2)} ({i.next_euro_low:.2f} to {i.next_euro_high:.2f})",
                pct(i.probability_above),
                DECISION[i.decision],
                change,
            ]
        )
    return rows


def render(result: dict) -> str:
    plan, config, data = result["plan"], result["config"], result["data"]
    settings = config["plan"]
    by_channel = channel_rows(plan)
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
                    eur(r["next"], 2),
                ]
                for r in by_channel
            ],
        ),
        "## 2. How leads respond to spend",
        "",
        "For each channel, the elasticity: the percentage of extra leads that 1 % more spend "
        "brings. At 1 the channel scales in proportion; near 0 it is saturated. One elasticity "
        "is shared by a channel's markets, because single campaigns are too noisy to estimate "
        "their own.",
        "",
        *table(
            ["Channel", "Elasticity", "80 % range", "Campaigns behind it"],
            [
                [
                    channel(name),
                    f"{point:.2f}",
                    f"{low:.2f} to {high:.2f}",
                    str(n) + (" (nothing to borrow from)" if n == 1 else ""),
                ]
                for name, (point, low, high, n) in plan.elasticity.items()
            ],
        ),
    ]
    example = max(
        (i for i in plan.items if i.planned != i.current),
        key=lambda i: abs(i.planned - i.current),
        default=max(plan.items, key=lambda i: i.current),
    )
    out += [
        f"One campaign as an example. Each dot is a week, the line is the curve and the band "
        f"its 80 % range: `{example.key}`.",
        "",
        "![Response curve](response_curve.svg)",
        "",
        "## 3. What a lead is worth, by channel",
        "",
        "A lead's value comes from `crm-to-bidding`, by market, company size and email type. "
        "That value does not know the channel, so here each channel's won deals are compared "
        "with the deals its lead values predicted. The raw ratio rests on a few dozen deals "
        f"and is mostly noise, so it is pulled towards 1 with the weight of "
        f"{config['value']['ratio_prior_deals']} deals before it is used.",
        "",
        *table(
            ["Channel", "Deals won", "Deals predicted", "Raw ratio", "Ratio used"],
            [
                [channel(name), str(won), f"{expected:.1f}", f"{raw:.2f}", f"{used:.2f}"]
                for name, (raw, used, won, expected) in plan.ratio.items()
            ],
        ),
        "Only leads older than "
        f"{config['data']['mature_days']} days are counted, so that recent leads which have "
        "not had time to close do not drag the ratio down.",
        "",
        "## 4. The plan",
        "",
        f"A campaign moves only if the probability that its next euro beats the next euro of "
        f"the movable budget as a whole ({eur(plan.reference, 2)}) is at least "
        f"{pct(settings['evidence'])}, or at most {pct(1 - settings['evidence'])}. A move is "
        f"one step of {pct(settings['step'])}, kept inside the spend the campaign has actually "
        "seen. Total spend does not change.",
        "",
        *table(
            [
                "Campaign",
                "Average euro",
                "Next euro (80 % range)",
                "Chance it beats the rest",
                "Decision",
                "Spend a day",
            ],
            _plan_rows(plan),
        ),
    ]
    reasons = sorted({i.fixed for i in plan.items if i.fixed})
    out += ["Not moved:", "", *(f"- {reason.capitalize()}." for reason in reasons), ""]
    out += [
        f"Expected effect: {signed(plan.gain / plan.value_now)} attributed value "
        f"({signed(plan.gain_low / plan.value_now)} to {signed(plan.gain_high / plan.value_now)}"
        f"), {eur(plan.gain * 365)} a year. The chance that it is positive is "
        f"{'over 99 %' if plan.gain_probability > 0.99 else pct(plan.gain_probability)}. "
        "The range covers the curves, the value of a lead and the channel ratio. It "
        "does not cover what the method cannot see: attribution, and whether the curve has the "
        "assumed shape.",
        "",
        "The same plan as a file: `plan.csv`.",
        "",
        "## 5. Is the total budget the right size?",
        "",
        "Not a search for the best total, which would mean guessing far outside what has been "
        "observed. Three sizes are tested, every campaign scaled alike. A contract pays its "
        f"annual value over twelve months at a {pct(config['payback']['gross_margin'])} gross "
        f"margin, {data.median_days_to_win:.0f} days after the lead on the median.",
        "",
        *table(
            [
                "Total budget",
                "A day",
                "Average euro pays back in",
                "Next euro pays back in (80 % range)",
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
                f"Leads expected in {watch_weeks} weeks (80 % range)",
                "Weeks until the change shows",
            ],
            [
                [
                    "Raised" if w["decision"] == "increase" else "Lowered",
                    str(w["campaigns"]),
                    f"{eur(w['spend_before'])} → {eur(w['spend_after'])}",
                    f"{w['leads_per_week_before']:.1f} → {w['leads_per_week_after']:.1f}",
                    f"{w['expected']:.0f} ({w['low']:.0f} to {w['high']:.0f})",
                    f"{w['weeks_to_see']:.0f}",
                ]
                for w in result["watch"]
            ],
        )
        up = next((w for w in result["watch"] if w["decision"] == "increase"), None)
        out += [
            f"- **Do not judge the move by lead counts after {watch_weeks} weeks.** The change "
            "is smaller than the week-to-week noise, as the last column shows.",
        ]
        if up:
            out.append(
                f"- **Undo the increase** if the raised campaigns bring fewer than "
                f"{up['low']:.0f} leads in {watch_weeks} weeks. That is below what they were "
                "expected to bring even on a bad run."
            )
        out += [
            "- **Check that the money was spent.** A campaign on a target cost or target return "
            "may not spend a higher budget, and a search campaign that already shows for nearly "
            "every search cannot. If spend does not follow the budget, the budget was not the "
            "lever.",
            "- **Take the next step only after rerunning this report** with the new weeks in.",
            "",
        ]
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
    out += table(
        ["Channel", "Leads reported", "Leads in the CRM", "Next euro, reported", "Next euro, CRM"],
        [
            [
                r["label"],
                f"{counts[r['channel']][0]:,}",
                f"{counts[r['channel']][1]:,}",
                eur(other[r["channel"]]["next"], 2),
                eur(r["next"], 2),
            ]
            for r in by_channel
        ],
    )
    crm = {i.key: i.decision for i in plan.items}
    flipped = [i.key for i in result["by_platform"].items if i.decision != crm[i.key]]
    most = max(by_channel, key=lambda r: counts[r["channel"]][0] / counts[r["channel"]][1])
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
        out += [
            "## 8. Checked against the truth, and where the method breaks",
            "",
            "Tallybrook is simulated, so the real curve of every campaign is known. The planner "
            "never reads it; it is used here only to score the plan.",
            "",
            *table(
                ["Channel", "Elasticity estimated", "80 % range", "True elasticity"],
                [
                    [
                        channel(name),
                        f"{point:.2f}",
                        f"{low:.2f} to {high:.2f}",
                        f"{truth['elasticity'][name]:.2f}",
                    ]
                    for name, (point, low, high, _) in plan.elasticity.items()
                ],
            ),
            *table(
                ["With the same total spend", "Change in attributed value"],
                [
                    ["What the plan expects", signed(truth["predicted"], 2)],
                    ["What the plan really delivers", signed(truth["realised"], 2)],
                    ["The best possible plan under the same limits", signed(truth["best"], 2)],
                    ["Sorting by average return, brand held out", signed(truth["naive"], 2)],
                    [
                        "Sorting by average return, brand included",
                        signed(truth["naive_with_brand"], 2),
                    ],
                ],
            ),
            f"{truth['right']} of the {truth['moved']} campaigns moved were moved in the right "
            f"direction. The next euro of the whole budget truly returns "
            f"{eur(truth['true_next_euro'], 2)}; the planner's estimate is "
            f"{eur(next(r for r in result['payback'] if r['change'] == 0)['next_euro'], 2)}.",
            "",
        ]
        if max(truth["naive"], truth["naive_with_brand"]) >= 0.8 * truth["realised"]:
            out += [
                "Read the last two rows with care: **the shortcut does about as well as the "
                "curves here.** Sorting campaigns by average return and moving one step picks "
                "nearly the same winners and losers, because campaigns differ far more in "
                "level than in how fast they saturate. What the curves add is not a better "
                "ranking. It is the size of the gain, its range, the answer on the total budget "
                "in section 5, and the refusal to move campaigns the data cannot rank.",
                "",
            ]
        out += [
            "That check is the easy one: the data was generated with the same kind of curve the "
            "planner fits. So the method is rerun on simulated companies with the same "
            f"campaigns under harder rules, {config['stress']['runs']} companies per rule.",
            "",
        ]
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
    demand = result["stress"]["demand"]
    ideal = result["stress"]["ideal"]
    out += [
        f"- **When spend follows demand, the curves are wrong.** Weeks with more demand have "
        f"more spend and more leads, and the method reads that as spend working. The "
        f"elasticity error goes from {ideal['elasticity_error']:.2f} to "
        f"{demand['elasticity_error']:.2f} and the plan expects "
        f"{demand['predicted'] / demand['realised']:.1f} times what it delivers. This is the "
        "normal situation in a real account, and the reason the expected gain in section 4 "
        "should be read as an upper figure.",
        f"- **The plan expects more than it delivers even under ideal rules** "
        f"({signed(ideal['predicted'], 2)} against {signed(ideal['realised'], 2)}). Money goes "
        "to the campaigns that look best, and some look best by luck.",
        "- **The direction of the moves survives; the promised size does not.** Which "
        "campaigns sit above or below the rest depends mostly on their level, which the data "
        "pins down, not on the exact shape of the curve.",
        "- **Sharing an elasticity across markets costs accuracy when small markets saturate "
        "sooner.** More moves go the wrong way there than anywhere else.",
        "",
        f"## {section + 1}. What this does not do",
        "",
        "- **It does not measure incrementality.** Only an experiment does: a holdout by "
        "region, or switching brand search off in one market.",
        "- **It does not see effects between channels**, such as Meta or LinkedIn creating "
        "the demand that brand search collects.",
        "- **It does not know sales capacity.** More leads in a market are worth less if "
        "nobody can call them.",
        "- **It does not plan beyond one step.** Curves say little far from the spend they "
        "were fitted on.",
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
    charts.write(plan, channel_rows(plan), example, out_dir)
    with (out_dir / "plan.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            [
                "campaign_id",
                "channel",
                "market",
                "decision",
                "reason_not_moved",
                "current_daily_spend_eur",
                "planned_daily_spend_eur",
                "average_return",
                "next_euro_return",
                "next_euro_low",
                "next_euro_high",
                "probability_above_rest",
            ]
        )
        for i in plan.items:
            writer.writerow(
                [
                    i.key,
                    i.channel,
                    i.market,
                    i.decision,
                    i.fixed,
                    f"{i.current:.2f}",
                    f"{i.planned:.2f}",
                    f"{i.average_return:.3f}",
                    f"{i.next_euro_return:.3f}",
                    f"{i.next_euro_low:.3f}",
                    f"{i.next_euro_high:.3f}",
                    f"{i.probability_above:.3f}",
                ]
            )
