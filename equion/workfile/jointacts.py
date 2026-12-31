#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VAR · VECM · 오차수정모형의 파일 동작과 보기 (0.15.0, D81).

- `var` · `vecm`: 추정해서 그 객체로 둔다. `varview` 는 저장해 둔 것의 충격반응 · 분산분해 · 전망 · 시차 고르기 · Granger · 안정성.
- `ecm`: 새 종류의 객체를 만들지 않는다 — 장기식과 단기식을 식 객체로 둔다. 단기식의 보기에 조정 속도와 장기 계수가 함께 나온다.
- 분석 `an var|vecm|ecm … --keep 이름` 도 이 코드로 남긴다(`keep`).

등록은 actions.py 가 끝에서 이 모듈을 부를 때 된다.
"""

import json
import os
from typing import List, Optional, Sequence

import numpy as np
import pandas as pd

from . import eqfile, joint
from .actions import (ActionError, Arg, FileAction, Opt, Result, _doc, _expand_groups, _facts, _fmt, _line_spec, _name_clash, _num, _short,
                      _show_equation, _Tables, action, command_text)
from .kinds import label
from .runtime import quiet

ERRORS = (ValueError, KeyError, RuntimeError, np.linalg.LinAlgError)
KEEPS = ("var", "vecm", "ecm")                     # an … --keep 이 메모가 아니라 객체로 남기는 분석
TRENDS = {"n": "없음", "c": "상수", "ct": "상수와 추세"}
DETS = ("n", "ci", "co", "li", "lo")
DET_KO = {"n": "없음", "ci": "관계 안의 상수", "co": "관계 밖의 상수", "li": "관계 안의 추세", "lo": "관계 밖의 추세"}
WHATS = {"irf": "충격반응", "fevd": "분산분해", "forecast": "전망", "lags": "시차 고르기", "granger": "Granger 인과", "stability": "안정성"}


def _why(e: Exception) -> str:
    return str(e.args[0] if isinstance(e, KeyError) and e.args else e)


def _free_for(wf, name: str, kind: str) -> None:
    """그 이름으로 둘 수 있나 — 시리즈나 다른 종류의 객체가 쓰는 이름이면 까닭."""
    if wf._col(name) is not None:
        raise ActionError(_name_clash(wf, name, label(kind), f"{kind if kind != 'equation' else 'eq'}_{name.lower()}"))
    o = wf._objects.get(name.lower())
    if o is not None and o.kind != kind:
        raise ActionError(f"'{name}'은(는) {label(o.kind)} 객체입니다 — 다른 이름을 쓰세요")


def _is_stale(wf, name: str) -> Optional[str]:
    return next((x["detail"] for x in eqfile.stale(wf) if x["object"] == name), None)


# ---------------------------------------------------------------------------
# 추정
# ---------------------------------------------------------------------------
@action(FileAction("var", "VAR 추정", "추정", True,
                   args=[Arg("name", "VAR 이름(객체)", kind="object", metavar="이름"),
                         Arg("series", "변수 — 시리즈 · 식 · 그룹(둘 이상, 예: dlog(Y) R). 충격반응은 이 차례로 셈한다", nargs="+", kind="series", metavar="변수")],
                   options=[Opt("lags", "int", 1, help="시차 수(기본 1)", metavar="N"),
                            Opt("trend", "choice", "c", tuple(TRENDS), help="결정항(기본 c) — n 없음 · c 상수 · ct 상수와 추세")],
                   help="VAR 를 추정해 이 파일에 둔다(같은 이름이면 다시 추정) — 모형에 넣을 수 있고 충격반응 · 분산분해 · 전망은 varview 로",
                   example='equion toy.equion var v1 "dlog(Y)" R --lags 2'))
def _var(wf, ctx, name, series, lags=1, trend="c"):
    return _estimate(wf, ctx, "var", name, series, lambda s: wf.var(name, s, lags=lags, trend=trend))


@action(FileAction("vecm", "VECM 추정", "추정", True,
                   args=[Arg("name", "VECM 이름(객체)", kind="object", metavar="이름"),
                         Arg("series", "변수(수준) — 시리즈 · 식 · 그룹(둘 이상, 예: RL R). 공적분 벡터는 첫 변수의 계수를 1 로 둔다", nargs="+",
                             kind="series", metavar="변수")],
                   options=[Opt("lags", "int", 1, help="차분 시차 수(기본 1, 0 이상)", metavar="N"),
                            Opt("rank", "int", 1, help="공적분 순위(기본 1 — 분석 coint 로 정한다)", metavar="N"),
                            Opt("det", "choice", "ci", DETS, help="결정항(기본 ci) — " + " · ".join(f"{k} {v}" for k, v in DET_KO.items()))],
                   help="VECM(Johansen)을 추정해 이 파일에 둔다(같은 이름이면 다시 추정) — 모형에 넣을 수 있고 충격반응 · 분산분해 · 전망은 varview 로",
                   example="equion toy.equion vecm k1 RL R --rank 1"))
def _vecm(wf, ctx, name, series, lags=1, rank=1, det="ci"):
    return _estimate(wf, ctx, "vecm", name, series, lambda s: wf.vecm(name, s, lags_diff=lags, rank=rank, deterministic=det))


def _estimate(wf, ctx, kind: str, name: str, series: Sequence[str], fit) -> Result:
    _free_for(wf, name, kind)
    names = [str(s) for s in _expand_groups(wf, series)]
    had = {e.name for e in joint.derived(wf, name)}
    try:
        o = quiet(fit, names)
    except ERRORS as e:
        raise ActionError(f"{label(kind)} 추정({' '.join(names)}): {_why(e)}") from None
    res = show(wf, o, f"{o.name} — {os.path.basename(ctx.path)}", _Tables())
    moved = [e.name for e in joint.derived(wf, name)]
    freed = sorted(had - set(moved))
    res.summary = f"{_method(o)} {' '.join(o.series)} — n={o.fit.nobs}" + (f" · 나온 식 {', '.join(moved)} 의 계수도 새로" if moved else "") + (
        f" · 계수를 정해 둔 식으로 남긴 것 {', '.join(freed)}" if freed else "")
    res.data.update({"updated": moved, "freed": freed})
    res.changed = True
    res.view = command_text("show", {"target": o.name}, {})
    return res


@action(FileAction("ecm", "오차수정모형", "추정", True,
                   args=[Arg("name", "단기식의 이름(장기식은 이름_lr)", kind="object", metavar="이름"),
                         Arg("y", "목표 — 시리즈나 식(보통 로그 수준, 예: log(CN))", kind="series", metavar="목표"),
                         Arg("x", "설명 변수(하나 이상, 예: log(Y))", nargs="+", kind="series", metavar="설명변수", label="설명 변수")],
                   options=[Opt("lags", "int", 0, help="단기식에 넣을 차분 시차 수(기본 0)", metavar="N"),
                            Opt("method", "choice", "two-step", ("two-step", "nls"), help="two-step 장기식을 먼저(기본) · nls 장기와 단기를 한 번에")],
                   help="오차수정모형을 추정해 장기식과 단기식을 식으로 둔다 — 단기식을 모형에 넣는다. 장기식이 바뀌면 단기식의 균형 오차도 다시 만든다(refresh)",
                   example='equion toy.equion ecm ecm_cn "log(CN)" "log(Y)" --lags 1'))
def _ecm(wf, ctx, name, y, x, lags=0, method="two-step"):
    xs = [str(s) for s in _expand_groups(wf, x)]
    lr = f"{name}_lr"
    _free_for(wf, name, "equation")
    had = wf._objects.get(lr.lower())
    own = str(((getattr(wf._objects.get(name.lower()), "origin", None) or {}).get("object")) or "").lower() == lr.lower()
    if method == "two-step":
        _free_for(wf, lr, "equation")
        if had is not None and not own:
            raise ActionError(f"장기식의 이름 '{lr}'을(를) 이미 다른 식이 씁니다 — 다른 이름을 쓰세요")
    snap = {k: wf._objects.get(k) for k in (name.lower(), lr.lower())}
    try:
        e = quiet(wf.ecm, name, y, xs, method=method, lags=lags)
    except ERRORS as ex:
        for k, o in snap.items():                  # 장기식만 추정되고 단기식이 실패한 채로 남지 않게
            wf._objects.pop(k, None)
            if o is not None:
                wf._objects[k] = o
        raise ActionError(f"오차수정모형({y} · {' · '.join(xs)}): {_why(ex)}") from None
    if method == "nls" and (had is None or own):   # 한 번에 추정하면 장기식은 시작값을 정할 때만 쓴다
        wf._objects.pop(lr.lower(), None)
        e.shortrun.origin = {"ecm": e.shortrun.origin["ecm"]}
    res = _show_equation(wf, e.shortrun, f"{e.shortrun.name} — {os.path.basename(ctx.path)}", _Tables())
    hl = e.half_life
    res.summary = (f"오차수정 {y} — 조정 속도 {_fmt(float(e.adjustment['계수']))}" + (f" · 반감기 {hl:.1f}기" if np.isfinite(hl) else "")
                   + (f" · 장기식 {lr}" if method == "two-step" else " · 한 번에 추정(NLS)"))
    res.changed = True
    res.view = command_text("show", {"target": e.shortrun.name}, {})
    return res


def keep(wf, ctx, analysis: str, name: str, target: str, opts: dict) -> Result:
    """분석 var · vecm · ecm 의 결과를 그 객체로 남긴다 — 분석과 같은 설정 · 같은 표본으로."""
    from ..projects.analyses import _tokens
    items = _tokens(target)
    if analysis == "ecm":
        return _ecm(wf, ctx, name, items[0], items[1:], lags=opts["lags"], method=opts["method"])
    if analysis == "var":
        return _var(wf, ctx, name, items, lags=opts["lags"], trend=opts["trend"])
    return _vecm(wf, ctx, name, items, lags=opts["lags_diff"], rank=opts["rank"], det=opts["det"])


# ---------------------------------------------------------------------------
# 보기 — 객체의 내용
# ---------------------------------------------------------------------------
def _method(o) -> str:
    if o.kind == "var":
        return f"VAR({o.fit.p})"
    if o.kind == "vecm":
        return f"VECM(순위 {o.fit.rank} · 차분 시차 {o.fit.k_diff})"
    return (o.method or "").upper()


def _det(o) -> str:
    if o.kind == "var":
        return TRENDS[o.fit.trend]
    return DET_KO.get(o.fit.det, o.fit.det)


def _used(wf, o) -> str:
    """추정에 쓴 기간 — 시차로 준 앞부분을 뺀 것."""
    idx = o._index[len(o._index) - int(o.fit.nobs):] if o.kind != "system" else o._index
    return f"{wf._label(idx[0])}~{wf._label(idx[-1])}"


def _made(wf, o) -> List[dict]:
    """그 객체에서 나온 식들과 그것을 쓰는 모형."""
    return [{"식": e.name, "변수": e.origin["series"], "쓰는 모형": ", ".join(joint.users(wf, e)) or "–"} for e in joint.derived(wf, o.name)]


def _coef_tables(T, title: str, est: pd.DataFrame, se: Optional[pd.DataFrame] = None) -> str:
    out = T.table(title, est, index=True)
    if se is not None:
        out += "\n\n" + T.table(f"{title} — t값", est / se, index=True, digits=2)
    return out


def show(wf, o, title: str, T) -> Result:
    """시스템 · VAR · VECM 의 내용 — 계수 표 · 통계 · 나온 식."""
    if o.fit is None:
        return Result(o.name, _doc(title, "추정 전입니다."), data={"name": o.name, "kind": o.kind}, facts=_facts(("상태", "추정 전")))
    old = _is_stale(wf, o.name)
    made = _made(wf, o)
    data = {"name": o.name, "kind": o.kind, "method": _method(o), "smpl": o.smpl, "stale": bool(old), "equations": [r["식"] for r in made]}
    state = ("상태", "낡음 — 추정 뒤 자료가 바뀌었습니다(다시 계산하면 맞습니다)" if old else None)
    tail = " — **낡음**: 추정 뒤 자료가 바뀌었습니다(다시 계산하면 맞습니다)." if old else "."
    if o.kind == "system":
        lines = list(o._lines)
        lead = f"{_method(o)} · 식 {len(lines)}개 · 표본 {_used(wf, o)}({_nobs(o)}기){tail}"
        secs = [("계수", T.table("계수 추정값", o.output().data, index=True)), ("식마다", T.table("식마다의 통계", o.equation_stats(), index=True))]
        facts = _facts(("방법", _method(o)), ("식", f"{len(lines)}개"), ("표본", f"{_used(wf, o)} ({_nobs(o)}기)"), state)
        data.update({"lines": lines, "coefficients": {str(k): _num(v) for k, v in o.coefs.items()},
                     "std_errors": {str(k): _num(v) for k, v in o.stderrs.items()}})
    else:
        lead = f"{_method(o)} · 변수 {', '.join(o.series)} · 결정항 {_det(o)} · 표본 {_used(wf, o)}({o.fit.nobs}기){tail}"
        facts = _facts(("방법", _method(o)), ("변수", ", ".join(o.series), "code"), ("결정항", _det(o)), ("표본", f"{_used(wf, o)} ({o.fit.nobs}기)"), state)
        data.update({"series": list(o.series), **o._settings(), "n_obs": int(o.fit.nobs)})
        secs = _var_parts(o, T, data) if o.kind == "var" else _vecm_parts(o, T, data)
    if made:
        secs.append(("나온 식", T.table("모형에 넣은 식 — 계수는 이 객체의 추정값을 따른다", pd.DataFrame(made))))
    return Result(o.name, _doc(title, lead, secs), data=data, facts=facts)


def _nobs(o) -> int:
    return int(o.fit.resid.shape[0]) if o.kind == "system" else int(o.fit.nobs)


def _var_parts(o, T, data) -> list:
    f, ic = o.fit, o.ic()
    y = o._used.iloc[f.p:]
    r2 = {s: 1.0 - float((o.resid[s] ** 2).sum() / ((y[s] - y[s].mean()) ** 2).sum()) for s in o.series}
    per = pd.DataFrame({"R²": r2, "회귀 표준오차": np.sqrt(np.diag(o.sigma.to_numpy()))}, index=o.series)
    stat = pd.DataFrame([{"AIC": ic["aic"], "BIC": ic["bic"], "HQ": ic["hqic"], "가장 큰 근": float(np.abs(f.eigenvalues()).max()),
                          "안정": "예" if f.is_stable else "아니오"}])
    data.update({"coefficients": {s: {k: _num(v) for k, v in o.coefs[s].items()} for s in o.series},
                 "std_errors": {s: {k: _num(v) for k, v in o.stderrs[s].items()} for s in o.series},
                 "statistics": {**{k: _num(v) for k, v in ic.items()}, "stable": bool(f.is_stable)}, "r_squared": {k: _num(v) for k, v in r2.items()}})
    return [("계수", _coef_tables(T, "계수(열이 식 하나)", o.coefs, o.stderrs)),
            ("통계", T.table("적합 통계", stat) + "\n\n" + T.table("식마다", per, index=True))]


def _vecm_parts(o, T, data) -> list:
    f = o.fit
    data.update({"alpha": {c: {k: _num(v) for k, v in o.alpha[c].items()} for c in o.alpha}, "beta": {c: {k: _num(v) for k, v in o.beta[c].items()} for c in o.beta},
                 "gamma": {k: {c: _num(v) for c, v in r.items()} for k, r in o.gamma.iterrows()}, "eigenvalues": [_num(x) for x in f.eigenvalues]})
    secs = [("장기 관계", T.table("공적분 벡터 β — 관계마다 이 계수로 묶은 값이 0 이면 균형", o.beta, index=True)),
            ("조정 속도", T.table("조정 속도 α — 균형에서 벗어난 값에 각 변수가 반응하는 크기", o.alpha, index=True))]
    if o.gamma.shape[1]:
        secs.append(("단기 계수", T.table("단기 계수 Γ(행이 식 하나)", o.gamma, index=True)))
    secs.append(("통계", "Johansen 고윳값: " + ", ".join(_fmt(float(x)) for x in f.eigenvalues) + "."))
    return secs


def equation_parts(wf, o, T) -> tuple:
    """식의 보기에 덧붙일 것 — 어디서 나온 식인가, 오차수정모형이면 조정 속도와 장기 계수. (방법 이름, 앞글에 더할 짝, 절, 자료)"""
    src = joint.source_of(wf, o)
    if src is not None:
        who = f"{label(src.kind)} {src.name}"
        return who, [("나온 곳", who)], [], {"from": src.name}
    e = joint.ecm_result(wf, o, coint=True)
    if e is None:
        return None, [], [], {}
    a, hl = e.adjustment, e.half_life
    p = None if e.coint is None else float(e.coint.pvalue)
    row = {"조정 속도 α": a["계수"], "표준오차": a["표준오차"], "t값": a["t값"], "반감기(기)": hl if np.isfinite(hl) else None,
           "Engle-Granger p값": p}
    body = T.table("균형으로 돌아가는 속도", pd.DataFrame([row]))
    long = e.longrun()
    if e.method == "two-step":
        long = long[["계수"]]
    body += "\n\n" + T.table(f"장기 관계 — {e.y} 의 균형" + (f"(장기식 {e.longrun_eq.name})" if e.method == "two-step" else ""), long, index=True)
    data = {"ecm": {"method": e.method, "y": e.y, "x": list(e.xs), "adjustment": _num(a["계수"]), "half_life": _num(hl), "coint_pvalue": _num(p),
                    "longrun": {str(k): _num(v) for k, v in long["계수"].items()},
                    "longrun_equation": e.longrun_eq.name if e.method == "two-step" else None}}
    kind = "두 단계" if e.method == "two-step" else "한 번에(NLS)"
    return None, [("오차수정모형", kind + (f" · 장기식 {e.longrun_eq.name}" if e.method == "two-step" else ""))], [("오차수정", body)], data


# ---------------------------------------------------------------------------
# 보기 — 동학
# ---------------------------------------------------------------------------
@action(FileAction("varview", "VAR · VECM 의 다른 보기", "추정", False,
                   args=[Arg("name", "VAR · VECM 이름", kind="object", metavar="이름")],
                   options=[Opt("what", "choice", "irf", tuple(WHATS), help="무엇을(기본 irf) — " + " · ".join(f"{k} {v}" for k, v in WHATS.items())),
                            Opt("periods", "int", None, help="몇 기까지(충격반응 · 분산분해 12, 전망 8, 시차 고르기 8)", metavar="N"),
                            Opt("shock", "choice", "sd", ("sd", "unit"), help="충격반응의 충격 — sd 촐레스키 1 표준편차(기본 — 변수의 차례가 뜻을 갖는다) · unit 그 변수만 1")],
                   help="저장해 둔 VAR · VECM 의 충격반응 · 예측오차 분산분해 · 전망 · 시차 고르기 · Granger · 안정성(파일을 고치지 않는다)",
                   example="equion toy.equion varview v1 --what irf --periods 12"))
def _varview(wf, ctx, name, what="irf", periods=None, shock="sd"):
    o = wf._objects.get(str(name).lower())
    if o is None or o.kind not in ("var", "vecm"):
        have = [x.name for x in wf._objects.values() if x.kind in ("var", "vecm")]
        raise ActionError(f"'{name}'은(는) 이 파일의 VAR · VECM 이 아닙니다" + (f" — 있는 것: {', '.join(have)}" if have else " — var · vecm 으로 먼저 추정하세요"))
    if o.fit is None:
        raise ActionError(f"{o.name}: 아직 추정하지 않았습니다")
    if what in ("lags", "granger") and o.kind == "vecm":
        raise ActionError(f"{WHATS[what]} 은(는) VAR 에서만 봅니다 — VECM 의 시차는 수준 VAR 의 시차에서 1 을 뺀 것입니다")
    n = periods if periods is not None else 8 if what in ("forecast", "lags") else 12
    if n < 1 or n > 200:
        raise ActionError(f"--periods 는 1 에서 200 사이입니다(받은 값 {n})")
    T = _Tables()
    try:
        lead, secs, data = {"irf": _irf, "fevd": _fevd, "forecast": _forecast, "lags": _lags, "granger": _granger, "stability": _stability}[what](
            wf, o, T, n, shock)
    except ERRORS as e:
        raise ActionError(f"{WHATS[what]}({o.name}): {_why(e)}") from None
    old = _is_stale(wf, o.name)
    if old:
        lead += " **낡음**: 추정 뒤 자료가 바뀌었습니다(다시 계산하면 맞습니다)."
    return Result(WHATS[what], _doc(f"{o.name} {WHATS[what]} — {os.path.basename(ctx.path)}", f"{_method(o)} · {', '.join(o.series)}. {lead}", secs),
                  data={"name": o.name, "kind": o.kind, "what": what, "periods": n, "stale": bool(old), **data})


def _pick_rows(df: pd.DataFrame) -> pd.DataFrame:
    """표에 넣을 기 — 짧으면 모두, 길면 앞은 촘촘히 뒤는 드문드문."""
    if len(df) <= 14:
        return df
    last = int(df.index[-1])
    want = [k for k in (0, 1, 2, 3, 4, 6, 8, 12, 16, 20, 24, 30, 40, 60, 80, 100, 150, 200) if k in df.index]
    return df.loc[sorted({*want, last})]


def _irf(wf, o, T, n, shock):
    R = o.irf(n, orth=shock == "sd")
    unit = "촐레스키 1 표준편차 충격" if shock == "sd" else "그 변수에만 1 만큼의 충격"
    lead = f"{unit}, {n}기까지." + (f" 충격은 {' → '.join(o.series)} 차례로 풀었습니다 — 앞의 변수는 뒤의 충격에 그 기에는 반응하지 않습니다." if shock == "sd" else "")
    if o.kind == "vecm":
        lead += " 수준의 반응이라 0 으로 돌아가지 않을 수 있습니다."
    lead += " 신뢰구간은 셈하지 않습니다."
    secs, data = [], {}
    for s in o.series:
        df = R[s].copy()
        df.columns = [f"{c} 충격" for c in df.columns]
        rows = [{"기": int(h), "충격": str(c), "반응": _short(v)} for h, r in R[s].iterrows() for c, v in r.items()]
        spec = {"height": 200, "width": "container", "data": {"values": rows},
                "layer": [{"data": {"values": [{}]}, "mark": {"type": "rule", "strokeDash": [4, 3]}, "encoding": {"y": {"datum": 0}}},
                          {"mark": {"type": "line"}, "encoding": {
                              "x": {"field": "기", "type": "quantitative", "title": "기", "axis": {"tickMinStep": 1}},
                              "y": {"field": "반응", "type": "quantitative", "title": None},
                              "color": {"field": "충격", "type": "nominal", "title": "충격", "sort": None}}}]}
        secs.append((f"{s} 의 반응", T.chart(f"{s} 의 반응", spec) + "\n\n" + T.table(f"{s} 의 반응", _pick_rows(df), index=True)))
        data[s] = {str(c): [_num(v) for v in R[s][c]] for c in R[s].columns}
    return lead, secs, {"shock": shock, "irf": data}


def _fevd(wf, o, T, n, shock):
    D = o.fevd(n)
    lead = f"예측 오차의 분산을 어느 충격이 만드나(%), {n}기까지 — 촐레스키, 차례는 {' → '.join(o.series)}."
    secs, data = [], {}
    for s in o.series:
        df = D[s] * 100
        rows = [{"기": int(h), "충격": str(c), "몫": _short(v)} for h, r in df.iterrows() for c, v in r.items()]
        spec = {"height": 200, "width": "container", "data": {"values": rows}, "mark": {"type": "bar"},
                "encoding": {"x": {"field": "기", "type": "ordinal", "title": "기", "axis": {"labelAngle": 0}},
                             "y": {"field": "몫", "type": "quantitative", "title": "%", "stack": "zero", "scale": {"domain": [0, 100]}},
                             "color": {"field": "충격", "type": "nominal", "title": "충격", "sort": None}}}
        tab = df.rename(columns={c: f"{c} 충격(%)" for c in df.columns})
        secs.append((f"{s} 의 분산", T.chart(f"{s} 의 예측오차 분산", spec) + "\n\n" + T.table(f"{s} 의 예측오차 분산(%)", _pick_rows(tab), index=True, digits=1)))
        data[s] = {str(c): [_num(v / 100) for v in df[c]] for c in df.columns}
    return lead, secs, {"fevd": data}


def _forecast(wf, o, T, n, shock):
    fc = o.forecast(n)
    used = o._used
    lead = (f"추정에 쓴 자료의 끝 {wf._label(used.index[-1])} 다음부터 {n}기의 점 예측입니다. 파일의 시리즈로 넣지는 않습니다"
            " — 다른 식과 함께 풀려면 모형에 넣고 전망(forecast)을 하세요.")
    tab = fc.reset_index()
    secs = [("예측값", T.table("예측값", tab))]
    back = used.tail(max(12, n))
    for s in o.series:
        rows = [{"기간": wf._label(t), "구분": "실측", "값": _short(float(v))} for t, v in back[s].items()]
        rows.append({"기간": rows[-1]["기간"], "구분": "예측", "값": rows[-1]["값"]})             # 선이 이어지게 끝 실측에서 시작한다
        rows += [{"기간": str(p), "구분": "예측", "값": _short(float(v))} for p, v in fc[s].items()]
        order = list(dict.fromkeys(r["기간"] for r in rows))
        spec = {"height": 200, "width": "container", "data": {"values": rows}, "mark": {"type": "line"},
                "encoding": {"x": {"field": "기간", "type": "ordinal", "title": None, "sort": order, "axis": {"labelOverlap": True}},
                             "y": {"field": "값", "type": "quantitative", "scale": {"zero": False}, "title": None},
                             "color": {"field": "구분", "type": "nominal", "title": None, "sort": ["실측", "예측"]},
                             "strokeDash": {"field": "구분", "type": "nominal", "title": None, "sort": ["실측", "예측"]}}}
        secs.append((s, T.chart(f"{s} — 실측과 예측", spec)))
    return lead, secs, {"periods_label": [str(p) for p in fc.index], "forecast": {str(s): [_num(v) for v in fc[s]] for s in fc}}


def _lags(wf, o, T, n, shock):
    room = (len(o._used) - 2) // (len(o.series) + 1) - 1        # 시차가 많아 셈할 수 없게 되기 전까지
    n = max(1, min(n, room))
    t = quiet(o.lag_order, n)
    best = {c: int(t.data.index[t.data[f"{c}*"] == "*"][0]) for c in ("AIC", "BIC", "HQ", "FPE")}
    lead = f"지금 시차 {o.fit.p}. 정보기준이 고른 시차는 " + " · ".join(f"{k} {v}" for k, v in best.items()) + " 입니다(값이 가장 작은 것)."
    df = t.data[["AIC", "BIC", "HQ", "FPE"]].reset_index()
    return lead, [("시차마다", T.table("시차마다의 정보기준", df))], {"selected": best, "table": json.loads(df.to_json(orient="split", force_ascii=False))}


def _granger(wf, o, T, n, shock):
    P = quiet(o.granger_table).data
    hit = [f"{c} → {e}" for c, r in P.iterrows() for e, p in r.items() if str(c) != str(e) and np.isfinite(p) and p < 0.05]
    lead = f"행의 변수가 열의 변수를 예측하는 데 도움이 되나 — 시차 {o.fit.p} 의 F 검정 p값. 5%에서 유의한 것: " + (", ".join(hit) if hit else "없음") + "."
    return lead, [("p값", T.table("Granger p값(행 원인 · 열 결과)", P, index=True))], {
        "pvalues": {str(c): {str(e): _num(p) for e, p in r.items()} for c, r in P.iterrows()}, "significant": hit}


def _stability(wf, o, T, n, shock):
    t = quiet(o.stability)
    lead = " ".join(t.head).replace("⚠ ", "") + "."
    return lead, [("근", T.table("동반행렬의 근", t.data))], {"moduli": [_num(x) for x in t.data["모듈러스"]]}


__all__ = ["KEEPS", "keep", "show", "equation_parts"]
