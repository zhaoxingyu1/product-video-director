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

if __package__:
    from . import pace, value
else:
    import pace, value

FPS = 30
SIZES = {"9:16": (1080, 1920), "16:9": (1920, 1080), "3:4": (1080, 1440), "1:1": (1080, 1080)}
STILLS = {".jpg", ".jpeg", ".png", ".webp"}
VIDEOS = {".mp4", ".mov", ".webm", ".mkv", ".m4v"}
AUDIO = {".wav", ".aac", ".m4a", ".mp3", ".flac", ".ogg"}
ROLES = {"scene", "before", "action", "result", "cta", "explain"}
DEFAULT_FONT = "Noto Sans CJK SC"
DEFAULT_PAD = "111111"


def require(cond, message):
    if not cond:
        raise ValueError(message)


def field(obj, k):
    val = obj.get(k)
    require(isinstance(val, str) and val.strip(), f"需要非空文本 {k}")
    return val.strip()


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def ident(obj):
    key = field(obj, "id")
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", key), "ID 仅限 1–64 位字母数字、下划线或短横线，首位字母数字")
    return key


def normalize(s):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", s).casefold())


def parse_pad_color(raw):
    if raw is None:
        return DEFAULT_PAD
    require(isinstance(raw, str) and re.fullmatch(r"#?[0-9A-Fa-f]{6}", raw.strip()),
            "pad_color 须为 6 位十六进制颜色，例如 #111111")
    return raw.strip().lstrip("#").lower()


def parse_font(raw):
    if raw is None:
        return DEFAULT_FONT
    require(isinstance(raw, str) and raw.strip() and not re.search(r"[\r\n\x00,{}\\]", raw),
            "subtitle_font 须为非空且不含特殊控制字符的字体名称")
    return raw.strip()


LAUNCH = {"launch", "spotlight"}
MODES = LAUNCH | {"demo", "solution", "tutorial"}
LAUNCH_ROLES = ROLES | {"reveal", "proof", "brand"}
LAUNCH_CHECKS = {
    1: "第一眼的焦点在哪里？",
    3: "第一次观看能说出产品类别或业务用途吗？",
    5: "客户看见哪一个对自己有价值的变化？",
    8: "哪一处真实产品依据兑现了期待？",
}


def mode_of(t):
    # Jobs from v1 always had a decision and no mode.
    default = "demo" if "decision" in t and "desired_recall" not in t else "launch"
    mode = t.get("mode", default)
    require(isinstance(mode, str) and mode in MODES, "未知 mode，请检查选题模式")
    return mode


def signature(t):
    key = "desired_recall" if mode_of(t) in LAUNCH else "decision"
    return tuple(normalize(field(t, x)) for x in ("audience", key, "evidence"))


def launch_brief(topic, version, soundtrack):
    """Shared instructions for a custom production and its review."""
    brief = {k: field(topic, k) for k in (
        "desired_recall", "visual_change", "art_direction", "sound_plan")}
    brief["creative_mode"] = topic.get("creative_mode", "hybrid")
    require(brief["creative_mode"] in ("hybrid", "motion", "product"), "未知 creative_mode")
    for k in ("must_keep", "must_not_imply", "omit"):
        values = topic.get(k, [])
        require(isinstance(values, list) and all(isinstance(v, str) and v.strip() for v in values),
                f"{k} 应为非空文本组成的数组")
        brief[k] = values
    audible = soundtrack != "silent"
    for k, default in (("voiceover", False), ("music", audible),
                       ("sound_design", audible), ("subtitles", False)):
        brief[k] = version.get(k, topic.get(k, default))
        require(type(brief[k]) is bool, f"{k} 必须为布尔值")
    require(audible == any(brief[k] for k in ("voiceover", "music", "sound_design")),
            "soundtrack 与旁白、音乐或音效设置冲突")
    if not audible:
        brief["sound_plan"] = "全程静音，按画面动作与停顿组织节奏。"
    return brief


def optional_copy(val):
    require(val is None or isinstance(val, str), "短句必须为字符串或 null")
    return (val or "").strip()


