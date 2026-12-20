"""Cross-category regression tests. Only fictional, offline fixtures."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import director
import pace


class Reviews(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parents[1]/"assets"/"launch-value.json"
        self.doc = json.loads(path.read_text(encoding="utf-8"))
        self.doc["demo_only"] = False
        self.topics = self.doc["topics"]
        for asset in self.doc["assets"].values():
            asset["cleared"] = True
        for t in self.topics:
            t["verified"] = True
            t["value"]["checked"] = True
        self.pair = self.topics[2]["value"]["comparison"]
        self.pair["comparable"] = True
        self.timing = self.topics[0]["versions"][0]["pace"]
        self.task = self.timing["reading"][0]

    def plan(self, i=0):
        t = self.topics[i]
        return director.prepare(self.doc, t, t["versions"][0])

    def test_different_forms_and_no_mutation(self):
        original = copy.deepcopy(self.doc)
        for i in range(3):
            plan = self.plan(i)
            self.assertEqual(plan["blockers"], [])
            self.assertFalse(plan["brief"]["review"]["notes"])
            self.assertEqual(bool(plan["brief"]["value"]["metrics"]), i == 2)
        self.assertEqual(original, self.doc)

    def test_single_uninterrupted_action(self):
        self.assertEqual(self.plan(1)["rows"][0]["role"], "proof")
        self.doc["assets"]["lamp"]["file"] = "still.png"
        self.assertIn("连续实拍", str(self.plan(1)["blockers"]))

    def test_incompatible_source(self):
        for kind in ("illustration", "screen", "photo"):
            self.doc["assets"]["edit"]["kind"] = kind
            self.assertIn("连续实拍", str(self.plan()["blockers"]))

    def test_no_reveal_or_missing_evidence(self):
        self.topics[0]["value"]["evidence"] = [1, 10]
        self.assertEqual(len(self.plan()["blockers"]), 2)

    def test_version_override(self):
        t = self.topics[0]
        t["versions"][0]["value"] = dict(t["value"], claim="other")
        self.assertEqual(len(self.plan()["blockers"]), 2)
        self.assertEqual(t["value"]["claim"], "live-type")

    def test_unverified_scope(self):
        self.pair["comparable"] = False
        self.assertIn("条件待核实", str(self.plan(2)["blockers"]))

    def test_arithmetic_and_percentage_points(self):
        rows = self.plan(2)["brief"]["value"]["metrics"]
        self.assertEqual(rows["待确认"]["relative_pct"], "-15.0")
        self.assertIsNone(rows["退回率"]["relative_pct"])
        self.assertEqual(rows["退回率"]["delta_unit"], "个百分点")

    def test_unrelated_metric(self):
        self.pair["statements"][0]["metric"] = "工时"
        self.assertIn("未登记", str(self.plan(2)["blockers"]))

    def test_wrong_unit_or_direction(self):
        self.pair["statements"][0]["value"] = 3
        self.pair["statements"][1]["unit"] = "%"
        self.assertEqual(len(self.plan(2)["blockers"]), 2)

    def test_zero_denominator(self):
        self.pair["metrics"]["待确认"]["a"] = 0
        self.pair["statements"][0].update(form="relative_pct", unit="%", value=100)
        self.assertTrue(self.plan(2)["blockers"])

    def test_decimal_rounding(self):
        self.pair["metrics"]["待确认"].update(a=80, b=79)
        self.pair["statements"][0].update(form="relative_pct", unit="%", value=-1.3)
        self.assertEqual(self.plan(2)["blockers"], [])

    def test_bad_numbers(self):
        for num in (True, float("nan"), float("inf"), "12"):
            self.pair["metrics"]["待确认"]["b"] = num
            with self.assertRaises(ValueError):
                self.plan(2)

    def test_batch_isolation_and_markdown(self):
        self.topics[0]["value"]["evidence"] = []
        self.pair["comparable"] = False
        with tempfile.TemporaryDirectory() as temp, patch.object(director, "preflight") as probe:
            root = Path(temp)
            log = director.run(self.doc, root, root/"batch", "check")
            self.assertEqual([r["status"] for r in log], ["error", "checked", "blocked"])
            probe.assert_called_once()
            text = (root/"batch/review-room/review.md").read_text(encoding="utf-8")
            for part in ("可能质疑", "观看任务", "2 个百分点", "系统试算", "-15.0%"):
                self.assertIn(part, text)

    def test_uninterrupted_window(self):
        self.task.update(windows=[[60, 100], [100, 140], [144, 204]])
        report = self.plan()["brief"]["review"]
        self.assertEqual(report["reading"][0]["available_frames"], 80)
        self.assertEqual(report["reading"][0]["missing_frames"], 19)
        self.assertIn("19 帧", str(report["notes"]))

    def test_outside_cut(self):
        for key, val in [("shot", 4), ("windows", [[58, 62]]), ("shifts", True),
                         ("seconds", 0), ("kind", "unsupported")]:
            old = self.task.get(key)
            self.task[key] = val
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.plan()
            if old is None:
                del self.task[key]
            else:
                self.task[key] = old

    def test_observed_variable_fps(self):
        data = dict(self.timing, fps=24, frames=210, silent=False)
        del self.task["shot"]
        self.assertEqual(pace.evaluate(data)["reading"][0]["min_frames"], 80)

    def test_empty_window_not_silently_passed(self):
        self.task["windows"] = []
        self.assertEqual(self.plan()["brief"]["review"]["reading"][0]["missing_frames"], 99)

    def test_null_value_and_null_comparison(self):
        self.topics[2]["value"]["comparison"] = None
        plan = self.plan(2)
        self.assertEqual(plan["brief"]["value"]["metrics"], {})
        self.assertEqual(plan["blockers"], [])
        self.topics[0]["versions"][0]["value"] = None
        self.assertNotIn("value", self.plan(0)["brief"])

    def test_non_bool_continuous_rejected(self):
        self.topics[0]["value"]["continuous"] = "yes"
        with self.assertRaisesRegex(ValueError, "continuous"):
            self.plan(0)


if __name__ == "__main__":
    unittest.main()
