# Decisions

Each entry is a choice that could reasonably have gone another way: what was
chosen, why, and what was left out. Numbers quoted here come from the committed
report and the tests.

## 1. Budgets follow the next euro, not the average euro

**Chosen.** Every campaign gets two returns: what its whole budget has
returned on average, and what one more euro would return. The plan uses the
second.

**Why.** A campaign can have an excellent average and much less left to give.
In the committed report, Performance Max returns €1.23 per euro on average
and €0.82 on the next euro. The gap between the two is not the same
everywhere (from 1.3 times in generic search to 1.9 in Microsoft Search), so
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
ones, 186 of 198 moves go the right way, against 199 of 213 under ideal
rules. A channel present in one market (Microsoft Search here) has nothing to
borrow from and gets a wide range, 0.05 to 0.78.

## 4. The value of a lead comes from the CRM, corrected by channel in two steps

**Chosen.** Each lead is valued with the output of `crm-to-bidding`, by
market, company size and email type. For each channel, what happened is then
compared with what those values predicted, in two steps: lead to MQL, and MQL
to won deal. The second step is pulled towards 1 with the weight of 30
records. The ratio used is the product.

**Why.** The same profile of lead closes more often from one channel than
from another, and a plan that ignored it would overfund channels with cheap,
weak leads. Won deals alone are too few to measure it: 2 to 55 a channel.
Most of the difference shows earlier, at the MQL step, where there are 31 to
824 records a channel. Meta's leads become MQLs far less often than their
profile predicts (391 against 547), and that is measured well.

**What it costs.** The correction goes the right way and stops short. Meta's
ratio is 0.64 where the truth is 0.50; brand's is 1.20 where the truth is
1.82. In the committed report every move still goes the right way; on the
eight other versions, fewer do once the true value of a lead is used (108 of 116 against 114 of 116). The later steps of the funnel simply do not hold enough
deals to say more.

**Left out.** A ratio per campaign, and recent leads: only leads older than
90 days are compared, because younger ones have not had time to close.

## 5. Some campaigns are not moved

**Chosen.** Brand search, retargeting and campaigns under one lead a week
keep their budget whatever the numbers say. Brand search and retargeting
are also left out of the question on the total budget (decision 10).

**Why.** Brand spend follows demand: people search for the name, the campaign
spends. Its curve describes that, not what a budget change would do. The real
decision for brand is whether to bid at all, and that takes an experiment.
Retargeting is the same case on a smaller scale: it shows ads to the people
the site already has, so its size follows traffic and most of its leads
would have come back anyway.
A campaign with under a lead a week has no curve worth the name; whether to
be in that market is a strategic call, not an optimisation.

**Left out.** Recommending to cut brand on the strength of a curve. What a
holdout says about it is decision 14.

## 6. A move needs evidence, and "no evidence" is an answer

**Chosen.** A campaign moves only if the probability that its next euro
clears the bar (decision 17) is at least 70%, or at most 30%. The
rest are labelled "no evidence" and stay. A campaign within 4 points of
either threshold is labelled "borderline" and stays too.

**Why.** Returns are estimates. A plan that moves everything also moves the
campaigns it cannot rank, and each move has a cost the numbers do not show:
delivery shifts for days, and someone has to explain the change. At 70%, all
12 campaigns moved in the committed report go the right way, and 108 of 116
across eight other versions of the data.

**Why a borderline band, and 2,000 draws.** The probability is itself an
estimate. With 300 draws it carried an error of about 3 points, and four
campaigns changed decision when only the random seed changed. With 2,000
draws the error is about 1 point. The band names the close calls instead of
moving them. It does not remove the edge: over six seeds, two campaigns
that sit on it still switch between "borderline" and "decrease". They are,
by definition, the weakest moves in the plan.

**What it costs.** Gain. The best possible plan under the same limits gains
+3.13%; this one delivers +2.79%.

**Left out.** A full optimiser that equalises every campaign's next-euro
return.

## 7. One step of 15%, inside the spend already seen

**Chosen.** A move is at most 15% of the campaign's budget and never leaves
the range between the 10th and 90th percentile of its weekly spend.

**Why.** Two different reasons. A large budget change moves delivery for days and blurs what caused the result, and on Meta it can restart learning, so a small step costs less. And the curve says little outside the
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
what holds (the direction of the moves, in 71% to 96% of cases) and what
does not (the promised size: the plan expects up to 1.8 times what it
delivers, and most when spend follows demand).

