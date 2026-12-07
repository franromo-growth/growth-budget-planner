# growth-budget-planner

Decide which paid campaigns deserve the next euro, and say so when the data
cannot tell. For B2B teams that split one budget across markets and
channels.

## The problem

Budgets are usually moved towards the campaigns with the best return. That
return is an average over everything the campaign has spent. The decision is
about the next euro, which is worth less, and by a different amount in each
channel. The next euro can be estimated from how leads moved with spend in
the past, but with a few leads a week most differences between campaigns are
noise, and a plan that moves everything is mostly moving noise.

A good return is not enough either. A search campaign that loses its
impressions to rank, or a Meta campaign that has already reached its
audience, will not turn a larger budget into more leads.

This planner estimates the next euro per campaign, moves only the campaigns
where the evidence is clear and the platform has room, and labels the rest
"no evidence" or "cannot rise".

## Result

The repo ships with the data of a fictional company, Tallybrook: 37
campaigns in six markets, 18 months, about 59,000 € a month. Budget
problems were planted in it, with sizes fixed before the planner was run,
and its true response curves and ceilings are known, so the plan can be
scored ([full report](reports/report.md)).

| Question | Answer in the committed report |
|---|---|
| How many campaigns should move? | 17 of 37. 4 show no evidence, 13 are not moved on principle |
| Which deserve a rise and cannot take it? | 2. One search campaign loses its impressions to rank, one Meta campaign has used up its audience |
| How much money changes hands? | 85 € a day, 4.3 % of the budget |
| What does the plan expect? | +1.5 % attributed contract value (+0.9 % to +2.2 %), same total spend |
| Is brand search worth its return of 4.54 € per euro? | No. Switched off in France for 8 weeks, 88 % of its clicks (60 % to 115 %) arrived anyway |
| Should the total budget grow? | No. Brand search and retargeting aside, the next euro pays back in 21 months, against a limit of 18 months |
| How long until the change can be judged? | About 28 weeks for the raised campaigns |

The planted problems, next to what the planner found:

| Planted problem | Truth | Found |
|---|---|---|
| One budget split copied to every market, where a lead costs up to 50 % more or 40 % less | 7 campaigns with a changed cost | 5 moved, all 5 the way the truth says. One is held back by its audience, one is too small to judge |
| Brand search collects demand | 85 % of its leads arrive anyway | 88 % of its clicks arrived anyway (60 % to 115 %) |
| Spend follows demand in search and retargeting | Five channels | The same five flagged as "needs a test" |
| A good return with no room, in search | Generic search in Spain loses 60 % of its impressions to rank | Held back: loses impressions to rank, not to budget |
| Cheap leads with no room, in Meta | Meta in Spain already reaches most of its audience | Held back: has already reached most of its audience |

Scored against the true curves, ceilings and lead values, which the planner
never reads:

| Check | Result |
|---|---|
| Moves in the right direction | 17 of 17 |
| Gain the plan expects | +1.53 % |
| Gain the plan really delivers | +1.25 % |
| Best possible plan under the same limits | +1.44 % |
| Shortcut: sort by average return, brand and retargeting held out | +1.30 % |
| Shortcut: sort by average return, brand and retargeting included | +0.16 % |

Several results here are not flattering, and they are the point:

- **The shortcut does about as well as the curves.** Sorting by average
  return and moving every campaign one step delivers +1.30 % here, and
  +0.62 % against the plan's +0.46 % on eight other random versions of the
  same company. The curves do not give a better ranking. They give the size
  of the gain, the answer on the total budget and the list of campaigns the
  data cannot rank.
- **The shortcut fails where it matters most.** Left to itself it funds
  brand search and retargeting, the best average returns in the account. On
  the fitted curves that promises +3.83 %. In truth it gives +0.16 %,
  because they spend what the searches and the site's visitors allow and no
  more.
