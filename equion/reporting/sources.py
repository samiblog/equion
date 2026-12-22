#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""보고서에 옮길 표·차트의 자료 줄(0.13.0, D77) — `equion 파일 show eq_c --cite`.

Lectern Studio 가 결과를 문서로 보낼 때 표·차트마다 붙이는 줄과 같은 꼴이다. 터미널에서 돌린 결과를 Claude 가 문서에 옮겨도 Studio 가 그 표를
다시 보고 낡았는지 알 수 있다.

    자료: 소비.equion · eq_c · 고친 차례 4 <!-- equion path="분석/소비.equion" view="show eq_c" item=1 rev=4 sum=1f3a9c02-77ab01cd -->

규칙(어디까지가 표인지 · 지문을 어떻게 내는지)은 Studio 의 것과 글자까지 같아야 한다 — 지문이 다르면 옮기자마자 '낡음' 으로 보인다.
시험(test_filecmds O)은 Studio 의 계산으로 만든 값을 고정해 두고 견준다.
"""

import re
from typing import List, NamedTuple, Optional

_CAPTION = re.compile(r"^(\s*(?:\*\*)?[〈<]?)(표|그림|Table|Figure)([ \t]*)([0-9]{1,4})(?=\.(?![0-9])|:|[〉>]|\*\*)")
_NOTE = re.compile(r"^[\s※*·•\-]*[(\[]?\s*(?:자료|출처|원자료|원문|주|source|sources|data source|note)\s*[)\]]?\s*[:：]", re.I)
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*([A-Za-z0-9_-]*)")
_CHART = re.compile(r"^(?:vega-lite|vega|echarts|plotly|dot|graphviz|mermaid)$", re.I)
_SEPARATOR = re.compile(r"^\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?\s*$")
_STYLE = re.compile(r"^\s*(?://|%%)")


class Exhibit(NamedTuple):
    """글 속의 표·차트 하나 — 줄은 0부터. a·b: 몸체의 첫·끝 줄, notes: 바로 아래의 자료·주 줄들, end: 마지막 줄."""
    kind: str
    a: int
    b: int
    notes: List[int]
    end: int
    title: str


def _hash(text: str) -> str:
    h = 0x811C9DC5                                         # FNV-1a, UTF-16 부호 단위로(Studio 의 charCodeAt 와 같게)
    raw = text.encode("utf-16-le", "surrogatepass")
    for i in range(0, len(raw), 2):
        h = ((h ^ (raw[i] | raw[i + 1] << 8)) * 0x01000193) & 0xFFFFFFFF
    return f"{h:08x}"


def _title(line: str) -> Optional[str]:
    m = _CAPTION.match(line or "")
    if not m:
        return None
    t = re.sub(r"^(?:\.|:|[〉>])?(?:\*\*)?[.:]?\s*", "", line[m.end():], count=1)
    return re.sub(r"\*\*\s*$", "", t).strip()


def exhibits(lines: List[str]) -> List[Exhibit]:
    out: List[Exhibit] = []

    def add(kind, a, b):
        c = a - 1
        while c >= 0 and a - c <= 2 and not lines[c].strip():
            c -= 1
        notes, i, gap = [], b + 1, 0
        while i < len(lines) and gap < 2:
            if not lines[i].strip():
                gap += 1
            elif _NOTE.match(lines[i]):
                notes.append(i)
                gap = 0
            else:
                break
            i += 1
        out.append(Exhibit(kind, a, b, notes, notes[-1] if notes else b, (_title(lines[c]) if c >= 0 else None) or ""))

    i = 0
    while i < len(lines):
        f = _FENCE.match(lines[i])
        if f:
            j = i + 1
            while j < len(lines) and not (lines[j].strip().startswith(f.group(1)) and not re.sub(r"^[`~]+", "", lines[j].strip())):
                j += 1
            if j < len(lines) and _CHART.match(f.group(2)):
                add("chart", i, j)
            i = j
        elif re.match(r"^\s{0,3}\|", lines[i]) and i + 1 < len(lines) and _SEPARATOR.match(lines[i + 1]) and "-" in lines[i + 1]:
            j = i + 1
            while j + 1 < len(lines) and re.match(r"^\s{0,3}\|", lines[j + 1]):
                j += 1
            add("table", i, j)
            i = j
        i += 1
    return out


def _cells(row: str) -> List[str]:
    row = re.sub(r"(?<!\\)\|\s*$", "", re.sub(r"^\|", "", row.strip()), count=1)
    return [c.strip() for c in re.split(r"(?<!\\)\|", row)]


def fingerprint(lines: List[str], ex: Exhibit) -> str:
    """표·차트의 지문과 캡션의 지문 — 칸 사이의 빈칸·맞춤 줄·차트의 표시 줄은 보지 않는다."""
    body = lines[ex.a:ex.b + 1]
    if ex.kind == "table":
        text = "\n".join("|".join(_cells(r)) for i, r in enumerate(body) if i != 1)
    else:
        text = "\n".join(s.strip() for s in body[1:-1] if s.strip() and not _STYLE.match(s))
    return f"{_hash(text)}-{_hash(ex.title)}"


def _attr(s: str) -> str:
    s = s.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"-(?=-)", "&#45;", s)                   # 주석 안의 '--' 는 주석의 끝으로 읽는 뷰어가 있다


def link(lines: List[str], ex: Exhibit, looks: List[tuple]) -> Optional[tuple]:
    """그 표·차트가 다시 나오는 (보기 명령, 몇째). looks 는 (보기 명령, 그 결과의 줄들)."""
    mark = fingerprint(lines, ex)
    for view, now in looks:
        for n, x in enumerate(exhibits(now), 1):
            if x.kind == ex.kind and x.title == ex.title and fingerprint(now, x) == mark:
                return view, n
    return None


def with_sources(text: str, what: str, path: str, revision: int, looks: List[tuple]) -> str:
    """md 의 표·차트마다 자료 줄을 단다.

    what: 사람이 읽는 출처('소비.equion · eq_c') · path: 문서와 같은 프로젝트의 맨 위에서 본 경로 · looks: 다시 볼 보기들
    [(보기 명령, 그 결과의 md)] — 거기 없는 표는 글만 단다(다시 볼 수 없으니 잇지 않는다)."""
    lines = split(text)
    found = [(view, split(now)) for view, now in looks]
    out: List[str] = []
    at = 0
    for ex in exhibits(lines):
        to = link(lines, ex, found)
        row = f"자료: {what} · 고친 차례 {int(revision)}"
        if to:
            row += f' <!-- equion path="{_attr(path)}" view="{_attr(to[0])}" item={to[1]} rev={int(revision)} sum={fingerprint(lines, ex)} -->'
        out += [*lines[at:ex.end + 1], *([] if ex.notes else [""]), row]
        if ex.end + 1 < len(lines) and lines[ex.end + 1].strip():
            out.append("")
        at = ex.end + 1
    return "\n".join([*out, *lines[at:]]).strip()


def split(text: str) -> List[str]:
    return text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
