"""The planner on Tallybrook's data, scored against the curves that generated it."""

from __future__ import annotations

import copy
import csv
import json
import math
import random
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from budget_planner import curves, evaluate, report, stress
from budget_planner.__main__ import main, run
from budget_planner.data import DATA_DIR, ROOT, VALUES, load_config
from budget_planner.plan import Item, decide

CONFIG = load_config()
QUICK = copy.deepcopy(CONFIG)
QUICK["stress"]["runs"] = 1
RESULTS = run(DATA_DIR, VALUES, CONFIG, versions=True)
PLAN = RESULTS["plan"]


class Curves(unittest.TestCase):
    def test_recovers_a_known_elasticity(self):
        groups = []
        for a in (0.05, 0.2, 0.6):
            groups.append([(s, round(7 * a * s**0.55 * 50)) for s in range(20, 200, 4)])
        self.assertAlmostEqual(curves.fit_elasticity(groups), 0.55, delta=0.02)

    def test_weeks_with_no_leads_are_used_not_dropped(self):
        rng = random.Random(1)
        weeks = [
            (float(s), int(rng.random() < 0.02 * s**0.5)) for _ in range(12) for s in range(10, 110)
        ]
        self.assertGreater(sum(y == 0 for _, y in weeks), len(weeks) / 2)
        self.assertAlmostEqual(curves.fit_elasticity([weeks]), 0.5, delta=0.25)

    def test_spend_that_never_moved_says_nothing(self):
        self.assertEqual(curves.fit_elasticity([[(50.0, 3)] * 30]), 1.0)

    def test_a_campaign_without_leads_does_not_break_the_fit(self):
        empty = [(float(s), 0) for s in range(10, 60)]
        self.assertEqual(curves.fit_elasticity([empty]), 1.0)
        self.assertGreater(curves.level(empty, 0.6), 0)


class ThePlan(unittest.TestCase):
    def test_total_spend_does_not_change(self):
        self.assertAlmostEqual(
            sum(i.planned for i in PLAN.items), sum(i.current for i in PLAN.items), places=6
        )

    def test_moves_stay_inside_one_step_and_the_observed_range(self):
        step = CONFIG["plan"]["step"]
        for i in PLAN.items:
            self.assertLessEqual(abs(i.planned / i.current - 1), step + 1e-9, i.key)
            if i.planned > i.current:
                self.assertLessEqual(i.planned, i.high + 1e-9, i.key)
            if i.planned < i.current:
                self.assertGreaterEqual(i.planned, i.low - 1e-9, i.key)

    def test_brand_and_tiny_campaigns_are_not_moved(self):
        fixed = [i for i in PLAN.items if i.fixed]
        self.assertEqual(
            sum(i.channel == "google_search_brand" for i in fixed),
            sum(i.channel == "google_search_brand" for i in PLAN.items),
        )
        self.assertTrue(any(i.channel != "google_search_brand" for i in fixed))
        for i in fixed:
            self.assertEqual(i.planned, i.current)
            self.assertEqual(i.decision, "fixed")

    def test_a_move_needs_evidence(self):
        need = CONFIG["plan"]["evidence"]
        for i in PLAN.items:
            if i.planned > i.current:
                self.assertGreaterEqual(i.probability_above, need, i.key)
            if i.planned < i.current:
                self.assertLessEqual(i.probability_above, 1 - need, i.key)
        self.assertTrue(any(i.decision == "no evidence" for i in PLAN.items))

    def test_demanding_more_evidence_moves_fewer_campaigns(self):
        strict = copy.deepcopy(CONFIG)
        strict["plan"]["evidence"] = 0.95
        again = run(DATA_DIR, VALUES, strict)["plan"]
        self.assertLess(
            sum(i.planned != i.current for i in again.items),
            sum(i.planned != i.current for i in PLAN.items),
        )

    def test_the_next_euro_is_worth_less_than_the_average_euro(self):
        for i in PLAN.items:
            if i.curve.b < 1:
                self.assertLess(i.next_euro_return, i.average_return, i.key)

    def test_same_seed_same_plan(self):
        again = run(DATA_DIR, VALUES, CONFIG)["plan"]
        self.assertEqual(
            [(i.key, i.decision, i.planned) for i in again.items],
            [(i.key, i.decision, i.planned) for i in PLAN.items],
        )

    def test_the_channel_ratio_is_pulled_towards_one(self):
        prior = CONFIG["value"]["ratio_prior"]
        for ratio in PLAN.ratio.values():
            used = 1.0
            for seen, predicted in ratio["steps"]:
                step = (seen + prior) / (predicted + prior)
                self.assertLessEqual(abs(step - 1), abs(seen / predicted - 1) + 1e-9)
                used *= step
            self.assertAlmostEqual(ratio["used"], used)

    def test_the_channel_ratio_points_the_right_way(self):
        truth = RESULTS["truth"]["ratio"]
        for name in ("google_search_brand", "meta", "google_pmax"):
            self.assertEqual(PLAN.ratio[name]["used"] > 1, truth[name] > 1, name)
        self.assertLess(PLAN.ratio["meta"]["used"], PLAN.ratio["linkedin"]["used"])


