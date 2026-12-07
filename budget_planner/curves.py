"""Response curves: how many leads a campaign brings at each level of spend.

The form is a power curve, leads a day = a * spend ** b. With b below 1 every
extra euro brings less than the one before. b is the elasticity: a 10 % rise
in spend brings about b * 10 % more leads.

One elasticity is estimated per channel and shared by its markets; each
campaign keeps its own level a. Weekly lead counts are small, so the fit
treats them as counts (a Poisson likelihood) instead of taking logarithms,
which breaks on weeks with zero leads.

This describes how leads moved with spend in the past. It is not proof that
spend caused them: see "Where the method breaks" in the report.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

# One observation: (mean euros a day in the week, leads in the week).
Weeks = list[tuple[float, int]]


@dataclass
class Curve:
    a: float  # leads a day at one euro a day
    b: float  # elasticity

    def leads_per_day(self, spend: float) -> float:
        return self.a * spend**self.b if spend > 0 else 0.0

    def next_euro(self, spend: float) -> float:
        """Leads a day that one more euro a day brings, at this spend."""
        return self.a * self.b * spend ** (self.b - 1) if spend > 0 else 0.0


def level(weeks: Weeks, b: float) -> float:
    """The best a for a given b: total leads over total spend ** b."""
    exposure = sum(7 * s**b for s, _ in weeks)
    return max(sum(y for _, y in weeks), 0.5) / exposure if exposure else 0.0


def fit_elasticity(groups: list[Weeks]) -> float:
    """The b that best explains several campaigns at once, each with its own a.

    Newton's method on the likelihood with every a already set to its best
    value. Kept between 0.05 and 1.5.
    """
    prepared = [
        ([math.log(s) for s, _ in weeks], [y for _, y in weeks])
        for weeks in groups
        if sum(y for _, y in weeks) > 0
    ]
    if not prepared:
        return 1.0
    b = 0.6
    for _ in range(40):
        slope = curvature = 0.0
        for logs, counts in prepared:
            total = sum(counts)
            w = [math.exp(b * x) for x in logs]
            s0 = sum(w)
            s1 = sum(wi * x for wi, x in zip(w, logs, strict=True))
            s2 = sum(wi * x * x for wi, x in zip(w, logs, strict=True))
            slope += sum(y * x for y, x in zip(counts, logs, strict=True)) - total * s1 / s0
            curvature -= total * (s2 / s0 - (s1 / s0) ** 2)
        if curvature >= -1e-12:  # spend never changed: the data says nothing about b
            return 1.0
        step = slope / curvature
        b = min(max(b - step, 0.05), 1.5)
        if abs(step) < 1e-7:
            break
    return b


def resample(groups: list[Weeks], rng: random.Random, block: int = 13) -> list[Weeks]:
    """Redraw each campaign's history in blocks of about a quarter.

    Spend moves mostly from quarter to quarter, so single weeks are not
    independent evidence. Drawing whole blocks keeps the ranges honest.
    """
    out = []
    for weeks in groups:
        blocks = [weeks[i : i + block] for i in range(0, len(weeks), block)]
        drawn: Weeks = []
        for _ in blocks:
            drawn.extend(rng.choice(blocks))
        out.append(drawn)
    return out