**Left out.** A demand index in the simulated companies. They are fitted
blind to demand on purpose, to show what the method does when nothing
measures it (decision 13 is what it does when something does). The
simulated companies also take the value of a lead as known: they test the
curves, not the values.

## 9. The shortcut is reported even when it wins

**Chosen.** The plan is scored next to the common shortcut: sort campaigns by
average return, move one step from the bottom half to the top half.

**Why.** It is the honest control, and it says where the plan's gain comes
from. In the committed report the shortcut delivers +1.30% against the
plan's +2.79%, and +0.60% against +2.82% across eight other versions. The
plan is not ahead because it ranks better: every campaign of a channel
shares one elasticity, so inside a channel the next euro ranks campaigns
exactly as the average return does, and the order between channels rests
on a handful of uncertain numbers. It is ahead because of the bar
(decision 17). With the total held fixed, as an earlier version of this
planner did, the shortcut won: +1.30% against +1.19%. That result is what
showed that comparing campaigns with one another was the wrong question.

The shortcut has one failure, and it is the expensive one. Nothing in it
stops money from going to brand search and retargeting, the best average
returns in the account. On the fitted curves that version promises +3.81%.
In truth it delivers +0.12%: they spend what the searches and the site's
visitors allow, the extra budget is not spent, and the campaigns that gave
it up lose their leads.

What the curves add is therefore not a better ranking. It is a next-euro
return to hold against the bar, the answer on the total budget, and the
list of campaigns the data cannot rank.

**Left out.** A dataset built to make the shortcut lose. The data was
revised once to plant the budget problems of decision 12, with sizes fixed
before the planner was run on them. The shortcut still ranks as well as the
curves do, and the report says so.

## 10. The total budget gets a yes or no, not a number

**Chosen.** Three sizes are tested (20% less, current, 20% more): does the
next euro pay back within 18 months, at an 80% gross margin, counting the
time a lead takes to close. Brand search and retargeting are left out of
the sum.

**Why.** "The optimal budget" would be read off the far end of a curve
fitted somewhere else. The table shows how much of each scenario lies
outside observed spend (7% at current size, 38% at 20% more), so the
reader sees how far each row is a guess. Brand search and retargeting are
left out because their spend follows demand and site traffic: a larger
budget there is not spent, and the attributed return of brand is the one
the holdout contradicts. With them in the sum the next euro looked as if it
paid back in time; without them it takes 21 months and the answer is no.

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
company shared by the three code repositories of this portfolio, with budget
problems built in: one budget split copied to every market although a lead
costs up to 50% more or 40% less from one to the next, demand that moves
with the calendar and pulls search spend with it, brand search and
retargeting that collect demand (85% of brand leads would arrive anyway),
and two campaigns with a good return and no room to grow.

**Why.** Anyone can run it with nothing to install and read every line that
produces a number. The data is fictional so that the true curves are known
and no real company's figures are exposed. The problems are there because a
tool shown only on tidy data proves little: each is one that real accounts
have, each was sized before the planner was run on it, and the report
prints the truth next to what was found.

**What it showed.** The first version of the data had a balanced split, and
the plan gained about 1%. With the split planted wrong the plan finds the
planted campaigns (4 moved, all the right way) and, with the total held
fixed, still gained little more than 1%: one cautious step between
campaigns is a small lever however wrong the split is. The larger finding
was that most of the budget does not clear the payback bar at all
(decision 17).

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
estimated at 0.00 for generic search where the truth is 0.35, and its
elasticity comes out at 0.75 where the truth is 0.65. That is why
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
In the committed data 88% of the clicks arrived anyway (60% to 115%),
where the truth is 85%. That turns the best return of the account, €4.54
per euro, into about €0.56.

**What it costs.** It can be read in clicks and not in leads. A few dozen
brand leads in one market for eight weeks are inside the weekly noise, and
the report shows that range (from -44% to 355%) instead of hiding it. The
step from clicks to leads is an assumption, stated as one.

**Left out.** Recommending to switch brand off. One market and eight weeks,
with no view of what competitors would do with the empty slot, support "do
not add budget", not "cut".

## 15. A rise needs room in the platform, read by type of campaign

**Chosen.** A campaign whose return earns it a rise gets one only if its
platform has somewhere to spend the money. The test depends on the type of
campaign, and uses what the platform reports over the latest 13 weeks:

