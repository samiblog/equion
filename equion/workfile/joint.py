#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""함께 추정한 결과(시스템 · VAR · VECM)와 그것에서 나온 식 (0.15.0, D81).

세 객체는 식 여럿을 한 번에 추정한다. 여기에는 셋이 같이 쓰는 것을 둔다.

- 표본: 추정할 때의 표본(`smpl`)을 객체가 기억한다. 다시 추정할 때는 파일의 지금 표본이 아니라 이 표본을 쓴다(`sampled`).
- 지문: 추정에 쓴 자료와 설정의 지문(`inputs`). 자료가 바뀌면 낡은 결과로 보인다.
- 나온 식: 모형에 넣을 때 만든 식(계수를 고정한 식)은 어느 객체의 어느 변수에서 나왔는지(`origin`)를 갖는다. 그 객체를 다시 추정하면
  식의 계수도 함께 바뀐다(`sync`). 그래서 모형 속의 식과 객체가 다른 숫자를 말하지 않는다.

두 단계 오차수정모형의 단기식도 장기식의 계수를 숫자로 품으므로 여기서 함께 다룬다(`ecm_spec` · `ecm_refresh`). 단기식의 `origin` 은 장기식의 이름과
`ecm`(y · x · 시차 · 상수항 · 방법)이다.
"""

import hashlib
import json
import re
from contextlib import contextmanager
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

JOINT = ("system", "var", "vecm")
_NUMBER = re.compile(r"(?<![A-Za-z0-9_.])\d+(?:\.\d*)?(?:[eE][+-]?\d+)?|(?<![A-Za-z0-9_])\.\d+(?:[eE][+-]?\d+)?")
SAME = 1e-7                             # 다른 컴퓨터에서 다시 셈한 계수의 말자리 차이는 같은 것으로 본다


# ---------------------------------------------------------------------------
# 표본
# ---------------------------------------------------------------------------
def sample_of(wf) -> Optional[List[Optional[str]]]:
    """지금 표본 [처음, 끝] — 정하지 않았으면(전체) None."""
    from ..data.periods import format_period
    return [format_period(p, wf.freq) if p is not None else None for p in wf._smpl] if wf._smpl else None


@contextmanager
def sampled(wf, smpl):
    """잠깐 그 표본으로 — None 이면 전체. 끝나면(오류가 나도) 앞의 표본으로 돌아온다."""
    from ..data.periods import parse_period
    old = wf._smpl
    a, b = smpl if smpl else (None, None)
    try:
        wf._smpl = (parse_period(a, wf.freq) if a else None, parse_period(b, wf.freq, end=True) if b else None) if smpl else None
        yield wf
    finally:
        wf._smpl = old


def start_position(wf, first) -> int:
    """기간 하나의 자리 — 파일의 첫 기간이 0. 파일의 기간을 앞으로 늘린 뒤에도 맞는다(@trend 가 세는 자리)."""
    from ..data.periods import to_period
    return int(to_period(first, wf.freq).ordinal - to_period(wf.index[0], wf.freq).ordinal)


def span_to_json(wf, index) -> dict:
    """쓴 기간 — 이어지면 처음과 끝만, 빠진 기간이 있으면 그것도."""
    from ..data.periods import format_period, parse_period, period_starts
    lab = [format_period(t, wf.freq) for t in index]
    full = [format_period(t, wf.freq) for t in period_starts(parse_period(lab[0], wf.freq), parse_period(lab[-1], wf.freq), wf.freq)]
    have = set(lab)
    return {"start": lab[0], "end": lab[-1], **({"skip": [x for x in full if x not in have]} if len(full) != len(lab) else {})}


def span_from_json(wf, d: dict) -> pd.DatetimeIndex:
    from ..data.periods import format_period, parse_period, period_starts
    full = period_starts(parse_period(d["start"], wf.freq), parse_period(d["end"], wf.freq), wf.freq)
    skip = set(d.get("skip") or [])
    return pd.DatetimeIndex([t for t in full if format_period(t, wf.freq) not in skip] if skip else full, name="date")


# ---------------------------------------------------------------------------
# 지문
# ---------------------------------------------------------------------------
def fingerprint(wf, o) -> Optional[str]:
    """추정에 쓴 설정과 자료의 지문 — 쓴 마지막 기간까지만 본다(뒤로 자료가 늘어도 낡지 않는다). 만들 수 없으면 None."""
    from . import eqfile
    try:
        names = o._sources()
        parts = {"kind": o.kind, "smpl": o.smpl, "names": names, **o._settings()}
        h = hashlib.sha256(json.dumps(eqfile._plain(parts), sort_keys=True, ensure_ascii=False, default=str).encode("utf-8"))
        eqfile._digest_columns(h, wf, eqfile._tokens(names), skip=wf._results.keys(), upto=o._index[-1])
        return "sha256:" + h.hexdigest()
    except Exception:  # noqa: BLE001 — 지문은 돕는 것: 만들지 못하면 낡음을 보지 않는다
        return None


def same_text(a: Optional[str], b: Optional[str]) -> bool:
    """식 둘이 같은가 — 글자는 그대로, 수는 말자리 차이를 봐준다(VECM 의 공적분 벡터처럼 계수가 글에 든 식)."""
    a, b = str(a or ""), str(b or "")
    if a == b:
        return True
    x, y = [float(v) for v in _NUMBER.findall(a)], [float(v) for v in _NUMBER.findall(b)]
    return _NUMBER.sub("#", a) == _NUMBER.sub("#", b) and len(x) == len(y) and bool(np.allclose(x, y, rtol=SAME, atol=1e-12))


def same_shape(a: Optional[str], b: Optional[str]) -> bool:
    """수를 빼고 같은 식인가 — 옛 파일의 식이 어디서 나왔는지 알아볼 때."""
    return _NUMBER.sub("#", str(a or "")) == _NUMBER.sub("#", str(b or ""))


# ---------------------------------------------------------------------------
# 나온 식
# ---------------------------------------------------------------------------
def derived(wf, name: str) -> list:
    """그 이름의 시스템 · VAR · VECM 에서 나온 식들(차례는 파일의 차례)."""
    low = str(name).lower()
    return [e for e in wf._objects.values() if e.kind == "equation" and (e.origin or {}).get("series")
            and str(e.origin.get("object", "")).lower() == low]


def source_of(wf, e):
    """식이 나온 객체(시스템 · VAR · VECM) — 없으면 None."""
    og = getattr(e, "origin", None) or {}
    o = wf._objects.get(str(og.get("object", "")).lower()) if og.get("series") else None
    return o if o is not None and o.kind in JOINT else None


def users(wf, e) -> List[str]:
    """그 식을 쓰는 모형들."""
    return [m.name for m in wf._objects.values() if m.kind == "model" and e.name.lower() in {n.lower() for n in m._eq_names}]


def _free(wf, base: str) -> str:
    n, i = base, 2
    while n in wf._objects or wf._col(n) is not None:
        n, i = f"{base}_{i}", i + 1
    return n


def _put(o, e, spec, coefs, key) -> None:
    with sampled(o._wf, o.smpl):
        eq = e._make(spec, method="fixed", coefficients=coefs)
    e._adopt(eq, spec, loud=False, origin={"object": o.name, "series": key})


def make_equations(o) -> list:
    """추정한 계수를 고정한 식들을 만든다 — 이미 만든 것은 그 객체를 그대로 두고 계수만 새로 넣는다."""
    from .objects import EquationObject
    o._require()
    wf, out = o._wf, []
    have = {str(e.origin["series"]).lower(): e for e in derived(wf, o.name)}
    for key, name, spec, coefs in o._specs():
        e = have.get(key.lower())
        if e is None:
            e = wf._register(EquationObject(wf, _free(wf, name)))
        _put(o, e, spec, coefs, key)
        out.append(e)
    return out


def sync(o) -> Dict[str, List[str]]:
    """이미 만든 식들의 계수를 지금 추정값으로 — {updated: 바꾼 식, freed: 그 변수가 이제 없어 계수를 정해 둔 식으로 남긴 것}."""
    specs = {key.lower(): (key, spec, coefs) for key, _, spec, coefs in o._specs()}
    out: Dict[str, List[str]] = {"updated": [], "freed": []}
    for e in derived(o._wf, o.name):
        hit = specs.get(str(e.origin["series"]).lower())
        if hit is None:
            e.origin = None
            out["freed"].append(e.name)
        else:
            _put(o, e, hit[1], hit[2], hit[0])
            out["updated"].append(e.name)
    return out


def follows(o, e) -> bool:
    """식의 계수가 그 객체의 지금 추정값과 같은가."""
    for key, _, spec, coefs in o._specs():
        if key.lower() == str(e.origin["series"]).lower():
            have = (e.eq.regression_results or {}).get("coefficients") or {}
            if isinstance(coefs, dict) and set(coefs) != set(have):
                return False
            now = np.asarray([coefs[k] for k in have] if isinstance(coefs, dict) else coefs, dtype=float)
            was = np.asarray(list(have.values()), dtype=float)
            return same_text(e.spec, spec) and now.shape == was.shape and bool(np.allclose(now, was, rtol=SAME, atol=1e-12))
    return False


def release(wf, o) -> Tuple[List[str], List[str]]:
    """객체를 지울 때 — 나온 식 가운데 모형이 쓰는 것은 계수를 정해 둔 식으로 남기고, 아무도 쓰지 않는 것은 함께 지운다. (지운 것, 남긴 것)"""
    gone, kept = [], []
    for e in derived(wf, o.name):
        if users(wf, e):
            e.origin = None
            kept.append(e.name)
        else:
            del wf._objects[e.name.lower()]
            gone.append(e.name)
    return gone, kept


# ---------------------------------------------------------------------------
# 두 단계 오차수정모형 — 단기식은 장기식의 계수를 숫자로 품는다
# ---------------------------------------------------------------------------
def longrun_of(wf, e):
    """두 단계 오차수정모형의 단기식이 쓰는 장기식(식 객체) — 한 번에 추정한 것(nls)이거나 없으면 None."""
    og = getattr(e, "origin", None) or {}
    two = (og.get("ecm") or {}).get("method") == "two-step"
    o = wf._objects.get(str(og.get("object") or "").lower()) if two else None
    return o if o is not None and o.kind == "equation" and o.eq is not None else None


def ecm_term(lr, y: str) -> str:
    """균형 오차의 한 기 앞 값 — (y − a − b·x …)(-1). 장기식의 지금 계수로."""
    if lr.eq.method in ("nls", "nl2sls") or any(re.match(r"(?i)^c\(\d+\)$", str(k)) for k in lr.coefs.index):
        raise ValueError(f"장기식 {lr.name}이(가) 계수 c(n)을 쓴 식이라 균형 오차를 만들지 못합니다 — 장기식은 'Y c X' 꼴로 추정하세요")
    b = lr.coefs
    a = float(b["const"]) if "const" in b.index else 0.0
    return f"(({y}) - ({a!r})" + "".join(f" - ({float(v)!r})*({k})" for k, v in b.items() if k != "const") + ").t(-1)"


def ecm_spec(lr, y: str, xs: Sequence[str], lags: int, const: bool) -> str:
    """두 단계 오차수정모형의 단기식 — d(y) c d(x)… EC(-1) 과 시차항."""
    dterms = [f"d({x})" for x in xs]
    lagterms = [f"d({v}).t(-{i})" for i in range(1, int(lags) + 1) for v in [y, *xs]]
    return f"d({y}) {'c ' if const else ''}{' '.join(dterms)} {ecm_term(lr, y)} {' '.join(lagterms)}".strip()


def ecm_text(wf, e) -> Optional[str]:
    """단기식이 지금 장기식으로 써야 할 글 — 두 단계가 아니거나 장기식이 없으면 None."""
    lr = longrun_of(wf, e)
    x = (getattr(e, "origin", None) or {}).get("ecm") or {}
    if lr is None:
        return None
    return ecm_spec(lr, x["y"], x["xs"], x.get("lags") or 0, bool(x.get("const", True)))


def ecm_result(wf, e, coint: bool = False):
    """식 객체 → `ECMResult`(조정 속도 · 반감기 · 장기 계수). 오차수정모형이 아니거나 장기식이 없으면 None."""
    from .objects import ECMResult
    x = (getattr(e, "origin", None) or {}).get("ecm")
    if not x or e.eq is None:
        return None
    lr = longrun_of(wf, e)
    if x["method"] == "two-step" and lr is None:
        return None
    test = None
    if coint:
        try:
            with sampled(wf, [e.eq.smpl_start, e.eq.smpl_end] if e.eq.smpl_start or e.eq.smpl_end else None):
                test = wf.coint(x["y"], list(x["xs"]), trend="c" if x.get("const", True) else "n")
        except Exception:  # noqa: BLE001 — 검정은 덧붙이는 것
            test = None
    return ECMResult(wf, e.name, x["method"], x["y"], x["xs"], e, lr, test, const=bool(x.get("const", True)))


# ---------------------------------------------------------------------------
# 옛 파일 — 어디서 나온 식인지 적기 전
# ---------------------------------------------------------------------------
def link(wf) -> None:
    """0.14 까지의 파일은 식이 어디서 나왔는지 적지 않았다 — 이름과 식의 꼴이 맞는 것만 잇는다."""
    for o in list(wf._objects.values()):
        if o.kind in JOINT and o.fit is not None:
            o.inputs = o.inputs or fingerprint(wf, o)
            try:
                specs = o._specs()
            except Exception:  # noqa: BLE001 — 잇지 못하면 그대로 둔다
                continue
            for key, name, spec, _ in specs:
                e = wf._objects.get(name)
                if e is not None and e.kind == "equation" and e.eq is not None and not e.origin and e.eq.method == "fixed" \
                        and same_shape(e.spec, spec):
                    e.origin = {"object": o.name, "series": key}
        elif o.kind == "equation" and o.eq is not None and not o.origin and o.eq.method == "ols" and o.spec and ").t(-1)" in o.spec:
            lr = wf._objects.get(f"{o.name}_lr".lower())
            if lr is None or lr.kind != "equation" or lr.eq is None or lr.eq.method != "ols":
                continue
            y, xs, const = lr.eq.dependent_var, [str(k) for k in lr.coefs.index if k != "const"], "const" in lr.coefs.index
            for lags in range(0, 13):
                try:
                    hit = same_shape(ecm_spec(lr, y, xs, lags, const), o.spec)
                except ValueError:
                    break
                if hit:
                    o.origin = {"object": lr.name, "ecm": {"method": "two-step", "y": y, "xs": xs, "lags": lags, "const": const}}
                    break


__all__ = ["JOINT", "sample_of", "sampled", "fingerprint", "derived", "source_of", "users", "make_equations", "sync", "follows", "release",
           "longrun_of", "ecm_spec", "ecm_text", "ecm_result", "link"]
