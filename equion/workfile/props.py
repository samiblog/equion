#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""시리즈의 속성 (0.15.0, D81) — 이름 · 설명 · 단위 · 출처 · 집계 방식 · 메모와, 고칠 수 없는 사실(주기 · 기간 · 만든 식 · 쓰는 곳).

동작 `meta`(명령줄과 화면의 '속성' 폼)가 쓴다."""

from typing import Dict, List

from . import eqfile, joint

FIELDS: Dict[str, str] = {"desc": "설명", "unit": "단위", "source": "출처", "agg": "집계 방식", "notes": "메모"}
AGG: Dict[str, str] = {"mean": "평균", "sum": "합계", "first": "처음 값", "last": "마지막 값", "max": "가장 큰 값", "min": "가장 작은 값"}


def used_by(wf, name: str) -> Dict[str, List[str]]:
    """그 시리즈를 쓰는 객체 — {종류: [이름]}. 모형은 그 식이나 항등식이 쓰면 쓰는 것이다. 메모와 표는 보지 않는다.

    예
        >>> import equion as eqn
        >>> from equion.workfile.props import used_by
        >>> wf = eqn.datasets.load("toy_q")
        >>> _ = wf.model("m1").merge(wf.equation("eq_i").ls("I c Y(-1) R")).append("Y = CN + I + G")
        >>> used_by(wf, "R"), used_by(wf, "G")
        ({'equation': ['eq_i'], 'model': ['m1']}, {'model': ['m1']})
    """
    low, out, hit = str(name).lower(), {}, set()
    for o in wf._objects.values():
        if o.kind == "equation":
            ok = o.spec and low in eqfile._tokens(o.spec, list(getattr(o.eq, "instruments", None) or []), getattr(o.eq, "weights_expr", None))
        elif o.kind in joint.JOINT:
            ok = low in eqfile._tokens(o._sources())
        elif o.kind == "group":
            ok = low in eqfile._tokens(o.members)
        elif o.kind == "graph":
            try:
                ok = low in {str(c).lower() for c in o._columns()}
            except (KeyError, ValueError):
                ok = False
        else:
            continue
        if ok:
            out.setdefault(o.kind, []).append(o.name)
            hit.add(o.name.lower())
    for o in wf._objects.values():
        if o.kind == "model" and (low in eqfile._tokens(o._identities) or any(n.lower() in hit for n in o._eq_names)):
            out.setdefault("model", []).append(o.name)
    return out


def made_by(wf, name: str):
    """그 시리즈를 만든 식(한 일의 기록에서) — 가져온 자료이거나 뒤에 다르게 고쳤으면 None."""
    from .refresh import _writers
    return next((w["expr"] for w in _writers(wf) if w["name"].lower() == str(name).lower()), None)


def properties(wf, col: str) -> dict:
    """속성과 사실 한 벌."""
    s = wf.data[col].dropna()
    return {"name": str(col), **{k: (wf._meta.get(col) or {}).get(k) for k in FIELDS}, "freq": wf.freq,
            "range": [wf._label(s.index[0]), wf._label(s.index[-1])] if len(s) else None, "n": int(len(s)),
            "formula": made_by(wf, col), "result": wf._results.get(str(col).lower()), "used_by": used_by(wf, col)}


__all__ = ["FIELDS", "AGG", "properties", "used_by", "made_by"]
