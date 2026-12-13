# growth-budget-planner

Read a paid media budget for what it can and cannot tell: which channels
earn their return, whether the total pays back, which campaigns have room
to grow, and where the next euro should go. For B2B teams that split one
budget across markets and channels.

## The problem

Budgets are usually moved towards the campaigns with the best return. Three
things are wrong with that:

- The return is an average over everything a campaign has spent. The
  decision is about the next euro, which is worth less.
- The best returns belong to brand search and retargeting, which collect
  demand that would mostly arrive anyway.
- "Better than another campaign" is not the test. The test is whether the
  euro pays back, and a budget can fail it everywhere at once.

## Result

The repo ships with the data of a fictional company, Tallybrook: 37
campaigns in six markets, 18 months, €59,282 a month over the last 13 weeks. Budget problems
were planted in it, with sizes fixed before the planner was run, and its
true response curves are known, so the plan can be scored
([full report](reports/report.md)).

| Question | Answer in the committed report |
|---|---|
| Does brand search earn its €4.54 per euro? | Mostly not. Switched off in France for 8 weeks, 88% of its clicks (60% to 115%, so possibly all of them) arrived anyway. Its return is nearer €0.56 |
| What if budget follows the best average return? | It goes to brand search and retargeting. That promises +3.81% and delivers +0.12% |
| Does the total budget pay back? | Not at the margin. The next euro takes 21 months against a limit of 18 months. No channel of five clearly passes |
| Which channel is the open question? | LinkedIn, a third of the budget, takes 23 months even on its average euro |
| What should change now? | 11 campaigns down a step and 1 up. €140 a day is freed, €7 is re-spent and €133 is kept: 6.8% less spend for 2.8% less attributed value |
| Which campaigns deserve a rise and cannot take it? | 2. One search campaign loses its impressions to rank, one Meta campaign has used up its audience. There the lever is the bid, the ad and the audience, not the budget |
| Where is the room to grow? | Generic search, the only channel whose next euro pays back on the central estimate. The report proposes raising it by 30% in Germany and France as a test, from €341 to €444 a day, against the markets the plan leaves alone |

Return here is first-year contract value per euro of media. A euro has to
return €0.91 to pay back in 18 months, and the euros the plan stops spending
were returning €0.52. To score the plan, each euro kept is credited at that
€0.91, and the result is checked against the true curves, ceilings and lead
values, which the planner never reads:

| Check | This data | Eight other random versions of the data |
|---|---|---|
| Moves in the right direction | 12 of 12 | 108 of 116 |
| Net gain the plan expects | +2.10% | +2.35% |
| Net gain the plan delivers | +2.79% | +2.82% |
| Best possible plan under the same limits | +3.13% | +3.13% |
| Shortcut: sort by average return, total held fixed | +1.30% | +0.60% |

What the report says against itself:

- **The plan does not rank campaigns better than a sort by average
  return.** Every campaign of a channel shares one elasticity, so inside a
  channel the two rank alike. The plan is ahead because it asks whether a
  euro pays back, and can stop spending it. That needs a next-euro return,
  which is what the curves are for.
- **It expects more than it delivers where spend follows demand**: rerun on
  simulated companies of that kind, it expects +1.82% and delivers +1.00%.
- **One step cannot be read in leads.** So the report proposes three tests
  that would settle more, sooner: a second brand holdout, a first
  retargeting holdout, and one larger move in generic search.
- **The channel verdicts are mostly "not established".** The 80% range of
  three channels of five crosses the 18-month limit.

![Average and next-euro return by channel](reports/average_vs_next_euro.svg)

## Run it

Python 3.11 or later. Nothing to install.

```
python -m budget_planner
```

It reads `data/synthetic/` and `data/inputs/values.csv`, and writes
`reports/report.md`, `reports/plan.csv` and two charts. On your own data:

```
python -m budget_planner --data path/to/csv/files --values path/to/values.csv --out my_report
```

Tests:

```
python -m unittest discover -s tests
```

## How it works

1. **Weeks.** Daily spend and CRM leads are grouped by campaign and week.
2. **Curves.** Leads a day = a × spend ^ b. One elasticity b per channel,
   shared by its markets; one level a per campaign. Fitted on counts, so
   weeks with zero leads are used as they are.
3. **Demand.** Organic clicks on the brand name give a weekly demand index.
   The fit uses it, so that a busy season is not read as spend working, and
   channels whose spend follows demand are flagged.
4. **Value.** Each lead is valued by market, company size and email type
   with the output of `crm-to-bidding`, the first repo of this set. A ratio
   per channel, measured in two steps (lead to MQL, MQL to won deal),
   corrects for channels whose leads close better or worse than their
   profile suggests.
5. **Doubt.** The history is redrawn 2,000 times in blocks of a quarter,
   together with the value of a lead and the channel ratio. Every range in
   the report comes from those draws.
6. **Decision.** The bar is the return a euro needs to pay back in 18
   months. A campaign moves if its next euro clears it in at least 70% of
   the draws, or in at most 30%. Within 4 points of either threshold it is
   marked borderline and left alone. One step of 15%, inside the spend it
   has already seen. Money freed is re-spent only above the bar, and
   otherwise kept. Brand search, retargeting and campaigns under a lead a
   week stay put.
7. **Room.** A rise also needs somewhere to go, read by type of campaign
   from what its platform reports. Search: impressions lost to budget (not
   to rank). Meta and LinkedIn: audience reached and frequency. Any
   campaign: whether it spends the budget it has.
