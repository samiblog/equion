#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""이름 바꾸기 (0.14.0, D79) — 시리즈나 객체의 이름을 바꾸고, 그 이름을 쓰는 것을 모두 함께 바꾼다.

시리즈면 식(글 · 계수 이름 · 도구변수 · 가중치) · 항등식 · 시나리오 · 풀이 결과 시리즈(CP_0 …) · 그룹 · 그래프 · 시스템 · VAR 가, 식이면 그것을 쓰는
모형이 함께 바뀐다. 값과 추정 결과는 다시 계산하지 않는다 — 계수는 그대로이고 이름표만 바뀐다. 낡지 않은 결과는 낡지 않은 채로, 낡은 것은 낡은 채로 남는다.

저장하는 글(`_dump_objects`)에서 이름을 바꾸고 되살린다. 되살리는 길이 파일을 여는 길과 같아, 바꾼 뒤에 저장하고 열어도 같다. 하나라도 되살리지
못하면 모두 처음대로 돌려놓고 까닭을 말한다. 사람이 쓴 글(메모 · 제목 · 설명)은 바꾸지 않는다 — 그 이름이 나오는 메모를 알리기만 한다.
"""

import re
from typing import Any, Dict, List, Mapping

from . import eqfile

def swap(text: str, names: Mapping[str, str]) -> str:
    """식 글에서 이름을 바꾼다 — names 는 {옛 이름(소문자): 새 이름}. 함수(@pc) · 뒤에 붙는 것(.yoy) · 기간(2000Q1)과 # 뒤의 설명은 그대로 둔다.

    예
        >>> from equion.workfile.rename import swap
        >>> swap("dlog(CP) c dlog(cp(-1)) @trend CP.yoy  # CP 의 식", {"cp": "CONS"})
        'dlog(CONS) c dlog(CONS(-1)) @trend CONS.yoy  # CP 의 식'
    """
    whole = names.get(str(text).strip().lower())
    if whole is not None:                                  # 이름 하나뿐인 글 — 빈칸이 든 열 이름도
        return whole
    body, hash_, note = str(text).partition("#")
    return _WORD.sub(lambda m: names.get(m.group(0).lower(), m.group(0)), body) + hash_ + note


_WORD = re.compile(r"(?<![\w@.])[^\W\d]\w*")


def _told(md: str, names: Mapping[str, str]) -> bool:
    """메모의 글에 그 이름이 나오나 — 한글 토씨가 붙은 것(CP를)도."""
    return any(re.search(rf"(?<![A-Za-z0-9_@.]){re.escape(k)}(?![A-Za-z0-9_])", str(md), re.IGNORECASE) for k in names)


def _each(xs, names) -> list:
    return [swap(x, names) if isinstance(x, str) else x for x in xs or []]


def _keys(d, names) -> dict:
    """열쇠가 변수 이름이거나 계수 이름인 사전."""
    return {swap(k, names) if isinstance(k, str) else k: v for k, v in (d or {}).items()}


def _object(o: dict, names: Mapping[str, str]) -> dict:
    """저장하는 글 하나에서 시리즈 이름을 바꾼 새 글 — 이름이 드는 칸만 안다(설정 낱말이 시리즈 이름과 같아도 건드리지 않게)."""
    t, d = o["type"], dict(o)
    if t == "equation":
        d["spec"] = swap(o["spec"], names) if o.get("spec") else o.get("spec")
        sv = dict(o.get("saved") or {})
        for k in ("dependent_var", "original_input", "equation_str", "pandas_formula", "target_override", "weights"):
            if isinstance(sv.get(k), str):
                sv[k] = swap(sv[k], names)
        for k in ("independent_vars", "instruments"):
            sv[k] = _each(sv.get(k), names)
        sv["regression_results"] = {k: _keys(v, names) if isinstance(v, dict) else v for k, v in (sv.get("regression_results") or {}).items()}
        st = dict(sv.get("statistics") or {})
        if isinstance(st.get("weights"), str):
            st["weights"] = swap(st["weights"], names)
        for k in ("collinear", "endogenous"):
            if isinstance(st.get(k), (list, tuple)):
                st[k] = _each(st[k], names)
        sv["statistics"] = st
        d["saved"] = sv if o.get("saved") else o.get("saved")
        if o.get("origin"):
            d["origin"] = _origin(o["origin"], names)
    elif t == "model":
        d["identities"] = _each(o.get("identities"), names)
        d["scenarios"] = [_scenario(s, names) for s in o.get("scenarios") or []]
        if o.get("solved"):
            d["solved"] = [dict(r, **({"series": _each(r["series"], names)} if r.get("series") else {}),
                                **({"why": _why(r["why"], names)} if r.get("why") else {})) for r in o["solved"]]
    elif t == "system":
        d["lines"], d["inst"] = _each(o.get("lines"), names), _each(o.get("inst"), names)
        opts = dict(o.get("options") or {})
        if opts.get("inst"):
            opts["inst"] = swap(opts["inst"], names) if isinstance(opts["inst"], str) else _each(opts["inst"], names)
        d["options"] = opts if o.get("options") else o.get("options")
        if (o.get("fit") or {}).get("stats"):              # 식마다의 통계 — 식과 목표변수의 이름이 든다
            d["fit"] = dict(o["fit"], stats=[{k: swap(v, names) if isinstance(v, str) else v for k, v in r.items()} for r in o["fit"]["stats"]])
    elif t in ("var", "vecm"):
        d["series"] = _each(o.get("series"), names)
    elif t == "group":
        d["members"] = _each(o.get("members"), names)
    elif t == "graph":
        d["series"] = [n if any(ch in n for ch in "*?[") else swap(n, names) for n in o.get("series") or []]
        if (o.get("look") or {}).get("set"):
            d["look"] = dict(o["look"], set=_keys(o["look"]["set"], names))
    return d


def _origin(og: dict, names: Mapping[str, str]) -> dict:
    """어디서 나온 식인가(joint.py) — 그 변수와 오차수정모형의 변수들."""
    d = dict(og)
    if d.get("series"):
        d["series"] = swap(d["series"], names)
    if d.get("ecm"):
        d["ecm"] = dict(d["ecm"], y=swap(d["ecm"]["y"], names), xs=_each(d["ecm"].get("xs"), names))
    return d


def _scenario(s: dict, names: Mapping[str, str]) -> dict:
    d = dict(s)
    for k in ("overrides", "excludes", "add_factors"):
        d[k] = _keys(s.get(k), names)
    for k in ("add_factor_inits", "shocks"):
        d[k] = [[swap(x[0], names), *x[1:]] for x in s.get(k) or []]
    d["controls"] = [[swap(t, names), swap(i, names), path] for t, i, path in s.get("controls") or []]
    return d


def _why(why: List[dict], names: Mapping[str, str]) -> List[dict]:
    """풀리지 않은 까닭(D78)의 변수 이름 — 글 속의 것도."""
    out = []
    for w in why:
        w = dict(w)
        for k in ("text", "advice", "variable"):
            if isinstance(w.get(k), str):
                w[k] = swap(w[k], names)
        for k in ("variables", "values"):
            if w.get(k):
                w[k] = _each(w[k], names)
        w["equations"] = [dict(q, **{"target": swap(q["target"], names)}) if q.get("target") else q for q in w.get("equations") or []]
        out.append(w)
    return out


def _same_name(x: Any, old: str, new: str) -> Any:
    return new if isinstance(x, str) and x.lower() == old.lower() else x


def rename(wf, old: str, new: str) -> dict:
    """이름 하나를 바꾼다 — 워크파일의 메서드 `wf.rename` 이 부른다. 바꿀 수 없으면 ValueError 이고 아무것도 바뀌지 않는다."""
    old, new = str(old).strip(), str(new).strip()
    if ":" in old:
        raise ValueError("시나리오의 이름은 바꾸지 않습니다 — 새 이름으로 시나리오를 만들고 앞의 것을 지우세요")
    col, obj = wf._col(old), wf._objects.get(old.lower())
    if col is None and obj is None:
        raise ValueError(f"'{old}'은(는) 이 파일의 시리즈도 객체도 아닙니다")
    old = str(col) if col is not None else obj.name
    if new == old:
        raise ValueError(f"새 이름이 지금 이름과 같습니다: {old}")
    if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", new):
        raise ValueError(f"쓸 수 없는 이름입니다: {new!r} — 영문자나 밑줄로 시작하고 영문자 · 숫자 · 밑줄만 씁니다")
    names = {old.lower(): new}
    if col is not None:
        names = _series_names(wf, old, new)
    elif new.lower() != old.lower():
        if wf._col(new) is not None:
            raise ValueError(f"'{new}'은(는) 이미 시리즈 이름입니다 — 시리즈와 객체는 이름을 함께 씁니다")
        if new.lower() in wf._objects:
            raise ValueError(f"'{new}'은(는) 이미 {wf._objects[new.lower()].kind} 객체 이름입니다")
    return _apply(wf, old, new, names, col is not None)


def _series_names(wf, old: str, new: str) -> Dict[str, str]:
    """시리즈와 함께 바꿀 이름들 {옛 이름(소문자): 새 이름} — 그 변수의 풀이 결과까지. 겹치거나 못 바꾸는 이름이면 ValueError."""
    if old.lower() in wf._results:
        raise ValueError(f"{old}은(는) 풀이 결과입니다({wf._results[old.lower()]}) — 이름은 변수와 시나리오의 꼬리로 정해지므로 변수의 이름을 바꾸세요")
    if old in wf._data.indicators:
        raise ValueError(f"{old}은(는) 식의 지시자({wf._data.indicators[old]})로 만든 열이라 이름을 바꾸지 않습니다")
    wf._check_series_name(new)
    names = {old.lower(): new}
    for m in wf._objects.values():
        for rec in (getattr(m, "_solved", None) or {}).values():
            alias = rec.get("alias") or ""
            hit = wf._col(f"{old}{alias}")
            if alias and hit is not None and hit.lower() in wf._results:
                names[hit.lower()] = f"{new}{alias}"
    for a, b in names.items():
        if b.lower() != a and wf._col(b) is not None:
            raise ValueError(f"'{b}'은(는) 이미 시리즈 이름입니다" + ("" if b == new else f" — {wf._col(a)}의 새 이름과 겹칩니다"))
        if b.lower() in wf._objects:
            raise ValueError(f"'{b}'은(는) 이미 {wf._objects[b.lower()].kind} 객체 이름입니다")
    return names


def _apply(wf, old: str, new: str, names: Dict[str, str], series: bool) -> dict:
    stale = {(x["object"].lower(), str(x.get("scenario") or "").lower()) for x in eqfile.stale(wf)}
    objs, resid = wf._dump_objects()
    kind = "series" if series else wf._objects[old.lower()].kind
    texts = [o["name"] for o in objs if o["type"] == "text" and _told(o["md"], names)]
    wide = {}                                              # 그래프의 이름 무늬(CP*) — 바꾼 뒤에 다른 것이 잡히면 이름으로 적는다
    fresh, touched = [], []
    for o in objs:
        if series:
            d = _object(o, names)
            if o["type"] == "graph" and any(ch in p for p in o["series"] for ch in "*?["):
                try:
                    wide[o["name"].lower()] = [names.get(c.lower(), c) for c in wf._objects[o["name"].lower()]._columns()]
                except KeyError:
                    pass
        else:
            d = dict(o)
            if o["type"] == "model" and kind == "equation":
                d["equations"] = [_same_name(n, old, new) for n in o.get("equations") or []]
                d["solved"] = [_why_names(r, old, new) for r in o.get("solved") or []]
            if (o.get("origin") or {}).get("object"):      # 나온 곳(VAR … · 장기식)의 이름
                d["origin"] = dict(o["origin"], object=_same_name(o["origin"]["object"], old, new))
            if o["name"].lower() == old.lower():
                d["name"] = new
        if eqfile._plain(d) != eqfile._plain(o) and o["name"].lower() != old.lower():
            touched.append({"kind": o["type"], "name": o["name"]})
        fresh.append(d)
    if not series and kind == "equation":
        resid = {(new if k.lower() == old.lower() else k): v for k, v in resid.items()}

    keep = (wf._wt.data.data, dict(wf._data.indicators), wf._objects, wf._meta, wf._results)
    moved = [[str(wf._col(a)), b] for a, b in names.items()] if series else [[old, new]]
    order = [str(o["name"]).lower() for o in fresh]
    try:
        if series:
            wf._wt.data.data = wf.data.rename(columns={a: b for a, b in moved})
            wf._meta = {names.get(str(k).lower(), k): v for k, v in wf._meta.items()}
            wf._results = {names.get(k, k).lower(): v for k, v in wf._results.items()}
        elif kind == "model":
            wf._results = {k: (f"모델 {new}·" + v[len(f"모델 {old}·"):] if v.startswith(f"모델 {old}·") else v) for k, v in wf._results.items()}
        wf._objects = {}
        _restore(wf, fresh, resid)
        wf._objects = {k: wf._objects[k] for k in order}
        for k, cols in wide.items():
            g = wf._objects[k]
            if [c.lower() for c in g._columns()] != [c.lower() for c in cols]:
                g.series = cols
        _reprint(wf, {(new.lower() if a == old.lower() and not series else a, b) for a, b in stale})
    except Exception as e:
        wf._wt.data.data, ind, wf._objects, wf._meta, wf._results = keep
        wf._data._indicators = ind
        raise ValueError(f"{old}을(를) {new}(으)로 바꾸지 못했습니다 — {' '.join(str(e).split())[:300]}. 아무것도 바꾸지 않았습니다") from e
    _same_objects(wf, keep[2], None if series else (old.lower(), new.lower()))
    return {"old": old, "new": new, "kind": kind, "renamed": moved, "changed": touched, "texts": texts}


def _why_names(rec: dict, old: str, new: str) -> dict:
    """풀리지 않은 까닭에 적힌 식의 이름도."""
    if not rec.get("why"):
        return rec
    out = dict(rec, why=[])
    for w in rec["why"]:
        w = dict(w, advice=str(w.get("advice") or "").replace(f"({old})", f"({new})"))
        w["equations"] = [dict(q, equation=_same_name(q["equation"], old, new)) if "equation" in q else q for q in w.get("equations") or []]
        out["why"].append(w)
    return out


def _restore(wf, objs: List[dict], resid) -> None:
    """바꾼 글로 객체를 되살린다 — 파일을 여는 길과 같은 함수로. 하나라도 안 되면 그 오류를 그대로 낸다."""
    import pandas as pd
    models: List[dict] = []
    frame = pd.DataFrame(resid) if resid else None
    for d in objs:
        wf._restore_object(d, frame, models)
    for d in models:
        wf._restore_model(d)


def _reprint(wf, stale: set) -> None:
    """낡지 않았던 결과의 지문을 새 이름으로 다시 만든다. 낡았던 것은 앞의 지문을 두어 낡은 채로 남긴다."""
    from . import joint
    for low, o in wf._objects.items():
        if o.kind in joint.JOINT and o.fit is not None and o.inputs and (low, "") not in stale:
            o.inputs = joint.fingerprint(wf, o)
        if o.kind == "equation" and o.eq is not None and o.inputs and (low, "") not in stale:
            o.inputs = eqfile.equation_inputs(wf, o.eq, o.spec)
    for low, o in wf._objects.items():
        if o.kind == "model":
            for sc, rec in o._solved.items():
                if rec.get("inputs") and (low, sc) not in stale:
                    rec["inputs"] = eqfile.model_inputs(wf, o, rec.get("scenario"), rec.get("options") or {})
    now = {(x["object"].lower(), str(x.get("scenario") or "").lower()) for x in eqfile.stale(wf)}
    if now != stale:
        raise ValueError(f"바꾼 뒤 낡음이 달라집니다({', '.join(sorted(a for a, _ in now ^ stale))})")


def _same_objects(wf, before: dict, moved) -> None:
    """Python 에서 들고 있던 객체(eq · m …)가 그대로 이 워크파일의 것이게 — 새로 되살린 내용을 앞의 객체에 옮긴다."""
    for low in list(wf._objects):
        was = before.get(moved[0] if moved and low == moved[1] else low)
        now = wf._objects[low]
        if was is None or type(was) is not type(now):
            continue
        was.__dict__.clear()
        was.__dict__.update(now.__dict__)
        for sc in (getattr(was, "_scenarios", None) or {}).values():
            sc._m = was
        wf._objects[low] = was


__all__ = ["rename", "swap"]
