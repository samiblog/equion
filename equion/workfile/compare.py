#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""작업 파일 둘을 견준다 (0.14.0, D79) — 무엇이 한쪽에만 있고, 같은 이름의 무엇이 어떻게 다른가. 어느 파일도 고치지 않는다.

이름으로 짝을 짓는다(대소문자는 가리지 않는다). 시리즈는 같은 기간끼리 견주고, 한쪽에만 값이 있는 기간도 다른 것으로 센다. 다른 컴퓨터에서 계산한
파일은 끝자리가 다를 수 있어, 상대 차이가 아주 작으면(`SAME`) 같은 것으로 본다.
"""

import json
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from . import eqfile

SAME = 1e-9                             # 이보다 작은 상대 차이는 같은 값으로 본다


def _differs(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """칸마다 다른가 — 둘 다 빈 칸은 같고, 한쪽만 비면 다르다."""
    na, nb = np.isnan(a), np.isnan(b)
    with np.errstate(invalid="ignore"):
        close = np.abs(a - b) <= SAME * np.maximum(np.abs(a), np.abs(b))
    return ~((na & nb) | (a == b) | (~na & ~nb & close))


def _top(wf, idx, a: np.ndarray, b: np.ndarray, off: np.ndarray) -> Optional[dict]:
    """가장 크게 다른 칸 — 둘 다 값이 있는 곳에서."""
    both = off & np.isfinite(a) & np.isfinite(b)
    if not both.any():
        return None
    i = int(np.argmax(np.where(both, np.abs(b - a), -1.0)))
    return {"period": wf._label(idx[i]), "a": float(a[i]), "b": float(b[i]), "pct": float(100 * (b[i] - a[i]) / abs(a[i])) if a[i] else None}


def _series(a, b, results: bool) -> Dict[str, Any]:
    ca, cb = ({str(c).lower(): str(c) for c in w.data.columns if c not in w._data.indicators} for w in (a, b))     # 지시자(@trend …)의 열은 사람이 만든 것이 아니다
    made = {k for k in {**ca, **cb} if k in a._results or k in b._results}
    ca, cb = ({k: v for k, v in c.items() if (k in made) == results} for c in (ca, cb))
    idx = a.data.index.union(b.data.index)
    out = {"only_a": [v for k, v in ca.items() if k not in cb], "only_b": [v for k, v in cb.items() if k not in ca], "same": 0, "diff": []}
    for k, name in ca.items():
        if k not in cb:
            continue
        x, y = (w.data[c].reindex(idx).to_numpy(dtype=float) for w, c in ((a, name), (b, cb[k])))
        off = _differs(x, y)
        ma, mb = ({f: v for f, v in (w._meta.get(c) or {}).items() if v} for w, c in ((a, name), (b, cb[k])))
        if not off.any() and (ma == mb or results):
            out["same"] += 1
            continue
        at = np.flatnonzero(off)
        out["diff"].append({"name": name, "n": int(len(at)), "first": a._label(idx[at[0]]) if len(at) else None,
                            "last": a._label(idx[at[-1]]) if len(at) else None, "largest": _top(a, idx, x, y, off),
                            "one_side": int((off & (np.isnan(x) | np.isnan(y))).sum()), "meta": ma != mb})
    return out


def _settings(o) -> Dict[str, Any]:
    """식의 설정 — 사람이 읽는 이름표로."""
    eq = o.eq
    out = {"식": " ".join(str(o.spec or "").split("#", 1)[0].split())}
    if eq is None:
        return dict(out, 추정법="(추정 전)")
    cov = "보통" if eq.cov_type == "nonrobust" else f"{eq.cov_type}" + (f"({eq.cov_lags})" if eq.cov_lags is not None else "")
    smpl = "전체" if eq.smpl_start is None and eq.smpl_end is None else f"{eq.smpl_start or ''}~{eq.smpl_end or ''}"
    return dict(out, 추정법=str((eq.statistics or {}).get("method") or eq.method.upper()), 표본=smpl, 공분산=cov,
                **({"가중치": eq.weights_expr} if eq.weights_expr else {}))


def _equation(x, y) -> Optional[dict]:
    """같은 이름의 식 둘 — 다른 설정 · 관측 수 · R² · 계수. 같으면 None."""
    sa, sb = _settings(x), _settings(y)
    same_spec = sa["식"].lower() == sb["식"].lower()
    keys = [k for k in dict.fromkeys([*sa, *sb]) if (sa.get(k) != sb.get(k) if k != "식" else not same_spec)]
    out = {"name": x.name, "settings": [{"what": k, "a": sa.get(k), "b": sb.get(k)} for k in keys], "coefs": []}
    ra, rb = ((o.eq.regression_results or {}) if o.eq is not None else {} for o in (x, y))
    ca, cb = ({str(k).lower(): (str(k), v) for k, v in (r.get("coefficients") or {}).items()} for r in (ra, rb))
    se = {str(k).lower(): v for k, v in (ra.get("std_errors") or {}).items()}
    for k in dict.fromkeys([*ca, *cb]):
        va, vb = (float(c[k][1]) if k in c else None for c in (ca, cb))
        if va is not None and vb is not None and not _differs(np.array([va]), np.array([vb]))[0]:
            continue
        s = float(se.get(k) or np.nan)
        out["coefs"].append({"name": (ca.get(k) or cb.get(k))[0], "a": va, "b": vb,
                             "se": (vb - va) / s if None not in (va, vb) and np.isfinite(s) and s > 0 else None})
    for key, field in (("관측 수", "n_obs"), ("R²", "r_squared")):
        va, vb = ((o.eq.statistics or {}).get(field) if o.eq is not None else None for o in (x, y))
        if va != vb and not (va is not None and vb is not None and not _differs(np.array([float(va)]), np.array([float(vb)]))[0]):
            out["settings"].append({"what": key, "a": va, "b": vb})
    return out if out["settings"] or out["coefs"] else None


def _joint(x, y) -> Optional[dict]:
    """같은 이름의 시스템 · VAR · VECM 둘 — 설정과 계수. 추정에 쓴 자료는 계수가 말해 준다. 같으면 None."""
    from .refresh import _flat
    names = {"lags": "시차", "trend": "결정항", "lags_diff": "차분 시차", "rank": "공적분 순위", "deterministic": "결정항", "lines": "식", "inst": "도구변수",
             "options": "추정 설정"}
    if (x.fit is None) != (y.fit is None):
        return {"name": x.name, "kind": x.kind, "what": ["추정"]}
    p, q = ({"시리즈": getattr(o, "series", None), **{names.get(k, k): v for k, v in o._settings().items()}, "표본": o.smpl} for o in (x, y))
    what = [k for k in p if _plain(p[k]) != _plain(q.get(k))]
    if x.fit is not None:
        fa, fb = _flat(x), _flat(y)
        if set(fa) != set(fb) or any(_differs(np.array([fa[k][0]]), np.array([fb[k][0]]))[0] for k in fa):
            what.append("계수")
    return {"name": x.name, "kind": x.kind, "what": what} if what else None


def _model(x, y, a, b) -> Optional[dict]:
    """같은 이름의 모형 둘 — 든 식 · 항등식 · 시나리오. 같으면 None."""
    from .workfile import _scenario_to_json
    out = {"name": x.name, "parts": []}

    def part(what, p, q):
        lp, lq = {s.lower().replace(" ", ""): s for s in p}, {s.lower().replace(" ", ""): s for s in q}
        pa, pb = [v for k, v in lp.items() if k not in lq], [v for k, v in lq.items() if k not in lp]
        if pa or pb:
            out["parts"].append({"what": what, "a": pa, "b": pb})
    part("식", x._eq_names, y._eq_names)
    part("항등식", x._identities, y._identities)
    part("시나리오", [s.name for s in x._scenarios.values()], [s.name for s in y._scenarios.values()])
    for k, s in x._scenarios.items():
        t = y._scenarios.get(k)
        if t is not None and _plain(_scenario_to_json(s, a)) != _plain(_scenario_to_json(t, b)):
            out["parts"].append({"what": f"시나리오 {s.name}의 내용", "a": [repr(s)[1:-1]], "b": [repr(t)[1:-1]]})
    for k, r in x._solved.items():
        q = y._solved.get(k)
        if q is None or _plain(r.get("options")) != _plain(q.get("options")):
            span = [(f"{(z.get('options') or {}).get('start')}~{(z.get('options') or {}).get('end')} {(z.get('options') or {}).get('mode') or ''}".strip()
                     if z else "(풀지 않음)") for z in (r, q)]
            out["parts"].append({"what": f"{r.get('scenario')}의 풀이", "a": [span[0]], "b": [span[1]]})
    for k, q in y._solved.items():
        if k not in x._solved and k in x._scenarios:
            o = q.get("options") or {}
            out["parts"].append({"what": f"{q.get('scenario')}의 풀이", "a": ["(풀지 않음)"], "b": [f"{o.get('start')}~{o.get('end')} {o.get('mode') or ''}".strip()]})
    return out if out["parts"] else None


def _plain(x) -> str:
    return json.dumps(eqfile._plain(x), sort_keys=True, ensure_ascii=False, default=str)


def compare(a, b) -> dict:
    """워크파일 둘을 견준다 — 워크파일의 메서드 `wf.compare` 가 부른다."""
    same_freq = a.freq == b.freq
    empty = {"only_a": [], "only_b": [], "same": 0, "diff": []}
    facts = []
    for what, f in (("주기", lambda w: w.freq), ("기간", lambda w: f"{w._label(w.index[0])}~{w._label(w.index[-1])}" if len(w.index) else "없음"),
                    ("표본", lambda w: "~".join(w.smpl()) if len(w.index) else "없음")):
        if f(a) != f(b):
            facts.append({"what": what, "a": f(a), "b": f(b)})
    out = {"file": facts, "series": _series(a, b, False) if same_freq else empty, "results": _series(a, b, True) if same_freq else empty,
           "comparable": same_freq, "objects": {"only_a": [], "only_b": [], "same": 0, "kinds": []}, "equations": [], "models": [], "others": []}
    obj, da, db = out["objects"], *({o["name"].lower(): o for o in w._dump_objects()[0]} for w in (a, b))
    for k, x in a._objects.items():
        y = b._objects.get(k)
        if y is None:
            obj["only_a"].append({"name": x.name, "kind": x.kind})
        elif y.kind != x.kind:
            obj["kinds"].append({"name": x.name, "a": x.kind, "b": y.kind})
        else:
            if x.kind == "equation":
                got = _equation(x, y)
                out["equations"] += [got] if got else []
            elif x.kind == "model":
                got = _model(x, y, a, b)
                out["models"] += [got] if got else []
            elif x.kind in ("system", "var", "vecm"):
                got = _joint(x, y)
                out["others"] += [got] if got else []
            else:
                p, q = ({m: v for m, v in d[k].items() if m != "name"} for d in (da, db))
                got = None if _plain(p) == _plain(q) else {"name": x.name, "kind": x.kind,
                                                           "what": [m for m in dict.fromkeys([*p, *q]) if _plain(p.get(m)) != _plain(q.get(m))]}
                out["others"] += [got] if got else []
            obj["same"] += got is None
    obj["only_b"] = [{"name": y.name, "kind": y.kind} for k, y in b._objects.items() if k not in a._objects]
    out["equal"] = not (facts or obj["only_a"] or obj["only_b"] or obj["kinds"] or out["equations"] or out["models"] or out["others"]
                        or any(out[s][k] for s in ("series", "results") for k in ("only_a", "only_b", "diff")))
    return out


def frame(res: dict) -> pd.DataFrame:
    """값이 다른 시리즈의 표(시리즈 · 처음 다른 기간 · 다른 기간 수 · 가장 큰 차이)."""
    rows = [{"시리즈": x["name"], "처음 다른 기간": x["first"], "다른 기간 수": x["n"], **{k: (x["largest"] or {}).get(v) for k, v in
            (("가장 큰 차이의 기간", "period"), ("a", "a"), ("b", "b"), ("차이(%)", "pct"))}} for x in res["series"]["diff"]]
    return pd.DataFrame(rows, columns=["시리즈", "처음 다른 기간", "다른 기간 수", "가장 큰 차이의 기간", "a", "b", "차이(%)"])


__all__: List[str] = ["compare", "frame", "SAME"]