def assess_launch(rows, frames, warnings):
    proofs = [r for r in rows if r["role"] in ("proof", "result")]
    require(proofs, "发布片缺少真实产品依据，请使用 proof 或 result")
    if proofs[0]["start"] >= 8 * FPS:
        warnings.append("前 8 秒未见产品依据，请复核首段承诺")
    caption_frames = sum(r["end"] - r["start"] for r in rows if r["caption"])
    copy_frames = sum(r["end"] - r["start"] for r in rows if r["copy"])
    text_frames = sum(r["end"] - r["start"] for r in rows if r["caption"] or r["copy"])
    if caption_frames > frames / 2:
        warnings.append("逐句字幕超过半片，检查静音时能否看见主角")
    if copy_frames > frames / 2:
        warnings.append("外加短句超过半片，删减与画面重复的文字")
    if len(rows) >= 4 and len({r["end"] - r["start"] for r in rows}) == 1:
        warnings.append("所有镜头等长，检查是否缺少节奏变化和留白")
    elif len(rows) >= 4:
        lengths = [r["end"] - r["start"] for r in rows]
        if max(lengths) - min(lengths) <= 2:
            warnings.append("镜头近似等长，检查是否有意等拍")
    if text_frames > frames / 2 and caption_frames <= frames / 2 and copy_frames <= frames / 2:
        warnings.append("字幕与短句合计覆盖超过半片，检查文字是否抢走焦点")
    if all(Path(r["file"]).suffix.lower() in STILLS for r in rows):
        warnings.append("全部素材为静态图片，基础拼接不能呈现动态设计")


def stamp(frame, ass=False):
    sec, fraction = divmod(round(frame * (100 if ass else 1000) / FPS), 100 if ass else 1000)
    mins, sec = divmod(sec, 60)
    hour, mins = divmod(mins, 60)
    if ass:
        return f"{hour}:{mins:02}:{sec:02}.{fraction:02}"
    return f"{hour:02}:{mins:02}:{sec:02},{fraction:03}"


