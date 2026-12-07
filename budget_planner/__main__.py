"""Run the planner.

python -m budget_planner
python -m budget_planner --data path/to/your/csv/files --values path/to/values.csv
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import random
import sys
import tempfile
from pathlib import Path

from . import contract, demand, evaluate, outlook, report, stress
from .data import DATA_DIR, ROOT, VALUES, load, load_config
from .plan import decide, hurdle, items_from


def _score(plan, leads, next_euro, worth, config: dict) -> dict:
    right, moved = evaluate.moves_in_the_right_direction(plan, next_euro, worth)
    value = evaluate.true_value(plan, leads, worth)
    realised = evaluate.realised_gain(plan, leads, worth) / value
    return dict(
        right=right,
        moved=moved,
        realised=realised,
        inside=plan.gain_low / plan.value_now <= realised <= plan.gain_high / plan.value_now,
        best=evaluate.best_within_bounds(plan, leads, next_euro, config, worth) / value,
        naive=evaluate.naive_gain(plan, leads, config, True, worth) / value,
        naive_with_brand=evaluate.naive_gain(plan, leads, config, False, worth) / value,
    )


def _against_truth(plan, truth: dict, config: dict) -> dict:
    """Score a plan twice: on its curves alone, and on curves and lead values."""
    curves = {k: (v["a"], v["b"]) for k, v in truth["response_curves"]["campaigns"].items()}
    # Where leads stop growing: at the campaign's ceiling, or at what it spends
    # now when demand sets its spend.
    ceilings = {}
    for item in plan.items:
        true_curve = truth["response_curves"]["campaigns"][item.key]
        if true_curve.get("spend_set_by_demand"):
            ceilings[item.key] = item.current
        elif true_curve.get("spend_ceiling_eur"):
            ceilings[item.key] = true_curve["spend_ceiling_eur"]
    leads, next_euro = evaluate.power_truth(curves, ceilings)

    def fitted(item, spend):
        return item.curve.leads_per_day(spend)

    shortcut_expects = (
        evaluate.naive_gain(plan, fitted, config, False, evaluate.planner_value) / plan.value_now
    )
    worth = evaluate.true_lead_values(truth, plan.items)
    attributed = evaluate.true_lead_values(truth, plan.items, incremental=False)
    by_channel, ratio, follows_demand = {}, {}, {}
    for item in plan.items:
        by_channel.setdefault(item.channel, set()).add(curves[item.key][1])
        true_curve = truth["response_curves"]["campaigns"][item.key]
        follows_demand[item.channel] = true_curve.get("demand_exponent")
        cell = ratio.setdefault(item.channel, [0.0, 0.0])
        volume = item.curve.leads_per_day(item.current)
        cell[0] += attributed(item) * volume
        cell[1] += item.value * volume
    # The split that was copied to every market: is each planted campaign moved the right way?
    planted = truth.get("planted_for_budget", {})
    movable = [i for i in plan.items if not i.fixed]
    reference = plan.hurdle or sum(
        worth(i) * next_euro(i, i.current) * i.current for i in movable
    ) / sum(i.current for i in movable)
    held = set(config["plan"]["fixed_channels"])
    scalable = [i for i in plan.items if i.channel not in held]
    split = []
    for row in planted.get("cost_per_lead_by_channel_and_market", []):
        for i in plan.items:
            if (i.channel, i.market) == (row["channel"], row["market"]):
                split.append(
                    dict(
                        key=i.key,
                        relative_cost=row["relative_cost_per_lead"],
                        decision=i.decision,
                        truly_above=worth(i) * next_euro(i, i.current) > reference,
                    )
                )
    room = planted.get("room_to_grow", {})
    by_key = {i.key: i for i in plan.items}
    return dict(
        ceilings=ceilings,
        no_room=[
            dict(kind=kind, item=by_key[room[kind]["campaign_id"]])
            for kind in ("rank_limited", "audience_exhausted")
            if kind in room and room[kind]["campaign_id"] in by_key
        ],
        shortcut_expects=shortcut_expects,
        split=split,
        demand_exponent=follows_demand,
        brand=planted.get("brand_search"),
        spend_follows_demand=planted.get("seasonal_demand", {}).get("spend_follows_demand"),
        holdout=planted.get("brand_holdout"),
        elasticity={c: sorted(b)[0] for c, b in by_channel.items()},
        ratio={c: true / profile for c, (true, profile) in ratio.items()},
        predicted=plan.gain / plan.value_now,
        curves_only=_score(plan, leads, next_euro, evaluate.planner_value, config),
        full=_score(plan, leads, next_euro, worth, config),
        channel_next_euro={
            name: sum(worth(i) * next_euro(i, i.current) * i.current for i in members)
            / sum(i.current for i in members)
            for name in {i.channel for i in scalable}
            for members in [[i for i in scalable if i.channel == name and i.current > 0]]
            if members
        },
        # Over the same campaigns as the payback section: everything but brand search.
        true_next_euro=sum(worth(i) * next_euro(i, i.current) * i.current for i in scalable)
        / sum(i.current for i in scalable),
    )


def _other_versions(data_dir: Path, values_path: Path, config: dict) -> list[dict] | None:
    """The same company generated again with other random numbers, planned and scored."""
    generator = data_dir / "generate.py"
    count = config["check"]["versions"]
    if not count or not generator.exists():
        return None
    spec = importlib.util.spec_from_file_location("generate", generator)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    out = []
    for seed in range(1, count + 1):
        with tempfile.TemporaryDirectory() as folder:
            truth = module.generate(Path(folder), seed)
            data = load(Path(folder), values_path, config)
        items, seen = items_from(data, config)
        rng = random.Random(config["curves"]["random_seed"])
        plan = decide(
            items,
            seen,
            config,
            rng,
            config["check"]["version_draws"],
            hurdle(config, data.median_days_to_win),
        )
        out.append(_against_truth(plan, truth, config))
    return out


def run(data_dir: Path, values_path: Path, config: dict, versions: bool = False) -> dict:
    data = load(data_dir, values_path, config)
    weeks = max(len(c.weeks) for c in data.campaigns.values())
    if weeks < config["data"]["min_weeks"]:
        raise ValueError(
            f"{weeks} whole weeks of history; the planner needs {config['data']['min_weeks']}. "
            "With fewer, the ranges it reports would be falsely narrow."
        )
    seed, draws = config["curves"]["random_seed"], config["curves"]["bootstrap_draws"]
    items, wins = items_from(data, config)
    bar = hurdle(config, data.median_days_to_win)
    plan = decide(items, wins, config, random.Random(seed), draws, bar)
    platform_items, _ = items_from(data, config, leads="platform")
    by_platform = decide(platform_items, wins, config, random.Random(seed), draws, bar)
    truth_file = data_dir / "ground_truth.json"
    truth = None
    if truth_file.exists():
        raw = json.loads(truth_file.read_text("utf-8"))
        truth = _against_truth(plan, raw, config)
        if data.has_delivery:
            # The same plan made without the platforms' figures, to see what they are worth.
            blind_items, _ = items_from(data, config)
            for item in blind_items:
                item.brake, item.room = "", None
            blind = decide(blind_items, wins, config, random.Random(seed), draws, bar)
            truth["blind"] = _against_truth(blind, raw, config)["full"]
    holdouts = demand.holdouts(data, config)
    return dict(
        config=config,
        data=data,
        plan=plan,
        by_platform=by_platform,
        holdouts=holdouts,
        tests=outlook.tests(plan, holdouts, config),
        payback=outlook.payback(plan, data.median_days_to_win, config),
        watch=outlook.watch(plan, config),
        payback_by_channel=outlook.by_channel(plan, data.median_days_to_win, config),
        truth=truth,
        versions=_other_versions(data_dir, values_path, config) if versions and truth else None,
        stress=stress.run(plan, config),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="budget_planner", description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, default=DATA_DIR, help="folder with the CSV files")
    parser.add_argument(
        "--values", type=Path, default=VALUES, help="values.csv written by crm-to-bidding"
    )
    parser.add_argument("--out", type=Path, default=ROOT / "reports", help="where to write")
    args = parser.parse_args(argv)
    problems = contract.validate(args.data)
    if problems:
        print("The data does not follow docs/data_contract.md:", file=sys.stderr)
        for problem in problems[:20]:
            print(f"  {problem}", file=sys.stderr)
        return 1
    try:
        result = run(args.data, args.values, load_config(), versions=True)
    except ValueError as problem:
        print(problem, file=sys.stderr)
        return 1
    args.out.mkdir(parents=True, exist_ok=True)
    report.write(result, args.out)
    plan = result["plan"]
    moves = sum(i.planned != i.current for i in plan.items)
    print(f"{moves} of {len(plan.items)} campaigns move. Report in {args.out / 'report.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
