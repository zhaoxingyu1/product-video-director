"""Frame-based film review for planned and manually observed timelines."""
import argparse
import json
import math
from pathlib import Path


# Editing starting points in seconds. Override per task after a real viewing.
READ_SECONDS = {"glance": 0.5, "number": 1.5, "compare": 2.5, "interface": 3,
                "logic": 4, "payoff": 2.5, "end": 2, "motion": 1}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def parse_spans(items, low, high, message):
    check(isinstance(items, list), message)
    parsed = []
    for span in items:
        check(isinstance(span, (list, tuple)) and len(span) == 2
              and type(span[0]) is int and type(span[1]) is int
              and low <= span[0] < span[1] <= high, message)
        parsed.append((span[0], span[1]))
    return parsed


def refine(rows, shots, automatic):
    """Remove only opted-in, repeated context. Keep source offsets and crops."""
    kept, cuts, seen = [], [], set()
    cursor = 0
    for r, shot in zip(rows, shots):
        idea = shot.get("idea", "")
        opted = shot.get("optional_repeat", False)
        protect = shot.get("protect", False)
        check(isinstance(idea, str) and type(opted) is bool, "检查 idea 和 optional_repeat")
        check(type(protect) is bool, "protect 应为布尔值")
        idea = idea.strip()
        if opted:
            check(idea and r["role"] in ("scene", "explain") and r["n"] not in (1, len(rows))
                  and not any(r[k] for k in ("voice", "caption", "copy", "cue"))
                  and not protect, "仅可标记无文案、无声音事件、未保护的中间情境或解释镜头")
        length = r["end"] - r["start"]
        if idea and idea in seen:
            cuts.append(dict(original=r["n"], idea=idea, frames=length, removed=automatic and opted))
            if automatic and opted:
                continue
        seen.add(idea)
        kept.append(dict(r, idea=idea, original=r["n"], n=len(kept)+1, start=cursor, end=cursor+length))
        cursor += length
    return kept, cuts


