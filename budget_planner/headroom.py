"""How much room a campaign has to grow, as its platform reports it.

A response curve says how many leads more spend would bring. It does not say
whether a larger budget would be spent. Each type of campaign answers that
with its own numbers:

- Search: the share of eligible impressions lost to budget is what money can
  buy. What is lost to rank needs a better bid or a better ad.
- Meta and LinkedIn: the share of the audience already reached, and how often.
- Any campaign: whether it spends the budget it already has.

Read from `delivery_weekly.csv`, which is optional. Without it nothing is
held back and the report says so.
"""

from __future__ import annotations

BRAKES = {
    "rank": "loses impressions to rank, not to budget",
    "coverage": "already shows for nearly every search it can",
    "audience": "has already reached most of its audience",
    "unspent": "does not spend the budget it has",
}


def reading(delivery: dict | None) -> str:
    """The platform's figures behind the verdict, in a few words."""
    if not delivery:
        return ""
    if delivery.get("impression_share") is not None:
        return (
            f"impression share {100 * delivery['impression_share']:.0f} %, "
            f"lost to budget {100 * delivery['lost_budget']:.0f} %, "
            f"to rank {100 * delivery['lost_rank']:.0f} %"
        )
    if delivery.get("reached") is not None:
        return (
            f"audience reached {100 * delivery['reached']:.0f} %, "
            f"frequency {delivery['frequency']:.1f} a week"
        )
    if delivery.get("budget_use") is not None:
        return f"spends {min(100 * delivery['budget_use'], 100):.0f} % of its budget"
    return ""


def assess(delivery: dict | None, config: dict) -> tuple[str, float | None]:
    """What holds the campaign back, if anything, and how far it could grow.

    Returns a key of BRAKES (or "") and the spend it could reach as a multiple
    of the current one (None when the platform gives no figure).
    """
    if not delivery:
        return "", None
    limits = config["headroom"]
    lost_budget, share = delivery.get("lost_budget"), delivery.get("impression_share")
    if lost_budget is not None and share:
        if lost_budget < limits["min_search_lost_to_budget"]:
            lost_rank = delivery.get("lost_rank") or 0.0
            lost_to_rank = lost_rank >= limits["min_search_lost_to_budget"]
            return ("rank" if lost_to_rank else "coverage"), 1.0
        # Buying back every impression lost to budget costs about this much more.
        return "", 1 + lost_budget / share
    reached, frequency = delivery.get("reached"), delivery.get("frequency")
    if reached is not None and (
        reached >= limits["max_audience_reached"] or (frequency or 0) >= limits["max_frequency"]
    ):
        return "audience", 1.0
    use = delivery.get("budget_use")
    if use is not None and use < limits["min_budget_use"]:
        return "unspent", 1.0
    return "", None
