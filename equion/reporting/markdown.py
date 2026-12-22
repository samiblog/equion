#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""md 렌더러 (D33) — 작업 기록의 카드(`summary.md`)·노트·보고서가 같은 모양을 쓴다.

표는 파이프 표, 차트는 ```` ```vega-lite ```` 블록(자료는 같은 폴더의 CSV — Lectern이 그린다). 출력 객체의 `.md()`도 여기를 거친다.
"""

import json
import math
from typing import Iterable, List, Optional, Sequence, Tuple

import pandas as pd


def cell(v, digits: int = 4) -> str:
    """표 칸 하나 — 숫자는 자릿수를 맞추고, 글자의 `|`·줄바꿈은 표가 깨지지 않게."""
    if v is None:
        return ""
    if isinstance(v, bool):
        return "예" if v else "아니오"
    if isinstance(v, (int,)) and not isinstance(v, bool):
        return f"{v:,}"
    if isinstance(v, float):
        if math.isnan(v):
            return "NA"
        if v != 0 and (abs(v) >= 1e6 or abs(v) < 1e-3):
            return f"{v:.{digits}e}"
        return f"{v:,.{digits}f}"
    try:
        import numpy as np
        if isinstance(v, np.integer):
            return f"{int(v):,}"
        if isinstance(v, np.floating):
            return cell(float(v), digits)
    except ImportError:  # pragma: no cover
        pass
    return str(v).replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def table(df: pd.DataFrame, index: bool = True, digits: int = 4, index_label: str = None) -> str:
    """DataFrame → 파이프 표. 빈 표는 '(없음)'."""
    if df is None or len(df) == 0:
        return "(없음)"
    cols = [str(c) for c in df.columns]
    head = ([index_label or (df.index.name or "")] if index else []) + cols
    lines = ["| " + " | ".join(cell(h) for h in head) + " |",
             "|" + "|".join("---" for _ in head) + "|"]
    for key, *row in df.itertuples(index=True, name=None):      # 열마다 자료형 그대로(정수는 정수로)
        vals = ([cell(key)] if index else []) + [cell(v, digits) for v in row]
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def kv(rows: Iterable[Tuple[str, object]]) -> str:
    """두 칸 표(항목 · 값) — 기록의 머리 정보."""
    rows = [(k, v) for k, v in rows if v not in (None, "", [])]
    lines = ["| 항목 | 값 |", "|---|---|"]
    lines += [f"| {cell(k)} | {cell(v)} |" for k, v in rows]
    return "\n".join(lines)


def bullets(items: Sequence[str]) -> str:
    """글머리 목록(없으면 '없음')."""
    return "\n".join(f"- {cell(x)}" for x in items) if items else "없음"


def _data(csv) -> dict:
    """차트 자료 — 같은 폴더의 CSV 이름(글)이면 url, 행 목록이면 차트 안에(values)."""
    return {"url": csv} if isinstance(csv, str) else {"values": list(csv)}


def keep_order(labels=None) -> dict:
    """가로축(ordinal)을 자료의 차례대로 두는 칸 — vega-lite 는 정하지 않으면 글자 차례로 늘어놓아 월이 1·10·11·12·2월이 된다.
    글자 차례가 자료의 차례와 같으면(분기·연) 빈 사전. labels 가 None(다른 파일의 자료)이면 늘 자료의 차례로 적는다."""
    if labels is None:
        return {"sort": None}
    got = list(dict.fromkeys(labels))
    try:
        return {} if got == sorted(got) else {"sort": None}
    except TypeError:
        return {"sort": None}


def _x_order(csv, x: str) -> dict:
    return keep_order(None if isinstance(csv, str) else [r.get(x) for r in csv])


def vega_line(csv, x: str, series: Sequence[str], title: str = "", height: int = 220) -> str:
    """선 차트 블록 — 같은 폴더의 CSV(넓은 표: x 열 + 시리즈 열) 또는 행 목록(차트 안에)을 vega-lite로. Lectern·vega 렌더러가 그린다."""
    spec = {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "title": title, "height": height, "width": "container",
        "data": _data(csv),
        "transform": [{"fold": list(series), "as": ["시리즈", "값"]}],
        "mark": {"type": "line"},
        "encoding": {"x": {"field": x, "type": "ordinal", "axis": {"labelOverlap": True}, "title": None, **_x_order(csv, x)},
                     "y": {"field": "값", "type": "quantitative", "scale": {"zero": False}, "title": None},
                     "color": {"field": "시리즈", "type": "nominal", "title": None}},
    }
    return "```vega-lite\n" + json.dumps(spec, ensure_ascii=False) + "\n```"


def _block(spec: dict) -> str:
    spec = {"$schema": "https://vega.github.io/schema/vega-lite/v5.json", **spec}
    return "```vega-lite\n" + json.dumps(spec, ensure_ascii=False) + "\n```"


def vega_bar(csv, x: str, y: str, title: str = "", height: int = 200, band: float = None, line: str = None,
             x_type: str = "ordinal") -> str:
    """막대 차트 블록 — 같은 폴더 CSV의 x 열(가로)과 y 열(막대). band를 주면 ±band 점선(자기상관의 95% 한계),
    line을 주면 그 열을 점 찍은 선으로 겹친다(히스토그램의 정규 기대도수)."""
    enc_x = {"field": x, "type": x_type, "title": None, "axis": {"labelAngle": 0, "labelOverlap": True},
             **(_x_order(csv, x) if x_type == "ordinal" else {})}
    layers = [{"mark": {"type": "bar"}, "encoding": {"x": enc_x, "y": {"field": y, "type": "quantitative", "title": None}}}]
    if band:
        layers.append({"data": {"values": [{"한계": float(band)}, {"한계": -float(band)}]},
                       "mark": {"type": "rule", "strokeDash": [4, 3]}, "encoding": {"y": {"field": "한계", "type": "quantitative"}}})
    if line:
        layers.append({"mark": {"type": "line", "point": True}, "encoding": {"x": enc_x, "y": {"field": line, "type": "quantitative"}}})
    return _block({"title": title, "height": height, "width": "container", "data": _data(csv), "layer": layers})


def vega_heat(csv, row: str = "행", col: str = "열", value: str = "값", title: str = "", domain=(-1, 1)) -> str:
    """색 격자 블록 — 긴 CSV 또는 행 목록(행·열·값)을 칸마다 색과 값 글자로. 상관 행렬에 쓴다.

    색 조합은 적지 않는다(Lectern이 사람이 고른 색 조합으로 그린다) — 값의 범위(domain)만 −1~1로 고정해 같은 상관은 같은 색이 되게."""
    order_r = {"field": row, "type": "nominal", "title": None, "sort": None}
    order_c = {"field": col, "type": "nominal", "title": None, "sort": None, "axis": {"orient": "top", "labelAngle": 0}}
    lo, hi = domain
    return _block({
        "title": title, "width": "container", "data": _data(csv),
        "encoding": {"y": order_r, "x": order_c},
        "layer": [
            {"mark": {"type": "rect"}, "encoding": {"color": {"field": value, "type": "quantitative", "title": None,
                                                              "scale": {"domain": [lo, hi]}}}},
            {"mark": {"type": "text"}, "encoding": {"text": {"field": value, "type": "quantitative", "format": ".2f"}}},
        ]})


def vega_scatter(csv, x: str, y: str, title: str = "", height: int = 240) -> str:
    """산점도 블록 — 같은 폴더 CSV의 두 열을 점으로, 최소제곱 직선을 겹친다."""
    enc = {"x": {"field": x, "type": "quantitative", "scale": {"zero": False}}, "y": {"field": y, "type": "quantitative", "scale": {"zero": False}}}
    return _block({"title": title, "height": height, "width": "container", "data": _data(csv), "layer": [
        {"mark": {"type": "point", "filled": True, "opacity": 0.6, "size": 26}, "encoding": enc},
        {"transform": [{"regression": y, "on": x}], "mark": {"type": "line"}, "encoding": enc},
    ]})


def card(title: str, head: Sequence[Tuple[str, object]] = (), sections: Sequence[Tuple[str, str]] = (),
         lead: Optional[str] = None) -> str:
    """기록 카드 하나 — `# 제목`, 머리 정보 표, 절(`## 제목` + 본문)."""
    out: List[str] = [f"# {title}", ""]
    if lead:
        out += [lead, ""]
    if head:
        out += [kv(head), ""]
    for h, body in sections:
        if body is None or body == "":
            continue
        out += [f"## {h}", "", body.rstrip(), ""]
    return "\n".join(out).rstrip() + "\n"


def output_md(out) -> str:
    """출력 객체(TableOutput·TextOutput) → md. 제목은 굵게, 머리·꼬리 줄은 문단."""
    lines: List[str] = []
    if getattr(out, "title", ""):
        lines += [f"**{out.title}**", ""]
    head = getattr(out, "head", None) or []
    lines += [h for h in head] + ([""] if head else [])
    if getattr(out, "kind", "") == "table":
        lines.append(table(out.df, index=out.index, digits=out.digits))
    else:
        lines += ["```text", str(getattr(out, "body", out.text())), "```"]
    foot = getattr(out, "foot", None) or []
    if foot:
        lines += [""] + [f for f in foot]
    return "\n".join(lines).rstrip() + "\n"
