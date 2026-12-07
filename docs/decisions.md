# Decisions

Each entry is a choice that could reasonably have gone another way: what was
chosen, why, and what was left out. Numbers quoted here come from the committed
report and the tests.

## 1. Budgets follow the next euro, not the average euro

**Chosen.** Every campaign gets two returns: what its whole budget has
returned on average, and what one more euro would return. The plan uses the
second.

**Why.** A campaign can have an excellent average and much less left to give.
In the committed report, generic search returns 1.41 € per euro on average
and 0.82 € on the next euro. The gap between the two is not the same
everywhere (from 1.2 times in Microsoft Search to 1.7 in generic search), so
the average says little about the size of what a budget change would bring.

**Left out.** Claiming that the average always misleads on which campaign is
better. In this data it does not: see decision 9.

## 2. A power curve, fitted on counts

**Chosen.** Leads a day = a × spend ^ b, per campaign, fitted on weekly lead
counts with a Poisson likelihood.

**Why.** The curve has one parameter that means something to a marketer: b is
the share of a spend increase that comes back as leads. Weekly counts in a
small market are often zero, one or two; taking logarithms would drop or
distort exactly those weeks.

**Left out.** Curves with a ceiling and adstock. Seasonality enters only
through the demand index of decision 13. With 77 weeks and about six real
levels of spend per campaign there is not enough information to tell those
shapes apart. The report measures what that simplification costs
(decision 8).

## 3. One elasticity per channel, a level per campaign

**Chosen.** The campaigns of a channel share one b. Each keeps its own a.

**Why.** A single campaign cannot estimate its own elasticity: with a few
leads a week, the fit of one campaign swings widely from one version of the
data to the next. Sharing across the six markets of a channel brings the
typical error to about 0.1. The level, which most of the decision rests on,
is well estimated per campaign.

**Left out.** A full hierarchical model with partial pooling. It is harder
to explain and, in the standard library, harder to get right. The price of
the simpler choice is stated: when small markets saturate sooner than large
ones, 189 of 220 moves go the right way, against 219 of 227 under ideal
rules. A channel present in one market (Microsoft Search here) has nothing to
borrow from and gets a wide range, 0.20 to 1.33.

## 4. The value of a lead comes from the CRM, corrected by channel in two steps

**Chosen.** Each lead is valued with the output of `crm-to-bidding`, by
market, company size and email type. For each channel, what happened is then
compared with what those values predicted, in two steps: lead to MQL, and MQL
to won deal. The second step is pulled towards 1 with the weight of 30
records. The ratio used is the product.

**Why.** The same profile of lead closes more often from one channel than
from another, and a plan that ignored it would overfund channels with cheap,
weak leads. Won deals alone are too few to measure it: 3 to 59 a channel.
Most of the difference shows earlier, at the MQL step, where there are 61 to
879 records a channel. Meta's leads become MQLs far less often than their
profile predicts (413 against 570), and that is measured well.

**What it costs.** The correction goes the right way and stops short. Meta's
ratio is 0.68 where the truth is 0.51; brand's is 1.19 where the truth is
1.82. In the committed report the plan still delivers what its curves alone
would give (+1.18 % against +1.16 %); on the eight other versions, fewer of
its moves go the right way once the true value of a lead is used (91 of 109
against 104 of 109). The later steps of the funnel simply do not hold enough
deals to say more.

**Left out.** A ratio per campaign, and recent leads: only leads older than
90 days are compared, because younger ones have not had time to close.

## 5. Some campaigns are not moved

**Chosen.** Brand search and campaigns under one lead a week keep their
budget whatever the numbers say. Brand search is also left out of the
question on the total budget (decision 10).

**Why.** Brand spend follows demand: people search for the name, the campaign
spends. Its curve describes that, not what a budget change would do. The real
decision for brand is whether to bid at all, and that takes an experiment.
A campaign with under a lead a week has no curve worth the name; whether to
be in that market is a strategic call, not an optimisation.