def evaluate(data, *, planned=False):
    """Review one cut. All time intervals are half-open, in output frames."""
    check(isinstance(data, dict), "观测数据应为对象")
    check("fps" in data and "frames" in data, "缺少帧率 fps 或总帧数 frames")
    fps, total = data["fps"], data["frames"]
    check(type(fps) in (float, int) and math.isfinite(fps) and fps > 0
          and type(total) is int and total > 0, "帧率与总帧数须为正数")
    notes = []

    def frame(f):
        check(type(f) is int and 0 <= f < total, "事件须为片内帧号")
        return f

    def ranges(items):
        merged = []
        for a, b in sorted(parse_spans(items, 0, total, "可读区间超出画面")):
            if merged and a <= merged[-1][1]:
                merged[-1][1] = max(b, merged[-1][1])
            else:
                merged.append([a, b])
        return merged

    for key, label, deadline in [('identity', '产品辨识', 3), ('value', '客户价值', 5), ('peak', '视觉高潮', None)]:
        if data.get(key) is None:
            notes.append(label+"尚未标注")
        else:
            at = frame(data[key])
            if deadline and at >= fps*deadline:
                notes.append(f"{label}到第 {deadline} 秒仍未建立，请复核")

    need, claim = data.get("required"), data.get("claim")
    check(isinstance(claim, str) and claim.strip() and isinstance(need, list) and need
          and all(isinstance(x, str) and x.strip() for x in need) and len(set(need)) == len(need),
          "需要主张 claim 和不重复的必读字段 required")
    hold = data.get("hold_s", 1.5)
    check(type(hold) in (float, int) and math.isfinite(hold) and hold > 0, "hold_s 须为正数")
    length = math.ceil(fps*hold - 1e-9)
    proofs = data.get("proofs", [])
    check(isinstance(proofs, list), "proofs 应为数组")
    windows = []
    for proof in proofs:
        check(isinstance(proof, dict) and "range" in proof, "证据项格式错误，需含 range")
        a, b = ranges([proof["range"]])[0]
        if (proof.get("claim") != claim or proof.get("kind") not in ("capture", "screen", "photo")
                or not proof.get("source") or (not planned and proof.get("checked") is not True)):
            notes.append("有证据的主张、来源、核对状态或素材类型不符，未计入")
            continue
        readable = proof.get("readable", {})
        check(isinstance(readable, dict), "proofs.readable 应为对象")
        common = [[a, b]]
        for name in need:
            spans = ranges(readable.get(name, []))
            if not spans:
                notes.append(f"未标注可读字段 · {name}")
            common = [[max(x, u), min(y, v)] for x, y in common for u, v in spans
                      if max(x, u) < min(y, v)]
        windows.extend([x, y] for x, y in common if y-x >= length)
    first = min(windows)[0] if windows else None
    end = first+length if windows else None
    if not windows:
        notes.append("没有同一来源、同一镜头内连续可读的主张证据")
    elif end > 8*fps:
        notes.append("前 8 秒不足以读完主张证据，前移或简化画面")

    tasks = data.get("reading", [])
    check(isinstance(tasks, list), "reading 应为数组")
    reading = []
    for task in tasks:
        check(isinstance(task, dict) and "name" in task and "kind" in task and "windows" in task,
              "观看任务需包含 name、kind 和 windows")
        name, kind = task["name"], task["kind"]
        check(isinstance(name, str) and name.strip() and kind in READ_SECONDS, "检查观看任务名称和类型")
        seconds = task.get("seconds", READ_SECONDS[kind])
        shifts = task.get("shifts", 0)
        check(type(seconds) in (float, int) and math.isfinite(seconds) and seconds > 0
              and type(shifts) is int and shifts >= 0, "检查观看时间和视线转移次数")
        minimum = math.ceil(fps*(seconds+0.3*shifts) - 1e-9)
        check(isinstance(task["windows"], list), "观看区间应为数组")
        spans = ranges(task["windows"])
        available = max((b-a for a, b in spans), default=0)
        missing = max(0, minimum-available)
        reading.append(dict(name=name, kind=kind, available_frames=available,
                            min_frames=minimum, missing_frames=missing))
        if missing:
            notes.append(f"观看任务 · {name} · 连续时间缺 {missing} 帧，先减少焦点或拆分，再考虑延长")

    sync = []
    check(type(data.get("silent")) is bool, "silent 应为布尔值")
    events = data.get("hits", [])
    check(isinstance(events, list), "hits 应为数组")
    if data["silent"]:
        check(not events, "静音版不可含卡点，请独立检查视觉节奏")
    else:
        tol = data.get("tolerance", 2)
        check(type(tol) is int and tol >= 0, "tolerance 应为非负帧数")
        for h in events:
            check(isinstance(h, dict) and "name" in h and "picture" in h and "sound" in h,
                  "卡点需包含 name、picture 和 sound")
            name, offset = h["name"], h.get("offset", 0)
            check(isinstance(name, str) and name.strip() and type(offset) is int, "检查卡点名称和预设偏移帧")
            delta = frame(h["picture"]) - frame(h["sound"]) - offset
            sync.append(dict(name=name, drift=delta, ms=round(delta*1000/fps, 1)))
            if abs(delta) > tol:
                notes.append(f"卡点偏差 · {name} · {delta:+d} 帧")
        if not events:
            notes.append("缺少声音与动作落点")
        elif data.get("peak") is not None and data["peak"] not in [h["picture"] for h in events]:
            notes.append("视觉高潮缺少配对落点，请标出声音事件或停拍")
    return dict(first_readable=first, hold_complete=end, sync=sync, notes=notes, reading=reading,
                stage="plan" if planned else "observations", status="manual_review")


def from_plan(pace, rows, assets, fps, silent):
    """Bind reader annotations to actual selected source and final cut boundaries."""
    if "silent" in pace:
        check(type(pace["silent"]) is bool and pace["silent"] == silent, "pace.silent 与版本 soundtrack 冲突")
    readable_map = pace.get("readable", {})
    check(isinstance(readable_map, dict), "readable 应为以原镜号为键的对象")
    proof_originals = {str(r["original"]) for r in rows if r["role"] in ("proof", "result")}
    for shot_key in readable_map:
        check(shot_key in proof_originals, f"readable 引用了不存在、已删除或非证据镜头 {shot_key}")
    proofs = []
    for r in rows:
        if r["role"] not in ("proof", "result"):
            continue
        asset = assets[r["asset"]]
        reading = readable_map.get(str(r["original"]), {})
        check(isinstance(reading, dict), f"镜头 {r['original']} 的 readable 应为对象")
        proofs.append(dict(source=r["asset"], kind=asset["kind"], checked=False,
                           claim=asset.get("supports"), range=[r["start"], r["end"]], readable=reading))
    selected = {r["original"]: r for r in rows}
    tasks = pace.get("reading", [])
    check(isinstance(tasks, list), "reading 应为数组")
    for task in tasks:
        check(isinstance(task, dict) and "shot" in task and "windows" in task, "观看任务需包含 shot 和 windows")
        shot = task["shot"]
        check(type(shot) is int and shot in selected, "观看任务引用了已删除或不存在的镜头")
        row = selected[shot]
        parse_spans(task["windows"], row["start"], row["end"], "观看区间超出精剪后的对应镜头")
    return dict(pace, fps=fps, frames=rows[-1]["end"], silent=silent, proofs=proofs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations", type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.observations.read_text(encoding="utf-8-sig"))
        result = evaluate(data)
    except (OSError, KeyError, TypeError, ValueError, AttributeError, OverflowError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