8. **Total.** Does the next euro pay back within 18 months at 20% less,
   the current budget and 20% more, and channel by channel, with its range?
   Brand search and retargeting are left out of the sum.
9. **Afterwards.** What to expect in six weeks, how long the change takes
   to show, what would undo it, and three tests that would teach more than
   the plan's own steps.
10. **Brand.** If brand search was switched off somewhere for four weeks or
    more, the report reads that holdout: how many of its clicks and leads
    arrived anyway.
11. **Score.** Against Tallybrook's true curves, ceilings, lead values and
    planted problems, against the shortcut, on eight other random versions
    of the data, and on simulated companies where the method's assumptions
    fail.

## Input data

The CSV files described in [docs/data_contract.md](docs/data_contract.md): leads, stages and deals from the CRM or from a query on the data warehouse, spend and delivery from the ad platforms.
The planner reads five of them: `campaigns.csv`, `daily_performance.csv`,
`leads.csv`, `funnel_events.csv` and, for the comparison with platform
counts, `platform_conversions.csv`. Two more are optional, and without
either the report says what is missing:

| Optional file | What it holds | What the planner does with it |
|---|---|---|
| `non_paid_weekly.csv` | Organic clicks on the brand name and leads with no paid source, by week | Corrects the curves for demand and reads a brand holdout |
| `delivery_weekly.csv` | Budget, bid strategy, search impression share and where it is lost, frequency and audience reached, by campaign and week | Checks that a campaign it wants to raise has room to grow |

It needs at least 52 weeks of history. The value file is the `values.csv` that
`crm-to-bidding` writes. Settings are in [config.toml](config.toml).

## Method and decisions

[docs/decisions.md](docs/decisions.md) explains the seventeen choices behind
the method, what each one costs and what was left out. The short version:

| Decision | Instead of |
|---|---|
| Next-euro return | Average return |
| Measured against the return that pays back, money kept if nothing clears it | Comparing campaigns with one another on a fixed total |
| One elasticity per channel | One per campaign, too noisy to estimate |
| Move only with 70% evidence, and not on a near miss | Equalising every campaign's return |
| One 15% step inside observed spend | A jump to the computed optimum |
| Brand, retargeting and tiny campaigns not moved | Treating every budget as a lever |
| A demand index in the fit | Reading a busy season as spend working |
| Brand judged by a holdout | Brand judged by its attributed return |
| A rise needs room in the platform | Trusting that a larger budget is spent |
| Yes or no on three budget sizes, and by channel | An "optimal budget" read off a curve |
| Tests proposed where the history cannot answer | More small steps |
| Tested where its assumptions fail | A single check on friendly data |

## Limits

- **Attributed, not incremental.** Every return is contract value the CRM
  attributes to the last click. Only an experiment shows what an ad caused.
- **The room to grow is read, not measured.** Impression share, frequency
  and audience reached are the platforms' own estimates, and Performance Max
  gives little to read: only whether it spends its budget. A campaign on a
  strict target cost or target return may still not spend a higher budget.
- **Spend that follows demand inflates the curves.** A demand index corrects
  part of it and the report flags the channels concerned. Only a planned
  budget change confirms their elasticity.
- **The holdout is read in clicks.** One market and eight weeks are too few
  to read it in leads, and the report says so.
- **The expected gain is optimistic.** It is computed on the same data
  that picked the campaigns.
- **The bar is an assumption.** 18 months, an 80% gross margin, contracts
  that renew and media cost alone, as if sales had room for every extra customer. With sales and marketing costing as much again as the media, the next euro would take 41 months instead of 21.
  Change them in `config.toml` and the plan changes with them.
- **No effects between channels**, no sales capacity, no creative fatigue.
  The demand index is itself partly the work of Meta and LinkedIn, so the
  plan leans the way last click always leans: towards search.
- **Performance Max is taken at its word.** Without brand exclusions it
  collects brand searches too; the data does not say.
- **One step.** After a move, rerun with the new weeks before the next.
- **Built and tested on synthetic data.** It has not been run on a live
  account.

## Repo map

| Path | What it holds |
|---|---|
| `budget_planner/curves.py` | The curve and its fit |
| `budget_planner/demand.py` | The demand index and the reading of a brand holdout |
| `budget_planner/headroom.py` | Room to grow, by type of campaign |
| `budget_planner/plan.py` | Values, draws, decisions and the plan |
| `budget_planner/outlook.py` | Payback of the next euro, and what to watch |
| `budget_planner/evaluate.py` | Scoring against known curves |
| `budget_planner/stress.py` | Simulated companies under harder rules |
| `budget_planner/report.py`, `charts.py` | The report and its two charts |
| `config.toml` | Every setting, each one a decision |
| `data/synthetic/` | Tallybrook's data and its generator |
| `data/inputs/values.csv` | Lead values from `crm-to-bidding` |
| `reports/` | The committed report, plan and charts |
| `tests/` | 106 tests, including the checks against the truth |

## How it was built

Built with Claude Code to my brief, in the same way as
[crm-to-bidding](https://github.com/franromo-growth/crm-to-bidding#how-it-was-built):
the method and the decisions are mine, most of the code is Claude's. What
each review found, and what was changed or left, is in
[docs/decisions.md](docs/decisions.md).

## Related

Same company, same data: [crm-to-bidding](https://github.com/franromo-growth/crm-to-bidding)
turns CRM revenue into conversion values, and [paid-media-skills](https://github.com/franromo-growth/paid-media-skills)
runs the weekly reviews as read-only agents. The rules behind all three are
in [growth-operating-manual](https://github.com/franromo-growth/growth-operating-manual).

## Licence

MIT.
