#!/usr/bin/env python3
"""Product video director. Local shot lists, subtitles, preflight and optional FFmpeg rough cuts."""
import argparse
import csv
import json
import math
import re
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

FPS = 30
SIZES = {"9:16": (1080, 1920), "16:9": (1920, 1080), "3:4": (1080, 1440), "1:1": (1080, 1080)}
STILLS = {".jpg", ".jpeg", ".png", ".webp"}
VIDEOS = {".mp4", ".mov", ".webm", ".mkv", ".m4v"}
AUDIO = {".wav", ".aac", ".m4a", ".mp3", ".flac", ".ogg"}
ROLES = {"scene", "before", "action", "result", "cta", "explain"}


def require(value, message):
    if not value:
        raise ValueError(message)


def field(obj, k):
    value = obj.get(k)
    require(isinstance(value, str) and value.strip(), f"需要非空文本 {k}")
    return value.strip()


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def ident(obj):
    key = field(obj, "id")
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", key), "ID 仅限 1–64 位字母数字、下划线或短横线，首位字母数字")
    return key


def normalize(s):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", s).casefold())


def signature(t):
    return tuple(normalize(field(t, x)) for x in ("audience", "decision", "evidence"))


def stamp(frame, ass=False):
    sec, fraction = divmod(round(frame * (100 if ass else 1000) / FPS), 100 if ass else 1000)
    mins, sec = divmod(sec, 60)
    hour, mins = divmod(mins, 60)
    if ass:
        return f"{hour}:{mins:02}:{sec:02}.{fraction:02}"
    return f"{hour:02}:{mins:02}:{sec:02},{fraction:03}"