class AgainstTheTruth(unittest.TestCase):
    """Tallybrook's true curves are in ground_truth.json. The planner never reads them."""

    def test_elasticity_ranges_hold_the_truth(self):
        truth = RESULTS["truth"]["elasticity"]
        inside = sum(low <= truth[c] <= high for c, (_, low, high, _) in PLAN.elasticity.items())
        self.assertGreaterEqual(inside, len(truth) - 1)

    def test_brand_search_is_found_to_be_the_most_saturated(self):
        self.assertEqual(
            min(PLAN.elasticity, key=lambda c: PLAN.elasticity[c][0]), "google_search_brand"
        )

    def test_the_plan_really_gains(self):
        truth = RESULTS["truth"]
        for score in (truth["curves_only"], truth["full"]):
            self.assertGreater(score["realised"], 0)
            self.assertLessEqual(score["realised"], score["best"] + 1e-9)
            self.assertGreaterEqual(score["right"], 0.8 * score["moved"])

    def test_true_lead_values_follow_the_generator(self):
        truth = json.loads((DATA_DIR / "ground_truth.json").read_text("utf-8"))
        worth = evaluate.true_lead_values(truth, PLAN.items)
        by_key = {i.key: i for i in PLAN.items}
        self.assertGreater(worth(by_key["de_google_search_brand"]), worth(by_key["de_meta"]))
        campaigns = RESULTS["data"].campaigns
        value = sum(
            worth(i) * len(campaigns[i.key].weeks) * campaigns[i.key].leads_per_week
            for i in PLAN.items
        )
        # 171 won deals worth 1,272,000 € in the data; the parameters should say about the same.
        self.assertAlmostEqual(value / truth["realised"]["won_acv_eur"], 1, delta=0.2)

    def test_other_random_versions_of_the_data(self):
        versions = RESULTS["versions"]
        self.assertEqual(len(versions), CONFIG["check"]["versions"])
        for which in ("curves_only", "full"):
            right = sum(v[which]["right"] for v in versions)
            moved = sum(v[which]["moved"] for v in versions)
            self.assertGreaterEqual(right, 0.75 * moved, which)
            self.assertGreater(sum(v[which]["realised"] for v in versions), 0, which)
        inside = sum(v["curves_only"]["inside"] for v in versions)
        self.assertGreaterEqual(inside, len(versions) - 2)


class WhereItBreaks(unittest.TestCase):
    def test_true_curves_of_a_simulated_company_match_its_campaigns(self):
        items, truths = stress.simulate(PLAN, "other shape", random.Random(3))
        for source, item in zip(PLAN.items, items, strict=True):
            truth = truths[item.key]
            self.assertAlmostEqual(
                truth.leads(source.current), source.curve.leads_per_day(source.current)
            )
            self.assertAlmostEqual(truth.elasticity(source.current), source.curve.b)
            self.assertLess(truth.leads(1e9), truth.ceiling + 1e-9)

    def test_the_plan_still_gains_under_every_rule(self):
        for name, score in RESULTS["stress"].items():
            self.assertGreater(score["realised"], 0, name)
            self.assertLessEqual(score["realised"], score["best"] + 1e-9, name)

    def test_the_known_weakness_stays_visible(self):
        ideal, demand = RESULTS["stress"]["ideal"], RESULTS["stress"]["demand"]
        self.assertGreater(demand["elasticity_error"], 2 * ideal["elasticity_error"])
        self.assertGreater(demand["predicted"], 1.5 * demand["realised"])
        for score in RESULTS["stress"].values():
            self.assertGreater(score["predicted"], score["realised"])

    def test_a_channel_whose_spend_never_moved_can_still_be_simulated(self):
        flat = copy.deepcopy(PLAN)
        for item in flat.items:
            item.curve.b = 1.0
        for scenario in stress.SCENARIOS:
            _, truths = stress.simulate(flat, scenario, random.Random(1))
            for truth in truths.values():
                self.assertGreater(truth.leads(50.0), 0)
                self.assertLess(truth.b, 1)


class Outlook(unittest.TestCase):
    def test_a_larger_budget_pays_back_more_slowly(self):
        months = [r["months"] for r in RESULTS["payback"]]
        self.assertEqual(months, sorted(months))
        for r in RESULTS["payback"]:
            self.assertGreater(r["months"], r["average_months"])
            self.assertLessEqual(r["months_low"], r["months"])
            self.assertLessEqual(r["months"], r["months_high"])

    def test_the_watch_list_matches_the_plan(self):
        moved = sum(i.planned != i.current for i in PLAN.items)
        self.assertEqual(sum(w["campaigns"] for w in RESULTS["watch"]), moved)
        for w in RESULTS["watch"]:
            self.assertLess(w["low"], w["expected"])
            self.assertTrue(math.isfinite(w["weeks_to_see"]))
            self.assertGreater(w["weeks_to_be_sure"], w["weeks_to_see"])


