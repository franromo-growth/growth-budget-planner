"""Run the planner.

python -m budget_planner
python -m budget_planner --data path/to/your/csv/files --values path/to/values.csv
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

from . import contract, evaluate, outlook, report, stress
from .data import DATA_DIR, ROOT, VALUES, load, load_config
from .plan import decide, items_from


def _against_truth(plan, truth: dict, config: dict) -> dict:
    curves = {k: (v["a"], v["b"]) for k, v in truth["response_curves"]["campaigns"].items()}
    leads, next_euro = evaluate.power_truth(curves)
    by_channel = {}
    for item in plan.items:
        by_channel.setdefault(item.channel, set()).add(curves[item.key][1])
    right, moved = evaluate.moves_in_the_right_direction(plan, next_euro)
    value = evaluate.true_value(plan, leads)
    return dict(
        elasticity={c: sorted(b)[0] for c, b in by_channel.items()},
        right=right,
        moved=moved,
        predicted=plan.gain / plan.value_now,
        realised=evaluate.realised_gain(plan, leads) / value,
        best=evaluate.best_within_bounds(plan, leads, next_euro, config) / value,
        naive=evaluate.naive_gain(plan, leads, config) / value,
        naive_with_brand=evaluate.naive_gain(plan, leads, config, hold_fixed=False) / value,
        true_next_euro=sum(i.value_used * next_euro(i, i.current) * i.current for i in plan.items)
        / plan.budget,
    )


def run(data_dir: Path, values_path: Path, config: dict) -> dict:
    data = load(data_dir, values_path, config)
    seed, draws = config["curves"]["random_seed"], config["curves"]["bootstrap_draws"]
    items, wins = items_from(data, config)
    plan = decide(items, wins, config, random.Random(seed), draws)
    platform_items, _ = items_from(data, config, leads="platform")
    by_platform = decide(platform_items, wins, config, random.Random(seed), draws)
    truth_file = data_dir / "ground_truth.json"
    truth = None
    if truth_file.exists():
        truth = _against_truth(plan, json.loads(truth_file.read_text("utf-8")), config)
    return dict(
        config=config,
        data=data,
        plan=plan,
        by_platform=by_platform,
        payback=outlook.payback(plan, data.median_days_to_win, config),
        watch=outlook.watch(plan, config),
        truth=truth,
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
    result = run(args.data, args.values, load_config())
    args.out.mkdir(parents=True, exist_ok=True)
    report.write(result, args.out)
    plan = result["plan"]
    moves = sum(i.planned != i.current for i in plan.items)
    print(f"{moves} of {len(plan.items)} campaigns move. Report in {args.out / 'report.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
