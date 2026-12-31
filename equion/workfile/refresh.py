#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""낡은 결과를 다시 계산한다 (0.14.0, D79) — 낡은 식을 다시 추정하고, 낡은 풀이를 다시 푼다.

'다시 추정'(est)과 다른 점은 설정이다. 여기서는 그 결과를 처음 계산할 때 쓴 것(추정법 · 표본 · 공분산 · 가중치 · 풀이 구간 · 전망의 채우는 규칙)을
그대로 쓴다. 파일의 지금 표본은 보지 않는다. 바뀐 것은 자료뿐이므로 앞뒤의 차이가 곧 자료가 바뀐 몫이다.

차례는 함께 추정한 것(시스템 · VAR · VECM) → 식 → 오차수정모형의 단기식 → 풀이다. 시스템 · VAR · VECM 에서 나온 식은 따로 추정하지 않는다 — 그 객체를
다시 추정하고 새 계수를 식에 옮긴다(0.14 까지는 식의 계수를 그대로 두고 다시 추정했다고 알렸다 — D81). 단기식은 장기식의 새 계수로 균형 오차를 다시
만든다. 식을 다시 추정하면 그것을 쓰는 풀이가 새로 낡으므로, 풀이는 식이 끝난 뒤에 다시 살핀다. 식 하나를 다시 추정하지 못하면 그 식을 쓰는
모형은 풀지 않는다 — 옛 계수로 푼 결과를 새것처럼 보이지 않게.