- **Reading the platforms is right and, here, worth little in gain.** The
  two campaigns held back had less room than one step. Made without the
  platforms' figures the plan delivers +1.23 % instead of +1.25 %: they are
  small campaigns. What the reading adds is the reason, and the lever to
  pull instead of the budget.
- **The plan delivers less than it expects.** +1.25 % against +1.53 % here,
  and +0.46 % against +0.61 % on the eight other versions.
- **The value of a lead by channel is the weak input.** The correction goes
  the right way and stops short: Meta's leads are valued at 0.65 of their
  profile where the truth is 0.50.
- **The method overpromises most when spend follows demand and nothing
  measures demand.** Rerun on simulated companies where budgets rise with
  demand, the plan expects +3.30 % and delivers +1.88 %.

### How big a lever this is

In this company, small. Moving budget between campaigns is expected to bring
about 13,791 € of contract value a year. In the same company, one tracking
fault in one market kept 12,266 € of value from the bidder in under eight
months (the committed report of `crm-to-bidding`).

That size is a property of the data and of the caution, not of
reallocation. It depends on how far apart the campaigns' next-euro returns
are, how much of the budget sits in the weak ones, and how far one step is
allowed to go. Tallybrook's split is wrong on purpose, and still one step
moves 4.3 % of the budget: a step is 15 % of a campaign, only for campaigns
with evidence and room, and the rest of the gap is left for the next run. The findings that weigh more here are not reallocations at all:
brand search does not earn its return, the total budget does not pay back
in time, and two campaigns need a better bid or a wider audience, not more
money. What the planner does is measure each lever for the account in
front of it, so that they can be weighed against one another.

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
5. **Doubt.** The history is redrawn 300 times in blocks of a quarter,
   together with the value of a lead and the channel ratio. Every range in
   the report comes from those draws.
6. **Decision.** A campaign moves if its next euro beats the rest of the
   budget in at least 70 % of the draws, or in at most 30 %. One step of
   15 %, inside the spend it has already seen. Brand search, retargeting
   and campaigns under a lead a week stay put.
7. **Room.** A rise also needs somewhere to go, read by type of campaign
   from what its platform reports. Search: impressions lost to budget (not
   to rank). Meta and LinkedIn: audience reached and frequency. Any
   campaign: whether it spends the budget it has.
8. **Total.** Does the next euro pay back within 18 months at 20 % less,
   the current budget and 20 % more? Brand search and retargeting are left
   out of the sum.
9. **Afterwards.** What to expect in six weeks, how long the change takes
   to show, and what would undo it.
10. **Brand.** If brand search was switched off somewhere for four weeks or
    more, the report reads that holdout: how many of its clicks and leads
    arrived anyway.
11. **Score.** Against Tallybrook's true curves, ceilings, lead values and
    planted problems, against the shortcut, on eight other random versions
    of the data, and on simulated companies where the method's assumptions
    fail.

## Input data

The CSV files described in [docs/data_contract.md](docs/data_contract.md).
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

[docs/decisions.md](docs/decisions.md) explains the fifteen choices behind
the method, what each one costs and what was left out. The short version:

| Decision | Instead of |
|---|---|
| Next-euro return | Average return |
| One elasticity per channel | One per campaign, too noisy to estimate |
| Move only with 70 % evidence | Equalising every campaign's return |
| One 15 % step inside observed spend | A jump to the computed optimum |
| Brand, retargeting and tiny campaigns not moved | Treating every budget as a lever |
| A demand index in the fit | Reading a busy season as spend working |
| Brand judged by a holdout | Brand judged by its attributed return |
| A rise needs room in the platform | Trusting that a larger budget is spent |
| Yes or no on three budget sizes | An "optimal budget" read off a curve |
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
- **The expected gain is an upper figure.** It is computed on the same data
  that picked the campaigns.
- **No effects between channels**, no sales capacity, no creative fatigue.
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
| `tests/` | 95 tests, including the checks against the truth |

## Licence

MIT. Part of a set of four repos on the same fictional company; the others
will be linked here as they are published.
