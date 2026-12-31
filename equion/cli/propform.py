"""propform.py — 시리즈의 '속성' 폼 (0.15.0, D81): 지금 값을 채워 두고, 바꾼 칸만 동작 `meta` 의 선택지로 보낸다.

칸: 시리즈 하나면 이름 · 설명 · 단위 · 출처 · 집계 방식 · 메모, 여럿이면 단위 · 출처 · 집계 방식(서로 같은 값만 채우고 다르면 '서로 다름').
화면이 그대로 돌려보내는 값 `h:was` 는 폼을 채울 때의 값이다 — 이것과 같은 칸은 보내지 않으므로, 폼을 연 사이에 다른 창에서 고친 것을 덮지 않는다."""

import json
from typing import Any, Dict, List, Optional, Tuple

ONE = ("rename", "desc", "unit", "source", "agg", "notes")
MANY = ("unit", "source", "agg")
LABELS = {"rename": "이름", "desc": "설명", "unit": "단위", "source": "출처", "agg": "집계 방식", "notes": "메모"}
HELP = {"rename": "바꾸면 식 · 모형 · 그래프에 쓰인 것까지 함께 바뀝니다", "desc": "표 · 개요 · 보고서에 나오는 글", "unit": "예: 조원 · % · 지수",
        "source": "예: 한국은행 국민계정", "agg": "낮은 주기로 바꿀 때 — 유량은 합계, 지수와 금리는 평균"}
MIXED = "(서로 다름)"


def _names(values: Dict[str, Any]) -> List[str]:
    from .ui import split_words
    raw = values.get("a:name")
    return [str(x) for x in raw] if isinstance(raw, list) else split_words(str(raw or ""))


def _now(wf, cols: List[str]) -> Dict[str, Optional[str]]:
    """지금 값 — 여럿이고 서로 다르면 None."""
    out: Dict[str, Optional[str]] = {}
    for k in ONE if len(cols) == 1 else MANY:
        got = {cols[0]} if k == "rename" else {str((wf._meta.get(c) or {}).get(k) or "") for c in cols}
        out[k] = got.pop() if len(got) == 1 else None
    return out


def request(values: Dict[str, Any]) -> Tuple[dict, dict]:
    """폼의 값 → run 의 (args, opts) — 채워 둔 값과 달라진 칸만. 비운 칸은 빈 글로(그 속성을 지운다)."""
    from ..workfile.actions import ActionError
    names = _names(values)
    if not names:
        raise ActionError("꼭 적을 칸이 비었습니다: 시리즈")
    try:
        was = json.loads(values.get("h:was") or "null")
    except ValueError:
        was = None
    opts = {}
    for k in ONE:
        raw = values.get(f"o:{k}")
        if raw is None:
            continue
        v = str(raw).strip()
        if was is None:                       # 폼을 거치지 않은 값(할 일 표) — 적은 것만
            if v:
                opts[k] = v
        elif k in was and v != (was[k] or ""):
            if k == "rename" and not v:
                raise ActionError("이름은 비울 수 없습니다")
            opts[k] = v
    return {"name": names}, opts


def form(wf, values: Optional[dict], changed: Optional[str], context: Optional[dict], ui) -> dict:
    from ..workfile import actions as A
    from ..workfile.props import AGG, properties
    from .ui import _field
    a = A.get("meta")
    v = dict(values or {})
    if not _names(v) and (context or {}).get("name") and wf._col(str(context["name"])) is not None:
        v["a:name"] = str(context["name"])
    words = A._expand_groups(wf, _names(v))
    cols = list(dict.fromkeys(c for c in (wf._col(n) for n in words) if c is not None))
    lost = [n for n in words if wf._col(n) is None]
    error = f"이 파일에 없는 시리즈입니다: {', '.join(lost)}" if lost else None
    who = " ".join(cols)
    if cols and v.get("h:who") != who:                      # 처음이거나 시리즈를 바꿨다 — 지금 값으로 채운다
        now = _now(wf, cols)
        first = "h:who" not in v
        v = {"a:name": v["a:name"], "h:who": who, "h:was": json.dumps(now, ensure_ascii=False),
             **{f"o:{k}": (str(v[f"o:{k}"]) if first and v.get(f"o:{k}") not in (None, "") else x or "") for k, x in now.items()}}
    was = json.loads(v.get("h:was") or "{}")
    fields = [_field("a:name", "시리즈", "text", ui, value=" ".join(words), required=True, many=True, live=True, error=error,
                     suggest=[str(c) for c in wf.data.columns], help="여럿이면 단위 · 출처 · 집계 방식을 함께 정합니다")]
    for k in was if cols else ():
        key, text = f"o:{k}", str(v.get(f"o:{k}") or "")
        mixed = was[k] is None
        if k == "agg":
            ch = [{"value": "", "label": MIXED if mixed else "정하지 않음"}] + [{"value": m, "label": f"{lab} ({m})"} for m, lab in AGG.items()]
            fields.append(_field(key, LABELS[k], "select", ui, choices=ch, value=text, help=HELP[k]))
        elif k == "notes":
            fields.append(_field(key, LABELS[k], "textarea", ui, value=text, rows=3))
        else:
            fields.append(_field(key, LABELS[k], "text", ui, value=text, help=HELP.get(k), required=k == "rename", placeholder=MIXED if mixed else None))
    facts = "\n".join(f"- {line}" for line in _facts(properties(wf, cols[0]), A)) if len(cols) == 1 else ""
    preview = {"md": facts, "before": "o:rename"} if facts and ui.has("features", "preview") else None
    why = error or (None if cols else "시리즈를 적으세요")
    title = f"속성 — {cols[0]}" if len(cols) == 1 else f"속성 — 시리즈 {len(cols)}개" if cols else "속성"
    return {"action": "meta", "scope": "file", "title": title, "help": "바꾼 칸만 저장합니다. 비우면 그 속성을 지웁니다.", "example": a.example, "fields": fields,
            "values": v, "changes": True, "ready": why is None, "why": why, "submit": "저장 — 파일을 고칩니다", **({"preview": preview} if preview else {})}


def _facts(p: dict, A) -> List[str]:
    """고칠 수 없는 사실 — 주기 · 기간 · 만든 식 · 쓰는 곳."""
    span = f"{p['range'][0]}~{p['range'][1]} ({p['n']}기)" if p["range"] else "값 없음"
    out = [f"{A.FREQ_KO.get(p['freq'], p['freq'])} · {span}"]
    if p["result"]:
        out.append(f"풀이 결과 — {p['result']}")
    if p["formula"]:
        out.append(f"만든 식 `{p['formula']}`")
    used = " · ".join(f"{A._KIND.get(k, k)} {', '.join(n)}" for k, n in p["used_by"].items())
    out.append(f"쓰는 곳 — {used}" if used else "쓰는 곳 — 없음")
    return out


__all__ = ["form", "request"]
