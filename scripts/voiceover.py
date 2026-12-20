#!/usr/bin/env python3
"""Generate natural Chinese/bilingual neural voiceover clips via public Gradio Edge-TTS.

Uses Python standard library only. Outputs per-scene MP3 files and a timing manifest
so shots can be paced to real spoken durations before final mix or HTML5 preview export.
"""
import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_SPACE = "https://innoai-edge-tts-text-to-speech.hf.space"
VOICES = {
    "xiaoxiao": "zh-CN-XiaoxiaoNeural - zh-CN (Female)",
    "xiaoyi": "zh-CN-XiaoyiNeural - zh-CN (Female)",
    "yunjian": "zh-CN-YunjianNeural - zh-CN (Male)",
    "yunxi": "zh-CN-YunxiNeural - zh-CN (Male)",
    "yunyang": "zh-CN-YunyangNeural - zh-CN (Male)",
}


def resolve_voice(name):
    if not isinstance(name, str) or not name.strip():
        raise ValueError("voice 须为非空音色名或预设代号")
    key = name.strip()
    return VOICES.get(key.casefold(), key)


def load_lines(path):
    """Load voiceover items from JSON array of {id, text, rate?, pitch?}."""
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(data, list) or not data:
        raise ValueError("口播脚本须为非空 JSON 数组")
    items = []
    seen = set()
    for i, item in enumerate(data, 1):
        if not isinstance(item, dict):
            raise ValueError(f"第 {i} 项须为对象")
        cid = item.get("id", f"s{i}")
        text = item.get("text")
        if not isinstance(cid, str) or not cid.strip():
            raise ValueError(f"第 {i} 项缺少有效 id")
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"第 {i} 项缺少非空口播文本 text")
        cid = cid.strip()
        if cid.casefold() in seen:
            raise ValueError(f"口播分段 id 重复：{cid}")
        seen.add(cid.casefold())
        rate = item.get("rate", -2)
        pitch = item.get("pitch", 0)
        if type(rate) not in (int, float) or type(pitch) not in (int, float):
            raise ValueError(f"第 {i} 项 rate 与 pitch 须为数字")
        items.append({"id": cid, "text": text.strip(), "rate": rate, "pitch": pitch})
    return items


def parse_sse_audio(sse_text, base_url):
    result = None
    for line in sse_text.splitlines():
        if line.startswith("data: "):
            payload = line[6:].strip()
            if not payload or payload == "null":
                continue
            try:
                parsed = json.loads(payload)
            except json.JSONDecodeError:
                continue
            if isinstance(parsed, list) and parsed and isinstance(parsed[0], dict):
                result = parsed[0]
    if not result:
        raise ValueError("语音服务未返回有效音频结果")
    url = result.get("url")
    if url:
        return url
    file_path = result.get("path")
    if file_path:
        return f"{base_url.rstrip('/')}/gradio_api/file={file_path}"
    raise ValueError("语音服务返回中缺少音频下载路径")


def synthesize_one(text, voice, rate, pitch, out_file, base_url=DEFAULT_SPACE, timeout=90):
    base = base_url.rstrip("/")
    payload = json.dumps({"data": [text, voice, rate, pitch]}).encode("utf-8")
    req = urllib.request.Request(
        f"{base}/gradio_api/call/tts_interface",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        event_id = json.loads(resp.read().decode("utf-8")).get("event_id")
    if not event_id:
        raise ValueError("语音服务未返回 event_id")
    with urllib.request.urlopen(f"{base}/gradio_api/call/tts_interface/{event_id}", timeout=timeout) as sse:
        audio_url = parse_sse_audio(sse.read().decode("utf-8", errors="replace"), base)
    with urllib.request.urlopen(audio_url, timeout=timeout) as audio_resp:
        data = audio_resp.read()
    if not data:
        raise ValueError(f"下载的音频为空：{out_file.name}")
    out_file.write_bytes(data)
    return len(data)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("script", type=Path, help="JSON array of {id, text, rate?, pitch?}")
    ap.add_argument("--out", type=Path, required=True, help="output directory for MP3 files")
    ap.add_argument("--voice", default="xiaoxiao",
                    help="preset (xiaoxiao/xiaoyi/yunjian/yunxi/yunyang) or full voice label")
    ap.add_argument("--space", default=DEFAULT_SPACE, help="Gradio Edge-TTS Space base URL")
    args = ap.parse_args()
    try:
        voice = resolve_voice(args.voice)
        items = load_lines(args.script)
        args.out.mkdir(parents=True, exist_ok=True)
        manifest = []
        for item in items:
            dest = args.out / f'{item["id"]}.mp3'
            size = synthesize_one(item["text"], voice, item["rate"], item["pitch"], dest, base_url=args.space)
            manifest.append({"id": item["id"], "file": dest.name, "bytes": size, "voice": voice})
            print(f'OK {dest.name} ({size} bytes)')
        (args.out / "voiceover-manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    except (OSError, ValueError, urllib.error.URLError) as exc:
        ap.error(str(exc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