def prepare(doc, topic, version):
    """Resolve one version without touching any file."""
    tid, vid = ident(topic), ident(version)
    signature(topic)
    for k in ("goal", "object", "title", "next_step"):
        field(topic, k)
    field(version, "platform")
    ratio = field(version, "ratio")
    require(ratio in SIZES, "不支持的画幅")
    audio = field(version, "soundtrack")
    hooks = topic.get("hooks")
    require(isinstance(hooks, list) and 1 <= len(hooks) <= 5, "需要 1–5 个候选开头")
    choices = set()
    for hook in hooks:
        choices.add(normalize(field(hook, "visual") + field(hook, "line")))
    require(len(choices) == len(hooks), "候选开头重复")
    if topic.get("marketing", True):
        require(len(hooks) >= 3, "营销片至少需要 3 个候选开头")
    idx = version.get("hook")
    require(type(idx) is int and 1 <= idx <= len(hooks), "hook 必须是从 1 开始的候选序号")
    hook = hooks[idx-1]
    shots = version.get("shots", topic.get("shots"))
    framing = version.get("framing")
    require(isinstance(shots, list) and shots, "缺少镜头")
    require(isinstance(framing, list) and len(framing) == len(shots), "每个画幅须逐镜指定 framing")
    target = version.get("seconds", topic.get("seconds"))
    require(number(target) and target > 0, "seconds 必须为正数")
    cursor, rows, warnings, blockers = 0, [], [], []
    if doc.get("demo_only") is not False:
        blockers.append("示例或未声明正式项目")
    if topic.get("verified") is not True:
        blockers.append("选题证据待核实")
    for i, (shot, crop) in enumerate(zip(shots, framing), 1):
        role = field(shot, "role")
        require(role in ROLES, f"镜头 {i} 角色错误")
        key = field(shot, "asset")
        asset = doc["assets"].get(key)
        require(isinstance(asset, dict), f"镜头 {i} 未登记素材 {key}")
        field(asset, "file")
        field(asset, "description")
        if asset.get("cleared") is not True:
            blockers.append(f"素材 {key} 权限或隐私待核实")
        kind = field(asset, "kind")
        require(kind in ("capture", "photo", "screen", "illustration", "scene"), "素材类型错误")
        if role in ("action", "result") and kind not in ("capture", "photo", "screen"):
            blockers.append(f"镜头 {i} 示意或情境素材不可证明功能")
        if role == "action" and kind != "capture":
            blockers.append(f"镜头 {i} 动作需要真实录屏或实拍")
        if role == "action" and Path(asset["file"].strip()).suffix.lower() in STILLS:
            blockers.append(f"镜头 {i} 静态图片不能证明交互")
        start, length = shot.get("in", 0), shot.get("duration")
        require(number(length) and length >= 0.1 and number(start) and start >= 0, f"镜头 {i} 时间无效")
        frames = round(length * FPS)
        require(crop == "fit" or (isinstance(crop, list) and len(crop) == 4
                and all(type(x) is int and x >= 0 and x % 2 == 0 for x in crop)
                and min(crop[2:]) > 0), f"镜头 {i} 需要 fit 或 [x,y,宽,高] 偶数数组")
        text = shot.get("caption", "")
        voice = shot.get("voice", "")
        require(isinstance(text, str) and isinstance(voice, str), "字幕与旁白必须是字符串")
        visual = field(shot, "visual")
        if i == 1:
            text, visual = field(hook, "line"), field(hook, "visual")
            require(hook.get("asset", key) == key, "开头与首镜素材不符，请调整该版本 shots")
        require(not re.search(r"[{}\\\r\x00<>]", text), "字幕不能含样式控制字符")
        if text:
            if len(text.splitlines()) > 2 or max(map(len, text.splitlines())) > 16:
                warnings.append(f"镜头 {i} 检查实际字幕宽度")
            if len(re.sub(r"\s", "", text)) * FPS / frames > 7:
                warnings.append(f"镜头 {i} 字幕阅读较快")
        if role == "result" and frames < 1.5 * FPS:
            warnings.append(f"镜头 {i} 结果停留不足 1.5 秒")
        if voice and audio == "silent":
            warnings.append(f"镜头 {i} 已写旁白但版本为静音")
        rows.append(dict(n=i, role=role, asset=key, file=field(asset, "file"), source=start,
                         start=cursor, end=cursor+frames, visual=visual, caption=text,
                         voice=voice, direction=field(shot, "direction"), crop=crop))
        cursor += frames
    require(abs(cursor-round(target*FPS)) <= 1, f"总长 {cursor/FPS:.2f} 秒与目标 {target} 不符")
    require(any(r["role"] == "result" for r in rows), "缺少结果镜头")
    first = next((r["start"]/FPS for r in rows if r["role"] in ("action", "result")), target)
    if first >= 5:
        warnings.append(f"首次操作或结果出现在第 {first:g} 秒，复核开头")
    if next(r["start"] for r in rows if r["role"] == "result") >= 8 * FPS:
        warnings.append("第 8 秒仍未进入结果镜头，请检查是否已展示中间证据")
    checks = {}
    for point in (1, 3, 5, 8):
        if point > cursor/FPS + 0.001:
            continue
        r = next(row for row in rows if row["end"] >= point*FPS)
        checks[str(point)] = {"shot": r["n"], "visual": r["visual"], "caption": r["caption"]}
    return dict(topic=tid, id=vid, ratio=ratio, platform=version["platform"],
                audio=audio, frames=cursor, rows=rows, checkpoints=checks,
                warnings=warnings, blockers=list(dict.fromkeys(blockers)))


def csvcell(value):
    value = str(value)
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value


def export(p, t, folder):
    rows = p["rows"]
    srt = []
    for r in rows:
        if r["caption"]:
            srt.append(f'{len(srt)+1}\n{stamp(r["start"])} --> {stamp(r["end"])}\n{r["caption"]}\n')
    (folder/"captions.srt").write_text("\n".join(srt), encoding="utf-8")
    with (folder/"shots.csv").open("w", encoding="utf-8-sig", newline="") as f:
        out = csv.writer(f)
        out.writerow(["镜头", "起秒", "止秒", "角色", "素材", "源起秒", "取景", "画面", "导演备注", "旁白", "字幕"])
        for r in rows:
            out.writerow(map(csvcell, [r["n"], round(r["start"]/FPS, 3), round(r["end"]/FPS, 3), r["role"],
                                     r["file"], r["source"], r["crop"], r["visual"], r["direction"], r["voice"], r["caption"]]))
    lines = [f'# {t["title"]}', f'{p["platform"]} · {p["ratio"]} · {p["frames"]/FPS:g} 秒',
             f'目标：{t["goal"]}。受众：{t["audience"]}。决定：{t["decision"]}',
             f'对象：{t["object"]}。结果依据：{t["evidence"]}', f'下一步：{t["next_step"]}',
             "## 黄金几秒待核对画面（按检查点前一帧）"]
    for point, r in p["checkpoints"].items():
        lines.append(f'- {point} 秒 · 镜头 {r["shot"]} · {r["visual"]} · {r["caption"]}')
    lines.extend(["## 逐镜复核"] + [f'- {r["n"]} · {r["start"]/FPS:g}–{r["end"]/FPS:g} 秒 · {r["visual"]} · {r["direction"]}' for r in rows])
    lines.extend(["## 注意事项"] + ["- "+s for s in p["blockers"]+p["warnings"]])
    lines.append("未完成内容审核。请对照原始素材复核事实、来源、可读性、隐私与声音。")
    (folder/"review.md").write_text("\n\n".join(lines)+"\n", encoding="utf-8")


