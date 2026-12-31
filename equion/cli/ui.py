#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""화면 자료 — 작업 프로세스 규약 판 2 (D74). Lectern 같은 화면은 여기서 만든 자료를 정해 둔 '화면 낱말'로 그리기만 한다.

무엇을 보일지(시작 화면 · 폼의 칸 · 처음 값 · 고를 거리 · 미리보기 · 오류 · 단추의 글 · Claude 에게 줄 요청 글)는 모두 equion 이
정한다. 그래서 equion 에 기능이나 흐름을 더해도 화면은 고치지 않는다. 화면을 고치는 것은 낱말을 늘릴 때뿐이고, 그때도 그 낱말을 모르는
옛 화면에는 대체 낱말로 보낸다(FALLBACK) — 화면은 hello 에서 아는 낱말을 알리고(`ui`), 여기서는 그 안에서만 쓴다.

- 낱말 `VOCAB` — 블록(화면의 덩어리) · 칸 · 명령(누르면 화면이 하는 일) · 기능 · 아이콘. `BASE` 는 판 2 화면이면 모두 아는 것.
- 시작 화면 `start_screen` · 폼 `file_form`(파일 동작 — 등록에서) · `new_form`(새 파일 — 프로젝트 동작) · 폼의 값 → 동작의 인자 `request`.
- 새 파일의 이름 정하기 `suggest_name` 은 명령줄(`equion new --example macro_q`)도 같이 쓴다 — 화면과 명령줄이 같은 이름을 고른다.
"""

import os
import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

# ---------------------------------------------------------------------------
# 낱말
# ---------------------------------------------------------------------------
VOCAB: Dict[str, Tuple[str, ...]] = {
    "blocks": ("md", "form", "list", "buttons"),
    "fields": ("text", "textarea", "number", "check", "select", "cards", "buttons", "project-file", "project-folder", "period"),
    "commands": ("open", "form", "run", "view", "docs", "ask", "object", "grid"),      # grid: 0.13.0 — 값 격자(D77)
    "features": ("suggest", "suffix", "more", "sections", "preview", "live", "notice",
                 "objects", "multi", "verbs", "object-screen", "quickline",       # 0.12.0 — 객체 중심(D76)
                 "preview-chart", "row-fields",       # 0.13.0 — 미리보기의 차트 · 한 줄에 놓는 칸(D77)
                 "facts"),                            # 앞글을 이름-값 짝으로 보인다(D80)
    "icons": ("equation", "model", "note", "chart", "table", "other", "series", "group", "scenario"),
}
BASE: Dict[str, Tuple[str, ...]] = {
    "blocks": ("md", "form"),
    "fields": ("text", "textarea", "number", "check", "select"),
    "commands": ("open", "form", "run"),
    "features": (),
    "icons": ("other",),
}
FALLBACK = {"cards": "select", "buttons": "select", "project-file": "text", "project-folder": "text", "period": "text"}


class UI:
    """화면이 아는 낱말 — hello 의 `ui`({blocks: [...], fields: [...], …}). 모르는 것은 BASE 와 대체 낱말로."""

    def __init__(self, announced: Any = None):
        self.known = {k: set(v) for k, v in BASE.items()}
        if isinstance(announced, dict):
            for k, allowed in VOCAB.items():
                got = announced.get(k)
                if isinstance(got, (list, tuple)):
                    self.known[k] |= {str(x) for x in got if x in allowed}

    def field(self, kind: str) -> str:
        k = kind
        while k not in self.known["fields"]:
            k = FALLBACK.get(k, "text")
        return k

    def has(self, group: str, name: str) -> bool:
        return name in self.known.get(group, ())

    def used(self) -> Dict[str, List[str]]:
        return {k: sorted(v) for k, v in self.known.items()}


def full_ui() -> UI:
    """모든 낱말을 아는 화면 — 명령줄의 시험·미리보기용."""
    return UI({k: list(v) for k, v in VOCAB.items()})


PROMPTS = {
    "start": "Equion 으로 일해 줘 — 먼저 equion guide 를 읽고: ",
    "file": "작업 파일 @{path} 로 일해 줘 — 먼저 equion guide 를 읽고, equion {path} show 로 지금 상태를 본 뒤: ",
    "object": "작업 파일 @{path} 의 {name} 을(를) 다뤄 줘 — 먼저 equion guide 를 읽고, equion {path} show {name} 으로 지금 상태를 본 뒤: ",
    "objects": "작업 파일 @{path} 의 {names} 로 일해 줘 — 먼저 equion guide 를 읽고, equion {path} verbs {names} 로 할 수 있는 일을 본 뒤: ",
}
ICONS = {"equation": "equation", "model": "model", "system": "model", "var": "model", "vecm": "model", "graph": "chart",
         "table": "table", "text": "note", "series": "series", "result": "series", "group": "group", "scenario": "scenario"}


def icon(kind: str, ui: UI) -> str:
    name = ICONS.get(kind, "other")
    return name if ui.has("icons", name) else "other"


def _field(name: str, label: str, kind: str, ui: UI, **more) -> dict:
    """칸 하나 — 값이 None 인 것은 싣지 않는다. 화면이 모르는 칸 종류는 대체 낱말로."""
    out = {"name": name, "label": label, "kind": ui.field(kind)}
    choices = more.pop("choices", None)
    if choices is not None:
        out["choices"] = [c if isinstance(c, dict) else {"value": str(c), "label": str(c)} for c in choices]
    for k, v in more.items():
        if v is None or v is False or v == "" or v == []:
            continue
        if k in ("suggest",) and not ui.has("features", "suggest"):
            continue
        if k == "suffix" and not ui.has("features", "suffix"):
            continue
        if k == "more" and not ui.has("features", "more"):
            continue
        if k == "section" and not ui.has("features", "sections"):
            continue
        if k == "live" and not ui.has("features", "live"):
            continue
        out[k] = v
    return out


def _placeholder(freq: Optional[str]) -> str:
    return {"Q": "예: 2015Q1", "M": "예: 2015M1", "A": "예: 2015"}.get(freq or "", "예: 2015Q1")


# ---------------------------------------------------------------------------
# 폼의 값 → 동작의 인자 (화면은 칸의 글을 그대로 보낸다)
# ---------------------------------------------------------------------------
def split_words(text: str) -> List[str]:
    """여럿을 받는 칸의 글 → 낱말들. 빈칸으로 나누되 괄호·따옴표 안의 빈칸은 나누지 않는다 ('dlog(CN) Y' → ['dlog(CN)', 'Y'])."""
    out, cur, depth, quote = [], "", 0, ""
    for ch in str(text or ""):
        if quote:
            if ch == quote:
                quote = ""
            else:
                cur += ch
            continue
        if ch in "\"'":
            quote = ch
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch.isspace() and depth == 0:
            if cur:
                out.append(cur)
            cur = ""
            continue
        cur += ch
    if cur:
        out.append(cur)
    return out


def split_lines(text: str) -> List[str]:
    return [s.strip() for s in str(text or "").splitlines() if s.strip()]


def _truthy(raw: Any) -> Optional[bool]:
    if isinstance(raw, bool):
        return raw
    if raw is None or raw == "":
        return None
    return str(raw).strip().lower() in ("1", "true", "on", "yes", "예")


def _option_value(typ: str, default: Any, raw: Any) -> Any:
    """선택지 하나의 값 — 기본값과 같거나 비었으면 None(보내지 않는다)."""
    if typ == "bool":
        b = _truthy(raw)
        return None if b is None or b == bool(default) else b
    if isinstance(raw, list):
        items = [str(x).strip() for x in raw if str(x).strip()]
        return items or None
    text = "" if raw is None else str(raw).strip()
    if not text:
        return None
    if typ == "list":
        return split_lines(text) or None
    if typ in ("int", "float"):
        try:
            n = float(text)
        except ValueError:
            raise ValueError(f"수가 아닙니다: {text}") from None
        v = int(n) if typ == "int" else n
        return None if default is not None and v == default else v
    return None if default is not None and text == str(default) else text


def request(action: str, values: Optional[dict], wf=None) -> Tuple[dict, dict]:
    """폼의 값(칸 이름 → 글) → run 의 (args, opts). 빈 칸은 보내지 않는다(동작의 기본값). 꼭 적을 칸이 비었으면 ActionError."""
    from ..workfile import actions as A
    a = A.get(action)
    if a.name == "graph":                              # 시리즈마다 칸이 있는 폼(D77)
        from . import chartform
        return chartform.request(values or {}, wf)
    if a.name == "meta":                               # 채워 둔 값과 달라진 칸만(D81)
        from . import propform
        return propform.request(values or {})
    values = values or {}
    args: Dict[str, Any] = {}
    opts: Dict[str, Any] = {}
    missing = []
    for g in a.args:
        raw = values.get(f"a:{g.name}")
        text = " ".join(str(x) for x in raw) if isinstance(raw, list) else ("" if raw is None else str(raw).strip())
        many = g.nargs in ("+", "*")
        if not text:
            if g.nargs not in ("?", "*"):
                missing.append(g.label or g.metavar or g.name)
            continue
        args[g.name] = split_words(text) if many else text
    if missing:
        raise A.ActionError(f"꼭 적을 칸이 비었습니다: {', '.join(missing)}")
    for o in a.options:
        if o.type == "dict":
            continue
        v = _option_value(o.type, o.default, values.get(f"o:{o.name}"))
        if v is not None:
            opts[o.name] = v
    if a.name == "an":
        an = _analysis(values.get("a:analysis"))
        inner = {}
        for o in (an.options if an else ()):
            v = _option_value(o.type, o.default, values.get(f"x:{o.name}"))
            if v is not None:
                inner[o.name] = v
        if inner:
            opts["options"] = inner
    return args, opts


# ---------------------------------------------------------------------------
# 파일 동작의 폼 (등록에서 — 동작이 늘어도 화면은 그대로)
# ---------------------------------------------------------------------------
def _analysis(name: Any):
    from .. import registry as reg
    from ..workfile import actions as A
    if not name or str(name) not in A.file_analyses():
        return None
    return reg.get(str(name))


ANALYSIS_GROUPS = ("자료 살펴보기", "기초 통계", "단위근·공적분", "인과·동학", "식", "모형", "부품을 내는 분석", "예측")


def _analyses_by_group() -> List[str]:
    """파일에서 돌 수 있는 분석 — 갈래 차례(자료 살펴보기 → 기초 통계 → 단위근·공적분 → 인과·동학 → 식 → 모형 → …)로."""
    from .. import registry as reg
    from ..workfile import actions as A
    names = A.file_analyses()
    order = {g: i for i, g in enumerate(ANALYSIS_GROUPS)}
    return sorted(names, key=lambda n: (order.get(reg.get(n).group, len(order)), names.index(n)))


def _option_field(prefix: str, o, values: dict, ui: UI, live: bool = False, label: Optional[str] = None) -> dict:
    key = f"{prefix}{o.name}"
    raw = values.get(key)
    help_ = getattr(o, "help", "") or ""
    label = label or f"--{o.name}"
    typ = o.type
    if typ == "bool":
        val = _truthy(raw)
        return _field(key, label, "check", ui, value=bool(o.default) if val is None else val, help=help_, live=live)
    choices = list(getattr(o, "choices", ()) or ())
    if typ == "choice" or choices:
        opts = ([{"value": "", "label": "(기본)"}] if o.default is None else []) + [{"value": str(c), "label": str(c)} for c in choices]
        cur = raw if raw not in (None, "") else ("" if o.default is None else str(o.default))
        return _field(key, label, "select", ui, choices=opts, value=str(cur), help=help_, live=live)
    if typ in ("int", "float"):
        return _field(key, label, "number", ui, value="" if raw is None else str(raw), help=help_, live=live,
                      placeholder=None if o.default is None else str(o.default), step="any" if typ == "float" else None,
                      min=getattr(o, "min", None), max=getattr(o, "max", None))
    if typ == "list":
        text = "\n".join(raw) if isinstance(raw, list) else ("" if raw is None else str(raw))
        return _field(key, label, "textarea", ui, value=text, help=help_, live=live, rows=3, placeholder="한 줄에 하나씩")
    return _field(key, label, "text", ui, value="" if raw is None else str(raw), help=help_, live=live,
                  placeholder=None if o.default in (None, "") else str(o.default))


def file_form(wf, action: str, values: Optional[dict] = None, changed: Optional[str] = None, context: Optional[dict] = None,
              ui: Optional[UI] = None, files: Optional[Callable[[], List[str]]] = None) -> dict:
    """파일 동작 하나의 폼 — 칸(이름 후보 · 처음 값 · 도움말), 단추의 글, 파일을 고치나. 분석(an)은 고른 분석의 선택지를 더한다.

    files 는 이 파일을 뺀 다른 작업 파일의 목록을 내는 함수 — 작업 파일을 고르는 칸(compare)이 쓴다."""
    from ..workfile import actions as A
    ui = ui or UI()
    a = A.get(action)
    if a.name == "graph":
        from . import chartform
        return chartform.form(wf, values, changed, context, ui)
    if a.name == "meta":
        from . import propform
        return propform.form(wf, values, changed, context, ui)
    vals = dict(values or {})
    ctx = context or {}
    series = [str(c) for c in wf.data.columns]
    objs = list(wf._objects.values())

    def by_kind(k):
        return [o.name for o in objs if o.kind == k]

    suggest = {"series": series, "model": by_kind("model"), "object": [o.name for o in objs],
               "name": series + [o.name for o in objs], "target": series + by_kind("equation") + by_kind("model")}
    if changed is None and not values and ctx.get("name") and a.args and a.args[0].kind in ("model", "name", "series", "target"):
        nm, k = str(ctx["name"]), a.args[0].kind   # 보던 이름을 첫 칸에 (모형 칸은 모형일 때만, 시리즈 칸은 시리즈일 때만)
        fits = {"model": nm in by_kind("model"), "series": nm in series}.get(k, True)
        if fits:
            vals[f"a:{a.args[0].name}"] = nm
    fields = []
    for g in a.args:
        key = f"a:{g.name}"
        raw = vals.get(key)
        text = " ".join(raw) if isinstance(raw, list) else ("" if raw is None else str(raw))
        need = g.nargs not in ("?", "*")
        many = g.nargs in ("+", "*")
        label = g.label or g.metavar or g.name
        if g.kind == "analysis":
            choices = [{"value": "", "label": "— 고르기 —"}]
            for n in _analyses_by_group():
                an = _analysis(n)
                choices.append({"value": n, "label": f"{an.label} ({n})", "group": an.group,
                                "desc": f"{an.group} — {an.help}" if an.help else an.group})
            fields.append(_field(key, label, "select", ui, choices=choices, value=text, help=g.help, required=need, live=True))
        elif g.kind == "text":
            fields.append(_field(key, label, "textarea", ui, value=text, help=g.help, required=need, rows=5))
        elif g.kind == "period":
            fields.append(_field(key, label, "period", ui, value=text, help=g.help, required=need, placeholder=_placeholder(wf.freq),
                                 freq=wf.freq))
        elif g.kind == "path":
            fields.append(_field(key, label, "project-file", ui, value=text, help=g.help, required=need, accept=list(g.accept),
                                 empty="이 프로젝트에 엑셀·CSV 파일이 없습니다 — 탐색기에서 이 프로젝트 폴더로 옮기면 여기에 나옵니다"))
        elif g.kind == "workfile":
            have = list(files()) if files is not None else []
            fields.append(_field(key, label, "select", ui, value=text, required=need,
                                 choices=[{"value": "", "label": "— 고르기 —"}] + [{"value": f, "label": f} for f in have],
                                 help=g.help if have else "이 프로젝트에 다른 작업 파일이 없습니다"))
        else:
            fields.append(_field(key, label, "text", ui, value=text, help=g.help, required=need, many=many,
                                 placeholder="여럿이면 빈칸으로" if many else None, suggest=suggest.get(g.kind) or None))
    for o in a.options:
        if o.type == "dict":
            continue
        fields.append(_option_field("o:", o, vals, ui, live=(o.name == a.changes_if)))
    if a.name == "an":
        an = _analysis(vals.get("a:analysis"))
        for o in (an.options if an else ()):
            fields.append(_option_field("x:", o, vals, ui))
    changes = a.changes or bool(a.changes_if and str(vals.get(f"o:{a.changes_if}") or "").strip())
    help_ = a.help
    if a.name == "an" and _analysis(vals.get("a:analysis")):
        an = _analysis(vals.get("a:analysis"))
        help_ = f"{an.label} — {an.help}" if an.help else an.label
    return {"action": a.name, "scope": "file", "title": a.label, "help": help_, "example": a.example, "fields": fields,
            "values": vals, "changes": changes, "submit": "실행 — 파일을 고칩니다" if changes else "실행", "ready": True}


# ---------------------------------------------------------------------------
# 새 파일 (프로젝트 동작)
# ---------------------------------------------------------------------------
EXAMPLE_ORDER = ("macro_q", "macro_m", "macro_a", "toy_q", "toy_m", "toy_a", "klein_like")
EXAMPLE_NAME = {"macro_q": "나라", "macro_m": "월", "macro_a": "연"}            # 따라하기의 파일 이름과 같게
EXAMPLE_TITLE = {"macro_q": "가상 나라 분기 모형", "macro_m": "가상 나라 월 지표", "macro_a": "가상 나라 연간"}
EXAMPLE_DOC = {"macro_q": ("follow-01-quarterly.md", "따라하기 1"), "macro_m": ("follow-02-monthly.md", "따라하기 2"),
               "macro_a": ("follow-03-annual.md", "따라하기 3")}
DATA_EXT = (".csv", ".xlsx")
FREQS = (("Q", "분기"), ("M", "월"), ("A", "연"))
EMPTY_RANGE = {"Q": ("2000Q1", "2030Q4"), "M": ("2000M1", "2030M12"), "A": ("2000", "2030")}
EMPTY_NAME = "모형"
_BAD_NAME = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
SOURCES = (("example", "예제로 연습", "공개 통계를 조금씩 바꾼 가상 나라 자료 — 설명서의 따라하기가 이 자료로 합니다"),
           ("data", "내 자료 파일로", "이 프로젝트 안의 엑셀·CSV — 첫 열이 시점이고 다음 열마다 시리즈인 표"),
           ("empty", "빈 파일로", "주기와 기간만 정하고 시작 — 자료는 만든 뒤에 넣습니다"))


def clean_folder(raw: Any) -> str:
    s = str(raw or "").strip().replace("\\", "/").strip("/")
    return "" if s in ("", ".") else s


def name_problem(name: str) -> Optional[str]:
    """파일 이름(확장자 없이)으로 쓸 수 없으면 까닭."""
    if not name:
        return "이름을 적으세요"
    if _BAD_NAME.search(name):
        return '이름에 \\ / : * ? " < > | 는 쓸 수 없습니다'
    if name.startswith(".") or name.endswith((".", " ")):
        return "이름은 점으로 시작하거나 점·빈칸으로 끝날 수 없습니다"
    if name.lower() in _RESERVED:
        return f"{name} 은(는) Windows 가 쓰는 이름이라 쓸 수 없습니다"
    if len(name) > 100:
        return "이름이 너무 깁니다(100자까지)"
    return None


def stem_for(source: str, example: Optional[str] = None, data: Optional[str] = None) -> Optional[str]:
    """자료에서 고른 파일 이름의 줄기 — 예제는 따라하기와 같은 이름(나라 · 월 · 연), 자료 파일은 그 이름, 빈 파일은 '모형'."""
    if source == "example" and example:
        return EXAMPLE_NAME.get(example, example)
    if source == "data" and data:
        stem = os.path.splitext(os.path.basename(str(data).replace("\\", "/")))[0].strip()
        return stem if stem and not name_problem(stem) else "자료"
    if source == "empty":
        return EMPTY_NAME
    return None


def suggest_name(root: str, folder: str, stem: str) -> str:
    """그 폴더에 없는 이름 — 줄기, 있으면 줄기-2, 줄기-3 …"""
    base = os.path.join(root, *[p for p in folder.split("/") if p]) if folder else root
    n = 1
    while True:
        name = stem if n == 1 else f"{stem}-{n}"
        if not os.path.exists(os.path.join(base, name + ".equion")):
            return name
        n += 1


def _quiet():
    from ..workfile.output import verbose

    class _Q:
        def __enter__(self):
            self.old = verbose()
            verbose(0)

        def __exit__(self, *exc):
            verbose(self.old)
    return _Q()


def _example_wf(name: str, cache: dict):
    key = ("example", name)
    if key not in cache:
        from .. import datasets
        with _quiet():
            cache[key] = datasets.load(name)
    return cache[key]


def _example_choices(cache: dict) -> List[dict]:
    from .. import datasets
    out = []
    have = datasets.names()
    for n in [x for x in EXAMPLE_ORDER if x in have] + [x for x in have if x not in EXAMPLE_ORDER]:
        first = datasets.describe(n).splitlines()[0]
        label, _, rest = first.partition("(")
        span = rest.split(")")[0] if rest else ""
        doc = EXAMPLE_DOC.get(n)
        desc = " · ".join(x for x in (span, f"{doc[1]}이 이 자료로 합니다" if doc else None) if x)
        out.append({"value": n, "label": f"{label.strip()} ({n})", "desc": desc})
    return out


def _series_table(wf, limit: int = 8) -> str:
    from ..workfile import actions as A
    rows = A._series_rows(wf)
    if not rows:
        return "시리즈가 없습니다."
    head = "| 이름 | 단위 | 설명 | 값이 있는 기간 |\n|---|---|---|---|"
    body = [f"| {r['name']} | {r['unit'] or ''} | {(r['desc'] or '').replace('|', '/')} | "
            f"{(r['first'] + '~' + r['last']) if r['first'] else '(값 없음)'} |" for r in rows[:limit]]
    more = f"\n\n그 밖에 {len(rows) - limit}개: {', '.join(r['name'] for r in rows[limit:])}" if len(rows) > limit else ""
    return "\n".join([head, *body]) + more


def _preview_wf(wf, lead: str) -> str:
    from ..workfile import actions as A
    return f"{lead}\n\n{A._range_text(wf)} · 시리즈 {len(wf.data.columns)}개\n\n{_series_table(wf)}"


def _ask_data(rel: str) -> str:
    return (f"자료 파일 @{rel} 로 작업 파일(.equion)을 만들어 줘 — 먼저 equion guide 를 읽고, 표의 꼴(머리 줄 · 시점 열 · 단위 줄)을 "
            "본 뒤 시점이 첫 열인 표로 맞춰 equion new 로: ")


def _plain_reason(text: str) -> str:
    """읽기 오류를 사람 말로 — 표 읽기 도구의 영어 문장은 줄 번호만 살린다."""
    m = re.search(r"Expected (\d+) fields? in line (\d+), saw (\d+)", text)
    if m:
        return f"{m[2]}째 줄의 칸 수({m[3]})가 위 줄들({m[1]})과 다릅니다 — 머리 줄이 표 위에 따로 있는 것 같습니다"
    return text.splitlines()[0][:300] if text else "알 수 없음"


def _data_preview(root: str, rel: str, cache: dict) -> Tuple[Optional[dict], Optional[str]]:
    """자료 파일을 읽어 본다 → (미리보기, 오류). 읽지 못하면 까닭과 'Claude 에게 맡기기'."""
    from ..workfile.workfile import wfopen
    from .serve import Denied, inside
    try:
        full = inside(root, rel, suffix=None)
    except (Denied, FileNotFoundError) as e:
        return None, str(e)
    if not full.lower().endswith(DATA_EXT):
        return None, f"엑셀(.xlsx)·CSV(.csv) 파일만 읽습니다: {rel}"
    st = os.stat(full)
    key = ("data", full, st.st_mtime_ns, st.st_size)
    if key not in cache:
        try:
            with _quiet():
                cache[key] = ("ok", wfopen(full))
        except Exception as e:  # noqa: BLE001 — 표의 꼴이 맞지 않는 것은 모두 까닭으로 보인다
            cache[key] = ("bad", str(e) or type(e).__name__)
    state, got = cache[key]
    if state == "ok":
        return {"md": _preview_wf(got, f"**{rel}** 을(를) 이렇게 읽습니다.")}, None
    md = (f"**{rel}** 은(는) 바로 읽을 수 있는 꼴의 표가 아닙니다.\n\n"
          "첫 열이 시점(2000Q1 · 2000-03 · 2000)이고 다음 열마다 시리즈인 표를 바로 읽습니다. 통계 사이트에서 받은 표처럼 "
          "머리 줄이 여러 줄이거나 시점이 오른쪽으로 가는 표는 Claude 에게 맡기면 표의 꼴을 보고 맞춰 만듭니다.\n\n"
          f"읽다 멈춘 곳: {_plain_reason(got)}")
    return {"md": md, "bad": True, "actions": [{"label": "Claude 에게 맡기기", "do": {"ask": _ask_data(rel)}}]}, "읽지 못한 표입니다 — 아래 미리보기를 보세요"


def new_form(root: str, values: Optional[dict] = None, changed: Optional[str] = None, context: Optional[dict] = None,
             ui: Optional[UI] = None, cache: Optional[dict] = None) -> dict:
    """새 .equion 파일의 폼 — 1 무엇으로 시작할까요 → 2 고른 것만 → 3 미리보기 · 이름 · 둘 곳 · 제목. 값이 바뀔 때마다 다시 부른다.

    이름은 자료에서 저절로 정한다(예제는 따라하기와 같은 이름, 자료 파일은 그 이름, 겹치면 -2). 사람이 이름을 고쳐 적으면 그대로 두고,
    무엇으로 시작할지(source)를 바꾸면 다시 저절로 (values 의 `_auto` 가 저절로 정한 이름 — 화면은 받은 values 를 그대로 돌려보낸다)."""
    from .. import datasets
    from ..workfile.workfile import wfcreate
    from .serve import Denied, inside
    ui = ui or UI()
    cache = cache if cache is not None else {}
    v = {k: val for k, val in (values or {}).items() if isinstance(k, str)}
    ctx = context or {}
    src = str(v.get("source") or "")
    if src not in {s[0] for s in SOURCES}:
        src = ""
    v["source"] = src
    s1, s3 = "1. 무엇으로 시작할까요", "3. 확인하고 만들기"
    fields = [_field("source", "시작", "cards", ui, required=True, live=True, section=s1, value=src,
                     choices=([] if ui.field("cards") == "cards" else [{"value": "", "label": "— 고르기 —"}])
                     + [{"value": k, "label": lab, "desc": d} for k, lab, d in SOURCES])]
    errors: Dict[str, str] = {}
    preview = None
    stem = None
    title_default = None
    if src == "example":
        ex = str(v.get("example") or "macro_q")
        v["example"] = ex
        fields.append(_field("example", "예제 자료", "cards", ui, value=ex, choices=_example_choices(cache), live=True,
                             section="2. 예제 자료", required=True))
        if ex not in datasets.names():
            errors["example"] = f"예제 자료 '{ex}' 가 없습니다"
        else:
            stem = stem_for(src, example=ex)
            title_default = EXAMPLE_TITLE.get(ex)
            wf = _example_wf(ex, cache)
            lead = datasets.describe(ex).splitlines()[0]
            doc = EXAMPLE_DOC.get(ex)
            if doc:
                lead += f" — 설명서의 {doc[1]}이 이 자료로 합니다."
            preview = {"md": _preview_wf(wf, lead)}
    elif src == "data":
        d = str(v.get("data") or "").strip().replace("\\", "/")
        v["data"] = d
        fields.append(_field("data", "자료 파일", "project-file", ui, value=d, accept=list(DATA_EXT), live=True, required=True,
                             section="2. 자료 파일", help="첫 열이 시점(2000Q1 · 2000-03 · 2000)이고 다음 열마다 시리즈인 표",
                             empty="이 프로젝트에 엑셀·CSV 파일이 없습니다 — 탐색기에서 이 프로젝트 폴더로 옮기면 여기에 나옵니다"))
        if d:
            preview, err = _data_preview(root, d, cache)
            if err:
                errors["data"] = err
            if preview and not preview.get("bad"):
                stem = stem_for(src, data=d)
    elif src == "empty":
        fq = str(v.get("freq") or "Q")
        if fq not in EMPTY_RANGE:
            fq = "Q"
        first, last = EMPTY_RANGE[fq]
        if changed == "freq" or not str(v.get("start") or "").strip() or v.get("_freq") != fq:
            v["start"], v["end"] = first, last   # 주기를 바꾸면 그 주기의 처음 값으로
        v["freq"], v["_freq"] = fq, fq
        s2 = "2. 주기와 기간"
        fields.append(_field("freq", "주기", "buttons", ui, value=fq, choices=[{"value": k, "label": lab} for k, lab in FREQS],
                             live=True, section=s2, required=True))
        fields.append(_field("start", "처음", "period", ui, value=str(v["start"]), placeholder=_placeholder(fq), freq=fq,
                             live=True, section=s2, required=True))
        fields.append(_field("end", "끝", "period", ui, value=str(v["end"]), placeholder=_placeholder(fq), freq=fq,
                             live=True, section=s2, required=True))
        try:
            with _quiet():
                wf = wfcreate("x", fq, str(v["start"]).strip(), str(v["end"]).strip())
            if not len(wf.index):
                raise ValueError("끝이 처음보다 앞입니다")
            unit = {"Q": "기", "M": "개월", "A": "년"}[fq]
            preview = {"md": f"{dict(FREQS)[fq]} {v['start']}~{v['end']} · {len(wf.index)}{unit} · 시리즈 없음\n\n"
                             "만든 뒤 '자료' 묶음의 '자료 가져오기'·'시리즈 만들기'로 시리즈를 넣습니다."}
            stem = stem_for(src)
        except Exception as e:  # noqa: BLE001 — 기간 표기가 틀린 것
            errors["start"] = f"기간이 맞지 않습니다 — {e}"
    name = ""
    if stem is not None:
        folder = clean_folder(v["folder"] if "folder" in v else ctx.get("folder"))
        try:
            if folder:
                inside(root, folder, suffix="/")
        except (Denied, FileNotFoundError) as e:
            errors["folder"] = str(e)
        auto = suggest_name(root, folder, stem) if "folder" not in errors else stem
        name = str(v.get("name") or "").strip()
        if name.lower().endswith(".equion"):
            name = name[:-len(".equion")].strip()
        if not name or name == v.get("_auto") or changed == "source":   # 시작을 바꾸면(예제 → 자료 파일) 다시 저절로
            name = auto
        v.update({"name": name, "_auto": auto, "folder": folder})
        bad = name_problem(name)
        if bad:
            errors["name"] = bad
        elif "folder" not in errors:
            base = os.path.join(root, *[p for p in folder.split("/") if p])
            if os.path.exists(os.path.join(base, name + ".equion")):
                errors["name"] = f"같은 이름의 파일이 이미 있습니다 — 다른 이름(예: {auto})으로 하세요"
        fields.append(_field("name", "파일 이름", "text", ui, value=name, suffix=".equion", live=True, section=s3, required=True,
                             help="자료에서 저절로 정했습니다 — 고쳐 적어도 됩니다"))
        fields.append(_field("folder", "둘 곳", "project-folder", ui, value=folder, live=True, section=s3,
                             help="이 프로젝트 안의 있는 폴더 — 비우면 맨 위", placeholder="(맨 위)"))
        fields.append(_field("title", "제목", "text", ui, value=str(v.get("title") or ""), more=True, section=s3,
                             placeholder=title_default or name, help="개요의 머리에 보이는 이름 — 비우면 " + (
                                 f"'{title_default}'" if title_default else "파일 이름")))
    else:   # 아직 이름 칸이 없다(자료 파일을 고르기 전) — 전에 정한 이름은 버려서 고른 자료로 다시 정하게
        v.pop("name", None)
        v.pop("_auto", None)
    for f in fields:
        if f["name"] in errors:
            f["error"] = errors[f["name"]]
    ready = stem is not None and not errors
    why = None
    if not src:
        why = "무엇으로 시작할지 고르세요"
    elif errors:
        why = next(iter(errors.values()))
    elif stem is None:
        why = "자료 파일을 고르세요" if src == "data" else "고를 것을 고르세요"
    if preview is not None:
        preview["before"] = "name"
        if not ui.has("features", "preview"):
            preview = None
    return {"action": "new", "scope": "project", "title": "새 작업 파일",
            "help": "자료 · 식 · 모형 · 결과 · 한 일을 파일 하나에 — 사람은 이 화면에서, Claude 는 터미널에서 같은 파일로 일합니다",
            "fields": fields, "values": v, "errors": errors, "preview": preview, "changes": True, "ready": ready, "why": why,
            "submit": f"{name}.equion 만들기" if ready else "만들기"}


def run_new(root: str, values: Optional[dict], context: Optional[dict] = None, who: str = "lectern",
            ui: Optional[UI] = None, cache: Optional[dict] = None) -> dict:
    """새 파일 폼의 값으로 .equion 파일을 만든다 — 폼과 같은 검사를 거친다(이름을 주지 않으면 저절로)."""
    import contextlib
    from ..workfile import actions as A
    from .serve import _rel, inside
    plan = new_form(root, values, None, context, ui or full_ui(), cache)
    if not plan["ready"]:
        raise A.ActionError(plan["why"] or "새 파일의 칸이 맞지 않습니다")
    v = plan["values"]
    rel = "/".join(p for p in (v["folder"], v["name"] + ".equion") if p)
    full = inside(root, rel, must_exist=False)
    src = v["source"]
    title = str(v.get("title") or "").strip() or (EXAMPLE_TITLE.get(v.get("example")) if src == "example" else None)
    kw: Dict[str, Any] = {"title": title}
    if src == "example":
        kw["example"] = v["example"]
    elif src == "data":
        kw["data"] = _rel(root, inside(root, v["data"], suffix=None))
    else:
        kw.update(freq=v["freq"], start=str(v["start"]).strip(), end=str(v["end"]).strip())
    with contextlib.chdir(root):
        res = A.new_file(full, force=False, who=who, **kw)
    out = {"title": res.title, "md": res.md, "data": res.data, "path": rel, "open": rel, "changed": True,
           "command": _new_command(rel, src, kw)}
    doc = EXAMPLE_DOC.get(v.get("example")) if src == "example" else None
    if doc:
        out["notice"] = {"text": f"{rel} 을(를) 만들었습니다 — 설명서의 {doc[1]}이 이 파일로 합니다. 옆에 띄우고 따라 해 보세요",
                         "label": f"{doc[1]} 열기", "do": {"docs": doc[0]}}
    else:
        out["notice"] = {"text": f"{rel} 을(를) 만들었습니다 — 위의 '추정' 메뉴의 '식 추정'으로 첫 식을 추정해 보세요"}
    return out


def _new_command(rel: str, src: str, kw: dict) -> str:
    import shlex
    words = ["new", rel]
    if src == "example":
        words += ["--example", kw["example"]]
    elif src == "data":
        words += ["--data", kw["data"]]
    else:
        words += ["--freq", kw["freq"], "--start", kw["start"], "--end", kw["end"]]
    if kw.get("title"):
        words += ["--title", kw["title"]]
    return shlex.join(words)


PROJECT_FORMS = {"new": new_form}


# ---------------------------------------------------------------------------
# 시작 화면
# ---------------------------------------------------------------------------
def _block(block: dict, ui: UI) -> Optional[dict]:
    """화면이 모르는 블록은 md 로 (명령 없이 글만)."""
    if ui.has("blocks", block["type"]):
        return block
    if block["type"] in ("list", "buttons"):
        lines = [f"**{block['title']}**", ""] if block.get("title") else []
        items = block.get("items") or []
        lines += [f"- {x['label']}" + (f" — {x['desc']}" if x.get("desc") else "") for x in items] or [block.get("empty") or ""]
        if block.get("note"):
            lines += ["", block["note"]]
        return {"type": "md", "md": "\n".join(lines)}
    return None


def start_screen(files: Sequence[dict], version: str, ui: UI) -> dict:
    """시작 화면 — 파일이 하나도 없으면 '예제로 바로 시작', 새 작업 파일 폼, 이 프로젝트의 작업 파일."""
    blocks = []
    if not files:
        blocks.append({"type": "buttons", "title": "처음이라면", "items": [
            {"label": "예제로 바로 시작 — 나라.equion", "primary": True,
             "tip": "가상 나라 분기 자료로 연습 파일을 만들어 엽니다 — 아무것도 묻지 않습니다",
             "do": {"run": "new", "values": {"source": "example", "example": "macro_q"}}}],
            "note": "만든 뒤 설명서의 따라하기 1 을 옆에 띄우고 그대로 따라 하면 됩니다. 아래에서 고르면 다른 자료로 시작합니다."})
    blocks.append({"type": "form", "action": "new"})
    blocks.append({"type": "list", "title": "이 프로젝트의 작업 파일",
                   "items": [{"label": f["path"], "desc": f.get("title") or "", "do": {"open": f["path"]}} for f in files],
                   "empty": "이 프로젝트에는 아직 작업 파일이 없습니다."})
    return {"name": "start", "title": "Equion", "sub": f"equion {version} · 이 프로젝트의 작업 파일",
            "blocks": [b for b in (_block(x, ui) for x in blocks) if b]}


def head_text(data: dict) -> str:
    """파일 머리의 한 줄 — 파일 · 주기 기간 · 표본 · 고친 차례."""
    return " · ".join(x["text"] for x in head_parts(data))


def head_parts(data: dict) -> List[dict]:
    """파일 머리의 조각들 — 이으면 head_text 다. do 가 있는 조각은 누르면 그것을 고치는 폼이 열린다(verbs 의 do 와 같은 꼴)."""
    from ..workfile.actions import FREQ_KO
    rng = f"{data['range'][0]}~{data['range'][1]}" if data.get("range") else "기간 없음"
    smpl = "~".join(data["smpl"]) if data.get("smpl") else "–"
    rev = data.get("revision")
    return [{"text": f"{data.get('path') or data.get('file')}"},
            {"text": f"{FREQ_KO.get(data.get('freq'), data.get('freq') or '')} {rng}"},
            {"text": f"표본 {smpl}", "tip": "추정과 풀이에 쓰는 기간", **({"do": {"form": "smpl", "values": {}}} if data.get("smpl") else {})},
            {"text": f"고친 차례 {rev if rev is not None else '–'}"}]


__all__ = ["VOCAB", "BASE", "FALLBACK", "UI", "full_ui", "PROMPTS", "icon", "request", "split_words", "split_lines", "file_form",
           "new_form", "run_new", "suggest_name", "stem_for", "name_problem", "clean_folder", "start_screen", "head_text", "head_parts",
           "PROJECT_FORMS", "EXAMPLE_NAME", "EXAMPLE_TITLE"]
