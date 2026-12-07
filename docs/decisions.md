# Decisions

Each entry is a choice that could reasonably have gone another way: what was
chosen, why, and what was left out. Numbers quoted here come from the committed
report and the tests.

## 1. Budgets follow the next euro, not the average euro

**Chosen.** Every campaign gets two returns: what its whole budget has
returned on average, and what one more euro would return. The plan uses the
second.

**Why.** A campaign can have an excellent average and nothing left to give.
In the committed report, brand search returns 3.77 € per euro on average and
1.18 € on the next euro. The gap between the two is not the same everywhere
(from 1.3 times in Performance Max to 3.2 in brand), so ranking by average is
not a safe stand-in.

**Left out.** Claiming that the average always misleads. In this data it
mostly does not: see decision 9.

## 2. A power curve, fitted on counts

**Chosen.** Leads a day = a × spend ^ b, per campaign, fitted on weekly lead
counts with a Poisson likelihood.

**Why.** The curve has one parameter that means something to a marketer: b is
the share of a spend increase that comes back as leads. Weekly counts in a
small market are often zero, one or two; taking logarithms would drop or
distort exactly those weeks.

**Left out.** Curves with a ceiling, adstock and seasonality terms. With 77
weeks and about six real levels of spend per campaign there is not enough
information to tell those shapes apart. The report measures what that
simplification costs (decision 8).

## 3. One elasticity per channel, a level per campaign

**Chosen.** The campaigns of a channel share one b. Each keeps its own a.

**Why.** A single campaign cannot estimate its own elasticity: in a prototype
the typical error was 0.13 to 0.26 on values between 0.35 and 0.80, and far
larger for small campaigns. Sharing across the six markets of a channel
brings it to about 0.1. The level, which most of the decision rests on, is
well estimated per campaign.

**Left out.** A full hierarchical model with partial pooling. It is harder
to explain and, in the standard library, harder to get right. The price of
the simpler choice is stated: if small markets saturate sooner than large
ones, more moves go the wrong way (169 of 202 right, against 203 of 214).
A channel present in one market (Microsoft Search here) has nothing to
borrow from and gets a wide range, 0.47 to 1.16.

## 4. The value of a lead comes from the CRM, with a cautious channel ratio

**Chosen.** Each lead is valued with the output of `crm-to-bidding`, by
market, company size and email type. Each channel's won deals are then
compared with the deals those values predicted, and the ratio is pulled
towards 1 with the weight of 30 deals.

**Why.** Leads from different channels close at different rates, and a plan
that ignored it would overfund the channels with cheap, weak leads. But the
raw ratio rests on 20 to 54 deals a channel. Meta's 0.68 becomes 0.84: enough
to count, not enough to swing the plan on noise. The ratio is redrawn in
every simulation, so its doubt is inside the ranges.

**Left out.** A ratio per campaign (3 to 15 deals each), and recent leads:
only leads older than 90 days are compared, because younger ones have not had
time to close.

## 5. Some campaigns are not moved

**Chosen.** Brand search and campaigns under one lead a week keep their
budget whatever the numbers say.

**Why.** Brand spend follows demand: people search for the name, the campaign
spends. Its curve describes that, not what a budget change would do. The real
decision for brand is whether to bid at all, and that takes an experiment.
A campaign with under a lead a week has no curve worth the name; whether to
be in that market is a strategic call, not an optimisation.

**Left out.** Recommending to cut brand. The data here cannot support it
either way.

## 6. A move needs evidence, and "no evidence" is an answer

**Chosen.** A campaign moves only if the probability that its next euro beats
the next euro of the movable budget is at least 70 %, or at most 30 %. The
rest are labelled "no evidence" and stay.

**Why.** Returns are estimates. Moving money towards whatever looks best
moves it towards whatever was overestimated. The threshold was set by
running the plan on 16 versions of the data: at 70 %, 92 % of the moves went
the right way and the realised gain stayed inside the stated range in all 16.
At 50 % the plan moved everything, gained slightly more on average and was
wrong on one move in five.

**Left out.** A full optimiser that equalises every campaign's next-euro
return. Under these limits the best possible plan gains 1.56 %; this one
delivers 1.22 %. The difference does not pay for the loss of an answer that
can be defended campaign by campaign.

## 7. One step of 15 %, inside the spend already seen

**Chosen.** A move is at most 15 % of the campaign's budget and never leaves
the range between the 10th and 90th percentile of its weekly spend.

**Why.** Two different reasons. Platforms relearn after a large budget
change, so a small step costs less. And the curve says little outside the
spend it was fitted on. A wider step reads better on paper (about 1.3 %
realised at 30 %, against 0.8 % at 15 %, over 16 versions of the data) and
is exactly where the paper is least reliable.

**Left out.** A multi-step path to the optimum. After a step, rerun the
report with the new weeks.

## 8. The method is tested where its assumptions fail

**Chosen.** Besides the check against Tallybrook's true curves, the planner
is rerun on simulated companies with the same campaigns under four sets of
rules, three of them unkind: a curve that flattens towards a ceiling, spend
that follows demand, and small markets that saturate sooner.

**Why.** Tallybrook's data was generated with the same kind of curve the
planner fits. Doing well there shows the code is right, not that the method
is. The hard cases show what holds (the direction of the moves, in 83 % to
95 % of cases) and what does not (the promised size: when spend follows
demand the plan expects 2.2 times what it delivers).

**Left out.** Correcting for demand-driven spend. It needs either an
experiment or a variable that moves spend and not demand, and neither is in
a CSV export.

## 9. The shortcut is reported even when it ties

**Chosen.** The plan is scored next to the common shortcut: sort campaigns by
average return, move one step from the bottom half to the top half.

**Why.** It is the honest control. Here the shortcut gains 1.16 % with brand
held out and 1.31 % with brand included, against the plan's 1.22 %. They
tie, because campaigns differ far more in level than in how fast they
saturate. The report says so. What the curves add is the size of the gain
with a range, the answer on the total budget, and the list of campaigns
nobody should touch yet.

**Left out.** A dataset built to make the shortcut lose.

## 10. The total budget gets a yes or no, not a number

**Chosen.** Three sizes are tested (20 % less, current, 20 % more): does the
next euro pay back within 18 months, at an 80 % gross margin, counting the
time a lead takes to close.

**Why.** "The optimal budget" would be read off the far end of a curve
fitted somewhere else. The table shows how much of each scenario lies
outside observed spend (6 % at current size, 44 % at 20 % more), so the
reader sees how far each row is a guess.

**Left out.** Churn, expansion revenue and cash timing. The payback uses the
first year's contract value only.

## 11. Returns are attributed, and the report says so every time

**Chosen.** Every return is described as contract value attributed by the
CRM to the last click.

**Why.** Nothing in a spend-and-leads table can show what would have
happened without the ad. Calling these numbers incremental would be the
largest overclaim available.

**Left out.** Media mix modelling and geo experiments. They answer the
incrementality question and need other data.

## 12. No dependencies, synthetic data

**Chosen.** Python's standard library only; the data is the fictional
company shared by the four repositories of this portfolio.

**Why.** Anyone can run it with nothing to install and read every line that
produces a number. The data is fictional so that the true curves are known
and no real company's figures are exposed.

**Left out.** numpy and scipy. The fit is forty lines of Newton's method.