def probe(path):
    cmd = ["ffprobe", "-v", "error", "-protocol_whitelist", "file", "-show_streams", "-show_format",
           "-of", "json", str(path)]
    return json.loads(subprocess.check_output(cmd, timeout=60, stderr=subprocess.PIPE))


def local(root, filename, suffixes):
    path = (root / filename).resolve()
    require(not Path(filename).is_absolute() and path.is_relative_to(root) and path.is_file() and path.suffix.lower() in suffixes,
            f"素材须位于项目内且格式可用：{filename}")
    return path


def stream(info, kind):
    item = next((x for x in info["streams"] if x["codec_type"] == kind), None)
    require(item, f"缺少 {kind} 轨")
    return item


def duration(info, track):
    return float(track.get("duration", info["format"].get("duration", 0)))


def preflight(p, root, cache):
    for r in p["rows"]:
        path = local(root, r["file"], STILLS | VIDEOS)
        if path not in cache:
            cache[path] = probe(path)
        info = cache[path]
        video = stream(info, "video")
        if path.suffix.lower() not in STILLS:
            end = r["source"] + (r["end"]-r["start"])/FPS
            require(duration(info, video)+0.04 >= end, f'镜头 {r["n"]} 超出源片时长')
        else:
            require(r["source"] == 0, "静态素材的 in 应为 0")
        if r["crop"] != "fit":
            x, y, w, h = r["crop"]
            require(not any(m.get("rotation") for m in video.get("side_data_list", [])),
                    "裁切前须将有旋转标签的素材转正")
            require(x+w <= video["width"] and y+h <= video["height"], "取景越过素材边界")
        r["path"] = path
    if p["audio"] != "silent":
        path = local(root, p["audio"], AUDIO)
        info = probe(path)
        require(duration(info, stream(info, "audio"))+0.04 >= p["frames"]/FPS, "混音文件比画面短")
        p["mix"] = path


def subtitles(p):
    w, h = SIZES[p["ratio"]]
    size = round(min(w,h)*0.046)
    lines = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {w}", f"PlayResY: {h}",
             "WrapStyle: 2", "ScaledBorderAndShadow: yes", "[V4+ Styles]",
             "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
             f"Style: Default,Noto Sans CJK SC,{size},&H00FFFFFF,&H00FFFFFF,&H200B1712,&H200B1712,0,0,0,0,100,100,0,0,3,6,0,2,48,48,{round(h*0.14)},1",
             "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    for r in p["rows"]:
        if r["caption"]:
            text = r["caption"].replace("\n", r"\N")
            lines.append(f'Dialogue: 0,{stamp(r["start"],True)},{stamp(r["end"],True)},Default,,0,0,0,,{text}')
    return "\n".join(lines)+"\n"


