"""Response curves: how many leads a campaign brings at each level of spend.

The form is a power curve, leads a day = a * spend ** b. With b below 1 every
extra euro brings less than the one before. b is the elasticity: a 10 % rise
in spend brings about b * 10 % more leads.

One elasticity is estimated per channel and shared by its markets; each
campaign keeps its own level a. When a demand index is available, the fit
also estimates how much leads follow demand at a given spend, so that a busy
season is not read as spend working. Weekly lead counts are small, so the fit
treats them as counts (a Poisson likelihood) instead of taking logarithms,
which breaks on weeks with zero leads.

This describes how leads moved with spend in the past. It is not proof that
spend caused them: see "Where the method breaks" in the report.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

# One observation: (mean euros a day in the week, leads in the week) and,
# optionally, the demand index of that week (1 = an average week).
Weeks = list[tuple]


def _demand(week: tuple) -> float:
    return week[2] if len(week) > 2 else 1.0


@dataclass
class Curve:
    a: float  # leads a day at one euro a day
    b: float  # elasticity

    def leads_per_day(self, spend: float) -> float:
        return self.a * spend**self.b if spend > 0 else 0.0

    def next_euro(self, spend: float) -> float:
        """Leads a day that one more euro a day brings, at this spend."""
        return self.a * self.b * spend ** (self.b - 1) if spend > 0 else 0.0


def level(weeks: Weeks, b: float, g: float = 0.0) -> float:
    """The best a for a given b and g: total leads over total spend ** b * demand ** g."""
    if g:
        exposure = sum(7 * w[0] ** b * _demand(w) ** g for w in weeks)
    else:
        exposure = sum(7 * w[0] ** b for w in weeks)
    return max(sum(w[1] for w in weeks), 0.5) / exposure if exposure else 0.0


def fit(groups: list[Weeks], start: tuple[float, float] = (0.6, 0.0)) -> tuple[float, float]:
    """The b and g that best explain several campaigns at once, each with its own a.

    Leads in a week = 7 * a * spend ** b * demand ** g. b is the elasticity to
    spend. g says how much of a swing in demand shows in leads at a given
    spend; it is 0, and not estimated, when the weeks carry no demand index.

    Newton's method on the likelihood with every a already set to its best
    value. b is kept between 0.05 and 1.5, g between 0 and 2. `start` is where
    the search begins; the likelihood has a single peak, so it only saves time.
    """
    groups = [weeks for weeks in groups if sum(w[1] for w in weeks) > 0]
    if not groups:
        return 1.0, 0.0
    with_demand = any(len(w) > 2 and w[2] != 1.0 for weeks in groups for w in weeks)
    log = math.log
    prepared = [
        (
            [log(w[0]) for w in weeks],
            [log(w[2]) for w in weeks] if with_demand else None,
            [w[1] for w in weeks],
        )
        for weeks in groups
    ]
    b, g = start
    exp = math.exp
    for _ in range(60):
        gb = gg = hbb = hgg = hbg = 0.0
        for xs, zs, counts in prepared:
            s0 = sx = sz = sxx = szz = sxz = yx = yz = 0.0
            total = 0
            if with_demand:
                for x, z, y in zip(xs, zs, counts, strict=True):
                    w = exp(b * x + g * z)
                    wx, wz = w * x, w * z
                    s0 += w
                    sx += wx
                    sz += wz
                    sxx += wx * x
                    szz += wz * z
                    sxz += wx * z
                    yx += y * x
                    yz += y * z
                    total += y
            else:
                for x, y in zip(xs, counts, strict=True):
                    w = exp(b * x)
                    wx = w * x
                    s0 += w
                    sx += wx
                    sxx += wx * x
                    yx += y * x
                    total += y
            mx, mz = sx / s0, sz / s0
            gb += yx - total * mx
            gg += yz - total * mz
            hbb -= total * (sxx / s0 - mx * mx)
            hgg -= total * (szz / s0 - mz * mz)
            hbg -= total * (sxz / s0 - mx * mz)
        if hbb >= -1e-12:  # spend never changed: the data says nothing about b
            return 1.0, 0.0
        determinant = hbb * hgg - hbg * hbg
        step_b, new_g = gb / hbb, g
        if with_demand and determinant > 1e-9 * hbb * hbb:
            new_g = min(max(g - (hbb * gg - hbg * gb) / determinant, 0.0), 2.0)
            if new_g != g:  # g is free to move: take the joint step
                step_b = (hgg * gb - hbg * gg) / determinant
        new_b = min(max(b - step_b, 0.05), 1.5)
        moved = abs(new_b - b) + abs(new_g - g)
        b, g = new_b, new_g
        if moved < 1e-6:
            break
    return b, g


def fit_elasticity(groups: list[Weeks]) -> float:
    """The elasticity alone. See `fit`."""
    return fit(groups)[0]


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