**Left out.** Recommending to cut brand on the strength of a curve. What a
holdout says about it is decision 14.

## 6. A move needs evidence, and "no evidence" is an answer

**Chosen.** A campaign moves only if the probability that its next euro beats
the next euro of the movable budget is at least 70 %, or at most 30 %. The
rest are labelled "no evidence" and stay.

**Why.** Returns are estimates. A plan that moves everything also moves the
campaigns it cannot rank, and each move has a cost the numbers do not show:
the platform relearns, and someone has to explain the change. At 70 %, all
14 campaigns moved in the committed report go the right way, and 91 of 109
across eight other versions of the data.

**What it costs.** Gain. The best possible plan under the same limits gains
+1.78 %; this one delivers +1.18 %. Across the other versions, the shortcut
that moves every campaign is ahead of it (decision 9).

**Left out.** A full optimiser that equalises every campaign's next-euro
return.

## 7. One step of 15 %, inside the spend already seen

**Chosen.** A move is at most 15 % of the campaign's budget and never leaves
the range between the 10th and 90th percentile of its weekly spend.

**Why.** Two different reasons. Platforms relearn after a large budget
change, so a small step costs less. And the curve says little outside the
spend it was fitted on. A wider step gains more on paper, and is exactly
where the paper is least reliable.

**Left out.** A multi-step path to the optimum. After a step, rerun the
report with the new weeks.

## 8. The method is tested where its assumptions fail

**Chosen.** Three checks, each harder than the last. Against Tallybrook's
true curves and true lead values. On eight other random versions of the same
company. And on simulated companies with the same campaigns under four sets
of rules, three of them unkind: a curve that flattens towards a ceiling,
spend that follows demand, and small markets that saturate sooner.

**Why.** Tallybrook's data was generated with the same kind of curve the
planner fits, and one dataset can be lucky: the committed one is. Doing well
there shows the code is right, not that the method is. The hard cases show
what holds (the direction of the moves, in 86 % to 96 % of cases) and what
does not (the promised size: the plan expects 1.3 to 2.0 times what it
delivers, and most when spend follows demand).

**Left out.** A demand index in the simulated companies. They are fitted
blind to demand on purpose, to show what the method does when nothing
measures it (decision 13 is what it does when something does). The
simulated companies also take the value of a lead as known: they test the
curves, not the values.

## 9. The shortcut is reported even when it wins

**Chosen.** The plan is scored next to the common shortcut: sort campaigns by
average return, move one step from the bottom half to the top half.

**Why.** It is the honest control. In the committed report the shortcut
delivers +1.80 % against the plan's +1.18 %. Across eight other versions it
is ahead too, +1.24 % against +0.73 %. Campaigns differ more in level than
in how fast they saturate, so the two rankings mostly agree, and the
shortcut moves every campaign where the plan holds back.

The shortcut has one failure, and it is the expensive one. Nothing in it
stops money from going to brand search, the best average return in the
account. On the fitted curves that version promises +2.98 %. In truth it
delivers +1.08 %, less than leaving brand out: brand search spends what the
searches cost, the extra budget is not spent, and the campaigns that gave it
up lose their leads.

What the curves add is therefore not a better ranking. It is the size of the
gain, the answer on the total budget, and the list of campaigns the data
cannot rank.

**Left out.** A dataset built to make the shortcut lose. The data was
revised once to plant the budget problems of decision 12, with sizes fixed
before the planner was run on them. The shortcut still wins among the
campaigns the plan moves, and the report says so.

## 10. The total budget gets a yes or no, not a number

**Chosen.** Three sizes are tested (20 % less, current, 20 % more): does the
next euro pay back within 18 months, at an 80 % gross margin, counting the
time a lead takes to close. Brand search is left out of the sum.