def command(p):
    w,h = SIZES[p["ratio"]]
    cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-n"]
    graph = []
    for i, r in enumerate(p["rows"]):
        path = r["path"]
        cmd += ["-protocol_whitelist", "file"]
        if path.suffix.lower() in STILLS:
            cmd += ["-f", "image2", "-pattern_type", "none", "-loop", "1", "-framerate", str(FPS)]
        else:
            cmd += ["-ss", str(r["source"])]
        frames = r["end"] - r["start"]
        cmd += ["-t", str((frames+2)/FPS), "-i", str(path)]
        crop = ""
        if r["crop"] != "fit":
            x,y,cw,ch = r["crop"]
            crop = f"crop={cw}:{ch}:{x}:{y},"
        graph.append(f"[{i}:v:0]fps={FPS},trim=end_frame={frames},setpts=PTS-STARTPTS,{crop}"
                     f"scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
                     f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=0x15221e,setsar=1,format=yuv420p[v{i}]")
    n = len(p["rows"])
    if "mix" in p:
        cmd += ["-protocol_whitelist","file","-i",str(p["mix"])]
    graph.append("".join(f"[v{i}]" for i in range(n))+f"concat=n={n}:v=1:a=0,ass=captions.ass[out]")
    cmd += ["-filter_complex", ";".join(graph), "-map", "[out]"]
    if "mix" in p:
        cmd += ["-map",f"{n}:a:0","-c:a","aac","-b:a","192k"]
    else:
        cmd += ["-an"]
    return cmd + ["-map_metadata","-1","-map_chapters","-1","-t",str(p["frames"]/FPS),"-c:v","libx264",
                  "-crf","18","-pix_fmt","yuv420p","-r",str(FPS),"-movflags","+faststart","preview.mp4"]


def render(p, folder):
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        path = Path(tmp)
        (path/"captions.ass").write_text(subtitles(p), encoding="utf-8")
        subprocess.run(command(p), cwd=path, check=True, stderr=subprocess.PIPE)
        video = path/"preview.mp4"
        info = probe(video)
        v = stream(info, "video")
        require((v["width"], v["height"]) == SIZES[p["ratio"]], "输出尺寸错误")
        require(abs(duration(info,v)*FPS - p["frames"]) <= 1.1, "输出时长错误")
        require(any(s["codec_type"]=="audio" for s in info["streams"]) == ("mix" in p), "音轨状态错误")
        video.rename(folder/"preview.mp4")


def run(doc, root, out, action):
    require(isinstance(doc, dict) and isinstance(doc.get("assets"),dict), "需要素材表 assets")
    topics = doc.get("topics")
    require(isinstance(topics,list) and topics, "需要非空 topics 数组")
    out.mkdir(parents=True, exist_ok=False)
    log, ids, keys, seen, cache = [], set(), set(), {}, {}
    for index,t in enumerate(topics,1):
        try:
            tid = ident(t)
            require(tid.casefold() not in ids, "选题 ID 重复")
            ids.add(tid.casefold())
            sig = signature(t)
            require(sig not in seen, f"与 {seen.get(sig)} 的角色、决定、证据重复，请合并为版本")
            vv = t.get("versions")
            require(isinstance(vv,list) and vv, "需要版本列表 versions")
            seen[sig] = tid
        except (ValueError, AttributeError, TypeError) as exc:
            log.append(dict(topic_index=index,status="error",message=str(exc)))
            continue
        for vi,v in enumerate(vv,1):
            record = dict(topic=tid,version_index=vi,status="error")
            log.append(record)
            try:
                vid = ident(v)
                record["version"] = vid
                require(vid.casefold() not in keys, "版本 ID 全批次须唯一")
                keys.add(vid.casefold())
                p = prepare(doc,t,v)
                folder = out/vid
                folder.mkdir()
                export(p,t,folder)
                record.update(warnings=p["warnings"],blockers=p["blockers"],seconds=p["frames"]/FPS)
                if action == "plan":
                    record["status"] = "draft" if p["blockers"] else "planned"
                elif p["blockers"]:
                    record["status"] = "blocked"
                else:
                    preflight(p,root,cache)
                    if action == "render":
                        render(p,folder)
                    record["status"] = "needs_review" if action=="render" else "checked"
            except subprocess.CalledProcessError as exc:
                record["message"] = exc.stderr.decode(errors="replace")[-700:] or "媒体处理失败"
            except (OSError,ValueError,OverflowError,KeyError,TypeError,AttributeError,subprocess.TimeoutExpired) as exc:
                record["message"] = str(exc)
    (out/"manifest.json").write_text(json.dumps(log, ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return log


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=["plan","check","render"])
    ap.add_argument("project",type=Path)
    ap.add_argument("--out",type=Path,required=True,help="new output directory")
    args = ap.parse_args()
    try:
        doc = json.loads(args.project.read_text(encoding="utf-8-sig"))
        log = run(doc,args.project.resolve().parent,args.out.resolve(),args.action)
    except (ValueError,OSError) as exc:
        ap.error(str(exc))
    for r in log:
        print(r.get("topic",r.get("topic_index")), r.get("version","-"), r["status"], r.get("message",""))
    print(args.out/"manifest.json")
    return int(any(r["status"] in ("error","blocked") for r in log))


if __name__ == "__main__":
    sys.exit(main())
