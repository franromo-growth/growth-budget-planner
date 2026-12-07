"""Load the contract tables into what the planner needs: weeks and leads."""

from __future__ import annotations

import csv
import tomllib
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

from . import TIER_OF_BAND, demand

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data" / "synthetic"
VALUES = ROOT / "data" / "inputs" / "values.csv"
CONFIG = ROOT / "config.toml"


def load_config(path: Path = CONFIG) -> dict:
    with path.open("rb") as f:
        return tomllib.load(f)


def _read(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def week_of(day: date) -> date:
    return day - timedelta(days=day.weekday())


@dataclass
class Week:
    start: date
    spend: float  # mean euros a day
    leads: int  # leads in the CRM created that week
    platform_leads: int  # leads the platform tag reported that week
    clicks: int = 0
    demand: float = 1.0  # demand index of the week; 1 when there is none


@dataclass
class Campaign:
    campaign_id: str
    name: str
    market: str
    platform: str
    channel: str
    weeks: list[Week] = field(default_factory=list)
    current_spend: float = 0.0  # mean euros a day over the latest weeks
    low: float = 0.0  # observed range of weekly spend, euros a day
    high: float = 0.0
    leads_per_week: float = 0.0
    value_per_lead: float = 0.0  # before the channel ratio
    value_spread: float = 0.0  # relative width of that value's range
    # Leads old enough to have closed: what the lead values predicted, and what happened.
    mature_leads: int = 0
    mqls: int = 0
    expected_mqls: float = 0.0
    wins: int = 0
    expected_wins_from_mqls: float = 0.0
    # What the platform reports over the latest weeks; None without delivery_weekly.csv.
    delivery: dict | None = None


@dataclass
class Dataset:
    as_of: date
    campaigns: dict[str, Campaign]
    median_days_to_win: float
    has_demand: bool = False  # a demand index was built from non_paid_weekly.csv
    has_delivery: bool = False  # delivery_weekly.csv was there
    non_paid: dict = field(default_factory=dict)  # (market, week) -> (brand clicks, leads)


def _percentile(sorted_values: list[float], q: float) -> float:
    position = (len(sorted_values) - 1) * q / 100
    low = int(position)
    high = min(low + 1, len(sorted_values) - 1)
    return sorted_values[low] + (sorted_values[high] - sorted_values[low]) * (position - low)


def load_values(path: Path = VALUES) -> dict:
    """Value of a lead by market, company size and email type.

    This file is the output of crm-to-bidding: what a lead is expected to bring,
    its range, and the chance that it becomes a customer.
    """
    out = {}
    rows = _read(path)
    from_mql = {
        (r["market"], r["company_size"], r["email_type"]): float(r["win_probability"])
        for r in rows
        if r["stage"] == "mql"
    }
    for r in rows:
        if r["stage"] != "lead":
            continue
        value = float(r["value_eur"])
        spread = (float(r["range_high_eur"]) - float(r["range_low_eur"])) / (2 * 1.2816 * value)
        key = (r["market"], r["company_size"], r["email_type"])
        win = float(r["win_probability"])
        out[key] = dict(
            value=value,
            spread=spread,
            win_probability=win,
            # Chance of becoming an MQL, and of winning once it is one.
            mql_probability=min(1.0, win / from_mql[key]) if from_mql.get(key) else 1.0,
            win_from_mql=from_mql.get(key, win),
        )
    return out


def load(data_dir: Path = DATA_DIR, values_path: Path = VALUES, config: dict | None = None):
    config = config or load_config()
    values = load_values(values_path)
    campaigns = {
        r["campaign_id"]: Campaign(
            r["campaign_id"], r["campaign_name"], r["market"], r["platform"], r["channel"]
        )
        for r in _read(data_dir / "campaigns.csv")
    }
    spend: dict[tuple, list] = {}
    last_day = date.min
    for r in _read(data_dir / "daily_performance.csv"):
        day = date.fromisoformat(r["date"])
        last_day = max(last_day, day)
        cell = spend.setdefault((r["campaign_id"], week_of(day)), [0.0, 0, 0])
        cell[0] += float(r["cost_eur"])
        cell[1] += 1
        cell[2] += int(r["clicks"])
    reported: dict[tuple, int] = {}
    for r in _read(data_dir / "platform_conversions.csv"):
        if r["conversion_action"] == "lead":
            key = (r["campaign_id"], week_of(date.fromisoformat(r["date"])))
            reported[key] = reported.get(key, 0) + int(r["conversions"])

    won_at, reached_mql = {}, set()
    for r in _read(data_dir / "funnel_events.csv"):
        if r["stage"] == "won":
            won_at[r["lead_id"]] = datetime.fromisoformat(r["occurred_at"].replace("Z", ""))
        elif r["stage"] == "mql":
            reached_mql.add(r["lead_id"])
    leads_in_week: dict[tuple, int] = {}
    sums: dict[str, list] = {}
    days_to_win = []
    mature_before = last_day - timedelta(days=config["data"]["mature_days"])
    for r in _read(data_dir / "leads.csv"):
        created = datetime.fromisoformat(r["created_at"].replace("Z", ""))
        campaign = campaigns[r["campaign_id"]]
        key = (campaign.campaign_id, week_of(created.date()))
        leads_in_week[key] = leads_in_week.get(key, 0) + 1
        tier = TIER_OF_BAND.get(r["company_size_band"], r["company_size_band"])
        cell = values.get((r["market"], tier, r["email_type"]))
        if cell is None:
            continue
        total = sums.setdefault(campaign.campaign_id, [0.0, 0.0, 0])
        total[0] += cell["value"]
        total[1] += cell["value"] * cell["spread"]
        total[2] += 1
        won = r["lead_id"] in won_at
        if won:
            days_to_win.append((won_at[r["lead_id"]] - created).days)
        if created.date() <= mature_before:
            campaign.mature_leads += 1
            campaign.expected_mqls += cell["mql_probability"]
            if r["lead_id"] in reached_mql or won:
                campaign.mqls += 1
                campaign.expected_wins_from_mqls += cell["win_from_mql"]
                campaign.wins += won

    recent = config["data"]["current_spend_weeks"]
    for (campaign_id, start), (euros, days, clicks) in sorted(spend.items()):
        if days == 7:  # whole weeks only
            campaigns[campaign_id].weeks.append(
                Week(
                    start,
                    euros / 7,
                    leads_in_week.get((campaign_id, start), 0),
                    reported.get((campaign_id, start), 0),
                    clicks,
                )
            )
    for campaign in campaigns.values():
        weeks = campaign.weeks
        ordered = sorted(w.spend for w in weeks)
        if not weeks:
            continue
        campaign.current_spend = sum(w.spend for w in weeks[-recent:]) / len(weeks[-recent:])
        campaign.low = _percentile(ordered, config["plan"]["observed_low_percentile"])
        campaign.high = _percentile(ordered, config["plan"]["observed_high_percentile"])
        campaign.leads_per_week = sum(w.leads for w in weeks) / len(weeks)
        value_sum, spread_sum, n = sums.get(campaign.campaign_id, [0.0, 0.0, 0])
        if n:
            campaign.value_per_lead = value_sum / n
            campaign.value_spread = spread_sum / value_sum
    days_to_win.sort()
    data = Dataset(last_day, campaigns, days_to_win[len(days_to_win) // 2] if days_to_win else 0.0)
    delivery_file = data_dir / "delivery_weekly.csv"
    if delivery_file.exists():
        by_campaign: dict[str, list] = {}
        for r in _read(delivery_file):
            by_campaign.setdefault(r["campaign_id"], []).append(r)
        for campaign_id, rows in by_campaign.items():
            campaign = campaigns[campaign_id]
            latest = sorted(rows, key=lambda r: r["week_start"])[-recent:]

            def mean(column: str, latest=latest) -> float | None:
                values = [float(r[column]) for r in latest if r.get(column)]
                return sum(values) / len(values) if values else None

            budget = mean("daily_budget_eur")
            campaign.delivery = dict(
                budget=budget,
                budget_use=campaign.current_spend / budget if budget else None,
                bid_strategy=latest[-1]["bid_strategy"],
                impression_share=mean("search_impression_share"),
                lost_budget=mean("search_lost_is_budget"),
                lost_rank=mean("search_lost_is_rank"),
                frequency=mean("frequency_7d"),
                reached=mean("audience_reached_share"),
            )
        data.has_delivery = True
    non_paid_file = data_dir / "non_paid_weekly.csv"
    if non_paid_file.exists():
        for r in _read(non_paid_file):
            data.non_paid[(r["market"], date.fromisoformat(r["week_start"]))] = (
                int(r["organic_brand_clicks"]),
                int(r["non_paid_leads"]),
            )
        index = demand.index(data, config)
        for campaign in campaigns.values():
            for week in campaign.weeks:
                week.demand = index.get(week.start, 1.0)
        data.has_demand = bool(index)
    return data
