"""Offline unit tests for scripts/voiceover.py (no network access)."""
import json
import tempfile
import unittest
from pathlib import Path

import voiceover as vo


class VoiceoverTests(unittest.TestCase):
    def test_resolve_voice_presets(self):
        self.assertIn("XiaoxiaoNeural", vo.resolve_voice("xiaoxiao"))
        self.assertIn("YunjianNeural", vo.resolve_voice("YUNJIAN"))
        self.assertEqual(vo.resolve_voice("custom-voice"), "custom-voice")
        with self.assertRaises(ValueError):
            vo.resolve_voice("   ")

    def test_load_lines_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "lines.json"
            p.write_text(json.dumps([
                {"id": "s1", "text": "先算，再装。"},
                {"id": "s2", "text": "报价前置。", "rate": -4, "pitch": 0},
            ], ensure_ascii=False), encoding="utf-8")
            items = vo.load_lines(p)
            self.assertEqual(len(items), 2)
            self.assertEqual(items[0]["rate"], -2)
            self.assertEqual(items[1]["rate"], -4)

            p.write_text(json.dumps([
                {"id": "s1", "text": "第一句"},
                {"id": "S1", "text": "重复 ID"},
            ], ensure_ascii=False), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "重复"):
                vo.load_lines(p)

            p.write_text(json.dumps([{"id": "s1", "text": "  "}]), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "text"):
                vo.load_lines(p)

    def test_parse_sse_audio(self):
        sse = 'event: complete\ndata: [{"path": "/tmp/a.mp3", "url": "https://example.com/a.mp3"}]\n'
        self.assertEqual(vo.parse_sse_audio(sse, "https://space.example"), "https://example.com/a.mp3")
        sse_rel = 'event: complete\ndata: [{"path": "/tmp/b.mp3"}]\n'
        self.assertEqual(vo.parse_sse_audio(sse_rel, "https://space.example/"), "https://space.example/gradio_api/file=/tmp/b.mp3")
        with self.assertRaises(ValueError):
            vo.parse_sse_audio("event: error\ndata: null\n", "https://space.example")


if __name__ == "__main__":
    unittest.main()
