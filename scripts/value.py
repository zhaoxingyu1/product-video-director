"""Review one customer promise against the selected cut. No network or media access."""
from decimal import Decimal, ROUND_HALF_UP, localcontext
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


def label(obj, key):
    s = obj.get(key)
    require(isinstance(s, str) and s.strip(), f"value 需要非空文本 {key}")
    return s.strip()


def number(n):
    require(type(n) in (float, int), "指标须为有限数字")
    x = Decimal(str(n))
    require(x.is_finite(), "指标须为有限数字")
    return x


def fmt(x):
    return format(x, "f")


def compare(pair, blockers):
    """One common scope, two explicitly named sources, one unit per metric."""
    require(isinstance(pair, dict), "comparison 应为对象")
    label(pair, "scope")
    label(pair, "difference")
    sides = []
    for k in ("baseline", "alternative"):
        side = pair.get(k)
        require(isinstance(side, dict), f"comparison 缺少对象 {k}")
        label(side, "origin")
        sides.append(side)
    require(label(sides[0], "name") != label(sides[1], "name"), "两个参照须可区分")
    if pair.get("comparable") is not True:
        blockers.append("比较范围、来源或条件待核实，先展示单项事实")
    metrics = pair.get("metrics")
    require(isinstance(metrics, dict) and metrics, "比较需登记同口径指标")
    results = {}
    for name, m in metrics.items():
        require(isinstance(name, str) and name.strip(), "需要指标名称")
        require(isinstance(m, dict) and "a" in m and "b" in m, f"指标 {name} 需包含对象及 a、b 数值")
        unit, source = label(m, "unit"), label(m, "source")
        a, b = number(m["a"]), number(m["b"])
        with localcontext() as ctx:
            ctx.prec = max(40, len(str(m["a"])) + len(str(m["b"])) + 12,
                           abs(a.adjusted()-b.adjusted())+50)
            delta = b-a
            delta = delta if delta else abs(delta)
            row = dict(a=fmt(a), b=fmt(b), unit=unit, source=source, delta=fmt(delta),
                       delta_unit="个百分点" if unit == "%" else unit, relative_pct=None)
            if a > 0 and b >= 0 and unit != "%":
                pct = (delta*100/a).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
                row["relative_pct"] = fmt(pct if pct else abs(pct))
        results[name] = row
    require(label(pair, "primary") in results, "主指标没有对应依据")
    statements = pair.get("statements", [])
    require(isinstance(statements, list), "statements 应为数组")
    for statement in statements:
        require(isinstance(statement, dict) and "value" in statement, "statements 各项须为含 value 的对象")
        key, form = label(statement, "metric"), label(statement, "form")
        require(form in ("delta", "relative_pct"), "只支持差值或相对变化")
        result = results.get(key)
        if result is None:
            blockers.append(f"{key} 未登记，不可从其他指标推算")
            continue
        expected = result[form]
        unit = result["delta_unit"] if form == "delta" else "%"
        if (expected is None or label(statement, "unit") != unit
                or number(statement["value"]) != Decimal(expected)):
            blockers.append(f"{key} 的方向、数值、单位或分母不支持此表述")
    return results


def review(spec, rows, assets, video_extensions, timing=None):
    """Shared across physical products, software, creative tools and services."""
    require(isinstance(spec, dict), "value 应为对象")
    for key in ("motivation", "selection", "objection", "boundary", "next_step", "claim"):
        label(spec, key)
    continuous = spec.get("continuous", False)
    require(type(continuous) is bool, "continuous 应为布尔值")
    blockers, notes = [], []
    claim = label(spec, "claim")
    evidence = spec.get("evidence")
    require(isinstance(evidence, list) and evidence, "请指定承担主张的原始镜号")
    require(all(type(i) is int and i > 0 for i in evidence) and len(set(evidence)) == len(evidence),
            "证据镜号须为不重复正整数")
    lookup = {r["original"]: r for r in rows}
    for i in evidence:
        r = lookup.get(i)
        if not r or r["role"] not in ("result", "proof"):
            blockers.append(f"原镜 {i} 未保留为依据或结果")
            continue
        asset = assets[r["asset"]]
        if asset["kind"] not in ("screen", "capture", "photo") or asset.get("supports") != claim:
            blockers.append(f"原镜 {i} 的素材类型或主张不匹配")
        if continuous and (
                asset["kind"] != "capture" or Path(r["file"]).suffix.lower() not in video_extensions):
            blockers.append(f"原镜 {i} 需连续实拍或录屏")
    if timing is not None and timing.get("claim") != claim:
        blockers.append("阅读检查与购买理由使用了不同的主张")
    if spec.get("checked") is not True:
        blockers.append("关键变化与能力边界待核实")
    comp = spec.get("comparison")
    results = compare(comp, blockers) if comp is not None else {}
    if len(results) > 1:
        notes.append("先展示一个主指标，核对其他变化是否影响选择，保留必要取舍")
    return dict(brief=spec, metrics=results, blockers=blockers, notes=notes)


def markdown(report):
    s = report["brief"]
    lines = ["## 客户为什么会在意"]
    for title, key in (("动机", "motivation"), ("选取理由", "selection"), ("可能质疑", "objection"),
                       ("表达边界", "boundary"), ("下一步", "next_step")):
        lines.append(f"- {title} · {s[key]}")
    lines.append(f'- 主张 {s["claim"]} · 对应原镜 ' + "、".join(map(str, s["evidence"])))
    if report["metrics"]:
        c = s["comparison"]
        a, b = c["baseline"], c["alternative"]
        lines.extend(["### 比较复核 · 内部使用",
                      f'- {a["name"]}（{a["origin"]}） → {b["name"]}（{b["origin"]}）',
                      f'- 共同范围 · {c["scope"]}　变化条件 · {c["difference"]}'])
        for name, item in report["metrics"].items():
            prefix = "主指标" if name == c["primary"] else "伴随指标"
            pct = item["relative_pct"]
            relative = "" if pct is None else f" · 相对变化约 {pct}%"
            lines.append(f'- {prefix} · {name} · {item["a"]} → {item["b"]} {item["unit"]} · '
                         f'差值 {item["delta"]} {item["delta_unit"]}{relative} · 依据 {item["source"]}')
        for st in c.get("statements", []):
            kind = "差值" if st["form"] == "delta" else "相对变化"
            lines.append(f'- 拟用表述 · {st["metric"]}（{kind}）· {st["value"]} {st["unit"]}')
    return lines
