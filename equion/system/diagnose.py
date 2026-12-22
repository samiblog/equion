#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""풀리지 않은 까닭 — 실패한 기간을 다시 들여다보고 어느 식부터 볼지 말한다 (D78).

풀이기는 '수렴하지 않음'까지만 안다. 여기서는 그 기간의 행렬(simulate.SolveTrace)을 놓고 까닭을 찾는다. 풀이 값은 바꾸지 않는다.

    explain(sim, names) → [까닭, …]   까닭 하나 = JSON 으로 적을 수 있는 사전(names 는 {목표변수: 식의 이름})
        kind       feedback(같은 기의 되먹임이 1에 가깝거나 넘어 맞는 값이 없음) · no_solution(맞는 값이 없음) · far_start(맞는 값이 있지만
                   시작값에서 찾아가지 못함) · dependent(식이 서로 종속) · domain(로그·나눗셈을 계산할 수 없음) · missing(입력 값이 없음) · other
        when · n   그 까닭으로 풀리지 않은 기간(글)과 수 · carried 앞 기가 풀리지 않아 시차 값이 없던 기간(글)
        variables  함께 풀던 변수(블록 — size 개, 많으면 앞의 12개) · text 까닭 · advice 할 일 · equations 살펴볼 식 · 그 밖의 수(gain · around · nearest …)

되먹임(gain): 블록에서 변수 하나(v)를 골라, v 가 1 늘 때 같은 기에 나머지 식들을 다 돌고 나서 v 의 식이 v 를 얼마나 다시 늘리는가.
자코비안을 식마다 자기 변수의 미분으로 나누어 y = M·y + … 꼴로 적으면 g = M_vv + M_v·(I − M_··)⁻¹·M_·v 이고, 승수는 1/(1 − g) 다.
식 i 의 몫은 g 가운데 그 식을 지나는 크기(u_i·r_i — r 은 v 에 대한 반응, u 는 v 의 식까지 돌아오는 크기), '빼면'은 그 식이 같은 기에
아무것에도 반응하지 않을 때의 g 다. v 는 그것을 고정했을 때 나머지가 가장 순차에 가까워지는 변수로 고른다.