식으로 만든 시리즈(genr)는 값만 남아 낡음을 표시하지 않는다. 대신 한 일의 기록에서 만든 식을 찾아 지금 재료로 다시 셈해 보고, 값이 다르면 이름을
알린다(`outdated_series`). 다시 만드는 것은 시킬 때만(series=True)이다 — 그 뒤에 Python 으로 고친 값일 수 있어 저절로 덮지 않는다.
"""

import re
import shlex
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from .. import progress
from . import eqfile


@dataclass
class RefreshResult:
    """`wf.refresh()` 의 결과 — done(다시 계산한 것) · failed(못 한 것과 까닭) · left(아직 낡은 것) · series(재료와 맞지 않는 시리즈) · made(다시 만든 시리즈)."""

    done: List[dict] = field(default_factory=list)
    failed: List[dict] = field(default_factory=list)
    left: List[dict] = field(default_factory=list)
    series: List[dict] = field(default_factory=list)
    made: List[dict] = field(default_factory=list)
    fresh: List[str] = field(default_factory=list)        # 이름을 주었지만 낡지 않은 것

    def __repr__(self):
        return f"<다시 계산: {self.text() or '없음'}>"

    def text(self) -> str:
        """한 줄 — 한 일의 기록에 남는 글.

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> _ = wf.equation("eq_i").ls("I c Y(-1) R")
            >>> wf["R"] = wf["R"] + 0.1
            >>> wf.refresh().text()
            '식 1 다시 계산'
        """
        n = {k: sum(x["kind"] == k for x in self.done) for k in ("system", "var", "vecm", "equation", "solution")}
        did = " · ".join(f"{lab} {k}" for lab, k in (("시리즈", len(self.made)), ("시스템", n["system"]), ("VAR", n["var"]), ("VECM", n["vecm"]),
                                                     ("식", n["equation"]), ("풀이", n["solution"])) if k)
        bad = f"못 한 것 {len(self.failed)}({', '.join(_label(x) for x in self.failed[:4])}{' …' if len(self.failed) > 4 else ''})" if self.failed else ""
        return " · ".join(x for x in (f"{did} 다시 계산" if did else "", bad) if x)


def _label(x: dict) -> str:
    sc = x.get("scenario")
    return x["object"] if not sc or str(sc).lower() == "baseline" else f"{x['object']}:{sc}"


# ---------------------------------------------------------------------------
# 식으로 만든 시리즈
# ---------------------------------------------------------------------------
_UNKNOWN = object()
_CELL = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*=")


def _writers(wf) -> List[dict]:
    """한 일의 기록에서 — 지금 값이 genr 한 줄로 만들어진 시리즈마다 {name, expr, smpl, until}. 그 뒤에 다른 길로 고친 것은 뺀다."""
    from ..formula.parser import normalize, split_equation
    out: Dict[str, dict] = {}
    smpl = _UNKNOWN                                        # 이 파일이 처음부터 여기서 만든 것이 아니면 표본을 모른다
    for e in wf._log:
        try:
            w = shlex.split(str(e.get("cmd") or ""))
        except ValueError:
            continue
        if not w or e.get("ok") is False:
            continue
        head, rest = w[0], w[1:]
        opts = {rest[i]: rest[i + 1] for i in range(len(rest) - 1) if rest[i].startswith("--")}
        if head == "new":
            smpl = None
        elif head == "smpl" and rest:
            smpl = None if rest[0].lower() in ("all", "@all") else tuple(rest[:2]) if len(rest) > 1 else _UNKNOWN
        elif head == "genr" and rest:
            try:
                name = split_equation(normalize(rest[0]))[0].strip()
            except ValueError:
                continue
            out.pop(name.lower(), None)
            if smpl is not _UNKNOWN:
                out[name.lower()] = {"name": name, "expr": rest[0], "smpl": smpl, "until": None}
        elif head == "edit":
            for n in _CELL.findall(" ".join(x for x in rest if not x.startswith("--"))):
                out.pop(n.lower(), None)
        elif head == "import":
            got = e.get("series")
            if not isinstance(got, list):                  # 0.13 까지는 무엇을 가져왔는지 적지 않았다
                out.clear()
            else:
                for n in got:
                    out.pop(str(n).lower(), None)
        elif head == "delete":
            for n in rest:
                out.pop(n.lower(), None)
        elif head == "seas" and rest:
            for suf in ("_sa", "_sf"):
                out.pop((opts.get("--name") or rest[0]).lower() + suf, None)
        elif head == "disagg" and len(rest) > 1:
            out.pop((opts.get("--name") or rest[1]).lower(), None)
        elif head == "forecast" and "--exog-fill" in rest and len(rest) > 1:
            for x in out.values():                         # 전망 구간의 값은 규칙으로 채운 것일 수 있다
                x["until"] = min((v for v in (x["until"], wf_pos(wf, rest[1])) if v is not None), default=None)
        elif (head == "rename" and len(rest) > 1) or (head == "meta" and rest and "--rename" in opts):
            from .rename import swap
            a, b = rest[0], rest[1] if head == "rename" else opts["--rename"]
            for k in list(out):
                x = out.pop(k)
                x["expr"] = swap(x["expr"], {a.lower(): b})
                x["name"] = b if k == a.lower() else x["name"]
                out[x["name"].lower()] = x
    return list(out.values())


def wf_pos(wf, period: str) -> Optional[int]:
    """그 기간의 자리 — 파일 밖이거나 읽을 수 없으면 None."""
    from ..data.periods import parse_period, period_starts
    try:
        p = parse_period(period, wf.freq)
        return int(wf.data.index.searchsorted(period_starts(p, p, wf.freq)[0]))
    except (ValueError, KeyError):
        return None


def _again(wf, w: dict) -> Optional[Tuple[str, np.ndarray, np.ndarray]]:
    """만든 때의 식과 표본으로 다시 셈한 값 — (열 이름, 값, 다시 쓸 칸). 셈할 수 없거나 자기 값을 고치는 식이면 None."""
    from ..data.periods import parse_period
    col = wf._col(w["name"])
    if col is None or col.lower() in wf._results:
        return None
    old = wf._smpl
    try:
        wf._smpl = None if w["smpl"] is None else (parse_period(w["smpl"][0], wf.freq), parse_period(w["smpl"][1], wf.freq, end=True))
        _, vals, own = wf._genr_values(w["expr"], True)
        if own:                                            # X = X*1.1 — 다시 하면 두 번 고친다
            return None
        mask = wf._smpl_mask()
    except Exception:  # noqa: BLE001 — 알리는 것이 일이다: 재료가 지워졌거나 식이 옛것이면 넘어간다
        return None
    finally:
        wf._smpl = old
    if w["until"] is not None:
        mask = mask & (np.arange(len(mask)) < w["until"])
    now = wf.data[col].to_numpy(dtype=float)
    diff = mask & np.isfinite(vals) & ~(np.isfinite(now) & np.isclose(now, vals, rtol=1e-9, atol=1e-12))
    return col, vals, diff


def outdated_series(wf) -> List[dict]:
    """지금 재료로 다시 만들면 값이 달라지는 시리즈 — [{name, expr, n, first, last}]. 한 일의 기록에 genr 로 남은 것만 본다."""
    out = []
    for w in _writers(wf):
        got = _again(wf, w)
        if got is not None and got[2].any():
            at = np.flatnonzero(got[2])
            out.append({"name": str(got[0]), "expr": w["expr"], "n": int(len(at)), "first": wf._label(wf.data.index[at[0]]),
                        "last": wf._label(wf.data.index[at[-1]])})
    return out


def _remake(wf, only: Optional[set]) -> List[dict]:
    """재료와 맞지 않는 시리즈를 만든 식으로 다시 — 서로 물린 것이 있으므로 더 바뀌지 않을 때까지."""
    made: Dict[str, dict] = {}
    writers = _writers(wf)
    for _ in range(len(writers) + 1):
        moved = False
        for w in writers:
            if only is not None and w["name"].lower() not in only:
                continue
            got = _again(wf, w)
            if got is None or not got[2].any():
                continue
            col, vals, diff = got
            now = wf.data[col].to_numpy(dtype=float).copy()
            at = np.flatnonzero(diff)
            now[at] = vals[at]
            wf._data.set_user_columns({col: now})
            made.setdefault(str(col), {"name": str(col), "expr": w["expr"], "n": int(len(at)), "first": wf._label(wf.data.index[at[0]]),
                                       "last": wf._label(wf.data.index[at[-1]])})
            moved = True
        if not moved:
            break
    return list(made.values())


# ---------------------------------------------------------------------------
# 앞과 뒤
# ---------------------------------------------------------------------------
def _num(x) -> Optional[float]:
    x = float(x)
    return x if np.isfinite(x) else None


def _equation_entry(o, before: Tuple[dict, dict]) -> dict:
    """식 하나의 앞뒤 — 관측 수 · R² · 앞의 표준오차에 견주어 가장 크게 달라진 계수."""
    (st0, rr0), eq = before, o.eq
    st, rr = eq.statistics or {}, eq.regression_results or {}
    out = {"object": o.name, "kind": "equation", "method": st.get("method") or eq.method.upper(),
           "smpl": [eq.smpl_start, eq.smpl_end], "n_obs": [st0.get("n_obs"), st.get("n_obs")],
           "r_squared": [_num(x.get("r_squared", np.nan)) for x in (st0, st)], "largest": None}
    b0, b1, se = rr0.get("coefficients") or {}, rr.get("coefficients") or {}, rr0.get("std_errors") or {}
    top = None
    for k in b1:
        if k not in b0 or b0[k] == b1[k]:
            continue
        s = float(se.get(k) or np.nan)
        size = abs(b1[k] - b0[k]) / s if np.isfinite(s) and s > 0 else abs(b1[k] - b0[k]) / max(abs(b0[k]), 1e-300)
        if np.isfinite(size) and (top is None or size > top[0]):
            top = (size, k, s)
    if top is not None:
        out["largest"] = {"name": top[1], "before": float(b0[top[1]]), "after": float(b1[top[1]]), "se": _num(top[2])}
    return out


def _flat(o) -> Dict[str, Tuple[float, float]]:
    """함께 추정한 객체의 계수를 한 줄로 — {이름: (값, 표준오차)}. VECM 은 α · Γ 와 공적분 벡터(표준오차 없음)."""
    if o.kind == "system":
        return {str(k): (float(v), float(o.stderrs[k])) for k, v in o.coefs.items()}
    if o.kind == "var":
        se = o.stderrs
        return {f"{s}: {r}": (float(o.coefs.loc[r, s]), float(se.loc[r, s])) for s in o.coefs.columns for r in o.coefs.index}
    out = {}
    for what, t in (("α", o.alpha), ("β", o.beta), ("Γ", o.gamma)):
        out.update({f"{what} {r}: {c}": (float(t.loc[r, c]), np.nan) for r in t.index for c in t.columns})
    return out


def _joint_method(o) -> str:
    return (o.method or "").upper() if o.kind == "system" else f"VAR({o.fit.p})" if o.kind == "var" else f"VECM(순위 {o.fit.rank})"


def _nobs(o) -> int:
    return int(o.fit.resid.shape[0]) if o.kind == "system" else int(o.fit.nobs)


def _joint_entry(o, before: Dict[str, Tuple[float, float]], n0: int, moved: List[str]) -> dict:
    """함께 추정한 객체 하나의 앞뒤 — 가장 크게 달라진 계수와 새 계수를 받은 식들."""
    out = {"object": o.name, "kind": o.kind, "method": _joint_method(o), "smpl": o.smpl, "n_obs": [n0, _nobs(o)], "largest": None,
           "equations": moved}
    top = None
    for k, (b, _) in _flat(o).items():
        a, s = before.get(k, (np.nan, np.nan))
        if not np.isfinite(a) or a == b:
            continue
        size = abs(b - a) / s if np.isfinite(s) and s > 0 else abs(b - a) / max(abs(a), 1e-300)
        if top is None or size > top[0]:
            top = (size, k, a, b, s)
    if top is not None:
        out["largest"] = {"name": top[1], "before": top[2], "after": top[3], "se": _num(top[4])}
    return out


def _solution_entry(m, r, before: Dict[str, np.ndarray], forecast: bool) -> dict:
    """풀이 하나의 앞뒤 — 기간의 상태 수 · 그 변수의 평균 크기에 견주어 가장 크게 달라진 값."""
    out = {"object": m.name, "kind": "solution", "scenario": r.scenario, "forecast": forecast, "start": r.start, "end": r.end,
           "counts": {k: int(v) for k, v in r.counts().items()}, "largest": None}
    top = None
    for v in r.values.columns:
        a, b = before.get(str(v)), r.values[v].to_numpy(dtype=float)
        if a is None or len(a) != len(b):
            continue
        ok = np.isfinite(a) & np.isfinite(b)
        if not ok.any():
            continue
        scale = float(np.mean(np.abs(a[ok]))) or 1.0
        d = np.where(ok, np.abs(b - a), 0.0) / scale
        i = int(np.argmax(d))
        if d[i] > 1e-12 and (top is None or d[i] > top[0]):
            top = (float(d[i]), str(v), i, float(a[i]), float(b[i]))
    if top is not None:
        _, v, i, a, b = top
        out["largest"] = {"name": v, "period": m._wf._label(r.values.index[i]), "before": a, "after": b,
                          "pct": _num(100.0 * (b - a) / abs(a)) if a else None}
    why = r.why()
    if why:
        out["why"] = why
    return out


# ---------------------------------------------------------------------------
# 다시 계산
# ---------------------------------------------------------------------------
def _pick(wf, names: Sequence[str]) -> Tuple[set, Dict[str, Optional[set]], set]:
    """준 이름들 → (식 · 시스템 · VAR · VECM, {모형: 시나리오들 또는 None(모두)}, 시리즈) — 모두 소문자. 모르는 이름이면 ValueError."""
    from . import joint
    from .objects import EquationObject, ModelObject
    eqs, models, series = set(), {}, set()
    for raw in names:
        name = str(raw).strip()
        base, _, sc = name.partition(":")
        o = wf._objects.get(base.lower())
        if isinstance(o, EquationObject) and not sc:
            if o.eq is None:
                raise ValueError(f"식 {o.name}은(는) 아직 추정 전입니다 — 먼저 추정하세요")
            eqs.add(base.lower())
            if joint.longrun_of(wf, o) is not None:            # 오차수정모형의 단기식 — 낡은 장기 계수로 새것처럼 보이지 않게 장기식부터
                eqs.add(joint.longrun_of(wf, o).name.lower())
        elif o is not None and o.kind in joint.JOINT and not sc:
            if o.fit is None:
                raise ValueError(f"{o.name}은(는) 아직 추정 전입니다 — 먼저 추정하세요")
            eqs |= {base.lower(), *(e.name.lower() for e in joint.derived(wf, o.name))}
        elif isinstance(o, ModelObject):
            if sc and sc.lower() not in o._scenarios:
                raise ValueError(f"시나리오 '{sc}'이(가) 없습니다: {', '.join(o._scenarios)}")
            if sc and sc.lower() not in o._solved:
                raise ValueError(f"{o.name}·{sc}은(는) 아직 풀지 않았습니다 — 먼저 푸세요")
            if not sc:
                models[base.lower()] = None
            elif models.get(base.lower(), ()) is not None:
                models.setdefault(base.lower(), set()).add(sc.lower())
        elif o is None and wf._col(name) is not None:
            if wf._col(name).lower() in wf._results:
                raise ValueError(f"{wf._col(name)}은(는) 풀이 결과입니다 — 그것을 푼 모형의 이름을 주세요")
            if name.lower() not in {w["name"].lower() for w in _writers(wf)}:
                raise ValueError(f"{wf._col(name)}은(는) 식으로 만든 시리즈가 아니거나 그 뒤에 값을 고쳐, 다시 만들 식을 모릅니다")
            series.add(name.lower())
        else:
            what = f"{o.kind} 객체라 낡음을 보지 않습니다" if o is not None else "이 파일에 없습니다"
            raise ValueError(f"'{name}'은(는) {what} — 식 · 시스템 · VAR · VECM · 모형 · 모형:시나리오의 이름을 주세요")
    return eqs, models, series


def refresh(wf, names: Sequence[str] = (), series: bool = False) -> RefreshResult:
    """낡은 결과를 다시 계산한다 — 워크파일의 메서드 `wf.refresh` 가 부른다."""
    from . import joint
    names = [n for n in names if str(n).strip()]
    eqs, models, want = _pick(wf, names)
    res = RefreshResult()

    def solutions(st):
        hits = [(x["object"], str(x["scenario"])) for x in st if x["kind"] == "solution"]
        if not names:
            return hits
        return [(m, s) for m, s in hits if m.lower() in models and (models[m.lower()] is None or s.lower() in models[m.lower()])]

    if series or want:
        res.made = _remake(wf, None if series and not names else want)
    st = eqfile.stale(wf)
    hit = [x["object"] for x in st if x["kind"] != "solution" and (not names or x["object"].lower() in eqs)]
    changing = {n.lower() for n in hit}
    users = {m.name.lower() for m in wf._objects.values() if m.kind == "model" and any(n.lower() in changing for n in m._eq_names)}
    groups: Dict[str, bool] = {}                           # 함께 추정한 객체 → 다시 추정할까(아니면 계수만 식에 옮긴다)
    plain: List[str] = []
    for n in hit:
        o = wf._objects[n.lower()]
        if o.kind in joint.JOINT:
            groups[n.lower()] = True
        elif joint.source_of(wf, o) is not None:
            groups.setdefault(joint.source_of(wf, o).name.lower(), False)
        else:
            plain.append(n)
    for n in groups:
        groups[n] = any(x["object"].lower() == n for x in st)
    todo = [*groups, *sorted(plain, key=lambda n: joint.longrun_of(wf, wf._objects[n.lower()]) is not None)]
    guess = {(m.lower(), s.lower()) for m, s in solutions(st)} | {
        (m, s) for m in users if not names or m in models for s in wf._objects[m]._solved if not names or models[m] is None or s in models[m]}
    if names:
        old = {x["object"].lower() for x in st}
        res.fresh = [n for n in names if n.partition(":")[0].lower() not in old and n.lower() not in want]
        res.fresh += [n for n in names if n.lower() in want and n.lower() not in {x["name"].lower() for x in res.made}]
    bad = set()
    with progress.task("다시 계산", len(todo) + len(guess)) as tell:
        k = 0
        for name in todo:
            tell(k, name)
            k += 1
            o = wf._objects[name.lower()]
            if o.kind in joint.JOINT:
                mine = [e.name for e in joint.derived(wf, o.name)]
                b0, n0 = _flat(o), _nobs(o)
                try:
                    if groups[name.lower()]:
                        o.refresh()
                    else:
                        joint.sync(o)
                except Exception as e:  # noqa: BLE001
                    bad |= {name.lower(), *(x.lower() for x in mine)}
                    res.failed.append({"object": o.name, "kind": o.kind, "why": _reason(e)})
                    continue
                res.done.append(_joint_entry(o, b0, n0, mine))
                continue
            lr = joint.longrun_of(wf, o)
            if lr is not None and lr.name.lower() in bad:
                bad.add(name.lower())
                res.failed.append({"object": o.name, "kind": "equation", "why": f"장기식 {lr.name}을(를) 다시 추정하지 못해 그대로 두었습니다"})
                continue
            before = (dict(o.eq.statistics or {}), dict(o.eq.regression_results or {}))
            try:
                o.refresh()
            except Exception as e:  # noqa: BLE001 — 하나가 안 되어도 나머지는 한다
                bad.add(name.lower())
                res.failed.append({"object": o.name, "kind": "equation", "why": _reason(e)})
                continue
            res.done.append(_equation_entry(o, before))
        for name, sc in solutions(eqfile.stale(wf)):
            m = wf._objects[name.lower()]
            tell(k, name if sc.lower() == "baseline" else f"{name}:{sc}")
            k += 1
            lost = [n for n in m._eq_names if n.lower() in bad]
            if lost:
                res.failed.append({"object": m.name, "kind": "solution", "scenario": sc,
                                   "why": f"쓰는 식 {', '.join(lost)}을(를) 다시 추정하지 못해 풀지 않았습니다"})
                continue
            rec = m._solved[sc.lower()]
            before = {}
            s, e = wf._bounds(*[(rec.get("options") or {}).get(x) for x in ("start", "end")])
            for v in rec.get("series") or []:
                col = wf._col(f"{v}{rec.get('alias') or ''}")
                if col is not None:
                    before[str(v)] = wf.data[col].to_numpy(dtype=float)[s:e + 1].copy()
            try:
                r = m.refresh(sc)
            except Exception as err:  # noqa: BLE001
                res.failed.append({"object": m.name, "kind": "solution", "scenario": sc, "why": _reason(err)})
                continue
            res.done.append(_solution_entry(m, r, before, rec.get("action") == "forecast"))
    res.left = eqfile.stale(wf)
    res.series = outdated_series(wf)
    return res


def _reason(e: Exception) -> str:
    return " ".join(str(e).split())[:400] or type(e).__name__


__all__ = ["refresh", "RefreshResult", "outdated_series"]
