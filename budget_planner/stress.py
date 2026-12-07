"""Rerun the method on simulated companies where its assumptions fail.

Tallybrook's data was generated with a power curve and with spend that moves
for reasons unrelated to demand: exactly what the method assumes. Doing well
there shows the code is right, not that the method is. Here the same campaigns
are simulated again under four sets of rules, three of them unkind:

  ideal        power curve, spend moves on its own
  other shape  the curve flattens towards a ceiling instead of following a power
  demand       spend is raised when demand is high, as budgets usually are
  markets      small markets saturate sooner than large ones in the same channel

Each simulated company keeps the real campaigns' spend, lead volume and value
per lead. The true curve is known, so the plan can be scored. The value of a
lead is taken as known here: these companies test the curves, not the values.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from . import evaluate
from .plan import Item, Plan, decide

SCENARIOS = {
    "ideal": "Power curve, spend moves on its own",
    "other shape": "The curve flattens towards a ceiling",
    "demand": "Spend follows demand",
    "markets": "Small markets saturate sooner",
}
WEEKS = 78


@dataclass
class Truth:
    kind: str  # "power" or "ceiling"
    a: float
    b: float  # elasticity at the reference spend
    ceiling: float = 0.0
    half: float = 0.0

    def leads(self, spend: float) -> float:
        if self.kind == "ceiling":
            return self.ceiling * spend / (spend + self.half)
        return self.a * spend**self.b

    def next_euro(self, spend: float) -> float:
        if self.kind == "ceiling":
            return self.ceiling * self.half / (spend + self.half) ** 2
        return self.a * self.b * spend ** (self.b - 1)

    def elasticity(self, spend: float) -> float:
        return self.next_euro(spend) * spend / self.leads(spend)


def _poisson(rng: random.Random, mean: float) -> int:
    if mean > 30:
        return max(0, round(rng.gauss(mean, math.sqrt(mean))))
    limit, k, product = math.exp(-mean), 0, rng.random()
    while product > limit:
        k += 1
        product *= rng.random()
    return k


def simulate(template: Plan, scenario: str, rng: random.Random) -> tuple[list[Item], dict]:
    """One simulated company: plan items and the true curve of each campaign."""
    size = {}
    for i in template.items:
        size[i.market] = size.get(i.market, 0.0) + i.current
    ranked = sorted(size, key=size.get)
    market_factor = {m: 0.6 + 0.55 * k / max(1, len(ranked) - 1) for k, m in enumerate(ranked)}
    season = [1 + 0.25 * math.sin(2 * math.pi * w / 52 + 1.0) for w in range(WEEKS)]
    items, truths = [], {}
    for source in template.items:
        if source.current <= 0:
            continue  # a paused campaign has no budget to plan
        spend0 = source.current
        leads0 = source.curve.leads_per_day(spend0)
        b = source.curve.b
        if scenario == "markets":
            b *= market_factor[source.market]
        b = min(0.95, max(0.05, b))  # a ceiling curve needs an elasticity below 1
        if scenario == "other shape":
            half = b * spend0 / (1 - b)
            truth = Truth("ceiling", 0, b, leads0 * (spend0 + half) / spend0, half)
        else:
            truth = Truth("power", leads0 / spend0**b, b)
        weeks, quarter = [], 1.0
        for w in range(WEEKS):
            if w % 13 == 0:
                quarter = rng.uniform(0.65, 1.4)
            demand = 1.0
            if scenario == "demand":
                demand = season[w] * math.exp(rng.gauss(0, 0.10))
            spend = spend0 * quarter * math.exp(rng.gauss(0, 0.15)) * demand
            weeks.append((spend, _poisson(rng, 7 * truth.leads(spend) * demand)))
        ordered = sorted(s for s, _ in weeks)
        items.append(
            Item(
                source.key,
                source.channel,
                source.market,
                weeks,
                sum(s for s, _ in weeks[-13:]) / 13,
                ordered[len(ordered) // 10],
                ordered[len(ordered) * 9 // 10],
                source.value_used,
                source.value_spread,
                source.fixed,
            )
        )
        truths[source.key] = truth
    return items, truths


def run(template: Plan, config: dict) -> dict:
    """Score the method on every scenario, averaged over several simulated companies."""
    settings = config["stress"]
    out = {}
    for scenario in SCENARIOS:
        rng = random.Random(f"{settings['random_seed']}:{scenario}")
        total = dict(
            predicted=0.0, realised=0.0, best=0.0, naive=0.0, value=0.0, right=0, moved=0, error=0.0
        )
        campaigns = 0
        for _ in range(settings["runs"]):
            items, truths = simulate(template, scenario, rng)
            plan = decide(items, {}, config, rng, settings["draws"], template.hurdle)

            def leads(item, spend, truths=truths):
                return truths[item.key].leads(spend)

            def next_euro(item, spend, truths=truths):
                return truths[item.key].next_euro(spend)

            right, moved = evaluate.moves_in_the_right_direction(plan, next_euro)
            total["predicted"] += plan.gain
            total["realised"] += evaluate.realised_gain(plan, leads)
            total["best"] += evaluate.best_within_bounds(plan, leads, next_euro, config)
            total["naive"] += evaluate.naive_gain(plan, leads, config)
            total["value"] += evaluate.true_value(plan, leads)
            total["right"] += right
            total["moved"] += moved
            for item in plan.items:
                total["error"] += abs(item.curve.b - truths[item.key].elasticity(item.current))
                campaigns += 1
        value = total["value"]
        out[scenario] = dict(
            elasticity_error=total["error"] / campaigns,
            right=total["right"],
            moved=total["moved"],
            predicted=total["predicted"] / value,
            realised=total["realised"] / value,
            best=total["best"] / value,
            naive=total["naive"] / value,
        )
    return out
