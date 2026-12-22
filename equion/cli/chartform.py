"""chartform.py — 차트 고치기 폼(D77 b): 그래프 객체의 지금 모양을 칸으로, 칸의 값을 동작 `graph` 의 선택지로.

칸은 시리즈에 따라 정해진다 — 시리즈마다 축 · 모양 · 값 세 칸(한 줄에). 빈 칸은 '자동' 이고, 자동일 때의 값은 고를 것의 첫 줄이나
placeholder 에 보인다. 미리보기는 지금 칸의 값으로 그린 차트다(파일은 고치지 않는다). 칸 없는 값 둘을 함께 주고받는다 —
`h:from`(폼을 연 그래프)과 `h:base`(그 이름의 그래프가 그때 어떤 모양이었나 — 그사이 터미널에서 고쳤는지 안다).
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Optional, Tuple

from ..workfile import look as L

_PLAIN = ("title", "kind", "transform", "base", "start", "end", "ytitle", "yrange", "yscale", "y2title", "y2range", "y2scale", "legend", "forecast")
_SERIES = ("axis", "kind", "transform")


def _graph(wf, name: str):
    o = wf._objects.get(str(name or "").strip().lower())
    return o if getattr(o, "kind", None) == "graph" else None


def base_of(wf, name: str) -> str:
    """이 이름의 그래프가 지금 어떤 모양인가 — '이름:지문'(없으면 '이름:-'). 값(자료)은 넣지 않는다: 자료가 바뀐 것은 모양을 고치는 데 상관없다."""
    g = _graph(wf, name)
    low = str(name or "").strip().lower()
    if g is None:
        return f"{low}:-"
    text = json.dumps([g.series, g.chart, g.title, str(g.start), str(g.end), g.look], ensure_ascii=False, sort_keys=True)
    return f"{low}:1-{hashlib.sha256(text.encode('utf-8')).hexdigest()[:16]}"


def moved(wf, values: dict) -> Optional[str]:
    """그대로 저장하면 모르고 덮게 되나 → 까닭(아니면 None). 폼을 연 뒤 그 그래프가 바뀌었거나, 다시 묻기 전에 있는 다른 그래프의
    이름을 적었을 때다. 지문이 없으면(옛 화면·터미널) 보지 않는다."""
    base, name = str((values or {}).get("h:base") or ""), _text((values or {}).get("a:name"))
    if not base or base == base_of(wf, name):
        return None
    if base.split(":")[0] == name.lower():
        return f"그래프 {name} 이(가) 폼을 연 뒤 바뀌었습니다 — 폼을 다시 읽은 뒤 저장하세요. 아무것도 바꾸지 않았습니다"
    return f"그래프 {name} 이(가) 이미 있습니다 — 폼을 다시 읽어 확인한 뒤 저장하세요. 아무것도 바꾸지 않았습니다" if _graph(wf, name) else None


def _text(raw: Any) -> str:
    return " ".join(str(x) for x in raw) if isinstance(raw, list) else ("" if raw is None else str(raw).strip())


def options(values: Dict[str, Any], columns: Optional[List[str]] = None) -> dict:
    """칸의 값 → 동작 graph 의 선택지. columns 를 주면 그 밖의 시리즈에 정한 것은 뺀다(시리즈를 지운 뒤 남은 칸)."""
    from .ui import split_lines
    out: dict = {k: _text(values.get(f"o:{k}")) for k in _PLAIN if _text(values.get(f"o:{k}"))}
    raw = values.get("o:line")
    lines = [str(x).strip() for x in raw if str(x).strip()] if isinstance(raw, list) else split_lines(raw)
    if lines:
        out["line"] = lines
    keep = None if columns is None else {c.lower() for c in columns}
    per: Dict[str, Dict[str, str]] = {}
    for k, v in values.items():
        part = str(k).split(":")
        if len(part) == 3 and part[0] == "s" and part[2] in _SERIES and _text(v) and (keep is None or part[1].lower() in keep):
            per.setdefault(part[1], {})[part[2]] = _text(v)
    if not any(d.get("axis") == "right" for d in per.values()):          # 오른쪽 축을 쓰는 시리즈가 없으면 그 축에 정한 것도 없다
        out = {k: x for k, x in out.items() if not k.startswith("y2")}
    if per:
        out["set"] = [f"{n}={L.words_text(d)}" for n, d in per.items()]
    return out


def request(values: Dict[str, Any], wf=None) -> Tuple[dict, dict]:
    """폼의 값 → run 의 (args, opts). 이름과 시리즈는 꼭 있어야 한다."""
    from ..workfile.actions import ActionError
    from .ui import split_words
    name, series = _text(values.get("a:name")), split_words(_text(values.get("a:series")))
    missing = [w for w, x in (("이름", name), ("시리즈", series)) if not x]
    if missing:
        raise ActionError(f"꼭 적을 칸이 비었습니다: {', '.join(missing)}")
    return {"name": name, "series": series}, options(values, None if wf is None else _columns(wf, series))


def _columns(wf, series: List[str]) -> Optional[List[str]]:
    from ..workfile.actions import ActionError, make_graph
    try:
        return make_graph(wf, "g_preview", series, {})._columns()
    except ActionError:
        return None


def _values_of(wf, g) -> dict:
    """그래프 객체 → 칸의 값(정한 것만)."""
    from ..workfile.actions import graph_options
    opts = graph_options(g)
    out: dict = {"a:name": g.name, "a:series": " ".join(map(str, g.series))}
    out.update({f"o:{k}": opts[k] for k in _PLAIN if opts.get(k)})
    if opts.get("line"):
        out["o:line"] = "\n".join(opts["line"])
    for n, d in (g.look.get("set") or {}).items():
        out.update({f"s:{n}:{q}": d[q] for q in _SERIES if d.get(q)})
    return out


def _last_change(wf, name: str) -> str:
    """이 그래프를 마지막으로 고친 한 일 — '터미널 14:32 graph g_y --title …'."""
    import shlex
    for x in reversed(wf._log):
        try:
            words = shlex.split(str(x.get("cmd") or ""))
        except ValueError:
            continue
        if len(words) > 1 and words[0] in ("graph", "delete") and name.lower() in [w.lower() for w in words[1:]]:
            who = {"terminal": "터미널", "claude": "Claude", "lectern": "화면", "python": "Python", "script": "스크립트"}.get(x.get("who"), str(x.get("who") or ""))
            return f"{who} · `{x['cmd']}`"
    return ""


def form(wf, values: Optional[dict], changed: Optional[str], context: Optional[dict], ui) -> dict:
    """차트 고치기 폼 — 처음 열면 그 그래프의 모양(없는 이름이면 새 그래프), 다시 물으면 적은 값 그대로."""
    from ..workfile import actions as A
    from .ui import _field, _placeholder, split_words
    a = A.get("graph")
    v = dict(values or {})
    if not _text(v.get("a:name")) and (context or {}).get("name") and "h:base" not in v and _graph(wf, context["name"]):
        v["a:name"] = _graph(wf, context["name"]).name
    if not _text(v.get("a:name")) and "h:base" not in v:                              # 처음 — 이름은 저절로
        from .objects import _unique
        v["a:name"] = _unique(wf, "gr1")
    name = _text(v.get("a:name"))
    here = _graph(wf, name)
    if here is not None and not _text(v.get("a:series")) and "h:base" not in v:      # 처음 — 있는 그래프의 모양으로
        v = {**_values_of(wf, here), **{k: x for k, x in v.items() if k != "a:series" and _text(x)}, "a:name": here.name}
    first = str(v.get("h:from") or name)
    errors: Dict[str, str] = {}
    notice, actions = None, []
    base = str(v.get("h:base") or "")
    if base and base != base_of(wf, name) and base.split(":")[0] == name.lower():      # 이름은 그대로인데 모양이 다르다
        how = _last_change(wf, name)
        if here is None:
            notice = f"폼을 연 뒤 그래프 {name} 이(가) 지워졌습니다{f'({how})' if how else ''} — 저장하면 새로 만듭니다."
        else:
            new = base.endswith(":-")
            notice = (f"폼을 연 뒤 그래프 {name} 이(가) {'생겼습니다' if new else '바뀌었습니다'}{f'({how})' if how else ''} — "
                      "이대로 저장하면 그 모양을 덮습니다.")
            actions = [{"label": "지금 모양으로 다시 열기", "do": {"form": "graph", "values": {"a:name": here.name}}}]
    v["h:from"], v["h:base"] = first, base_of(wf, name)

    words = split_words(_text(v.get("a:series")))
    g = None
    cols = _columns(wf, words) if words else []
    v = {k: x for k, x in v.items() if not str(k).startswith("s:") or (cols and str(k).split(":")[1] in cols) or cols is None}
    need = "이름을 적으세요(예: g_y)" if not name else None if words else "시리즈를 하나 이상 적으세요"
    if name and here is None:
        clash = wf._col(name)
        other = wf._objects.get(name.lower())
        if clash is not None:
            errors["a:name"] = f"시리즈 {clash} 의 이름입니다 — 그래프 이름을 다르게(예: g_{name.lower()})"
        elif other is not None:
            errors["a:name"] = f"{A._KIND_KO.get(other.kind, other.kind)} 객체의 이름입니다 — 그래프 이름을 다르게(예: g_{name.lower()})"
        elif not L.NAME.match(name):
            errors["a:name"] = "이름은 영문자나 밑줄로 시작하고 영문자 · 숫자 · 밑줄만 씁니다(예: g_y)"
    if words:
        try:
            g = A.make_graph(wf, name or "그래프", words, options(v, cols))
        except A.ActionError as e:
            errors[_where(str(e), v)] = str(e)
    p = None
    if g is not None:
        p = L.resolve(wf, g._columns(), g.chart, g.look, g.start, g.end)
    else:                                                   # 자동의 값은 그릴 수 있는 만큼만
        try:
            q = A.make_graph(wf, "g_preview", words, {}) if words else None
            p = L.resolve(wf, q._columns(), "line", {}) if q is not None else None
        except (A.ActionError, ValueError):
            p = None

    if name and here is not None and name.lower() != first.lower():
        name_help = f"있는 그래프 {here.name} 를 이 모양으로 바꿉니다"
        submit = f"저장 — 있는 그래프 {here.name} 를 바꿉니다"
    elif name and here is None and _graph(wf, first) is not None and "a:name" not in errors:
        name_help = f"새 그래프로 저장합니다 — {_graph(wf, first).name} 는 그대로 남습니다"
        submit = f"저장 — 새 그래프 {name}"
    else:
        name_help = "이 이름으로 파일에 둡니다 — 이름을 바꾸면 새 그래프로 저장합니다" if here is not None else "이 이름으로 파일에 둡니다"
        submit = f"저장 — 그래프 {name}" if name else "저장"

    def pick(key: str, label: str, table: Dict[str, str], auto: str, **more) -> dict:
        ch = [{"value": "", "label": f"자동 — {auto}"}] + [{"value": k, "label": x} for k, x in table.items()]
        return _field(key, label, "select", ui, choices=ch, value=_text(v.get(key)), live=True, **more)

    def text(key: str, label: str, auto: Optional[str], kind: str = "text", **more) -> dict:
        return _field(key, label, kind, ui, value=_text(v.get(key)) if key != "o:line" else str(v.get(key) or ""), live=True,
                      placeholder=f"자동 — {auto}" if auto else None, **more)

    row = {"row": True} if ui.has("features", "row-fields") else {}
    whole = _text(v.get("o:transform")) or "level"
    whole_kind = _text(v.get("o:kind")) or "line"
    auto = p.auto if p is not None else {}
    fields = [
        _field("a:name", "이름", "text", ui, value=name, required=True, live=True, help=name_help),
        _field("a:series", "시리즈", "text", ui, value=" ".join(words), required=True, many=True, live=True, placeholder="여럿이면 빈칸으로",
               suggest=[str(c) for c in wf.data.columns] + [o.name for o in wf._objects.values() if getattr(o, "kind", None) == "group"],
               help="처음 적은 것부터 범례에 놓입니다"),
        text("o:title", "제목", name or None),
        pick("o:kind", "모양", L.KINDS, L.KINDS["line"]),
        pick("o:transform", "값", L.TRANSFORMS, L.TRANSFORMS["level"]),
    ]
    if whole == "index" or any(_text(v.get(f"s:{c}:transform")) == "index" for c in cols or []):
        fields.append(text("o:base", "지수의 기준", auto.get("base"), "period", freq=wf.freq, help="이 기간의 값이 100"))
    s0, e0 = wf._bounds() if len(wf.index) else (0, -1)
    fields += [text("o:start", "처음", f"표본의 처음 {wf._label(wf.index[s0])}" if e0 >= 0 else None, "period", freq=wf.freq),
               text("o:end", "끝", f"표본의 끝 {wf._label(wf.index[e0])}" if e0 >= 0 else None, "period", freq=wf.freq)]
    if cols and (len(cols) > 1 or any(k.startswith("s:") for k in v)):
        own_kind = {k: L.KINDS[k] for k in L.SERIES_KINDS}
        for c in cols:
            fields += [pick(f"s:{c}:axis", "축", L.AXES, L.AXES["left"], section=c, **row),
                       pick(f"s:{c}:kind", "모양", own_kind, L.KINDS.get(whole_kind, L.KINDS["line"]), section=c, **row),
                       pick(f"s:{c}:transform", "값", L.TRANSFORMS, L.TRANSFORMS.get(whole, L.TRANSFORMS["level"]), section=c, **row)]
    axes = p.axes if p is not None else {}
    asked = {_text(v.get(f"s:{c}:axis")) or "left" for c in cols or []} or {"left"}
    for side, k in (("left", "y"), ("right", "y2")):
        if side not in asked:
            continue
        ax = axes.get(side) or {}
        span = f"{ax['span'][0]:.4g}:{ax['span'][1]:.4g}" if ax.get("span") else None
        sec = f"{L.AXES[side]} 축"
        fields += [text(f"o:{k}title", "제목", ax.get("auto_title") or "없음", section=sec, **row),
                   text(f"o:{k}range", "범위", span, section=sec, help="처음:끝 — 한쪽만 적어도 됩니다(0:)", **row),
                   pick(f"o:{k}scale", "눈금", L.SCALES, L.SCALES["linear"], section=sec, **row)]
    more = "범례 · 선 · 전망"
    fields += [pick("o:legend", "범례", L.LEGENDS, L.LEGENDS["bottom"] if len(cols or []) > 1 else L.LEGENDS["none"], section=more),
               text("o:line", "기준선", None, "textarea", rows=2, section=more, help="한 줄에 하나 — 기간이면 세로, 값이면 가로(2020Q1=충격 · 2=목표 · right:0)"),
               _field("o:forecast", "전망의 처음", "period", ui, value=_text(v.get("o:forecast")), live=True, placeholder=_placeholder(wf.freq), freq=wf.freq,
                      section=more, help="거기부터 끝까지 옅게 칠합니다")]
    for f in fields:
        if f["name"] in errors:
            f["error"] = errors[f["name"]]

    why = next(iter(errors.values())) if errors else need
    preview = None
    if ui.has("features", "preview"):
        if g is None and why:
            preview = {"md": why, "bad": True}
        elif g is not None:
            preview = {"md": _drawn(wf, g) if ui.has("features", "preview-chart") else L.sentence(p, g.chart)}
            if p is not None and p.unseen and ui.has("features", "preview-chart"):
                preview["md"] = f"{L.hidden(p)}\n\n{preview['md']}"
        if preview is not None:
            if notice:
                preview["md"] = f"{notice}\n\n{preview['md']}"
            preview.update({"kind": "chart", "before": "a:name", **({"actions": actions} if actions else {})})
    return {"action": "graph", "scope": "file", "title": "차트 고치기" if _graph(wf, first) is not None else "새 그래프", "help": a.help, "example": a.example,
            "fields": fields, "values": v, "errors": errors, "preview": preview, "changes": True, "ready": why is None,
            "why": why, "submit": submit}


def _where(why: str, v: dict) -> str:
    """틀린 까닭 → 고칠 칸(찾지 못하면 시리즈 칸)."""
    for key, marks in (("o:base", ("지수의 기준",)), ("o:forecast", ("전망의 처음",)), ("o:line", ("기준선",)),
                       ("o:y2range", ("오른쪽 축 범위", "오른쪽 축: 로그 눈금의 범위")), ("o:yrange", ("왼쪽 축 범위", "왼쪽 축: 로그 눈금의 범위")),
                       ("o:y2scale", ("오른쪽 축:",)), ("o:yscale", ("왼쪽 축:",)), ("a:series", ("없는 시리즈", "시리즈 '"))):
        if any(m in why for m in marks):
            return key
    for key in ("o:end", "o:start"):
        if _text(v.get(key)) and (_text(v.get(key)) in why or "구간이 비었습니다" in why):
            return key
    return "a:series"


def _drawn(wf, g) -> str:
    """차트 글(그림 1. 제목 + vega-lite) — 저장한 뒤 show 가 내는 것과 같은 함수로."""
    from ..workfile import actions as A
    was, A._CHARTS[0] = A._CHARTS[0], True
    try:
        return A._graph_chart(wf, g, A._Tables())[2]
    finally:
        A._CHARTS[0] = was


__all__ = ["form", "request", "options", "base_of", "moved"]