def prepare(doc, topic, version):
    """Resolve one version without touching any file."""
    require("mode" not in doc, "mode 应写在 topic 选题中，不要写在根对象")
    require("mode" not in version, "mode 应写在 topic 选题中，不要写在版本中")
    tid, vid = ident(topic), ident(version)
    signature(topic)
    mode = mode_of(topic)
    launch = mode in LAUNCH
    marketing = topic.get("marketing", mode != "tutorial")
    require(type(marketing) is bool, "marketing 应为布尔值")
    required = ("goal", "object", "title")
    if not launch:
        required += ("next_step",)
    for k in required:
        field(topic, k)
    field(version, "platform")
    ratio = field(version, "ratio")
    require(ratio in SIZES, "不支持的画幅")
    audio = field(version, "soundtrack")
    pad_color = parse_pad_color(version.get("pad_color", topic.get("pad_color")))
    subtitle_font = parse_font(version.get("subtitle_font", topic.get("subtitle_font")))
    brief = launch_brief(topic, version, audio) if launch else {}
    hooks = topic.get("hooks")
    require(isinstance(hooks, list) and 1 <= len(hooks) <= 5, "需要 1–5 个候选开头")
    choices = set()
    for hook in hooks:
        visual = field(hook, "visual")
        if launch:
            optional_copy(hook.get("line"))
            choices.add(normalize(visual))
        else:
            choices.add(normalize(visual + field(hook, "line")))
    require(len(choices) == len(hooks), "候选开头重复，请用版本区分文案")
    if not launch and marketing:
        require(len(hooks) >= 3, "营销片至少需要 3 个候选开头")
    idx = version.get("hook")
    require(type(idx) is int and 1 <= idx <= len(hooks), "hook 必须是从 1 开始的候选序号")
    hook = hooks[idx-1]
    shots = version.get("shots", topic.get("shots"))
    framing = version.get("framing")
    require(isinstance(shots, list) and shots, "缺少镜头")
    require(isinstance(framing, list) and len(framing) == len(shots), "每个画幅须逐镜指定 framing")
    target = version.get("seconds", topic.get("seconds"))
    automatic = launch and target == "auto"
    require(automatic or (number(target) and target > 0), "seconds 须为正数，发布片也可用 auto")
    cursor, rows, warnings, blockers = 0, [], [], []
    if launch and len(choices) < 3 and marketing:
        warnings.append("视觉开头不足三种，确认创意已选定或素材有限")
    if doc.get("demo_only") is not False:
        blockers.append("示例或未声明正式项目")
    if topic.get("verified") is not True:
        blockers.append("选题证据待核实")
    for i, (shot, crop) in enumerate(zip(shots, framing), 1):
        role = field(shot, "role")
        require(role in (LAUNCH_ROLES if launch else ROLES), f"镜头 {i} 角色错误")
        key = field(shot, "asset")
        asset = doc["assets"].get(key)
        require(isinstance(asset, dict), f"镜头 {i} 未登记素材 {key}")
        field(asset, "file")
        field(asset, "description")
        if asset.get("cleared") is not True:
            blockers.append(f"素材 {key} 权限或隐私待核实")
        kind = field(asset, "kind")
        require(kind in ("capture", "photo", "screen", "illustration", "scene"), "素材类型错误")
        if role in ("action", "result", "proof") and kind not in ("capture", "photo", "screen"):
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
        text, voice = text.strip(), voice.strip()
        visual = field(shot, "visual")
        copy = optional_copy(shot.get("copy")) if launch else ""
        cue = optional_copy(shot.get("cue")) if launch and audio != "silent" else ""
        if launch:
            require(not voice or brief["voiceover"], f"镜头 {i} 已关闭旁白，移除 voice 或显式开启")
            require(not text or brief["subtitles"], f"镜头 {i} 已关闭字幕，移除 caption 或显式开启")
        if i == 1:
            visual = field(hook, "visual")
            if launch:
                copy = optional_copy(version.get("opening_copy", hook.get("line", copy)))
            else:
                text = field(hook, "line")
            require(hook.get("asset", key) == key, "开头与首镜素材不符，请调整该版本 shots")
        require(not re.search(r"[{}\\\r\x00<>]", text), "字幕不能含样式控制字符")
        if text:
            if len(text.splitlines()) > 2 or max(map(len, text.splitlines())) > 16:
                warnings.append(f"镜头 {i} 检查实际字幕宽度")
            if len(re.sub(r"\s", "", text)) * FPS / frames > 7:
                warnings.append(f"镜头 {i} 字幕阅读较快")
        if role in ("result", "proof") and frames < 1.5 * FPS:
            warnings.append(f"镜头 {i} 结果停留不足 1.5 秒")
        if voice and audio == "silent":
            warnings.append(f"镜头 {i} 已写旁白但版本为静音")
        rows.append(dict(n=i, role=role, asset=key, file=field(asset, "file"), source=start,
                         start=cursor, end=cursor+frames, visual=visual, caption=text,
                         voice=voice, copy=copy, cue=cue, direction=field(shot, "direction"), crop=crop))
        cursor += frames
    if automatic:
        target = cursor/FPS
    require(abs(cursor-round(target*FPS)) <= 1, f"总长 {cursor/FPS:.2f} 秒与目标 {target} 不符")
    if launch:
        before = cursor
        rows, cuts = pace.refine(rows, shots, automatic)
        cursor = rows[-1]["end"]
        brief["edit"] = dict(automatic=automatic, before_frames=before, after_frames=cursor,
                             repeats=cuts, text_frames=sum(r["end"]-r["start"] for r in rows
                                                          if r["copy"] or r["caption"]))
        if before != cursor:
            warnings.append("已精简明确标记的重复镜头，请按新时间线重查取景、音乐、证据与披露")
        if any(not cut["removed"] for cut in cuts):
            warnings.append("有重复信息待精剪，请检查是否增加新依据或承担品牌回扣")
        timing = version.get("pace", topic.get("pace"))
        if timing is not None:
            require(isinstance(timing, dict), "pace 应为对象")
            data = pace.from_plan(timing, rows, doc["assets"], FPS, audio == "silent")
            report = pace.evaluate(data, planned=True)
            brief["pace"] = data
            brief["review"] = report
            warnings.extend(report["notes"])
        else:
            warnings.append("未标注认知与可读时间，请人工复核产品辨识、价值、证据与声画节奏")
        spec = version.get("value", topic.get("value"))
        if spec is not None:
            assessment = value.review(spec, rows, doc["assets"], VIDEOS, timing)
            brief["value"] = assessment
            blockers.extend(assessment["blockers"])
            warnings.extend(assessment["notes"])
        brief["selected_hook"] = idx
        brief["opening_copy"] = rows[0]["copy"]
        assess_launch(rows, cursor, warnings)
        if brief["subtitles"] and not any(r["caption"] for r in rows):
            warnings.append("已开启 subtitles，但所有镜头均无字幕内容")
        if brief["voiceover"] and not any(r["voice"] for r in rows):
            warnings.append("已开启 voiceover，但所有镜头均无旁白文案")
        if any(r["copy"] for r in rows):
            warnings.append("广告短句仅写入导演方案，基础剪辑器不排版短句")
    else:
        require(any(r["role"] == "result" for r in rows), "缺少结果镜头")
        first = next((r["start"]/FPS for r in rows if r["role"] in ("action", "result")), target)
        if first >= 5:
            warnings.append(f"首次操作或结果出现在第 {first:g} 秒，复核开头")
        if next(r["start"] for r in rows if r["role"] == "result") >= 8 * FPS:
            warnings.append("第 8 秒仍未进入结果镜头，请检查是否已展示中间证据")
    checks = {}
    for point in (1, 3, 5, 8):
        if point * FPS > cursor:
            continue
        r = next(row for row in rows if row["end"] >= point*FPS)
        current = next((row["n"] for row in rows if row["start"] <= point*FPS < row["end"]), None)
        checks[str(point)] = {"shot": r["n"], "at_shot": current, "visual": r["visual"],
                              "caption": r["caption"]}
    return dict(topic=tid, id=vid, mode=mode, brief=brief, ratio=ratio, platform=version["platform"],
                audio=audio, pad_color=pad_color, subtitle_font=subtitle_font, frames=cursor,
                rows=rows, checkpoints=checks, warnings=warnings, blockers=list(dict.fromkeys(blockers)))