class Scoring(unittest.TestCase):
    def test_the_best_plan_cannot_be_beaten_by_the_plan_it_bounds(self):
        truth = {i.key: (i.curve.a, i.curve.b) for i in PLAN.items}
        leads, next_euro = evaluate.power_truth(truth)
        best = evaluate.best_within_bounds(PLAN, leads, next_euro, CONFIG)
        self.assertGreaterEqual(best + 1e-6, evaluate.realised_gain(PLAN, leads))

    def test_nothing_moves_when_campaigns_are_alike(self):
        weeks = [(40.0 + (w % 13), 5) for w in range(52)]
        items = [Item(f"c{k}", "x", "DE", list(weeks), 46.0, 40.0, 52.0, 100.0) for k in range(4)]
        plan = decide(items, {}, CONFIG, random.Random(1), 50)
        self.assertEqual(plan.moved, 0)
        self.assertEqual(plan.gain, 0)


class Outputs(unittest.TestCase):
    def test_committed_report_matches_a_fresh_run(self):
        self.assertEqual(
            (ROOT / "reports" / "report.md").read_text("utf-8"), report.render(RESULTS)
        )

    def test_readme_quotes_the_committed_report(self):
        text = (ROOT / "reports" / "report.md").read_text("utf-8")
        readme = (ROOT / "README.md").read_text("utf-8")
        result = readme.split("## Result")[1].split("## Run it")[0]
        rows = [x for x in result.splitlines() if x.startswith("| ") and "---" not in x]
        self.assertGreaterEqual(len(rows), 8)
        for row in rows[1:]:
            for cell in re.findall(r"[+-]?\d[\d,.]* (?:€|%|months)", row):
                self.assertIn(cell, text, row)
        for figure in re.findall(r"[+-]\d\.\d\d %", result):
            self.assertIn(figure, text)
        flat = " ".join(result.split())
        self.assertIn(f"{PLAN.gain * 365:,.0f} € of contract value a year", flat)
        self.assertIn(f"one step moves {100 * PLAN.moved / PLAN.budget:.1f} % of the budget", flat)
        self.assertIn(f"{len(PLAN.items)} campaigns", " ".join(readme.split()))

    def test_runs_on_data_without_a_known_truth(self):
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder) / "data"
            shutil.copytree(DATA_DIR, data)
            (data / "ground_truth.json").unlink()
            out = Path(folder) / "out"
            self.assertEqual(main(["--data", str(data), "--out", str(out)]), 0)
            text = (out / "report.md").read_text("utf-8")
            self.assertIn("## 8. Where the method breaks", text)
            self.assertNotIn("True elasticity", text)
            self.assertEqual(len((out / "plan.csv").read_text("utf-8").splitlines()), 32)

    def _copy_with(self, folder: str, change) -> Path:
        data = Path(folder) / "data"
        shutil.copytree(DATA_DIR, data)
        path = data / "daily_performance.csv"
        with path.open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        rows = change(rows)
        with path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        return data

    def test_weeks_without_spend_do_not_break_it(self):
        def pause(rows):
            for r in rows:
                if r["campaign_id"] == "de_meta" and "2025-06-02" <= r["date"] <= "2025-06-22":
                    r["cost_eur"] = "0"
                if r["campaign_id"] == "nl_meta" and r["date"] >= "2026-03-01":
                    r["cost_eur"] = "0"
            return rows

        with tempfile.TemporaryDirectory() as folder:
            result = run(self._copy_with(folder, pause), VALUES, QUICK)
        by_key = {i.key: i for i in result["plan"].items}
        self.assertEqual(by_key["nl_meta"].fixed, "not spending now")
        self.assertEqual(by_key["nl_meta"].planned, 0)
        self.assertGreater(by_key["de_meta"].next_euro_return, 0)

    def test_a_short_history_is_refused(self):
        def recent(rows):
            return [r for r in rows if r["date"] >= "2026-04-01"]

        with tempfile.TemporaryDirectory() as folder:
            data = self._copy_with(folder, recent)
            with self.assertRaises(ValueError):
                run(data, VALUES, QUICK)
            self.assertEqual(main(["--data", str(data), "--out", folder]), 1)

    def test_data_that_breaks_the_contract_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder) / "data"
            shutil.copytree(DATA_DIR, data)
            (data / "campaigns.csv").unlink()
            self.assertEqual(main(["--data", str(data), "--out", folder]), 1)


if __name__ == "__main__":
    unittest.main()