맞는 값 찾기: v 를 시작값의 1/5배에서 5배까지(0 이하인 값이 있던 변수는 앞뒤로) 옮기며 나머지 식을 풀고, v 의 식의 잔차가 부호를 바꾸는 곳을 찾는다.
"""

import math
from typing import Dict, List, Optional, Tuple

import numpy as np

from .. import progress
from .analyzer import StructureError
from .compiler import ensure_compiled
from .solver import RCOND_MIN, _Ctx, equilibrated_rcond, solve_block

GAIN_NEAR = 0.85        # 되먹임이 이 이상이면 까닭으로 본다(승수 1/(1−g) ≈ 6.7배)
SPAN = 5.0              # 살펴보는 범위 — 시작값의 1/5배 ~ 5배
STEPS = 40              # 한쪽으로 살피는 점의 수(큰 블록은 STEPS_BIG)
STEPS_BIG = 16
MAX_GROUPS = 3          # 따로 들여다보는 블록의 수(나머지는 기간만)
MAX_EQS = 6
MAX_VARS = 12
_TEAR_MAX = 60          # 이보다 큰 블록은 많이 얽힌 변수 몇만 v 후보로


def explain(sim, names: Dict[str, str] = None) -> List[dict]:
    """풀리지 않은 기간의 까닭들(기간 차례) — 모두 풀렸으면 []. 여러 기간이 같은 블록에서 막혔으면 첫 기를 들여다본다."""
    out = _reasons(sim, {str(k).lower(): v for k, v in (names or {}).items()})
    pos = {s["period"]: s["t"] for s in sim.status}
    for r in out:
        p, c = r.pop("periods"), r.pop("carried")
        r["when"], r["n"] = _when(p, pos), len(p)
        if c:
            r["carried"] = _when(c, pos)
    return [{k: r[k] for k in ("kind", "when", "n", "carried", "variables", "text", "advice") if k in r}
            | {k: v for k, v in r.items() if k not in ("kind", "when", "n", "carried", "variables", "text", "advice")} for r in out]


def _when(periods: List[str], pos: Dict[str, int]) -> str:
    """기간들 → '2019Q3~2020Q2 (4기)' · 떨어져 있으면 '2015Q3 · 2018Q1~2018Q2 (3기)'."""
    spans: List[List[str]] = []
    for p in periods:
        if spans and pos[p] == pos[spans[-1][-1]] + 1:
            spans[-1].append(p)
        else:
            spans.append([p])
    words = [s[0] if len(s) == 1 else f"{s[0]}~{s[-1]}" for s in spans]
    text = " · ".join(words[:3]) + (" …" if len(words) > 3 else "")
    return text if len(periods) == 1 else f"{text} ({len(periods)}기)"


def _reasons(sim, eq_names: Dict[str, str]) -> List[dict]:
    tr = sim.trace
    if tr is None:
        return []
    names = tr.system.var_names
    bad = [s for s in sim.status if s["status"] in ("fallback", "failed")]
    out: List[dict] = []
    by_vars: Dict[Tuple[str, ...], dict] = {}
    for s in bad:
        t, when = s["t"], s["period"]
        found = tr.blocks.get(t) or []
        for blk, x0, message in found:
            key = tuple(sorted(names[j] for j in blk.vars))
            old = by_vars.get(key)
            if old is not None:
                old["periods"].append(when)
                continue
            if len(by_vars) < MAX_GROUPS:
                with np.errstate(all="ignore"):
                    r = _block(tr, t, blk, x0, message, eq_names)
            else:
                r = {"kind": "other", "text": f"{_block_name(key)} 풀지 못했습니다 — {message}", "advice": "", "equations": []}
            same = next((o for o in out if r["kind"] == o["kind"] == "domain" and o["periods"] == [when]
                         and o["values"] == r["values"] and r["values"]), None)
            if same is not None:                             # 같은 값 때문에 막힌 식이 여럿 — 하나로
                same["equations"] = (same["equations"] + r["equations"])[:MAX_EQS]
                same["variables"] = same["variables"] + [v for v in key if v not in same["variables"]]
                same["size"] = len(same["variables"])
                same["text"] = _domain_text([q["target"] for q in same["equations"]], same["values"])
                by_vars[key] = {"periods": []}
                continue
            order = sorted(key, key=lambda v: (v != r.get("variable") if len(key) > MAX_VARS else False, names.index(v)))
            r = {"kind": r.pop("kind"), "periods": [when], "carried": [], "variables": order[:MAX_VARS], "size": len(key), **r}
            by_vars[key] = r
            out.append(r)
        if found:
            continue
        if s["message"].startswith("MCE") and not s["excluded"]:
            _add(out, "other", when, [], "선행변수(기대)를 되풀이해 맞추는 계산이 수렴하지 않았습니다.",
                 "mce_damping 을 1보다 작게 하거나 모형의 안정성(stability)을 보세요.")
            continue
        roots, lagged = _missing(tr, t, s["excluded"], sim.start)
        if not roots and out:
            out[-1]["carried"].append(when)              # 앞 기가 풀리지 않아 시차 값이 없다
            continue
        what = roots or lagged or [x.split(":", 1)[-1] for x in s["excluded"]]
        _add(out, "missing", when, sorted({w.split("(")[0] for w in what}),
             f"식에 들어갈 값이 없습니다: {_join(what[:6])}{' …' if len(what) > 6 else ''}.",
             "그 시리즈의 값을 채우거나(전망이면 --exog-fill), 값이 있는 기간부터 푸세요.")
    return out


def _add(out: List[dict], kind: str, period: str, variables: List[str], text: str, advice: str) -> None:
    """같은 까닭이 이어지면 기간만 더한다."""
    for r in out:
        if r["kind"] == kind and r["variables"] == variables and r["text"] == text:
            r["periods"].append(period)
            return
    out.append({"kind": kind, "periods": [period], "carried": [], "variables": variables, "text": text, "advice": advice, "equations": []})


def _missing(tr, t: int, excluded: List[str], start: int) -> Tuple[List[str], List[str]]:
    """빠진 식의 까닭 가운데 뿌리 → (자료에 없는 값, 앞에서 풀지 못한 값). 같은 기의 내생변수가 빈 것은 다른 식이 빠진 탓이라 세지 않는다."""
    sy = tr.system
    roots, lagged = [], []
    for item in excluded:
        why = item.split(":", 1)[-1]
        name, _, rest = why.partition("(")
        j = sy.var_index.get(name)
        lag = int(rest.split(")")[0]) if rest else 0
        endo = j in sy.eq_of_var
        if endo and lag == 0:
            continue
        dst = lagged if endo and start <= t + lag < t else roots
        if why not in dst:
            dst.append(why)
    return roots, lagged


# ---------------------------------------------------------------------------
# 블록 하나
# ---------------------------------------------------------------------------
def _block(tr, t: int, blk, x0, message: str, eq_names: Dict[str, str]) -> dict:
    sy = tr.system
    names = [sy.var_names[j] for j in blk.vars]
    S = tr.S.copy()
    L = S if tr.L is tr.S else tr.L
    cb = ensure_compiled(sy, blk)
    ctx = _Ctx(cb, S, L, tr.AF, tr.P, t)
    x0 = np.array(x0, dtype=float)
    r = _domain(tr, ctx, blk, x0)
    if r:
        return r
    J = ctx.jac(x0)
    if J is None:
        return _other(names, message)
    r = _dependent(sy, blk, ctx, J, x0)
    if r:
        return r
    loop = _loop(sy, blk, J) if cb.n >= 2 else None
    k = loop["k"] if loop else 0
    scan = _scan(tr, ctx, blk, k, x0, S, L)
    v = names[k]
    rows = _equations(sy, blk, loop, eq_names) if loop else []
    gain = loop["gain"] if loop else None
    out = {"equations": rows, "variable": v, "start_value": _sig(x0[k])}
    if gain is not None:
        out["gain"] = _sig(gain, 4)
    turn = ""
    if gain is not None and gain >= GAIN_NEAR:
        turn = (f"{v}{_ga(v)} 1 늘면 같은 기에 다른 식들을 돌아 {v}{_ga(v)} 다시 {gain:.2f} 늘어납니다. "
                "이 되먹임이 1에 가깝거나 넘으면 식들이 만나는 점이 없거나 아주 멀리 있습니다.")
    owner = sy.eqs[blk.eqs[k]].target                      # v 를 정하는 식의 목표 — 목표 맞추기의 도구면 v 와 다르다
    tool = next(((sy.var_names[j], sy.eqs[e].target) for j, e in zip(blk.vars, blk.eqs) if j not in sy.eq_of_var), None)
    if cb.n > 1:
        head = f"{_block_name(names, v)} 함께 맞추는 값"
    else:
        head = f"{owner}{_eul(owner)} 목표에 맞추는 {v}의 값" if tool else f"{v}의 식에 맞는 값"
    plain = (f"목표 경로가 {tool[0]}{_euro(tool[0])} 닿을 수 있는 크기인지 보세요." if tool
             else "이 식들의 계수와, 이 기간에 들어간 값(시차 · 외생 경로 · 충격 · 조정항)을 보세요.")
    if scan.get("root") is not None:
        x = scan["root"]
        out.update(kind="far_start", root=_sig(x))
        far = f"시작값 {_f(x0[k])}의 {x / x0[k]:.2f}배" if x0[k] else f"시작값은 {_f(x0[k])}"
        out["text"] = f"{head}{_i(head)} {v} = {_f(x)} 근처에 있지만({far}) 시작값에서 찾아가지 못했습니다." + (f" {turn}" if turn else "")
        out["advice"] = (_advice(rows, v) if turn else "앞 기부터 이어서 풀거나, 충격이 크면 나누어 주세요.") + " 그 값이 뜻이 있는 크기인지도 보세요."
        return out
    if scan:
        near = ""
        if scan.get("nearest") is not None:
            out.update(around=[_sig(scan["lo"]), _sig(scan["hi"])], nearest=_sig(scan["nearest"]), gap=_sig(scan["gap"]))
            near = (f" {v}{_eul(v)} {_f(scan['lo'])}에서 {_f(scan['hi'])}까지 바꿔 보아도 맞는 곳이 없습니다"
                    f"(시작값 {_f(x0[k])}, 가장 가까운 {_f(scan['nearest'])}에서도 {owner}의 식의 좌변과 우변이 {_f(abs(scan['gap']))} 다릅니다).")
        out["kind"] = "feedback" if turn else "no_solution"
        out["text"] = f"{head}{_i(head)} 이 둘레에 없습니다.{near}" + (f" {turn}" if turn else "")
        out["advice"] = _advice(rows, v) if turn else plain
        return out
    if turn:
        out.update(kind="feedback", text=f"{head}{_eul(head)} 찾지 못했습니다. {turn}", advice=_advice(rows, v))
        return out
    return {**_other(names, message), "equations": rows}


def _other(names: List[str], message: str) -> dict:
    return {"kind": "other", "text": f"{_block_name(names)} 풀지 못했습니다 — {message}",
            "advice": "이 식들의 계수와, 이 기간에 들어간 값(시차 · 외생 경로 · 충격 · 조정항)을 보세요.", "equations": []}


def _domain(tr, ctx, blk, x0) -> Optional[dict]:
    """시작값에서 계산되지 않는 식(0 이하의 로그 · 0으로 나누기) — 0 이하인 입력을 짚는다."""
    sy, t = tr.system, ctx.t
    args = (ctx.S, ctx.L, ctx.AF, ctx.P, t)
    pos = {j: k for k, j in enumerate(blk.vars)}
    rows, blame = [], []                       # blame: 0 이하인 입력들
    for k, e in enumerate(blk.eqs):
        if math.isfinite(ctx.cb.eq_resid[k](x0, *args)):
            continue
        eq = sy.eqs[e]
        low = []
        for name, lag in sorted(eq.leaves, key=lambda z: (z[0], -z[1])):
            j = sy.var_index[name]
            v = x0[pos[j]] if lag == 0 and j in pos else ctx.S[t, j] if lag == 0 else ctx.L[t + lag, j]
            if math.isfinite(v) and v <= 0:
                low.append(f"{name}{f'({lag:+d})' if lag else ''} = {_f(v)}")
        rows.append({"target": eq.target})
        blame += [x for x in low if x not in blame]
    if not rows:
        return None
    return {"kind": "domain", "text": _domain_text([r["target"] for r in rows], blame), "values": blame[:MAX_EQS], "equations": rows[:MAX_EQS],
            "advice": "그 값이 맞는지 보고, 0 이하가 될 수 있는 변수면 로그 대신 수준이나 차분(d)을 쓰세요."}


def _domain_text(who: List[str], blame: List[str]) -> str:
    return (f"{_join(who[:4])}의 식을 계산할 수 없습니다"
            + (f" — 로그나 나눗셈에 0 이하의 값이 들어갑니다: {_join(blame[:4])}." if blame else " — 시작값에서 식의 값이 정해지지 않습니다."))


def _dependent(sy, blk, ctx, J, x0) -> Optional[dict]:
    """식이 서로 종속(크기를 맞춘 자코비안이 특이) — 없어지는 조합에 드는 식들."""
    n = len(blk.eqs)
    if n < 2:
        return None
    D, sc = np.maximum(np.abs(x0), 1.0), ctx.scale(x0)
    if equilibrated_rcond(J, D, sc) >= RCOND_MIN:
        return None
    A = J * D[None, :] / sc[:, None]
    r = np.max(np.abs(A), axis=1)
    A = A / np.where(r > 0, r, 1.0)[:, None]
    U, _s, _vt = np.linalg.svd(A)
    w = np.abs(U[:, -1])
    who = [k for k in np.argsort(-w) if w[k] > 0.1 * w.max()]
    rows = [{"target": sy.eqs[blk.eqs[k]].target} for k in sorted(who)][:MAX_EQS]
    tg = [r["target"] for r in rows]
    return {"kind": "dependent", "equations": rows,
            "text": f"{_join(tg)}의 식이 서로 겹쳐 값이 하나로 정해지지 않습니다.",
            "advice": "같은 관계를 두 번 적은 식(예: 항등식과 그것을 다른 변수로 고쳐 쓴 항등식)이 있으면 하나를 빼세요."}


def _response(M: np.ndarray, k: int):
    """v = k 를 1 늘렸을 때 → (g, 반응 r, 돌아오는 크기 u). 나머지가 특이하면 None."""
    n = len(M)
    rest = [i for i in range(n) if i != k]
    B = np.eye(n - 1) - M[np.ix_(rest, rest)]
    try:
        r = np.linalg.solve(B, M[rest, k])
        u = np.linalg.solve(B.T, M[k, rest])
    except np.linalg.LinAlgError:
        return None
    g = float(M[k, k] + M[k, rest] @ r)
    return (g, dict(zip(rest, r)), dict(zip(rest, u))) if math.isfinite(g) else None


def _loop(sy, blk, J) -> Optional[dict]:
    """블록의 되먹임 — 어느 변수로 재고(k), 얼마나 크고(gain), 어느 식을 지나나."""
    d = np.diag(J).copy()
    if not np.all(np.isfinite(J)) or np.any(d == 0):
        return None
    n = len(d)
    M = np.eye(n) - J / d[:, None]
    deg = (M != 0).sum(axis=0) + (M != 0).sum(axis=1)
    cand = list(range(n)) if n <= _TEAR_MAX else [int(k) for k in np.argsort(-deg)[:15]]
    best = None
    for k in cand:
        rest = [i for i in range(n) if i != k]
        rho = float(np.max(np.abs(np.linalg.eigvals(M[np.ix_(rest, rest)]))))
        key = (round(rho, 6), sy.eqs[blk.eqs[k]].kind != "identity", -int(deg[k]), k)
        if best is None or key < best[0]:
            best = (key, k)
    k = best[1]
    got = _response(M, k)
    if got is None:
        return None
    g, r, u = got
    share, without = {}, {}
    estimated = any(sy.eqs[e].kind != "identity" for e in blk.eqs)
    for i in range(n):
        if sy.eqs[blk.eqs[i]].kind == "identity" and (estimated or i == k):
            continue
        share[i] = float(u[i] * r[i]) if i != k else g
        cut = M.copy()
        cut[i, :] = 0.0
        rest = _response(cut, k)
        without[i] = rest[0] if rest else float("nan")
    return {"k": k, "gain": g, "share": share, "without": without}


def _equations(sy, blk, loop, eq_names: Dict[str, str]) -> List[dict]:
    rows = sorted(loop["share"].items(), key=lambda z: -abs(z[1]))

    def who(i):
        v = sy.eqs[blk.eqs[i]].target
        n = eq_names.get(v.lower())
        return {"target": v, **({"equation": n} if n else {})}
    return [{**who(i), "share": _sig(s, 4), "without": _sig(loop["without"][i], 4)}
            for n, (i, s) in enumerate(rows) if abs(s) >= 0.02 or n < 3][:MAX_EQS]


def _scan(tr, ctx, blk, k: int, x0, S, L) -> dict:
    """v 를 옮기며 나머지를 풀어 v 의 식의 잔차를 본다 → {root} 또는 {lo, hi, nearest, gap}. 볼 수 없으면 {}."""
    sy, t = tr.system, ctx.t
    j = blk.vars[k]
    try:
        subs = sy.structure(frozenset(blk.eqs) - {blk.eqs[k]}, frozenset(blk.vars) - {j}).blocks if len(blk.eqs) > 1 else []
    except StructureError:
        return {}
    place = {v: i for i, v in enumerate(blk.vars)}
    v0 = float(x0[k])
    hist = np.concatenate([tr.A[max(0, t - 40):t + 1, j], [v0]])
    hist = hist[np.isfinite(hist)]
    steps = STEPS if len(blk.eqs) <= _TEAR_MAX else STEPS_BIG
    if v0 > 0 and np.all(hist > 0):
        side = [[v0 * SPAN ** (s * i / steps) for i in range(1, steps + 1)] for s in (1, -1)]
    else:
        width = SPAN * max(float(np.max(np.abs(hist))), 1.0)
        side = [[v0 + s * width * (i / steps) for i in range(1, steps + 1)] for s in (1, -1)]
    args = (S, L, tr.AF, tr.P, t)

    def at(value, x):
        """v = value 일 때 (나머지를 푼 벡터, v 의 식의 좌변 − 우변, 식의 크기로 나눈 것) — 풀리지 않으면 None."""
        x = x.copy()
        x[k] = value
        S[t, blk.vars] = x
        for b in subs:
            res = solve_block(ensure_compiled(sy, b), np.array([x[place[i]] for i in b.vars]), *args, fallback=("hybr",))
            if not res.converged:
                return None
            S[t, b.vars] = res.x
            x[[place[i] for i in b.vars]] = res.x
        r = ctx.cb.eq_resid[k](x, *args)
        return (x, float(r), float(r / ctx.scale(x)[k])) if math.isfinite(r) else None

    mid = at(v0, x0)
    seen = [(v0, mid)] if mid else []
    for grid in side:
        prev = (v0, mid) if mid else None
        for value in grid:
            progress.check()
            got = at(value, prev[1][0] if prev else x0)
            if got is None:
                prev = None
                continue
            seen.append((value, got))
            if prev is not None and np.sign(prev[1][1]) != np.sign(got[1]):
                root = _bisect(at, prev, (value, got), ctx)
                if root is not None:
                    return {"root": root}
            prev = (value, got)
    if len(seen) < steps // 2:
        return {}
    seen.sort(key=lambda z: z[0])
    i = min(range(len(seen)), key=lambda q: abs(seen[q][1][2]))
    value, got = seen[i]
    ends = seen[0][0], seen[-1][0]
    lo, hi = seen[max(i - 1, 0)][0], seen[min(i + 1, len(seen) - 1)][0]
    for _ in range(4):                              # 가장 가까운 점 둘레를 좁혀 본다 — 두 점 사이에서 살짝 만나는 곳을 놓치지 않게
        near = [(v, g) for v in np.linspace(lo, hi, 11) if (g := at(float(v), got[0])) is not None]
        if not near:
            break
        cross = next((v for v in near if np.sign(v[1][1]) != np.sign(got[1])), None)
        if cross is not None:
            root = _bisect(at, (value, got), (float(cross[0]), cross[1]), ctx)
            if root is not None:
                return {"root": root}
            break
        best = min(near, key=lambda z: abs(z[1][2]))
        if abs(best[1][2]) < abs(got[2]):
            value, got = float(best[0]), best[1]
        step = (hi - lo) / 10
        lo, hi = max(value - step, ends[0]), min(value + step, ends[1])
    return {"lo": ends[0], "hi": ends[1], "nearest": value, "gap": got[1]}


def _bisect(at, a, b, ctx) -> Optional[float]:
    """부호가 바뀐 두 점 사이의 맞는 값 — 끊긴 곳(값이 튀는 곳)이면 None."""
    for _ in range(80):
        m = 0.5 * (a[0] + b[0])
        got = at(m, a[1][0])
        if got is None:
            return None
        if got[1] == 0:
            a = b = (m, got)
            break
        if np.sign(got[1]) == np.sign(a[1][1]):
            a = (m, got)
        else:
            b = (m, got)
        if abs(b[0] - a[0]) <= 1e-12 * max(1.0, abs(m)):
            break
    x = a[1][0]
    r = ctx.resid(x)
    if r is None or not np.all(np.isfinite(r)) or float(np.max(np.abs(r) / ctx.scale(x))) > 1e-6:
        return None
    return float(a[0])


# ---------------------------------------------------------------------------
# 글
# ---------------------------------------------------------------------------
def _advice(rows: List[dict], v: str) -> str:
    if not rows:
        return "이 변수들이 같은 기에 서로 반응하는 크기(계수)를 보세요."
    top = rows[0]["target"]
    who = f"{top}의 식({rows[0]['equation']})" if rows[0].get("equation") else f"{top}의 식"
    if top == v:
        return f"{who}부터 보세요 — 같은 기에 반응하는 계수가 왜 이만큼 큰지(표본 · 빠진 변수), 앞 기의 값으로 바꿀 수 있는지."
    return f"{who}부터 보세요 — 같은 기의 {v} 대신 앞 기의 {v}(-1)에 반응하게 하거나, 계수가 이만큼 큰 까닭(표본 · 빠진 변수)을 살핍니다."


def _sig(x, n: int = 7) -> Optional[float]:
    x = float(x)
    return float(f"{x:.{n}g}") if math.isfinite(x) else None


def _f(x: float) -> str:
    a = abs(x)
    return f"{x:,.1f}" if a >= 1000 else f"{x:,.2f}" if a >= 10 else f"{x:.4g}"


def _join(names) -> str:
    return " · ".join(str(n) for n in names)


def _block_name(names, first: str = None) -> str:
    """함께 푸는 변수들 + 을/를 — 많으면 여섯만(first 를 앞에)."""
    names = [str(n) for n in names]
    if len(names) <= 6:
        return _join(names) + _eul(names)
    head = ([first] if first in names else []) + [n for n in names if n != first]
    return f"{_join(head[:6])} 외 {len(names) - 6}개를"


def _final(word) -> bool:
    """마지막 글자에 받침이 있나 — 이름은 글자를 하나씩 읽는 대로(L · M · N · R 은 받침, 숫자는 0 · 1 · 3 · 6 · 7 · 8)."""
    if isinstance(word, (list, tuple)):
        word = word[-1] if word else ""
    c = str(word)[-1:]
    if "가" <= c <= "힣":
        return (ord(c) - ord("가")) % 28 != 0
    return c.upper() in "LMNR013678"


def _ga(word) -> str:
    return "이" if _final(word) else "가"


_i = _ga


def _eul(word) -> str:
    return "을" if _final(word) else "를"


def _euro(word) -> str:
    return "으로" if _final(word) and str(word)[-1:].upper() not in "LR178" else "로"
