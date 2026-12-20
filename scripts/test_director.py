"""Offline tests. Never encode media or access the network."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import director as d


class DirectorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.out = self.root/"out"
        self.doc = json.loads((Path(__file__).resolve().parents[1]/"assets"/"example.json").read_text(encoding="utf-8"))
        self.topic = self.doc["topics"][0]
        self.mobile, self.web = self.topic["versions"]

    def go(self, action="plan"):
        return d.run(self.doc, self.root, self.out, action)

    def verified_fixture(self):
        self.doc["demo_only"] = False
        self.topic["verified"] = True
        for a in self.doc["assets"].values():
            a["cleared"] = True

    def test_plan(self):
        self.assertEqual([x["status"] for x in self.go()], ["draft","draft"])
        text = (self.out/"stock-mobile"/"captions.srt").read_text(encoding="utf-8")
        self.assertIn("00:00:15,000", text)
        self.assertIn(self.topic["hooks"][0]["line"], text)
        self.assertEqual(len(list(self.out.rglob("*.mp4"))), 0)
        with self.assertRaises(FileExistsError):
            self.go()

    def test_draft_blocked(self):
        with patch.object(d, "render") as renderer, patch.object(d,"probe") as probe:
            self.assertEqual([r["status"] for r in self.go("render")],["blocked"]*2)
            renderer.assert_not_called()
            probe.assert_not_called()

    def test_timing(self):
        p = d.prepare(self.doc, self.topic, self.web)
        self.assertEqual([c["shot"] for c in p["checkpoints"].values()], [1,1,2,3])
        self.topic["seconds"] = 14
        with self.assertRaises(ValueError):
            d.prepare(self.doc, self.topic, self.web)

    def test_partial_success(self):
        self.mobile["hook"] = 2
        log = self.go()
        self.assertEqual([x["status"] for x in log], ["error","draft"])
        self.assertIn("素材",log[0]["message"])

    def test_duplicate_topic(self):
        duplicate = copy.deepcopy(self.topic)
        duplicate["id"] = "other"
        self.doc["topics"].append(duplicate)
        self.assertIn("合并",self.go()[-1]["message"])

    def test_duplicate_version(self):
        self.web["id"] = self.mobile["id"]
        self.assertIn("唯一", self.go()[-1]["message"])

    def test_hooks(self):
        self.topic["hooks"].pop()
        self.assertEqual(self.go()[0]["status"],"error")

    def test_missing_source(self):
        self.verified_fixture()
        self.assertEqual(self.go("check")[0]["status"],"error")

    def test_mock_preflight(self):
        self.verified_fixture()
        (self.root/"media").mkdir()
        for a in self.doc["assets"].values():
            (self.root/a["file"]).touch()
        fake = {"streams":[{"codec_type":"video","width":1920,"height":1080,"duration":"10"}],"format":{}}
        with patch.object(d,"probe",return_value=fake):
            self.assertEqual([r["status"] for r in self.go("check")],["checked"]*2)
            p = d.prepare(self.doc,self.topic,self.mobile)
            d.preflight(p,self.root,{})
            cmd = d.command(p)
            self.assertIn("crop=608:1080:600:0",cmd[cmd.index("-filter_complex")+1])
            self.assertIn("-an",cmd)
            self.assertIn("0:00:15.00",d.subtitles(p))
            p["rows"][0]["crop"]=[1800,0,608,1080]
            with self.assertRaises(ValueError):
                d.preflight(p,self.root,{})

    def test_path_boundaries(self):
        self.mobile["id"] = "../outside"
        self.assertEqual(self.go()[0]["status"],"error")
        with self.assertRaises(ValueError):
            d.local(self.root, str(Path(__file__).resolve()),{".py"})

    def test_unverified_artwork(self):
        self.verified_fixture()
        self.doc["assets"]["stock"]["kind"]="illustration"
        self.assertEqual(self.go("check")[0]["status"],"blocked")

    def test_duration_na_and_tags_rotate(self):
        self.verified_fixture()
        (self.root/"media").mkdir()
        for a in self.doc["assets"].values():
            (self.root/a["file"]).touch()
        na_info = {"streams":[{"codec_type":"video","width":1920,"height":1080,"duration":"N/A"}],
                   "format":{"duration":"10"}}
        with patch.object(d, "probe", return_value=na_info):
            p = d.prepare(self.doc, self.topic, self.mobile)
            d.preflight(p, self.root, {})
        rotated = {"streams":[{"codec_type":"video","width":1920,"height":1080,"duration":"10",
                               "tags":{"rotate":"90"}}], "format":{}}
        with patch.object(d, "probe", return_value=rotated):
            p = d.prepare(self.doc, self.topic, self.mobile)
            with self.assertRaisesRegex(ValueError, "旋转"):
                d.preflight(p, self.root, {})
        zero_rot = {"streams":[{"codec_type":"video","width":1920,"height":1080,"duration":"10",
                                "tags":{"rotate":"0"}, "side_data_list":[{"rotation":0}]}], "format":{}}
        with patch.object(d, "probe", return_value=zero_rot):
            p = d.prepare(self.doc, self.topic, self.mobile)
            d.preflight(p, self.root, {})

    def test_only_version_filter(self):
        log = d.run(self.doc, self.root, self.out, "plan", only=["stock-web"])
        self.assertEqual([r["version"] for r in log], ["stock-web"])
        self.assertFalse((self.out/"stock-mobile").exists())
        self.assertTrue((self.out/"stock-web"/"review.md").exists())
        with self.assertRaisesRegex(ValueError, "未找到指定版本"):
            d.run(self.doc, self.root, self.root/"out2", "plan", only=["missing-id"])

    def test_pad_color_and_subtitle_font(self):
        self.mobile["pad_color"] = "#0A1B2C"
        self.mobile["subtitle_font"] = "PingFang SC"
        p = d.prepare(self.doc, self.topic, self.mobile)
        for row in p["rows"]:
            row["path"] = Path(row["file"])
        self.assertIn("color=0x0a1b2c", d.command(p)[d.command(p).index("-filter_complex")+1])
        self.assertIn("PingFang SC", d.subtitles(p))
        self.mobile["pad_color"] = "red"
        with self.assertRaisesRegex(ValueError, "pad_color"):
            d.prepare(self.doc, self.topic, self.mobile)

    def test_mode_placement_rejected(self):
        self.mobile["mode"] = "demo"
        with self.assertRaisesRegex(ValueError, "mode"):
            d.prepare(self.doc, self.topic, self.mobile)
        del self.mobile["mode"]
        self.doc["mode"] = "demo"
        with self.assertRaisesRegex(ValueError, "mode"):
            d.prepare(self.doc, self.topic, self.mobile)


class LaunchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.out = self.root / "plan"
        self.assets = Path(__file__).resolve().parents[1] / "assets"
        self.doc = json.loads((self.assets / "launch.json").read_text(encoding="utf-8"))
        self.topic = self.doc["topics"][0]
        self.meeting, self.mobile = self.topic["versions"]

    def prepare(self):
        return d.prepare(self.doc, self.topic, self.meeting)

    def plan(self):
        return d.run(self.doc, self.root, self.out, "plan")

    def test_no_voice_does_not_mean_silence(self):
        self.assertEqual([r["status"] for r in self.plan()], ["draft", "draft"])
        meeting = self.out / "launch-meeting"
        self.assertFalse((meeting / "captions.srt").exists())
        spec = json.loads((meeting / "direction.json").read_text(encoding="utf-8"))
        self.assertEqual(spec["mode"], "launch")
        self.assertEqual(spec["brief"]["opening_copy"], "")
        self.assertFalse(spec["brief"]["voiceover"])
        self.assertTrue(spec["brief"]["music"] and spec["brief"]["sound_design"])
        self.assertTrue(spec["rows"][0]["cue"])
        self.assertEqual(spec["rows"][-1]["end"], 16 * spec["fps"])
        review = (meeting / "review.md").read_text(encoding="utf-8")
        self.assertIn("商业审片", review)
        self.assertIn(self.topic["desired_recall"], review)
        self.assertIn(self.topic["must_not_imply"][0], review)
        silent = json.loads((self.out / "launch-mobile" / "direction.json").read_text(encoding="utf-8"))
        self.assertFalse(silent["brief"]["music"] or silent["brief"]["sound_design"])
        self.assertFalse(any(r["cue"] for r in silent["rows"]))

    def test_opening_copy_stays_out_of_subtitles(self):
        self.topic["hooks"][0].pop("line")
        self.meeting["opening_copy"] = "生效前"
        p = self.prepare()
        self.assertEqual(p["rows"][0]["copy"], "生效前")
        self.assertFalse(any(r["caption"] for r in p["rows"]))
        for row in p["rows"]:
            row["path"] = Path(row["file"])
        p["mix"] = Path(p["audio"])
        cmd = d.command(p)
        self.assertIn("aac", cmd)
        self.assertNotIn("ass=captions.ass", cmd[cmd.index("-filter_complex")+1])

    def test_opt_in_voice_and_subtitles(self):
        self.topic["shots"][0].update(voice="配音", caption="字幕")
        with self.assertRaisesRegex(ValueError, "关闭旁白"):
            self.prepare()
        self.meeting["voiceover"] = True
        with self.assertRaisesRegex(ValueError, "关闭字幕"):
            self.prepare()
        self.meeting["subtitles"] = True
        p = self.prepare()
        self.assertIn("字幕", d.subtitles(p))
        self.assertTrue(p["brief"]["voiceover"])

    def test_conflicting_silent_soundtrack_isolated(self):
        self.mobile["music"] = True
        results = self.plan()
        self.assertEqual([r["status"] for r in results], ["draft", "error"])
        self.assertIn("冲突", results[1]["message"])

    def test_distinct_visual_hooks(self):
        self.topic["hooks"][1] = dict(self.topic["hooks"][0], line="换文案")
        with self.assertRaisesRegex(ValueError, "开头重复"):
            self.prepare()

    def test_single_direction_and_spotlight(self):
        self.topic["hooks"] = self.topic["hooks"][:1]
        self.topic["mode"] = "spotlight"
        self.assertTrue(any("视觉开头" in w for w in self.prepare()["warnings"]))

    def test_default_and_invalid_mode(self):
        del self.topic["mode"]
        self.assertEqual(self.prepare()["mode"], "launch")
        self.topic["mode"] = "lauch"
        with self.assertRaisesRegex(ValueError, "未知 mode"):
            self.prepare()

    def test_legacy_and_explicit_tutorial(self):
        old = json.loads((self.assets / "example.json").read_text(encoding="utf-8"))
        t = old["topics"][0]
        v = t["versions"][0]
        self.assertEqual(d.prepare(old, t, v)["mode"], "demo")
        t.update(mode="tutorial", marketing=False, hooks=t["hooks"][:1])
        self.assertEqual(d.prepare(old, t, v)["rows"][0]["caption"], t["hooks"][0]["line"])
        t["mode"] = "solution"
        self.assertEqual(d.prepare(old, t, v)["mode"], "solution")

    def test_proof_requires_evidence(self):
        self.topic["shots"][1]["asset"] = "dial"
        self.assertTrue(any("不可证明" in w for w in self.prepare()["blockers"]))
        for shot in self.topic["shots"]:
            if shot["role"] == "proof":
                shot["role"] = "scene"
        with self.assertRaisesRegex(ValueError, "产品依据"):
            self.prepare()

    def test_launch_opening_matches_source(self):
        self.meeting["hook"] = 2
        with self.assertRaisesRegex(ValueError, "首镜素材"):
            self.prepare()

    def test_timing_and_copy_density_review(self):
        self.topic["seconds"] = 20
        for shot in self.topic["shots"]:
            shot.update(duration=4, copy="短句")
        self.topic["shots"][1]["role"] = "scene"
        issues = " ".join(self.prepare()["warnings"])
        for note in ["前 8 秒", "短句超过半片", "等长"]:
            self.assertIn(note, issues)

    def test_batch_concept_warning_not_for_variants(self):
        other = copy.deepcopy(self.topic)
        other.update(id="second", audience="门店经理")
        for version in other["versions"]:
            version["id"] += "-other"
        self.doc["topics"].append(other)
        results = self.plan()
        for n, row in enumerate(results):
            self.assertEqual(any("批次创意" in w for w in row["warnings"]), n >= 2)

    def test_no_render_without_verified_sources(self):
        with patch.object(d, "render") as render, patch.object(d, "probe") as probe:
            items = d.run(self.doc, self.root, self.out, "render")
            self.assertEqual([i["status"] for i in items], ["blocked", "blocked"])
            render.assert_not_called()
            probe.assert_not_called()


if __name__ == "__main__":
    unittest.main()
