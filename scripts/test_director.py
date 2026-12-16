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


if __name__ == "__main__":
    unittest.main()