**Why.** "The optimal budget" would be read off the far end of a curve
fitted somewhere else. The table shows how much of each scenario lies
outside observed spend (7 % at current size, 40 % at 20 % more), so the
reader sees how far each row is a guess. Brand search is left out because
its spend follows demand: a larger budget there is not spent, and its
attributed return is the one the holdout contradicts. With brand in the
sum the next euro paid back in 18 months and the answer was yes; without
it, 22 months and no.

**Left out.** Churn, expansion revenue and cash timing. A contract is
assumed to pay its annual value month by month and to renew after twelve
months; a payback beyond a year depends on that renewal.

## 11. Returns are attributed, and the report says so every time

**Chosen.** Every return is described as contract value attributed by the
CRM to the last click.

**Why.** Nothing in a spend-and-leads table can show what would have
happened without the ad. Calling these numbers incremental would be the
largest overclaim available.

**Left out.** Media mix modelling and geo experiments. They answer the
incrementality question and need other data.

## 12. No dependencies, synthetic data with planted problems

**Chosen.** Python's standard library only. The data is the fictional
company shared by the four repositories of this portfolio, with three
budget problems built in: one budget split copied to every market although
a lead costs up to 50 % more or 40 % less from one to the next, demand that
moves with the calendar and pulls search spend with it, and a brand
campaign that collects demand (85 % of its leads would arrive anyway).

**Why.** Anyone can run it with nothing to install and read every line that
produces a number. The data is fictional so that the true curves are known
and no real company's figures are exposed. The problems are there because a
tool shown only on tidy data proves little: each is one that real accounts
have, each was sized before the planner was run on it, and the report
prints the truth next to what was found.

**What it showed.** The first version of the data had a balanced split, and
the plan gained about 1 %. With the split planted wrong the plan finds the
planted campaigns (6 moved, all the right way) and still gains about 1 %,
because one cautious step moves 2.5 % of the budget. The size of the gain
comes from the step, not from how wrong the split is.

**Left out.** numpy and scipy. The fit is a few dozen lines of Newton's
method.

## 13. A demand index in the fit

**Chosen.** When the data holds organic clicks on the brand name by week,
they become a demand index (1 in an average week), and the fit estimates
two things per channel: how leads follow spend, and how they follow demand
at the same spend. Channels whose spend moves with the index are flagged as
"needs a test".

**Why.** Demand moves leads whatever the budget. In search it moves spend
too, so a fit that sees only spend and leads reads a busy season as spend
working. Fitted blind, brand search comes out with an elasticity near 1, as
if it scaled without limit. Organic brand clicks are the cheapest honest
measure of demand a marketing team already has.

**What it costs.** The index is noisy, and where spend follows demand
closely the two effects are hard to tell apart: the demand effect is
estimated at 0.10 for generic search where the truth is 0.35. That is why
those channels are flagged instead of trusted. The weeks in which a brand
campaign was off are left out of the index, because its clicks land on the
organic result and stop measuring demand.

**Left out.** Month-of-year effects estimated from the leads themselves.
Eighteen months hold each month once or twice.

## 14. Brand is judged by a holdout, not by its return

**Chosen.** If a brand campaign was switched off for four weeks or more and
then came back, the report reads it as a test: organic brand clicks and
leads with no paid source in those weeks, against what the demand index
predicts, as a share of what the campaign would have brought.

**Why.** It is the only number in the report that says what an ad caused.
In the committed data 91 % of the clicks arrived anyway (63 % to 118 %),
where the truth is 85 %. That turns the best return of the account, 4.60 €
per euro, into about 0.43 €.

**What it costs.** It can be read in clicks and not in leads. A few dozen
brand leads in one market for eight weeks are inside the weekly noise, and
the report shows that range (from -43 % to 345 %) instead of hiding it. The
step from clicks to leads is an assumption, stated as one.

**Left out.** Recommending to switch brand off. One market and eight weeks,
with no view of what competitors would do with the empty slot, support "do
not add budget", not "cut".
