"""look.py — 그래프의 모양(D77 b): 종류 · 값(변환) · 축 둘 · 범위 · 범례 · 기준선 · 전망 구간.

그래프 객체는 '사람이 정한 것'만 갖는다(`look` 사전 — 비어 있으면 모두 자동). 그리는 데 쓸 것은 `resolve` 가 한 번에 풀어
내고(`Plot`), vega-lite(문서·화면)와 plotly(노트북·보고서)는 같은 `Plot` 을 옮겨 적기만 한다. 색·글꼴은 다루지 않는다 —
사람이 Lectern 에서 고른다.

    look = {"transform": "yoy", "base": "2015Q1",
            "set": {"R": {"axis": "right", "kind": "bar", "transform": "level"}},
            "left": {"title": "%", "range": [0, None], "scale": "log"}, "right": {...},
            "legend": "right", "lines": [{"at": "2020Q1", "text": "충격"}, {"value": 2.0, "axis": "left", "text": "목표"}],
            "forecast": "2020Q1"}
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

KINDS = {"line": "선", "bar": "막대", "stacked": "쌓은 막대", "area": "영역", "point": "점"}
SERIES_KINDS = ("line", "bar", "area", "point")                      # 시리즈 하나에 정할 수 있는 것('쌓은 막대'는 여럿의 모양)
TRANSFORMS = {"level": "수준", "log": "로그", "diff": "차분", "pct": "전기 대비 %", "yoy": "전년 같은 기 대비 %", "index": "지수(기준 = 100)"}
AXES = {"left": "왼쪽", "right": "오른쪽"}
SCALES = {"linear": "보통", "log": "로그"}
LEGENDS = {"bottom": "아래", "top": "위", "right": "오른쪽", "none": "없음"}
NEW_KINDS = ("area", "point")                                        # 형식 판 3 부터 있는 종류
_KEYS = ("transform", "base", "set", "left", "right", "legend", "lines", "forecast")
NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")                       # 객체 이름
_YEAR_LAG = {"A": 1, "Q": 4, "M": 12}


# ---------------------------------------------------------------------------
# 글 ↔ 모양 (명령줄의 선택지와 폼의 칸)
# ---------------------------------------------------------------------------
def parse_range(text: Any, what: str = "축 범위") -> List[Optional[float]]:
    """'0:100' · '0:' · ':100' → [처음, 끝] (빈 쪽은 None — 자동)."""
    s = str(text).strip()
    if s.count(":") != 1:
        raise ValueError(f"{what}는 '처음:끝' 으로 적습니다(예: 0:100 · 0: · :100) — 받은 것: {s}")
    out: List[Optional[float]] = []
    for part in s.split(":"):
        part = part.strip()
        if not part:
            out.append(None)
            continue
        try:
            v = float(part)
        except ValueError:
            raise ValueError(f"{what}의 '{part}' 는 수가 아닙니다") from None
        if not np.isfinite(v):
            raise ValueError(f"{what}의 '{part}' 는 쓸 수 없는 수입니다")
        out.append(v)
    if out == [None, None]:
        raise ValueError(f"{what}가 비었습니다 — 자동으로 두려면 적지 않습니다")
    if None not in out and out[0] >= out[1]:
        raise ValueError(f"{what}의 처음({num(out[0])})이 끝({num(out[1])})보다 작아야 합니다")
    return out


def range_text(r) -> str:
    return ":".join("" if v is None else num(v) for v in r)


def num(v: float) -> str:
    """짧은 수 글(1 · 0.25 · 1234.5) — 다시 읽으면 같은 수."""
    s = repr(float(v))
    return s[:-2] if s.endswith(".0") else s


def parse_words(text: str) -> Dict[str, str]:
    """'right level bar' → {"axis": "right", "transform": "level", "kind": "bar"} — 낱말마다 뜻이 하나라 차례는 상관없다."""
    out: Dict[str, str] = {}
    for w in str(text).replace(",", " ").split():
        k = w.lower()
        key = "axis" if k in AXES else "kind" if k in SERIES_KINDS else "transform" if k in TRANSFORMS else None
        if key is None:
            more = " — 쌓은 막대는 그래프 전체의 모양입니다(--kind stacked)" if k == "stacked" else ""
            raise ValueError(f"모르는 모양 '{w}'{more} (축 {' · '.join(AXES)} / 모양 {' · '.join(SERIES_KINDS)} / 값 {' · '.join(TRANSFORMS)})")
        if key in out:
            raise ValueError(f"'{out[key]}' 와 '{w}' 는 함께 쓸 수 없습니다")
        out[key] = k
    return out


def words_text(d: Dict[str, str]) -> str:
    return " ".join(d[k] for k in ("axis", "kind", "transform") if d.get(k))


def _period(wf, token: Any, what: str) -> str:
    try:
        return wf._label(wf.index[wf._index_of(str(token).strip())])
    except (ValueError, KeyError, IndexError) as e:
        raise ValueError(f"{what} '{token}' — {e.args[0] if e.args else e}") from None


def parse_line(wf, text: Any) -> dict:
    """기준선 한 줄 — '2020Q1=충격'(세로) · '2=목표'(가로) · 'right:2'(오른쪽 축의 가로). 네 자리 해는 기간으로 읽는다."""
    head, _, label = str(text).partition("=")
    head, label = head.strip(), label.strip()
    axis = None
    a, sep, rest = head.partition(":")
    if sep:
        if a.strip().lower() not in AXES:
            raise ValueError(f"기준선 '{text}' — ':' 앞에는 축(left · right)을 적습니다")
        axis, head = a.strip().lower(), rest.strip()
    if not head:
        raise ValueError(f"기준선 '{text}' — 기간(2020Q1)이나 값(0)을 적습니다")
    value = None
    if axis or not (len(head) == 4 and head.isdigit()):
        try:
            value = float(head)
        except ValueError:
            pass
    if value is None:
        if axis:
            raise ValueError(f"기준선 '{text}' — 축에 긋는 선은 값(수)이어야 합니다")
        out: dict = {"at": _period(wf, head, "기준선의 기간")}
    else:
        if not np.isfinite(value):
            raise ValueError(f"기준선 '{text}' — 쓸 수 없는 수입니다")
        out = {"value": value, "axis": axis or "left"}
    if label:
        out["text"] = label
    return out


def line_text(ln: dict) -> str:
    head = ln["at"] if "at" in ln else ("right:" if ln.get("axis") == "right" else "left:" if len(num(ln["value"])) == 4 else "") + num(ln["value"])
    return head + (f"={ln['text']}" if ln.get("text") else "")


def clean(look: Optional[dict]) -> dict:
    """빈 칸을 뺀 모양 — 정한 것만 남긴다(모르는 열쇠는 오류). 열쇠의 차례는 늘 같다."""
    if not isinstance(look or {}, dict):
        raise ValueError("그래프의 모양(look)은 사전입니다")
    look = dict(look or {})
    shapes = {"set": dict, "left": dict, "right": dict, "lines": (list, tuple)}
    wrong = [k for k, v in look.items() if v and not isinstance(v, shapes.get(k, str))]
    wrong += [f"set {n}" for n, d in (look.get("set") or {}).items() if not isinstance(d, dict)] if "set" not in wrong else []
    if "lines" not in wrong and not all(isinstance(x, dict) for x in look.get("lines") or []):
        wrong.append("lines")
    for k in ("left", "right"):
        r = (look.get(k) or {}).get("range") if k not in wrong else None
        if r and not (isinstance(r, (list, tuple)) and len(r) == 2 and all(x is None or isinstance(x, (int, float)) for x in r)):
            wrong.append(f"{k} 의 range")
    unknown = [k for k in look if k not in _KEYS]
    if unknown:
        raise ValueError(f"모르는 모양 칸: {', '.join(map(str, unknown))} (있는 것: {', '.join(_KEYS)})")
    if wrong:
        raise ValueError(f"모양 칸의 꼴이 틀렸습니다: {', '.join(wrong)}")
    out: dict = {}
    for k in _KEYS:
        v = look.get(k)
        if k == "set":
            v = {str(n): {q: d[q] for q in ("axis", "kind", "transform") if d.get(q)} for n, d in (v or {}).items()}
            v = {n: d for n, d in v.items() if d}
        elif k in ("left", "right"):
            v = {q: (v or {})[q] for q in ("title", "range", "scale") if (v or {}).get(q)}
        elif k == "lines":
            v = [dict(x) for x in (v or [])]
        if v:
            out[k] = v
    return out


def check(wf, columns: List[str], kind: str, look: dict) -> dict:
    """모양을 자료에 비추어 본다 — 이름·기간은 파일의 표기로 맞추고, 그릴 수 없는 것은 까닭과 함께 ValueError."""
    if kind not in KINDS:
        raise ValueError(f"그래프 kind는 {' · '.join(KINDS)} 중 하나입니다(받은 값 {kind!r})")
    out = clean(look)
    by = {str(c).lower(): str(c) for c in columns}
    if out.get("transform") and out["transform"] not in TRANSFORMS:
        raise ValueError(f"모르는 값(변환) '{out['transform']}' ({' · '.join(TRANSFORMS)})")
    fixed = {}
    for n, d in out.get("set", {}).items():
        c = by.get(str(n).lower())
        if c is None:
            raise ValueError(f"'{n}' 은(는) 이 그래프의 시리즈가 아닙니다 (있는 것: {', '.join(by.values())})")
        for q, table in (("axis", AXES), ("kind", SERIES_KINDS), ("transform", TRANSFORMS)):
            if d.get(q) and d[q] not in table:
                raise ValueError(f"{c}: 모르는 {q} '{d[q]}' ({' · '.join(table)})")
        fixed[c] = d
    if fixed:
        out["set"] = {c: fixed[c] for c in by.values() if c in fixed}
    for side in ("left", "right"):
        d = out.get(side) or {}
        if d.get("scale") and d["scale"] not in SCALES:
            raise ValueError(f"{AXES[side]} 축: 모르는 눈금 '{d['scale']}' ({' · '.join(SCALES)})")
        if d.get("range"):
            d["range"] = parse_range(range_text(d["range"]), f"{AXES[side]} 축 범위")
    if out.get("legend") and out["legend"] not in LEGENDS:
        raise ValueError(f"모르는 범례 자리 '{out['legend']}' ({' · '.join(LEGENDS)})")
    for k, what in (("base", "지수의 기준 기간"), ("forecast", "전망의 처음")):
        if out.get(k):
            out[k] = _period(wf, out[k], what)
    lines = []
    for ln in out.get("lines", []):
        if "at" in ln:
            lines.append({**ln, "at": _period(wf, ln["at"], "기준선의 기간")})
        elif "value" in ln and ln.get("axis", "left") in AXES:
            lines.append({**ln, "value": float(ln["value"]), "axis": ln.get("axis", "left")})
        else:
            raise ValueError(f"기준선은 기간(at)이나 값(value)이 있어야 합니다: {ln}")
    if lines:
        out["lines"] = lines
    return out


# ---------------------------------------------------------------------------
# 풀기 — 그릴 것 한 벌
# ---------------------------------------------------------------------------
@dataclass
class Plot:
    """그릴 것 한 벌 — 자동으로 정한 것까지 모두 채운 모양. vega · plotly 가 이것만 본다."""

    labels: List[str]                 # 기간
    series: List[dict]                # name · label · kind · axis · transform · values(결측 None)
    axes: Dict[str, dict]             # 쓰는 축만: title · range(정한 것) · scale · zero · span(자료의 범위)
    legend: str
    lines: List[dict] = field(default_factory=list)
    forecast: Optional[str] = None
    stacked: bool = False
    auto: Dict[str, Any] = field(default_factory=dict)      # 자동으로 정한 값(폼의 '자동 — …')
    unseen: List[str] = field(default_factory=list)         # 그리라고 했지만 이 구간에 보이지 않는 것


def transformed(wf, col: str, how: str, base: Optional[int]) -> np.ndarray:
    """시리즈 하나를 바꾼 값(파일 전체 구간 — 시차가 그래프의 처음에서 끊기지 않게)."""
    x = wf.data[col].to_numpy(dtype=float)
    if how == "level":
        return x
    with np.errstate(all="ignore"):
        if how == "log":
            y = np.where(x > 0, np.log(np.where(x > 0, x, 1.0)), np.nan)
        elif how == "index":
            y = x / x[base] * 100 if base is not None else np.full(len(x), np.nan)
        else:
            lag = _YEAR_LAG.get(wf.freq, 1) if how == "yoy" else 1
            prev = np.concatenate([np.full(min(lag, len(x)), np.nan), x[:-lag] if lag < len(x) else x[:0]])
            y = x - prev if how == "diff" else (x / prev - 1) * 100
    return np.where(np.isfinite(y), y, np.nan)


def resolve(wf, columns: List[str], kind: str, look: dict, start=None, end=None) -> Plot:
    """모양을 풀어 그릴 것 한 벌로 — 정하지 않은 것은 여기서 자동으로 정한다. 그릴 수 없으면 까닭과 함께 ValueError."""
    look = check(wf, columns, kind, look)
    s0, e0 = wf._bounds(start, end)
    labels = [wf._label(t) for t in wf.index[s0:e0 + 1]]
    all_kind = "bar" if kind == "stacked" else kind
    whole = look.get("transform", "level")
    base = wf._index_of(look["base"]) if look.get("base") else None
    series: List[dict] = []
    unseen: List[str] = []
    base_auto = None
    for c in columns:
        own = look.get("set", {}).get(c, {})
        how = own.get("transform", whole)
        b = base
        if how == "index":
            x = wf.data[c].to_numpy(dtype=float)
            if b is None:                                           # 자동 — 그래프 구간에서 값이 처음 있는 기간
                ok = [i for i in range(s0, e0 + 1) if np.isfinite(x[i]) and x[i] != 0]
                b = ok[0] if ok else None
                base_auto = base_auto or (wf._label(wf.index[b]) if b is not None else None)
            elif not np.isfinite(x[b]) or x[b] == 0:
                raise ValueError(f"지수의 기준 {look['base']} 에 {c} 의 값이 없거나 0 입니다 — 다른 기간을 고르세요")
        whole_y = transformed(wf, c, how, b)
        y = whole_y[s0:e0 + 1]
        if not np.isfinite(y).any():
            at = np.flatnonzero(np.isfinite(whole_y))
            unseen.append(f"{c}(값은 {wf._label(wf.index[at[0]])}~{wf._label(wf.index[at[-1]])})" if len(at) else f"{c}(값이 없음)")
        series.append({"name": c, "kind": own.get("kind", all_kind), "axis": own.get("axis", "left"), "transform": how,
                       "stack": kind == "stacked" and "kind" not in own,
                       "values": [float(v) if np.isfinite(v) else None for v in y]})
    hows = {side: {s["transform"] for s in series if s["axis"] == side} for side in AXES}
    for s in series:                                                # 한 축에 값이 섞이면 이름에, 같으면 축 제목에
        mark = TRANSFORMS[s["transform"]] if len(hows[s["axis"]]) > 1 and s["transform"] != "level" else None
        s["label"] = s["name"] + (f" ({mark})" if mark else "")
    axes: Dict[str, dict] = {}
    for side in ("left", "right"):
        mine = [s for s in series if s["axis"] == side]
        if not mine:
            continue
        d = look.get(side, {})
        vals = [v for s in mine for v in s["values"] if v is not None]
        filled = any(s["kind"] in ("bar", "area") for s in mine)
        scale = d.get("scale", "linear")
        if scale == "log":
            if filled:
                raise ValueError(f"{AXES[side]} 축: 막대와 영역은 0 에서 시작하므로 로그 눈금을 쓸 수 없습니다")
            low = min(vals) if vals else 1.0
            if low <= 0:
                who = next(s["name"] for s in mine if any(v is not None and v <= 0 for v in s["values"]))
                raise ValueError(f"{AXES[side]} 축: {who} 에 0 이하의 값이 있어 로그 눈금을 쓸 수 없습니다")
            if d.get("range") and any(v is not None and v <= 0 for v in d["range"]):
                raise ValueError(f"{AXES[side]} 축: 로그 눈금의 범위는 0 보다 커야 합니다")
        one = {s["transform"] for s in mine}
        units = {(wf._meta.get(s["name"]) or {}).get("unit") for s in mine}
        auto = TRANSFORMS[next(iter(one))] if len(one) == 1 and one != {"level"} else (next(iter(units)) if one == {"level"} and len(units) == 1 else None)
        axes[side] = {"title": d.get("title") or auto, "auto_title": auto, "range": d.get("range"), "scale": scale, "zero": filled,
                      "span": [min(vals), max(vals)] if vals else None}
    if "right" in axes and "left" in axes:
        for s in series:
            if s["axis"] == "right":
                s["label"] += " (오른쪽)"
    lines = []
    for ln in look.get("lines", []):
        if "at" in ln:
            if ln["at"] in labels:                                  # 구간 밖의 기준선은 그리지 않는다
                lines.append(ln)
            else:
                unseen.append(f"기준선 {line_text(ln)}")
        elif ln["axis"] in axes:
            lines.append(ln)
        else:
            raise ValueError(f"기준선 {line_text(ln)} — {AXES[ln['axis']]} 축을 쓰는 시리즈가 없습니다")
    fc = None
    if look.get("forecast"):
        i = wf._index_of(look["forecast"])
        fc = labels[max(i - s0, 0)] if i <= e0 else None
        if fc is None:
            unseen.append(f"전망의 처음 {look['forecast']}")
    legend = look.get("legend") or ("bottom" if len(series) > 1 else "none")
    return Plot(labels, series, axes, legend, lines, fc, kind == "stacked",
                {"base": base_auto, "start": labels[0], "end": labels[-1]}, unseen)


def sentence(p: Plot, kind: str) -> str:
    """모양을 한 문장으로 — 차트를 그리지 못하는 화면과 명령줄에."""
    hows = {s["transform"] for s in p.series}
    names = []
    for s in p.series:
        marks = (["오른쪽 축"] if s["axis"] == "right" and len(p.axes) == 2 else []) + ([TRANSFORMS[s["transform"]]] if len(hows) > 1 else [])
        names.append(s["name"] + (f"({', '.join(marks)})" if marks else ""))
    how = f", {TRANSFORMS[next(iter(hows))]}" if len(hows) == 1 and hows != {"level"} else ""
    more = (f" 전망은 {p.forecast} 부터." if p.forecast else "") + (f" 기준선 {len(p.lines)}개." if p.lines else "")
    return f"{KINDS[kind]} 차트 — {' · '.join(names)}{how}, {p.labels[0]}~{p.labels[-1]}.{more}" + (f" {hidden(p)}" if p.unseen else "")


def hidden(p: Plot) -> str:
    """그리라고 했지만 이 구간에 보이지 않는 것 한 문장 — 없으면 빈 글."""
    return f"이 구간({p.labels[0]}~{p.labels[-1]})에 보이지 않는 것: {' · '.join(p.unseen)}." if p.unseen else ""


# ---------------------------------------------------------------------------
# vega-lite
# ---------------------------------------------------------------------------
def _short(v: Optional[float]) -> Optional[float]:
    return None if v is None else float(f"{v:.7g}")


def vega(p: Plot, height: int = 260) -> dict:
    """vega-lite 그림 정의 — 자료는 맨 위의 values 하나이고, 층은 그것을 걸러 쓴다(가로축이 한 벌이라 기간의 차례가 어긋나지 않는다)."""
    rows = [{"기간": lab, "시리즈": s["label"], "값": _short(s["values"][i])} for i, lab in enumerate(p.labels) for s in p.series]
    names = [s["label"] for s in p.series]
    first = names[0]
    x = {"field": "기간", "type": "ordinal", "sort": None, "title": None, "axis": {"labelOverlap": True}}
    legend = None if p.legend == "none" else {"orient": p.legend}
    colour = {"field": "시리즈", "type": "nominal", "title": None, "scale": {"domain": names}, "legend": legend} if len(names) > 1 else None

    def y(side: str) -> dict:
        a = p.axes[side]
        scale: dict = {"type": "log"} if a["scale"] == "log" else {"zero": bool(a["zero"])}
        lo, hi = a["range"] or (None, None)
        if lo is not None and hi is not None:
            scale["domain"] = [lo, hi]
        elif lo is not None:
            scale["domainMin"] = lo
        elif hi is not None:
            scale["domainMax"] = hi
        enc = {"field": "값", "type": "quantitative", "title": a["title"], "scale": scale}
        if side == "right":
            enc["axis"] = {"orient": "right", **({"grid": False} if "left" in p.axes else {})}
        return enc

    def only(series_names: List[str], *more) -> List[dict]:
        out = [{"filter": {"field": "시리즈", "oneOf": series_names}}] if len(series_names) < len(names) else []
        return out + list(more)

    def layer(mark: dict, enc: dict, transform: List[dict]) -> dict:
        return {**({"transform": transform} if transform else {}), "mark": mark, "encoding": enc}

    def at(label: str) -> dict:
        return {"filter": {"field": "기간", "equal": label}}

    sides = []
    order = sorted(p.axes, key=lambda k: not p.axes[k]["zero"])       # 막대·영역이 있는 축을 뒤에 깔아 선을 가리지 않게
    back = {**x, "scale": {"domain": list(p.labels)}}                # 층마다 거른 자료라 전망 구간의 두 기간이 축의 처음으로 오지 않게
    if any(s["kind"] == "bar" for s in p.series):
        back["scale"].update({"paddingInner": 0.1, "paddingOuter": 0.05})
    for side in order:
        ye = y(side)
        clip = {"clip": True} if p.axes[side]["range"] else {}
        groups: Dict[Tuple[str, bool], List[str]] = {}
        for s in p.series:
            if s["axis"] == side:
                groups.setdefault((s["kind"], s["stack"]), []).append(s["label"])
        layers = []
        if side == order[0] and p.forecast:                         # 전망 구간 — 맨 뒤에 옅게
            layers.append(layer({"type": "rect", "opacity": 0.1}, {"x": {**back, "bandPosition": 0}, "x2": {"field": "끝", "bandPosition": 1}},
                                [{"filter": {"field": "시리즈", "equal": first}}, at(p.forecast), {"calculate": f"'{p.labels[-1]}'", "as": "끝"}]))
        for (kind, stack), members in sorted(groups.items(), key=lambda g: ("bar", "area", "line", "point").index(g[0][0])):
            enc = {"x": x, "y": dict(ye), **({"color": colour} if colour else {})}
            mark = {"line": {"type": "line"}, "bar": {"type": "bar"}, "area": {"type": "area", "line": True, "fillOpacity": 0.3},
                    "point": {"type": "point", "filled": True}}[kind]
            if kind == "bar" and len(members) > 1:
                if stack:
                    enc["y"]["stack"] = "zero"
                else:
                    enc["xOffset"] = {"field": "시리즈", "scale": {"domain": members}}
                    enc["y"]["stack"] = None
            elif kind == "area":
                enc["y"]["stack"] = None
            layers.append(layer({**mark, **clip}, enc, only(members)))
        for ln in p.lines:
            one = {"filter": {"field": "시리즈", "equal": first}}
            if "at" in ln and side == order[-1]:
                cut = [one, at(ln["at"])]
                layers.append(layer({"type": "rule", "strokeDash": [4, 3]}, {"x": x}, cut))
                if ln.get("text"):
                    layers.append(layer({"type": "text", "align": "left", "baseline": "top", "dx": 4}, {"x": x, "y": {"value": 2}, "text": {"value": ln["text"]}}, cut))
            elif "value" in ln and ln["axis"] == side:
                cut = [one, at(p.labels[-1]), {"calculate": num(ln["value"]), "as": "값"}]
                layers.append(layer({"type": "rule", "strokeDash": [4, 3]}, {"y": dict(ye)}, cut))
                if ln.get("text"):
                    layers.append(layer({"type": "text", "align": "right", "baseline": "bottom", "dy": -3}, {"x": {"value": "width"}, "y": dict(ye), "text": {"value": ln["text"]}}, cut))
        sides.append(layers)
    spec: dict = {"height": height, "width": "container", "data": {"values": rows}}
    if len(sides) == 2:
        return {**spec, "layer": [{"layer": ls} for ls in sides], "resolve": {"scale": {"y": "independent"}}}
    if len(sides[0]) == 1:
        return {**spec, **sides[0][0]}
    return {**spec, "layer": sides[0]}


# ---------------------------------------------------------------------------
# plotly (노트북 · 실행 보고서)
# ---------------------------------------------------------------------------
def plotly(p: Plot, x: List[str], layout: dict) -> dict:
    """plotly.js 그림 정의 — layout 은 늘 쓰는 바탕(GraphOutput 의 것)에 모양을 얹는다. x 는 날짜 글(기간의 첫날)."""
    layout = {**layout}
    traces = []
    for s in p.series:
        t: dict = {"type": "bar" if s["kind"] == "bar" else "scatter", "x": x, "y": s["values"], "name": s["label"]}
        if s["kind"] != "bar":
            t["mode"] = "markers" if s["kind"] == "point" else "lines"
        if s["kind"] == "area":
            t["fill"] = "tozeroy"
        if s["axis"] == "right":
            t["yaxis"] = "y2"
        traces.append(t)
    if p.stacked:
        layout["barmode"] = "relative"
    for side, key in (("left", "yaxis"), ("right", "yaxis2")):
        a = p.axes.get(side)
        if a is None:
            continue
        ax = dict(layout.get("yaxis") or {}) if side == "left" or "left" not in p.axes else {"showgrid": False}
        if side == "right":
            ax.update({"side": "right"}, **({"overlaying": "y"} if "left" in p.axes else {}))
        if a["title"]:
            ax["title"] = {"text": a["title"]}
        if a["scale"] == "log":
            ax["type"] = "log"
        if a["range"]:
            lo, hi = (v if v is not None else a["span"][i] for i, v in enumerate(a["range"]))
            ax["range"] = [float(np.log10(v)) for v in (lo, hi)] if a["scale"] == "log" else [lo, hi]
        layout[key] = ax
    layout["showlegend"] = p.legend != "none"
    layout["legend"] = {"right": {"orientation": "v"}, "top": {"orientation": "h", "y": 1.1}}.get(p.legend, {"orientation": "h"})
    pos = dict(zip(p.labels, x))
    shapes, notes = [], []
    if p.forecast:
        shapes.append({"type": "rect", "xref": "x", "yref": "paper", "x0": pos[p.forecast], "x1": x[-1], "y0": 0, "y1": 1,
                       "opacity": 0.1, "layer": "below", "line": {"width": 0}, "fillcolor": "#888888"})
    for ln in p.lines:
        dash = {"line": {"dash": "dash", "width": 1}}
        if "at" in ln:
            shapes.append({"type": "line", "xref": "x", "yref": "paper", "x0": pos[ln["at"]], "x1": pos[ln["at"]], "y0": 0, "y1": 1, **dash})
            if ln.get("text"):
                notes.append({"xref": "x", "yref": "paper", "x": pos[ln["at"]], "y": 1, "xanchor": "left", "showarrow": False, "text": ln["text"]})
        else:
            yref = "y2" if ln["axis"] == "right" else "y"
            shapes.append({"type": "line", "xref": "paper", "yref": yref, "x0": 0, "x1": 1, "y0": ln["value"], "y1": ln["value"], **dash})
            if ln.get("text"):
                notes.append({"xref": "paper", "yref": yref, "x": 1, "y": ln["value"], "xanchor": "right", "yanchor": "bottom", "showarrow": False, "text": ln["text"]})
    if shapes:
        layout["shapes"] = shapes
    if notes:
        layout["annotations"] = notes
    return {"data": traces, "layout": layout}
