"""Offline regression cases for v3. No private assets needed."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import director as d
import pace


def fixture(name):
    return json.loads((Path(__file__).resolve().parents[1]/"assets"/(name+".json")).read_text(encoding="utf-8"))


class Timing(unittest.TestCase):
    def setUp(self):
        self.data = fixture("observed")
        self.source = self.data["proofs"][0]

    def review(self):
        return pace.evaluate(self.data)

    def test_drift_and_intentional_lead(self):
        r = self.review()
        self.assertEqual([x["drift"] for x in r["sync"]], [8, 1, 0])
        self.assertEqual(len(r["notes"]), 1)
        self.assertEqual(r["first_readable"], 135)
        self.assertEqual(r["hold_complete"], 180)
        self.assertEqual(r["status"], "manual_review")

    def test_too_late_to_read(self):
        self.source["readable"]["方案"] = [[200, 265]]
        self.assertIn("前 8 秒", " ".join(self.review()["notes"]))

    def test_noncontiguous(self):
        self.source["readable"]["方案"] = [[140, 170], [180, 210]]
        self.assertIsNone(self.review()["first_readable"])
        self.source["readable"]["方案"][1][0] = 170
        self.assertEqual(self.review()["first_readable"], 140)

    def test_cropped(self):
        del self.source["readable"]["同批"]
        self.assertIsNone(self.review()["first_readable"])

    def test_unverified_wrong_or_conceptual(self):
        for key, bad in [("checked", False), ("claim", "other"), ("kind", "illustration"), ("source", "")]:
            with self.subTest(key=key):
                old = self.source[key]
                self.source[key] = bad
                self.assertIsNone(self.review()["first_readable"])
                self.source[key] = old

    def test_silent(self):
        self.data["silent"] = True
        with self.assertRaisesRegex(ValueError, "静音版"):
            self.review()
        self.data["hits"] = []
        self.assertFalse(self.review()["notes"])

    def test_other_frame_rate(self):
        self.data.update(fps=24, identity=72, value=120)
        r = self.review()
        self.assertEqual(r["hold_complete"], 171)
        self.assertIn("产品辨识", str(r["notes"]))
        self.assertIn("客户价值", str(r["notes"]))

    def test_bad_frames(self):
        for x in [-1, True, 780, "6"]:
            self.data["peak"] = x
            with self.assertRaises(ValueError):
                self.review()

    def test_hold_s_float_precision_and_peak_none(self):
        self.data["hold_s"] = 2.1
        self.data["hits"][0]["sound"] = 105
        r = self.review()
        self.assertEqual(r["hold_complete"], 135 + 63)
        self.data["peak"] = None
        notes = self.review()["notes"]
        self.assertIn("视觉高潮尚未标注", notes)
        self.assertNotIn("视觉高潮缺少配对落点，请标出声音事件或停拍", notes)

    def test_malformed_spans_rejected(self):
        self.source["readable"]["方案"] = [[140, "bad"]]
        with self.assertRaises(ValueError):
            self.review()


class Edits(unittest.TestCase):
    def setUp(self):
        self.doc = fixture("launch-auto")
        self.topic = self.doc["topics"][0]
        self.version = self.topic["versions"][0]

    def plan(self):
        return d.prepare(self.doc, self.topic, self.version)

    def test_rebuild_and_immutable(self):
        original = copy.deepcopy(self.doc)
        self.version["framing"][4] = [12, 12, 200, 200]
        p = self.plan()
        self.assertEqual(p["frames"], 26*d.FPS)
        self.assertEqual(p["rows"][3]["start"], 270)
        self.assertEqual(p["rows"][3]["crop"], self.version["framing"][4])
        self.assertEqual(p["rows"][-2]["source"], 5)
        self.assertEqual(p["brief"]["edit"]["before_frames"], 30*d.FPS)
        self.assertFalse(p["brief"]["review"]["notes"])
        self.assertEqual(p["brief"]["review"]["stage"], "plan")
        self.assertFalse(p["brief"]["pace"]["proofs"][0]["checked"])
        self.assertEqual(self.topic["shots"], original["topics"][0]["shots"])
        self.assertTrue(p["blockers"])

    def test_fixed_duration(self):
        self.version["seconds"] = 30
        p = self.plan()
        self.assertEqual(len(p["rows"]), 8)
        self.assertFalse(p["brief"]["edit"]["repeats"][0]["removed"])

    def test_protected_or_necessary(self):
        for key, val in [("role", "proof"), ("protect", True), ("copy", "模拟"), ("cue", "转折")]:
            with self.subTest(key=key):
                old = self.topic["shots"][3]
                self.topic["shots"][3] = dict(old, **{key: val})
                with self.assertRaisesRegex(ValueError, "中间情境"):
                    self.plan()
                self.topic["shots"][3] = old

    def test_opt_in_only(self):
        self.topic["shots"][3].pop("optional_repeat")
        self.assertEqual(self.plan()["frames"], 900)
        self.topic["shots"][3].update(optional_repeat=True, idea="新理由")
        self.assertEqual(self.plan()["frames"], 900)

    def test_mismatched_claim(self):
        self.doc["assets"]["result"]["supports"] = "different"
        self.assertIsNone(self.plan()["brief"]["review"]["first_readable"])

    def test_cut_and_text_union(self):
        data = fixture("launch")
        t = data["topics"][0]
        t["subtitles"] = True
        t["shots"][0]["caption"] = t["shots"][1]["caption"] = "钟"
        t["shots"][3]["copy"] = "完成"
        p = d.prepare(data, t, t["versions"][0])
        self.assertEqual(p["brief"]["edit"]["text_frames"], 13*d.FPS)
        self.assertIn("合计覆盖", str(p["warnings"]))
        self.assertEqual(p["checkpoints"]["5"]["shot"], 2)
        self.assertEqual(p["checkpoints"]["5"]["at_shot"], 3)

    def test_wrong_mix_length(self):
        p = self.plan()
        def probe(path):
            kind = "audio" if path.suffix == ".wav" else "video"
            return {"streams":[dict(codec_type=kind, duration=30)], "format":{}}
        with patch.object(d, "local", side_effect=lambda root, name, ext: Path(name)), patch.object(d, "probe", probe):
            with self.assertRaisesRegex(ValueError, "重新混音"):
                d.preflight(p, Path.cwd(), {})

    def test_batch_failure_isolated(self):
        bad = copy.deepcopy(self.version)
        bad["id"] = "bad"
        bad["pace"]["hits"][0]["sound"] = 900
        self.topic["versions"].insert(0, bad)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            log = d.run(self.doc, root, root/"out", "plan")
            self.assertEqual([r["status"] for r in log], ["error", "draft"])
            review = (root/"out"/"pack-meeting"/"review.md").read_text(encoding="utf-8")
            self.assertIn("30 秒 → 当前 26 秒", review)
            self.assertIn("满足停留 · 6 秒", review)
            self.assertIn("原镜 7", review)

    def test_pace_silent_conflict_and_orphan_readable(self):
        self.version["pace"]["silent"] = True
        with self.assertRaisesRegex(ValueError, "冲突"):
            self.plan()
        del self.version["pace"]["silent"]
        self.version["pace"]["readable"]["4"] = {"同批": [[120, 180]]}
        with self.assertRaisesRegex(ValueError, "readable"):
            self.plan()

    def test_non_bool_protect_rejected(self):
        self.topic["shots"][3]["protect"] = "false"
        with self.assertRaisesRegex(ValueError, "protect"):
            self.plan()


if __name__ == "__main__":
    unittest.main()