def csvcell(val):
    val = str(val)
    return "'" + val if val.lstrip().startswith(("=", "+", "-", "@")) else val


def export(p, t, folder):
    rows = p["rows"]
    srt = []
    for r in rows:
        if r["caption"]:
            srt.append(f'{len(srt)+1}\n{stamp(r["start"])} --> {stamp(r["end"])}\n{r["caption"]}\n')
    if srt or p["mode"] not in LAUNCH:
        (folder/"captions.srt").write_text("\n".join(srt), encoding="utf-8")
    spec = dict(p, fps=FPS, audience=t["audience"], evidence=t["evidence"],
                goal=t["goal"], title=t["title"], object=t["object"])
    if p["mode"] not in LAUNCH:
        spec.update(decision=t["decision"], next_step=t["next_step"])
    (folder/"direction.json").write_text(json.dumps(spec, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    with (folder/"shots.csv").open("w", encoding="utf-8-sig", newline="") as f:
        out = csv.writer(f)
        out.writerow(["镜头", "起秒", "止秒", "角色", "素材", "源起秒", "取景", "画面", "导演备注", "旁白", "字幕", "广告短句", "声音事件"])
        for r in rows:
            out.writerow(map(csvcell, [r["n"], round(r["start"]/FPS, 3), round(r["end"]/FPS, 3), r["role"],
                                     r["file"], r["source"], r["crop"], r["visual"], r["direction"], r["voice"], r["caption"], r["copy"], r["cue"]]))
    lines = [f'# {t["title"]}', f'{p["mode"]} · {p["platform"]} · {p["ratio"]} · {p["frames"]/FPS:g} 秒',
             f'目标 · {t["goal"]}　受众 · {t["audience"]}', f'对象 · {t["object"]}　依据 · {t["evidence"]}']
    if p["mode"] in LAUNCH:
        b = p["brief"]
        lines.extend(["## 客户初见", f'希望客户记住 · {b["desired_recall"]}',
                      f'核心变化 · {b["visual_change"]}', f'美术 · {b["creative_mode"]} · {b["art_direction"]}',
                      f'声音 · {b["sound_plan"]} · {p["audio"]}'])
        labels = {"voiceover": "旁白", "music": "音乐", "sound_design": "音效", "subtitles": "字幕"}
        lines.append("　".join(label + ("开启" if b[k] else "关闭") for k, label in labels.items()))
        for key, label in (("must_keep", "保留"), ("must_not_imply", "禁止暗示"), ("omit", "舍弃")):
            if b[key]:
                lines.append(label + " · " + "、".join(b[key]))
        edit = b["edit"]
        method = "自主定长" if edit["automatic"] else "指定时长"
        lines.extend(["## 时长与二次精剪",
                      f'{method} · 初排 {edit["before_frames"]/FPS:g} 秒 → 当前 {p["frames"]/FPS:g} 秒 · '
                      f'外加文字预计覆盖 {edit["text_frames"]/p["frames"]:.0%}'])
        for cut in edit["repeats"]:
            action = "已删" if cut["removed"] else "复核保留原因"
            lines.append(f'- 原镜 {cut["original"]} · {cut["idea"]} · {cut["frames"]/FPS:g} 秒 · {action}')
        lines.append("- [ ] 每镜新增了什么？试删一次，确认缩短后仍看得清条件、单位与结果。")
        if "pace" in b:
            timing, report = b["pace"], b["review"]
            lines.append("## 计划落点 · 按人工标注估计，须回看输出")
            for key, title in (("identity", "产品辨识"), ("value", "价值出现"), ("peak", "视觉高潮"),
                               ("first_readable", "证据可读"), ("hold_complete", "满足停留")):
                frame = (report if key in report else timing).get(key)
                lines.append(f'- {title} · ' + ("待查" if frame is None else f'{frame/FPS:g} 秒'))
            for hit in report["sync"]:
                lines.append(f'- {hit["name"]} · 画面相对声音校正后 {hit["drift"]:+d} 帧（{hit["ms"]:+g} ms）')
            if report["reading"]:
                lines.append("### 观看任务 · 最长连续可读时间 / 计划需要")
            for task in report["reading"]:
                lines.append(f'- {task["name"]} · {task["available_frames"]/FPS:.2f} / '
                             f'{task["min_frames"]/FPS:.2f} 秒 · 缺 {task["missing_frames"]} 帧')
            if timing["silent"]:
                lines.append("- 静音版跳过声画检查，单独复核视觉停顿。")
        if "value" in b:
            lines.extend(value.markdown(b["value"]))
        lines.extend(["## 商业审片", "- [ ] 第一次看，以为这是什么产品？从哪一帧看出来？", "- [ ] 静音时看见了哪个独特的产品变化？",
                      "- [ ] 移除宣传语后还能复述购买理由吗？",
                      "- [ ] 有没有让人误解为产品原生功能的后期效果？",
                      "- [ ] 行业人员能否指出被省略的条件、人工操作或代价？",
                      "- [ ] 导演复核。最吸引人的动作能否直接证明购买理由？",
                      "- [ ] 销售复核。看完还想亲自尝试哪一件事？"])
    else:
        lines.extend([f'决定 · {t["decision"]}', f'下一步 · {t["next_step"]}'])
    lines.append("## 黄金几秒待核对画面（前一帧与当帧）")
    for point, r in p["checkpoints"].items():
        question = LAUNCH_CHECKS[int(point)] if p["mode"] in LAUNCH else ""
        now = r["at_shot"] or "片尾"
        lines.append(f'- {point} 秒 · 前一帧镜头 {r["shot"]}，当帧 {now} · 前帧内容 · {r["visual"]} {r["caption"]} {question}'.rstrip())
    lines.append("## 逐镜复核")
    for r in rows:
        orig = f'（原镜 {r["original"]}）' if r.get("original") not in (None, r["n"]) else ""
        note = f'- {r["n"]}{orig} · {r["start"]/FPS:g}–{r["end"]/FPS:g} 秒 · {r["visual"]} · {r["direction"]}'
        for k, name in (("copy", "短句"), ("cue", "声音"), ("voice", "旁白"), ("caption", "字幕")):
            if r[k]:
                note += f" · {name}「{r[k]}」"
        lines.append(note)
    notes = [f"- [阻断] {s}" for s in p["blockers"]] + [f"- [提醒] {s}" for s in p["warnings"]]
    lines.extend(["## 注意事项"] + (notes or ["- 无自动化阻断或提醒。"]))
    lines.append("未完成内容审核。请对照原始素材复核事实、来源、可读性、隐私与声音。")
    (folder/"review.md").write_text("\n\n".join(lines)+"\n", encoding="utf-8")


def probe(path):
    cmd = ["ffprobe", "-v", "error", "-protocol_whitelist", "file", "-show_streams", "-show_format",
           "-of", "json", str(path)]
    try:
        out = subprocess.check_output(cmd, timeout=60, stderr=subprocess.PIPE)
    except FileNotFoundError as exc:
        raise ValueError("未找到 ffprobe，请先安装 FFmpeg 并加入 PATH") from exc
    return json.loads(out)


def local(root, filename, suffixes):
    base = Path(root).resolve()
    path = (base / filename).resolve()
    require(not Path(filename).is_absolute() and path.is_relative_to(base) and path.is_file() and path.suffix.lower() in suffixes,
            f"素材须位于项目内且格式可用：{filename}")
    return path


def stream(info, kind):
    item = next((x for x in info["streams"] if x["codec_type"] == kind), None)
    require(item, f"缺少 {kind} 轨")
    return item


def duration(info, track):
    for source in (track, info.get("format", {})):
        raw = source.get("duration") if isinstance(source, dict) else None
        if raw is None or raw == "N/A":
            continue
        try:
            val = float(raw)
        except (TypeError, ValueError):
            continue
        if math.isfinite(val) and val > 0:
            return val
    return 0.0


def has_rotation(video):
    candidates = [m.get("rotation") for m in video.get("side_data_list", []) if isinstance(m, dict)]
    tags = video.get("tags")
    if isinstance(tags, dict) and "rotate" in tags:
        candidates.append(tags["rotate"])
    for raw in candidates:
        if raw is None or raw == "":
            continue
        try:
            angle = float(raw)
        except (TypeError, ValueError):
            return True
        if math.isfinite(angle) and abs(angle % 360) > 1e-6:
            return True
    return False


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
            require(not has_rotation(video), "裁切前须将有旋转标签的素材转正")
            vw, vh = video.get("width"), video.get("height")
            require(type(vw) is int and type(vh) is int and x+w <= vw and y+h <= vh, "取景越过素材边界")
        r["path"] = path
    if p["audio"] != "silent":
        path = local(root, p["audio"], AUDIO)
        if path not in cache:
            cache[path] = probe(path)
        info = cache[path]
        seconds = duration(info, stream(info, "audio"))
        require(seconds+0.04 >= p["frames"]/FPS, "混音文件比画面短")
        edit = p["brief"].get("edit")
        if edit and edit["before_frames"] != edit["after_frames"]:
            require(abs(seconds-p["frames"]/FPS) <= .04, "自动删镜后需按精剪时长重新混音")
        p["mix"] = path


def subtitles(p):
    w, h = SIZES[p["ratio"]]
    size = round(min(w,h)*0.046)
    font = p.get("subtitle_font", DEFAULT_FONT)
    lines = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {w}", f"PlayResY: {h}",
             "WrapStyle: 2", "ScaledBorderAndShadow: yes", "[V4+ Styles]",
             "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
             f"Style: Default,{font},{size},&H00FFFFFF,&H00FFFFFF,&H30111111,&H30111111,0,0,0,0,100,100,0,0,3,6,0,2,48,48,{round(h*0.14)},1",
             "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    for r in p["rows"]:
        if r["caption"]:
            text = r["caption"].replace("\n", r"\N")
            lines.append(f'Dialogue: 0,{stamp(r["start"],True)},{stamp(r["end"],True)},Default,,0,0,0,,{text}')
    return "\n".join(lines)+"\n"


def command(p):
    w,h = SIZES[p["ratio"]]
    pad = p.get("pad_color", DEFAULT_PAD)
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
        cmd += ["-t", str((frames+6)/FPS), "-i", str(path)]
        crop = ""
        if r["crop"] != "fit":
            x,y,cw,ch = r["crop"]
            crop = f"crop={cw}:{ch}:{x}:{y},"
        graph.append(f"[{i}:v:0]fps={FPS},trim=end_frame={frames},setpts=PTS-STARTPTS,{crop}"
                     f"scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
                     f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=0x{pad},setsar=1,format=yuv420p[v{i}]")
    n = len(p["rows"])
    if "mix" in p:
        cmd += ["-protocol_whitelist","file","-i",str(p["mix"])]
    burn = ",ass=captions.ass" if any(r["caption"] for r in p["rows"]) else ""
    graph.append("".join(f"[v{i}]" for i in range(n))+f"concat=n={n}:v=1:a=0{burn}[out]")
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
        if any(r["caption"] for r in p["rows"]):
            (path/"captions.ass").write_text(subtitles(p), encoding="utf-8")
        try:
            subprocess.run(command(p), cwd=path, check=True, timeout=600, stderr=subprocess.PIPE)
        except FileNotFoundError as exc:
            raise ValueError("未找到 ffmpeg，请先安装 FFmpeg 并加入 PATH") from exc
        video = path/"preview.mp4"
        info = probe(video)
        v = stream(info, "video")
        require((v["width"], v["height"]) == SIZES[p["ratio"]], "输出尺寸错误")
        require(abs(duration(info,v)*FPS - p["frames"]) <= 1.1, "输出时长错误")
        require(any(s["codec_type"]=="audio" for s in info["streams"]) == ("mix" in p), "音轨状态错误")
        video.rename(folder/"preview.mp4")


def run(doc, root, out, action, only=None):
    require(isinstance(doc, dict) and isinstance(doc.get("assets"),dict), "需要素材表 assets")
    topics = doc.get("topics")
    require(isinstance(topics,list) and topics, "需要非空 topics 数组")
    selected = None
    if only is not None:
        selected = {x.strip().casefold() for x in only if isinstance(x, str) and x.strip()}
        require(selected, "only 需指定至少一个有效版本 ID")
        available = {v["id"].strip().casefold() for t in topics if isinstance(t, dict)
                     for v in (t.get("versions") or []) if isinstance(v, dict) and isinstance(v.get("id"), str)}
        missing = sorted(selected - available)
        require(not missing, f"未找到指定版本：{', '.join(missing)}")
    out.mkdir(parents=True, exist_ok=False)
    log, ids, keys, seen, cache = [], set(), set(), {}, {}
    concepts = {}
    for index,t in enumerate(topics,1):
        try:
            tid = ident(t)
            require(tid.casefold() not in ids, "选题 ID 重复")
            ids.add(tid.casefold())
            sig = signature(t)
            require(sig not in seen, f"与 {seen.get(sig)} 的受众、目标记忆或决定、证据重复，请合并为版本")
            vv = t.get("versions")
            require(isinstance(vv,list) and vv, "需要版本列表 versions")
            seen[sig] = tid
        except (ValueError, AttributeError, TypeError) as exc:
            log.append(dict(topic_index=index,status="error",message=str(exc)))
            continue
        for vi,v in enumerate(vv,1):
            if selected is not None:
                vid_raw = v.get("id") if isinstance(v, dict) else None
                if not isinstance(vid_raw, str) or vid_raw.strip().casefold() not in selected:
                    if isinstance(vid_raw, str) and vid_raw.strip():
                        keys.add(vid_raw.strip().casefold())
                    continue
            record = dict(topic=tid,version_index=vi,status="error")
            log.append(record)
            try:
                vid = ident(v)
                record["version"] = vid
                require(vid.casefold() not in keys, "版本 ID 全批次须唯一")
                keys.add(vid.casefold())
                p = prepare(doc,t,v)
                if p["mode"] in LAUNCH:
                    first, last = p["rows"][0], p["rows"][-1]
                    concept = tuple(normalize(x) for x in
                                    (first["visual"], p["brief"]["visual_change"], last["visual"]))
                    previous = concepts.setdefault(concept, tid)
                    if previous != tid:
                        p["warnings"].append(f"首镜、核心变化与收尾和 {previous} 相同，复核批次创意")
                folder = out/vid
                folder.mkdir()
                export(p,t,folder)
                record.update(mode=p["mode"], warnings=p["warnings"],blockers=p["blockers"],seconds=p["frames"]/FPS)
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
    ap.add_argument("--only",action="append",metavar="VERSION_ID",
                    help="only process specified version ID(s); may be repeated")
    args = ap.parse_args()
    try:
        doc = json.loads(args.project.read_text(encoding="utf-8-sig"))
        log = run(doc,args.project.resolve().parent,args.out.resolve(),args.action,only=args.only)
    except (ValueError,OSError) as exc:
        ap.error(str(exc))
    for r in log:
        detail = r.get("message") or ("; ".join(r.get("blockers", [])) if r["status"] == "blocked" else "")
        print(r.get("topic",r.get("topic_index")), r.get("version","-"), r["status"], detail)
    print(args.out/"manifest.json")
    return int(any(r["status"] in ("error","blocked") for r in log))


if __name__ == "__main__":
    sys.exit(main())
