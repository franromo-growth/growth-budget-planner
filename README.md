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

This planner estimates the next euro per campaign, moves only the campaigns
where the evidence is clear, and labels the rest "no evidence".

## Result

The repo ships with the data of a fictional company, Tallybrook: 31
campaigns in six markets, 18 months, about 61,000 € a month. Its true
response curves are known, so the plan can be scored
([full report](reports/report.md)).

| Question | Answer in the committed report |
|---|---|
| How many campaigns should move? | 15 of 31. 8 show no evidence, 7 are not moved on principle |
| How much money changes hands? | 77 € a day, 3.8 % of the budget |
| What is it expected to bring? | +1.6 % attributed contract value (+1.1 % to +2.2 %), same total spend |
| How far is the average from the next euro? | Brand search: 3.77 € on average, 1.18 € on the next euro |
| Should the total budget grow? | No. The next euro pays back in 21 months, against a limit of 18 months |
| How long until the change can be seen? | About 11 weeks for the raised campaigns |

Scored against the truth the planner never reads:

| Check | Result |
|---|---|
| Moves in the right direction | 14 of the 15 campaigns moved |
| Gain the plan expects | +1.58 % |
| Gain the plan really delivers | +1.22 % |
| Best possible plan under the same limits | +1.56 % |
| Shortcut: sort by average return, brand held out | +1.16 % |
| Shortcut: sort by average return, brand included | +1.31 % |

Two results here are not flattering, and they are the point:

- **The shortcut ties with the curves.** Sorting by average return picks
  nearly the same winners. The curves add the size of the gain with a
  range, the answer on the total budget and the list of campaigns nobody
  should touch yet.
- **The method overpromises when spend follows demand.** Rerun on simulated
  companies where budgets rise with demand, as they usually do, the plan
  expects +3.63 % and delivers +1.62 %. The direction of the moves holds;
  the promised size does not.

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
3. **Value.** Each lead is valued by market, company size and email type
   with the output of `crm-to-bidding`, the first repo of this set.
   A cautious ratio per channel corrects for channels whose leads close
   better or worse than their profile suggests.
4. **Doubt.** The history is redrawn 300 times in blocks of a quarter,
   together with the value of a lead and the channel ratio. Every range in
   the report comes from those draws.
5. **Decision.** A campaign moves if its next euro beats the rest of the
   budget in at least 70 % of the draws, or in at most 30 %. One step of
   15 %, inside the spend it has already seen. Brand search and campaigns
   under a lead a week stay put.
6. **Total.** Does the next euro pay back within 18 months at 20 % less,
   the current budget and 20 % more?
7. **Afterwards.** What to expect in six weeks, how long the change takes
   to show, and what would undo it.
8. **Score.** Against Tallybrook's true curves, against the shortcut, and
   on simulated companies where the method's assumptions fail.

## Input data

Six CSV files described in [docs/data_contract.md](docs/data_contract.md).
The planner uses four of them: `campaigns.csv`, `daily_performance.csv`,
`leads.csv` and `funnel_events.csv`, plus `platform_conversions.csv` for the
comparison with platform counts. The value file is the `values.csv` that
`crm-to-bidding` writes. Settings are in [config.toml](config.toml).

## Method and decisions

[docs/decisions.md](docs/decisions.md) explains the twelve choices behind
the method, what each one costs and what was left out. The short version:

| Decision | Instead of |
|---|---|
| Next-euro return | Average return |
| One elasticity per channel | One per campaign, too noisy to estimate |
| Move only with 70 % evidence | Equalising every campaign's return |
| One 15 % step inside observed spend | A jump to the computed optimum |
| Brand and tiny campaigns not moved | Treating every budget as a lever |
| Yes or no on three budget sizes | An "optimal budget" read off a curve |
| Tested where its assumptions fail | A single check on friendly data |

## Limits

- **Attributed, not incremental.** Every return is contract value the CRM
  attributes to the last click. Only an experiment shows what an ad caused.
- **The budget is not always the lever.** A campaign on a target cost or
  target return may not spend a higher budget. A search campaign that
  already shows for nearly every search cannot.
- **Spend that follows demand inflates the curves.** The report measures it
  on simulated data. It cannot correct it on real data.
- **No effects between channels**, no sales capacity, no creative fatigue.
- **One step.** After a move, rerun with the new weeks before the next.
- **Built and tested on synthetic data.** It has not been run on a live
  account.

## Repo map

| Path | What it holds |
|---|---|
| `budget_planner/curves.py` | The curve and its fit |
| `budget_planner/plan.py` | Values, draws, decisions and the plan |
| `budget_planner/outlook.py` | Payback of the next euro, and what to watch |
| `budget_planner/evaluate.py` | Scoring against known curves |
| `budget_planner/stress.py` | Simulated companies under harder rules |
| `budget_planner/report.py`, `charts.py` | The report and its two charts |
| `config.toml` | Every setting, each one a decision |
| `data/synthetic/` | Tallybrook's data and its generator |
| `data/inputs/values.csv` | Lead values from `crm-to-bidding` |
| `reports/` | The committed report, plan and charts |
| `tests/` | 59 tests, including the checks against the truth |

## Licence

MIT. Part of a set of four repos on the same fictional company; the others
will be linked here as they are published.
