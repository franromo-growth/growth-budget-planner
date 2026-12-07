"""Score a plan against curves that are known.

Used twice: on Tallybrook's data, whose true curves are in ground_truth.json,
and on the simulated companies of `stress.py`. Nothing here feeds the plan.
"""

from __future__ import annotations

from .plan import Item, Plan


def realised_gain(plan: Plan, true_leads) -> float:
    """Value a day the plan really adds. `true_leads(item, spend)` is leads a day."""
    return sum(
        i.value_used * (true_leads(i, i.planned) - true_leads(i, i.current)) for i in plan.items
    )


def true_value(plan: Plan, true_leads) -> float:
    return sum(i.value_used * true_leads(i, i.current) for i in plan.items)


def best_within_bounds(plan: Plan, true_leads, true_next_euro, config: dict) -> float:
    """Gain of the best plan allowed the same step, bounds and fixed campaigns.

    Moves a small amount at a time from the campaign whose last euro is worth
    least to the one whose next euro is worth most, until nothing improves.
    """
    step = config["plan"]["step"]
    spend = {i.key: i.current for i in plan.items}
    floor, ceiling = {}, {}
    for i in plan.items:
        if i.fixed:
            floor[i.key] = ceiling[i.key] = i.current
        else:
            floor[i.key] = min(i.current, max(i.current * (1 - step), i.low))
            ceiling[i.key] = max(i.current, min(i.current * (1 + step), i.high))
    unit = plan.budget / 2000
    for _ in range(4000):
        givers = [i for i in plan.items if spend[i.key] - unit >= floor[i.key]]
        takers = [i for i in plan.items if spend[i.key] + unit <= ceiling[i.key]]
        if not givers or not takers:
            break
        giver = min(givers, key=lambda i: i.value_used * true_next_euro(i, spend[i.key]))
        taker = max(takers, key=lambda i: i.value_used * true_next_euro(i, spend[i.key]))
        if giver.value_used * true_next_euro(giver, spend[giver.key]) >= (
            taker.value_used * true_next_euro(taker, spend[taker.key])
        ):
            break
        spend[giver.key] -= unit
        spend[taker.key] += unit
    return sum(
        i.value_used * (true_leads(i, spend[i.key]) - true_leads(i, i.current)) for i in plan.items
    )


def naive_gain(plan: Plan, true_leads, config: dict, hold_fixed: bool = True) -> float:
    """The common shortcut: take from the worst average return, give to the best.

    Same step and same bounds as the plan. With `hold_fixed` false, the
    campaigns the plan refuses to move (brand search above all) take part
    too, which is what the shortcut does when nobody stops it.
    """
    step = config["plan"]["step"]
    movable = sorted(
        (i for i in plan.items if not (hold_fixed and i.fixed)), key=lambda i: i.average_return
    )
    half = len(movable) // 2
    losers, winners = movable[:half], movable[-half:]
    release = {i.key: max(0.0, i.current - max(i.current * (1 - step), i.low)) for i in losers}
    room = {i.key: max(0.0, min(i.current * (1 + step), i.high) - i.current) for i in winners}
    moved = min(sum(release.values()), sum(room.values()))
    if moved <= 0:
        return 0.0
    gain = 0.0
    for i in losers:
        new = i.current - moved * release[i.key] / sum(release.values())
        gain += i.value_used * (true_leads(i, new) - true_leads(i, i.current))
    for i in winners:
        new = i.current + moved * room[i.key] / sum(room.values())
        gain += i.value_used * (true_leads(i, new) - true_leads(i, i.current))
    return gain


def moves_in_the_right_direction(plan: Plan, true_next_euro) -> tuple[int, int]:
    """Of the campaigns the plan moves, how many truly sit on that side of the rest."""
    movable = [i for i in plan.items if not i.fixed]
    reference = sum(i.value_used * true_next_euro(i, i.current) * i.current for i in movable) / sum(
        i.current for i in movable
    )
    moved = [i for i in plan.items if i.planned != i.current]
    right = sum(
        (i.value_used * true_next_euro(i, i.current) > reference) == (i.decision == "increase")
        for i in moved
    )
    return right, len(moved)


def power_truth(curves: dict):
    """`curves` maps campaign -> (a, b). Returns the two functions the scorers take."""

    def leads(item: Item, spend: float) -> float:
        a, b = curves[item.key]
        return a * spend**b

    def next_euro(item: Item, spend: float) -> float:
        a, b = curves[item.key]
        return a * b * spend ** (b - 1)

    return leads, next_euro