| Type | Can rise if | Otherwise the lever is |
|---|---|---|
| Search | It loses at least 10% of its eligible impressions to budget, and only as far as buying them back | The bid or the quality of the ad, when impressions are lost to rank |
| Meta and LinkedIn | It has reached under 75% of its audience and shows under 3.5 times a week | A wider audience or new creative |
| Any | It spends at least 85% of the budget it has | The bid strategy or its target |

Retargeting is not tested: it is held fixed like brand search (decision 5).

**Why.** A response curve says how many leads more spend would bring. It
cannot say whether a larger budget would be spent. Impressions lost to
budget are the part of search demand that money buys; impressions lost to
rank look the same in a spend-and-leads table and need the opposite fix. In
Meta and LinkedIn the audience is finite, and past it money buys
repetitions.

**What it showed.** Two campaigns were planted with a good return and no
room. Both are held back, for the planted reason. In gain it is worth
+2.79% against +2.47% without the platforms' figures. Its value is the reason it gives: which
lever to pull instead.

**What it costs.** The thresholds are conventions, not estimates, and the
figures are the platforms' own. Performance Max gives almost nothing to
read. The best possible plan had to be recomputed with ceilings in it.

**Left out.** Estimating the ceiling from the curve itself, and campaign
types inside a platform beyond prospecting and retargeting. Where the lead
form lives (in the platform or on the site) changes the quality of the
lead, which the value of a lead already carries, not the budget logic.

## 16. Say what the numbers say, and propose the test that would settle it

**Chosen.** Three additions to the report that are conclusions, not
estimates.

- The payback test is shown channel by channel as well as for the whole
  budget, each with its 80% range and, on this data, the truth. The verdict
  is yes or no only when the whole range lies on one side of the limit;
  otherwise it is "not established". When the test fails even with a fifth
  less budget, the report says the budget is too large at the margin, and
  names the channels that fail on their average euro.
- Campaigns raised in a channel whose spend follows demand are labelled "increase, on lost impressions": they rise on their platform's evidence of room, not on the curve, and stay out of the comparison in the channel's test.
- A short list of tests: a second brand holdout, a first retargeting
  holdout, and one larger move in the flagged channel, in its two largest
  markets against the markets the plan leaves alone.

**Why.** An earlier version stopped one step short. It said the case for
growing the budget was not there, when its own table failed at every size.
It lowered LinkedIn by one step in five markets without saying that
LinkedIn, a third of the budget, does not pay back in 18 months even on its
average euro (23 months). And it spread small moves across many campaigns
that could not be read in leads, while saying that only a planned change
confirms a curve. A later version printed "passes" for generic search on a
central estimate of 16 months whose range runs from 13 to 20, and whose
truth is 20.

**What it costs.** The verdict on a channel rests on the 18-month limit, on
contracts that renew, on media cost alone and on last-click attribution.
All four are stated next to it.

**Left out.** A view of what each channel does for the others, which this
data cannot give.

## 17. The bar is the return that pays back, and money can be kept

**Chosen.** A campaign's next euro is measured against the return a euro
needs to pay back within the limit: 12 / ((18 months - the time a lead
takes to close) x gross margin), €0.91 of contract value per euro here.
Campaigns below it give one step. Campaigns above it, with room, take what
they can. The rest is kept: the total can fall and never rises. The gain
is reported net, counting each euro kept at the bar.

**Why.** The first version compared each campaign with the rest of the
budget and held the total fixed. Its own payback table then said that the
budget failed at the margin, and its plan could only shuffle money between
campaigns that failed. A reviewer put it plainly: the plan and the verdict
answered different questions. With the bar, they answer the same one. In
the committed report 12 campaigns fall below the bar and 11 give a step
(the twelfth is already at the lowest spend seen), one campaign clears the
bar with room, and €133 a day of €1,950 is kept. Each euro kept was returning
€0.52.

**What it costs.** The bar is an assumption: the limit, the margin, renewal
and media cost alone. A business with another limit gets another plan, so
all four are in `config.toml`. Fewer campaigns are raised, because clearing
a fixed bar is harder than beating a weak average. And the plan now
recommends spending less on last-click evidence, which is hardest on the
channels that create demand. That is why it is one step, and why the tests
of decision 16 come with it.

**Left out.** A cut to where the curve meets the bar. That is a jump far
outside observed spend (decision 7). Setting `yardstick = "budget"` in
`config.toml` brings back the comparison between campaigns on a fixed
total.
