#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""객체 중심 (D76) — 사이드바의 객체 목록, 고른 것에 맞는 '할 수 있는 일'(오른쪽 메뉴·객체 화면), 객체 화면의 자료.

인터페이스 셋이 이 표 하나에서 나온다 — 이름표와 명령 줄이 세 길에서 같다.

- 메뉴: Lectern 의 위쪽 묶음 단추(동작 등록 그대로 — workfile/actions.py).
- 객체: 사이드바에서 고른 시리즈·그룹·식·모형 … 에 맞는 할 일(`VERBS`) — 오른쪽 메뉴와 객체 화면의 단추.
- AI: `equion 파일.equion verbs 이름…` 이 같은 표를 명령 줄과 함께 보인다(Claude 가 사람이 본 메뉴 그대로 고른다).

할 일 하나는 파일 동작 하나와 폼의 처음 값이다. 새 할 일은 `VERBS` 에 한 줄 — Lectern 은 고치지 않는다(D74).
"""

import os
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from ..workfile.kinds import LABEL, MEANING, SECTION

SECTIONS: Tuple[Tuple[str, str], ...] = tuple(SECTION.items())       # 묶음의 차례와 이름(영어 — 뜻은 MEANING 의 우리말, D81)
FOLD_SERIES = 30                       # 시리즈가 이보다 많으면 묶음을 접어 둔다(찾기 칸으로 거른다)
SERIESLIKE = ("series", "result", "group")


# ---------------------------------------------------------------------------
# 고른 것
# ---------------------------------------------------------------------------
def kind_of(wf, name: str) -> Optional[str]:
    """이름 하나의 종류 — 시리즈(풀이 결과는 result)·객체 종류·시나리오('모형:시나리오')."""
    from ..workfile.objects import ModelObject
    name = str(name)
    if ":" in name:
        m, _, sc = name.partition(":")
        o = wf._objects.get(m.lower())
        return "scenario" if isinstance(o, ModelObject) and sc.lower() in o._scenarios else None
    o = wf._objects.get(name.lower())
    if o is not None:
        return o.kind
    col = wf._col(name)
    if col is not None:
        return "result" if col.lower() in wf._results else "series"
    return None


def _canon(wf, name: str) -> str:
    """이름을 파일의 표기대로(시리즈는 그 대소문자, 객체는 그 이름)."""
    if ":" in name:
        m, _, sc = name.partition(":")
        o = wf._objects.get(m.lower())
        s = o._scenarios.get(sc.lower()) if o is not None else None
        return f"{o.name}:{s.name}" if s is not None else name
    o = wf._objects.get(name.lower())
    if o is not None:
        return o.name
    return wf._col(name) or name


def _members(wf, names: Sequence[str]) -> List[str]:
    from ..workfile.objects import GroupObject
    out = []
    for n in names:
        o = wf._objects.get(str(n).lower())
        out += list(o.members) if isinstance(o, GroupObject) else [n]
    return out


def _unique(wf, base: str) -> str:
    """파일에 없는 이름 — base, base2, base3 …(시리즈·객체가 함께 쓰는 이름)."""
    def taken(n):
        return wf._col(n) is not None or n.lower() in wf._objects
    if not taken(base):
        return base
    i = 2
    while taken(f"{base}{i}"):
        i += 1
    return f"{base}{i}"


def _ident(name: str) -> str:
    import re
    s = re.sub(r"[^A-Za-z0-9_]", "_", str(name)).strip("_") or "x"
    return s if (s[0].isalpha() or s[0] == "_") else f"x_{s}"


# ---------------------------------------------------------------------------
# 할 일 표
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Verb:
    """할 일 하나 — 대상(종류·수) · 이름표 · 갈래(보기 = 파일을 고치지 않음 · 할 일) · 파일 동작과 폼의 처음 값 · 폼을 띄우나."""

    id: str
    label: str
    group: str                                  # "보기" · "할 일"
    kinds: Tuple[str, ...]                      # 고른 것의 종류(모두 이 안이어야) — 파일 자체는 ("file",)
    count: str                                  # one · two · many(둘 이상) · file
    action: str
    values: Callable[[Any, List[str]], Dict[str, Any]]
    form: bool = False                          # 선택지를 고르게 폼으로(아니면 바로 한다)
    tip: str = ""
    default: bool = False                       # 객체 화면의 첫 보기
    when: Optional[Callable[[Any, List[str]], bool]] = None
    note: Optional[Callable[[Any, List[str]], str]] = None      # 이름표 뒤에 붙일 것(낡은 수 같은)


def _an(analysis: str, target: Callable[[Any, List[str]], Any] = None):
    return lambda wf, ns: {"a:analysis": analysis, "a:target": target(wf, ns) if target else list(ns)}


def _one(wf, ns):
    return ns[0]


def _is_single_group(wf, ns) -> bool:
    return len(ns) == 1 and kind_of(wf, ns[0]) == "group"


def _not_single_group(wf, ns) -> bool:
    return not _is_single_group(wf, ns)


def _has_pdl(wf, ns) -> bool:
    o = wf._objects.get(ns[0].lower())
    return bool(o is not None and getattr(o, "eq", None) is not None and getattr(o.eq, "pdl_terms", None))


def _obj(wf, ns):
    return wf._objects.get(str(ns[0]).lower())


def _estimated(wf, ns) -> bool:
    """이 식을 스스로 추정했나 — 계수를 정해 둔 식(VAR 에서 나온 식 …)은 계수 검정과 재귀 추정을 할 수 없다."""
    eq = getattr(_obj(wf, ns), "eq", None)
    return eq is not None and eq.method != "fixed"


def _is_ecm(wf, ns) -> bool:
    return bool((getattr(_obj(wf, ns), "origin", None) or {}).get("ecm"))


def _by_hand(wf, ns) -> bool:
    """식의 글을 고쳐 다시 추정할 식인가 — 함께 추정한 객체의 식과 오차수정모형은 그 폼에서 고친다."""
    from ..workfile import joint
    return not _is_ecm(wf, ns) and joint.source_of(wf, _obj(wf, ns)) is None


def _ecm_values(wf, ns) -> Dict[str, Any]:
    x = _obj(wf, ns).origin["ecm"]
    return {"a:name": ns[0], "a:y": x["y"], "a:x": list(x["xs"]), "o:lags": str(x.get("lags") or 0), "o:method": x["method"]}


def _joint_values(wf, ns) -> Dict[str, Any]:
    """VAR · VECM 의 '다시 추정' 폼 — 지금 설정 그대로."""
    o = _obj(wf, ns)
    out = {"a:name": ns[0], "a:series": list(o.series)}
    if o.fit is None:
        return out
    if o.kind == "var":
        return {**out, "o:lags": str(o.fit.p), "o:trend": o.fit.trend}
    return {**out, "o:lags": str(o.fit.k_diff), "o:rank": str(o.fit.rank), "o:det": o.fit.det}


def _view(what: str):
    return lambda wf, ns: {"a:name": ns[0], "o:what": what}


def _old(wf) -> List[dict]:
    """낡은 결과 — 할 일 하나마다 자료의 지문을 다시 만들지 않게, 할 일을 고르는 동안(`verbs_for`)만 기억한다."""
    from ..workfile import eqfile
    seen = _SEEN.get()
    if seen is None:
        return eqfile.stale(wf)
    if id(wf) not in seen:
        seen[id(wf)] = eqfile.stale(wf)
    return seen[id(wf)]


_SEEN: ContextVar[Optional[dict]] = ContextVar("equion_verbs_stale", default=None)


def _old_names(wf, ns) -> List[str]:
    """고른 것(식 · 모형 · 시나리오) 가운데 낡은 것."""
    st = _old(wf)
    whole = {x["object"].lower() for x in st}
    part = {f"{x['object']}:{x.get('scenario')}".lower() for x in st if x["kind"] == "solution"}
    return [n for n in ns if n.lower() in (part if ":" in n else whole)]


def _reest(wf, ns) -> Dict[str, Any]:
    """'다시 추정' 폼의 처음 값 — 그 식의 추정법 · 공분산 · 가중치까지(비워 두면 보통 OLS 로 바뀐다)."""
    o = wf._objects[ns[0].lower()]
    out: Dict[str, Any] = {"a:name": ns[0], "a:spec": o.spec or ""}
    eq = o.eq
    if eq is None:
        return out
    if eq.instruments and "@inst" not in out["a:spec"].lower():        # 도구변수를 따로 준 식(Python)
        out["a:spec"] += " @inst " + " ".join(eq.instruments)
    if eq.method in ("gmm", "liml"):
        out["o:method"] = eq.method
    if eq.method == "wls":
        out.update({"o:method": "wls", "o:weights": eq.weights_expr or ""})
    if eq.cov_type and eq.cov_type != "nonrobust":
        out["o:cov"] = eq.cov_type
    if eq.cov_lags is not None:
        out["o:lags"] = str(eq.cov_lags)
    return out


def _seasonal(wf, ns) -> bool:
    return wf.freq in ("Q", "M")


def _solved(wf, model: str, scenario: str) -> bool:
    return str(scenario).lower() in (getattr(wf._objects.get(str(model).lower()), "_solved", None) or {})


def _plain_series(wf, ns) -> List[str]:
    """고른 것 가운데 손으로 고칠 수 있는 시리즈(그룹은 구성원으로 — 식·풀이 결과는 뺀다)."""
    cols = [wf._col(n) for n in _members(wf, ns)]
    return [str(c) for c in dict.fromkeys(cols) if c is not None and str(c).lower() not in wf._results]


def _last_cell(wf, name: str) -> str:
    """'이름=마지막 값@그 기간' — 값 고치기 폼의 처음 값(꼴을 보이며 그 자리에서 고친다)."""
    from ..workfile.cells import value_text
    s = wf.data[wf._col(name)].dropna()
    if len(s):
        return f"{name}={value_text(float(s.iloc[-1]))}@{wf._label(s.index[-1])}"
    return f"{name}=NA@{wf._label(wf.index[-1])}" if len(wf.index) else f"{name}="


def _scen(ns):
    m, _, s = ns[0].partition(":")
    return m, s


S1 = ("series", "result")
MANY = SERIESLIKE
VERBS: Tuple[Verb, ...] = (
    # 파일(아무것도 고르지 않았을 때)
    Verb("file.show", "개요", "보기", ("file",), "file", "show", lambda wf, ns: {}, default=True, tip="시리즈·객체·낡은 결과·최근에 한 일"),
    Verb("file.log", "한 일", "보기", ("file",), "file", "log", lambda wf, ns: {}, tip="누가·언제·무엇을 했나"),
    Verb("file.check", "검사", "보기", ("file",), "file", "check", lambda wf, ns: {}, tip="형식과 낡은 결과"),
    Verb("file.refresh", "모두 다시 계산", "할 일", ("file",), "file", "refresh", lambda wf, ns: {},
         tip="낡은 식을 다시 추정하고 풀이까지 다시 푼다 — 설정은 처음 계산할 때의 것", when=lambda wf, ns: bool(_old(wf)),
         note=lambda wf, ns: f"({len(_old(wf))})"),
    Verb("file.edit", "값 고치기", "할 일", ("file",), "file", "edit", lambda wf, ns: {}, form=True,
         tip="시리즈의 값을 표로 — 새 시리즈도 여기서 친다"),
    Verb("file.genr", "새 시리즈(식으로)", "할 일", ("file",), "file", "genr", lambda wf, ns: {}, form=True),
    Verb("file.import", "자료 가져오기", "할 일", ("file",), "file", "import", lambda wf, ns: {}, form=True),
    Verb("file.disagg", "낮은 주기 자료 나누기", "할 일", ("file",), "file", "disagg", lambda wf, ns: {}, form=True,
         when=lambda wf, ns: wf.freq != "A"),
    Verb("file.compare", "다른 파일과 견주기", "보기", ("file",), "file", "compare", lambda wf, ns: {}, form=True,
         tip="한쪽에만 있는 것 · 값이 다른 시리즈 · 다른 식과 모형"),
    Verb("file.smpl", "표본", "할 일", ("file",), "file", "smpl", lambda wf, ns: {}, form=True),
    Verb("file.title", "제목", "할 일", ("file",), "file", "title", lambda wf, ns: {"a:text": wf.title or ""}, form=True),

    # 시리즈 하나
    Verb("series.show", "개요", "보기", S1, "one", "show", lambda wf, ns: {"a:target": ns[0]}, default=True, tip="요약 통계·끝 8기·흐름"),
    Verb("series.values", "값 표", "보기", S1, "one", "series", lambda wf, ns: {"a:names": [ns[0]]}),
    Verb("series.stats", "기술 통계", "보기", S1, "one", "an", _an("stats")),
    Verb("series.hist", "히스토그램", "보기", S1, "one", "an", _an("hist")),
    Verb("series.acf", "자기상관", "보기", S1, "one", "an", _an("acf")),
    Verb("series.unitroot", "단위근", "보기", S1, "one", "an", _an("unitroot"), form=True, tip="ADF·KPSS — 추세·시차를 고른다"),
    Verb("series.convert", "낮은 주기로 바꿔 보기", "보기", S1, "one", "an", _an("convert"), form=True,
         when=lambda wf, ns: wf.freq != "A"),
    Verb("series.log", "로그로 새 시리즈", "할 일", ("series",), "one", "genr",
         lambda wf, ns: {"a:expr": f"{_unique(wf, ns[0] + '_L')} = log({ns[0]})"}, form=True),
    Verb("series.diff", "차분으로 새 시리즈", "할 일", ("series",), "one", "genr",
         lambda wf, ns: {"a:expr": f"{_unique(wf, ns[0] + '_D')} = d({ns[0]})"}, form=True),
    Verb("series.growth", "증가율(%)로 새 시리즈", "할 일", ("series",), "one", "genr",
         lambda wf, ns: {"a:expr": f"{_unique(wf, ns[0] + '_G')} = @pc({ns[0]})"}, form=True),
    Verb("series.edit", "값 고치기", "할 일", ("series",), "one", "edit", lambda wf, ns: {"a:cells": _last_cell(wf, ns[0])}, form=True,
         tip="칸 여럿을 한 번에 — 이름=값@기간"),
    Verb("series.seas", "계절조정", "할 일", ("series",), "one", "seas", lambda wf, ns: {"a:series": ns[0]}, form=True, when=_seasonal),
    Verb("series.est", "식 추정(이것을 목표로)", "할 일", ("series",), "one", "est",
         lambda wf, ns: {"a:name": _unique(wf, "eq_" + _ident(ns[0]).lower()), "a:spec": f"{ns[0]} c "}, form=True),
    Verb("series.meta", "속성", "할 일", ("series",), "one", "meta", lambda wf, ns: {"a:name": [ns[0]]}, form=True,
         tip="이름 · 설명 · 단위 · 출처 · 집계 방식 · 메모"),
    Verb("series.rename", "이름 바꾸기", "할 일", ("series",), "one", "rename", lambda wf, ns: {"a:old": ns[0]}, form=True,
         tip="식 · 모형 · 그래프에 쓰인 것까지 함께"),
    Verb("series.delete", "지우기", "할 일", S1, "one", "delete", lambda wf, ns: {"a:names": list(ns)}, form=True),

    # 그룹 하나 (아래 '여럿' 의 할 일도 그룹의 구성원으로 함께 나온다)
    Verb("group.show", "개요", "보기", ("group",), "one", "show", lambda wf, ns: {"a:target": ns[0]}, default=True, tip="구성원의 끝 8기·흐름"),
    Verb("group.edit", "구성원 바꾸기", "할 일", ("group",), "one", "group",
         lambda wf, ns: {"a:name": ns[0], "a:members": list(wf._objects[ns[0].lower()].members)}, form=True),
    Verb("group.rename", "이름 바꾸기", "할 일", ("group",), "one", "rename", lambda wf, ns: {"a:old": ns[0]}, form=True),
    Verb("group.delete", "지우기", "할 일", ("group",), "one", "delete", lambda wf, ns: {"a:names": list(ns)}, form=True),

    # 시리즈 여럿(또는 그룹 — 구성원이 둘 이상)
    Verb("many.values", "값과 흐름", "보기", MANY, "many", "series", lambda wf, ns: {"a:names": list(ns)}, default=True,
         when=_not_single_group),
    Verb("many.corr", "상관", "보기", MANY, "many", "an", _an("corr")),
    Verb("many.xcorr", "교차상관", "보기", MANY, "two", "an", _an("xcorr"), form=True, tip="두 시리즈 — 시차를 고른다"),
    Verb("many.granger", "Granger 인과", "보기", MANY, "many", "an", _an("granger"), form=True, tip="쌍마다 — 시차를 고른다"),
    Verb("many.coint", "공적분", "보기", MANY, "many", "an", _an("coint"), form=True, tip="Johansen · Engle-Granger"),
    Verb("many.stats", "기술 통계", "보기", MANY, "many", "an", _an("stats")),
    Verb("many.fcsteval", "예측 평가(첫째가 실측)", "보기", MANY, "many", "fcsteval",
         lambda wf, ns: {"a:actual": _members(wf, ns)[0], "a:forecasts": _members(wf, ns)[1:]}, form=True,
         tip="RMSE·MAE·Theil U — 둘이면 Diebold-Mariano"),
    Verb("many.edit", "값 고치기", "할 일", ("series", "group"), "many", "edit",
         lambda wf, ns: {"a:cells": " ".join(_last_cell(wf, n) for n in _plain_series(wf, ns)[:3])}, form=True,
         tip="칸 여럿을 한 번에 — 이름=값@기간", when=lambda wf, ns: bool(_plain_series(wf, ns))),
    Verb("many.meta", "속성", "할 일", ("series", "group"), "many", "meta", lambda wf, ns: {"a:name": _plain_series(wf, ns)}, form=True,
         tip="단위 · 출처 · 집계 방식을 한 번에", when=lambda wf, ns: len(_plain_series(wf, ns)) > 1),
    Verb("many.group", "그룹으로 저장", "할 일", MANY, "many", "group",
         lambda wf, ns: {"a:name": _unique(wf, "grp1"), "a:members": _members(wf, ns)}, form=True, when=_not_single_group),
    Verb("many.var", "VAR 추정", "할 일", MANY, "many", "var",
         lambda wf, ns: {"a:name": _unique(wf, "var1"), "a:series": _members(wf, ns)}, form=True, tip="VAR 객체로 둔다 — 충격반응 · 분산분해 · 전망은 그 객체에서"),
    Verb("many.vecm", "VECM 추정", "할 일", MANY, "many", "vecm",
         lambda wf, ns: {"a:name": _unique(wf, "vecm1"), "a:series": _members(wf, ns)}, form=True, tip="공적분 관계를 둔 VAR — 수준 변수로"),
    Verb("many.ecm", "오차수정모형(첫째가 목표)", "할 일", MANY, "many", "ecm",
         lambda wf, ns: {"a:name": _unique(wf, "ecm_" + _ident(_members(wf, ns)[0]).lower()), "a:y": _members(wf, ns)[0],
                         "a:x": _members(wf, ns)[1:]}, form=True, tip="장기식과 단기식을 식으로 둔다"),
    Verb("many.est", "식 추정(첫째가 목표)", "할 일", MANY, "many", "est",
         lambda wf, ns: {"a:name": _unique(wf, "eq_" + _ident(_members(wf, ns)[0]).lower()),
                         "a:spec": " ".join([_members(wf, ns)[0], "c"] + _members(wf, ns)[1:])}, form=True),
    Verb("series.graph", "그래프로 저장", "할 일", ("series", "result"), "one", "graph",
         lambda wf, ns: {"a:name": _unique(wf, "g_" + _ident(ns[0]).lower()), "a:series": list(ns)}, form=True, tip="모양을 정해 이름 붙여 둔다"),
    Verb("many.graph", "그래프로 저장", "할 일", ("series", "result"), "many", "graph",
         lambda wf, ns: {"a:name": _unique(wf, "gr1"), "a:series": list(ns)}, form=True),
    Verb("many.delete", "지우기", "할 일", ("series", "result"), "many", "delete", lambda wf, ns: {"a:names": list(ns)}, form=True),

    # 식 하나
    Verb("eq.show", "결과", "보기", ("equation",), "one", "show", lambda wf, ns: {"a:target": ns[0]}, default=True, tip="계수·적합 통계"),
    Verb("eq.resid", "실측·적합·잔차", "보기", ("equation",), "one", "eqview", lambda wf, ns: {"a:equation": ns[0]}),
    Verb("eq.diag", "진단", "보기", ("equation",), "one", "an", _an("diag"), tip="계열상관·이분산·정규성·RESET·Chow·CUSUM"),
    Verb("eq.wald", "Wald 계수 제약", "보기", ("equation",), "one", "wald",
         lambda wf, ns: {"a:equation": ns[0], "a:restrictions": "c(2)=0"}, form=True, when=_estimated),
    Verb("eq.omitted", "누락 변수 검정", "보기", ("equation",), "one", "omitted", lambda wf, ns: {"a:equation": ns[0]}, form=True,
         when=_estimated),
    Verb("eq.redundant", "불필요 변수 검정", "보기", ("equation",), "one", "redundant", lambda wf, ns: {"a:equation": ns[0]}, form=True,
         when=_estimated),
    Verb("eq.recursive", "재귀 계수", "보기", ("equation",), "one", "eqview",
         lambda wf, ns: {"a:equation": ns[0], "o:what": "recursive"}, when=_estimated),
    Verb("eq.lags", "시차 분포(PDL)", "보기", ("equation",), "one", "eqview",
         lambda wf, ns: {"a:equation": ns[0], "o:what": "lags"}, when=_has_pdl),
    Verb("eq.refresh", "다시 계산", "할 일", ("equation",), "one", "refresh", lambda wf, ns: {"a:names": _old_names(wf, ns)},
         tip="바뀐 자료로 — 추정법 · 표본은 처음 추정할 때의 것", when=lambda wf, ns: bool(_old_names(wf, ns))),
    Verb("eq.reest", "다시 추정", "할 일", ("equation",), "one", "est", _reest, form=True, tip="식이나 설정을 바꿔 — 표본은 파일의 지금 표본",
         when=_by_hand),
    Verb("eq.ecm", "다시 추정", "할 일", ("equation",), "one", "ecm", _ecm_values, form=True, tip="변수나 시차를 바꿔 장기식부터 다시", when=_is_ecm),
    Verb("eq.model", "모형 만들기", "할 일", ("equation",), "one", "model",
         lambda wf, ns: {"a:name": _unique(wf, "m1"), "o:add": [ns[0]]}, form=True),
    Verb("eq.rename", "이름 바꾸기", "할 일", ("equation",), "one", "rename", lambda wf, ns: {"a:old": ns[0]}, form=True,
         tip="그 식을 쓰는 모형도 함께"),
    Verb("eq.delete", "지우기", "할 일", ("equation",), "one", "delete", lambda wf, ns: {"a:names": list(ns)}, form=True),

    # 식 여럿
    Verb("eqs.refresh", "다시 계산", "할 일", ("equation", "system", "var", "vecm", "model"), "many", "refresh", lambda wf, ns: {"a:names": _old_names(wf, ns)},
         tip="고른 것 가운데 낡은 것만", when=lambda wf, ns: bool(_old_names(wf, ns))),
    Verb("eqs.system", "시스템 추정", "할 일", ("equation",), "many", "system",
         lambda wf, ns: {"a:name": _unique(wf, "sys1"), "o:add": list(ns)}, form=True, tip="SUR · 3SLS · FIML"),
    Verb("eqs.model", "모형 만들기", "할 일", ("equation", "system", "var", "vecm"), "many", "model",
         lambda wf, ns: {"a:name": _unique(wf, "m1"), "o:add": list(ns)}, form=True),
    Verb("eqs.delete", "지우기", "할 일", ("equation", "system", "var", "vecm"), "many", "delete", lambda wf, ns: {"a:names": list(ns)}, form=True),

    # 모형 하나
    Verb("model.show", "구조", "보기", ("model",), "one", "show", lambda wf, ns: {"a:target": ns[0]}, default=True, tip="식·시나리오·푼 것"),
    Verb("model.solution", "풀이 결과", "보기", ("model",), "one", "solution", lambda wf, ns: {"a:model": ns[0]},
         tip="이미 푼 결과를 다시 본다", when=lambda wf, ns: _solved(wf, ns[0], "baseline")),
    Verb("model.stability", "동태 안정성", "보기", ("model",), "one", "an", _an("stability")),
    Verb("model.multipliers", "충격 승수", "보기", ("model",), "one", "an", _an("multipliers"), form=True),
    Verb("model.stochastic", "확률적 모의", "보기", ("model",), "one", "an", _an("stochastic"), form=True),
    Verb("model.refresh", "다시 계산", "할 일", ("model",), "one", "refresh", lambda wf, ns: {"a:names": _old_names(wf, ns)},
         tip="낡은 풀이를 같은 구간과 방식으로 다시 푼다", when=lambda wf, ns: bool(_old_names(wf, ns))),
    Verb("model.solve", "풀기", "할 일", ("model",), "one", "solve", lambda wf, ns: {"a:model": ns[0]}, form=True),
    Verb("model.scenario", "시나리오 만들기", "할 일", ("model",), "one", "scenario",
         lambda wf, ns: {"a:model": ns[0], "a:name": _next_scenario(wf, ns[0])}, form=True),
    Verb("model.forecast", "전망", "할 일", ("model",), "one", "forecast", lambda wf, ns: {"a:model": ns[0]}, form=True),
    Verb("model.rename", "이름 바꾸기", "할 일", ("model",), "one", "rename", lambda wf, ns: {"a:old": ns[0]}, form=True),
    Verb("model.delete", "지우기", "할 일", ("model",), "one", "delete", lambda wf, ns: {"a:names": list(ns)}, form=True),

    # 시나리오 하나('모형:시나리오')
    Verb("scen.show", "모형 보기", "보기", ("scenario",), "one", "show", lambda wf, ns: {"a:target": _scen(ns)[0]}, default=True),
    Verb("scen.solution", "풀이 결과", "보기", ("scenario",), "one", "solution",
         lambda wf, ns: {"a:model": _scen(ns)[0], "o:scenario": _scen(ns)[1]}, tip="이미 푼 결과를 다시 본다",
         when=lambda wf, ns: _solved(wf, *_scen(ns))),
    Verb("scen.refresh", "다시 계산", "할 일", ("scenario",), "one", "refresh", lambda wf, ns: {"a:names": _old_names(wf, ns)},
         tip="낡은 풀이를 같은 구간과 방식으로 다시 푼다", when=lambda wf, ns: bool(_old_names(wf, ns))),
    Verb("scen.solve", "이 시나리오로 풀기", "할 일", ("scenario",), "one", "solve",
         lambda wf, ns: {"a:model": _scen(ns)[0], "o:scenario": _scen(ns)[1]}, form=True),
    Verb("scen.edit", "고치기", "할 일", ("scenario",), "one", "scenario",
         lambda wf, ns: {"a:model": _scen(ns)[0], "a:name": _scen(ns)[1]}, form=True,
         tip="충격·고정·외생 경로·조정항·목표 맞추기를 더한다"),
    Verb("scen.forecast", "이 시나리오로 전망", "할 일", ("scenario",), "one", "forecast",
         lambda wf, ns: {"a:model": _scen(ns)[0], "o:scenario": _scen(ns)[1]}, form=True),

    # VAR · VECM · 시스템 하나
    Verb("joint.show", "결과", "보기", ("system", "var", "vecm"), "one", "show", lambda wf, ns: {"a:target": ns[0]}, default=True, tip="계수 · 통계 · 나온 식"),
    Verb("joint.irf", "충격반응", "보기", ("var", "vecm"), "one", "varview", _view("irf"), tip="한 변수의 충격에 모든 변수가 어떻게 움직이나"),
    Verb("joint.fevd", "분산분해", "보기", ("var", "vecm"), "one", "varview", _view("fevd"), tip="예측 오차를 어느 충격이 만드나"),
    Verb("joint.forecast", "전망", "보기", ("var", "vecm"), "one", "varview", _view("forecast"), tip="이 객체만으로 추정 표본 뒤를 예측한다"),
    Verb("joint.lags", "시차 고르기", "보기", ("var",), "one", "varview", _view("lags"), tip="AIC · BIC · HQ · FPE"),
    Verb("joint.granger", "Granger 인과", "보기", ("var",), "one", "varview", _view("granger")),
    Verb("joint.stability", "안정성", "보기", ("var", "vecm"), "one", "varview", _view("stability"), tip="동반행렬의 근"),
    Verb("joint.options", "보기 고르기", "보기", ("var", "vecm"), "one", "varview", _view("irf"), form=True, tip="기간 수와 충격의 크기를 정해 본다"),
    Verb("joint.refresh", "다시 계산", "할 일", ("system", "var", "vecm"), "one", "refresh", lambda wf, ns: {"a:names": _old_names(wf, ns)},
         tip="바뀐 자료로 — 설정과 표본은 처음 추정할 때의 것. 모형에 든 식의 계수도 함께 바뀐다", when=lambda wf, ns: bool(_old_names(wf, ns))),
    Verb("var.reest", "다시 추정", "할 일", ("var",), "one", "var", _joint_values, form=True, tip="변수나 시차를 바꿔 — 표본은 파일의 지금 표본"),
    Verb("vecm.reest", "다시 추정", "할 일", ("vecm",), "one", "vecm", _joint_values, form=True, tip="변수나 설정을 바꿔 — 표본은 파일의 지금 표본"),
    Verb("joint.model", "모형 만들기", "할 일", ("system", "var", "vecm"), "one", "model",
         lambda wf, ns: {"a:name": _unique(wf, "m1"), "o:add": [ns[0]]}, form=True, tip="변수마다 식 하나로 모형에 넣는다"),

    # 그 밖의 객체
    Verb("obj.show", "내용", "보기", ("graph", "table", "text"), "one", "show",
         lambda wf, ns: {"a:target": ns[0]}, default=True),
    Verb("text.edit", "고치기", "할 일", ("text",), "one", "memo",
         lambda wf, ns: {"a:name": ns[0], "a:text": wf._objects[ns[0].lower()].md}, form=True),
    Verb("graph.edit", "차트 고치기", "할 일", ("graph",), "one", "graph", lambda wf, ns: {"a:name": ns[0]}, form=True,
         tip="모양·축·값·기준선을 미리 보며 고친다"),
    Verb("obj.rename", "이름 바꾸기", "할 일", ("system", "var", "vecm", "graph", "table", "text"), "one", "rename",
         lambda wf, ns: {"a:old": ns[0]}, form=True),
    Verb("obj.delete", "지우기", "할 일", ("system", "var", "vecm", "graph", "table", "text"), "one", "delete",
         lambda wf, ns: {"a:names": list(ns)}, form=True),
)


def _next_scenario(wf, model: str) -> str:
    m = wf._objects.get(model.lower())
    have = set(getattr(m, "_scenarios", {}) or ())
    i = 1
    while f"s{i}" in have:
        i += 1
    return f"s{i}"


def _fits(v: Verb, wf, names: List[str], kinds: List[str]) -> bool:
    if v.count == "file":
        return not names and (v.when is None or bool(v.when(wf, names)))
    if not names or any(k not in v.kinds for k in kinds):
        return False
    n = len(_members(wf, names)) if all(k in SERIESLIKE for k in kinds) else len(names)
    ok = {"one": len(names) == 1, "two": n == 2, "many": n >= 2}[v.count]
    if ok and v.count in ("two", "many") and kinds == ["group"] and v.kinds == ("group",):
        return False
    return ok and (v.when is None or bool(v.when(wf, names)))


def verbs_for(wf, path: str, names: Sequence[str], ui=None) -> dict:
    """고른 이름들 → 할 수 있는 일(오른쪽 메뉴·객체 화면 — 보기·할 일). 섞여서 맞는 것이 없으면 message 로 까닭."""
    token = _SEEN.set({})
    try:
        return _verbs_for(wf, path, names, ui)
    finally:
        _SEEN.reset(token)


def _verbs_for(wf, path: str, names: Sequence[str], ui=None) -> dict:
    from ..workfile import actions as A
    from . import ui as U
    names = [_canon(wf, str(n).strip()) for n in names if str(n).strip()]
    kinds = []
    for n in names:
        k = kind_of(wf, n)
        if k is None:
            raise A.ActionError(f"'{n}'은(는) 이 파일의 시리즈도 객체도 아닙니다")
        kinds.append(k)
    fname = os.path.basename(path)
    items = []
    for v in VERBS:
        if not _fits(v, wf, names, kinds):
            continue
        values = v.values(wf, names)
        a = A.get(v.action)
        try:
            args, opts = U.request(v.action, values)
            command = f"equion {A.file_word(fname)} " + A.command_text(v.action, args, {**a.defaults(), **opts})
        except A.ActionError:
            command = None                       # 폼에서 더 적어야 한다
        changes = a.changing(_opts_only(values))
        do, form = {("form" if v.form else "run"): v.action, "values": values}, v.form
        if v.action == "edit" and ui is not None and ui.has("commands", "grid"):      # 값 격자를 아는 화면(D77)에는 폼 대신 격자
            do, form = {"grid": _plain_series(wf, names)}, False
        items.append({"id": v.id, "label": v.label + (v.note(wf, names) if v.note else ""), "group": v.group, "action": v.action, "form": form, "default": v.default,
                      "changes": changes, "command": command,
                      "tip": " — ".join(x for x in (v.tip or (_analysis_help(values) if v.action == "an" else a.help), command) if x),
                      "do": do})
    message = None
    if names and not items:
        message = ("고른 것이 섞여 있습니다 — 같은 종류끼리 고르세요(시리즈와 그룹은 함께 됩니다)" if len(set(kinds)) > 1
                   else "이것으로 할 수 있는 일이 아직 없습니다")
    return {"path": path, "names": names, "kinds": kinds, "items": items, "message": message}


def _opts_only(values: dict) -> dict:
    return {k[2:]: v for k, v in values.items() if k.startswith("o:")}


def _analysis_help(values: dict) -> str:
    from .. import registry as reg
    try:
        a = reg.get(values.get("a:analysis"))
    except KeyError:
        return ""
    return a.help or a.label


def verbs_result(wf, path: str, names: List[str]):
    """`equion 파일 verbs 이름…` 의 결과 — 갈래 · 할 일 · 명령(폼에서 더 적을 것은 '폼에서')."""
    import pandas as pd
    from ..workfile import actions as A
    v = verbs_for(wf, path, names)
    fname = os.path.basename(path)
    what = "파일" if not v["names"] else " · ".join(f"{LABEL.get(k, k)} {n}" for n, k in zip(v["names"], v["kinds"]))
    if not v["items"]:
        return A.Result("할 수 있는 일", A._doc(f"할 수 있는 일 — {fname}", f"{what}: {v['message']}."), data=v)
    rows = [{"갈래": x["group"], "할 일": x["label"], "명령": f"`{x['command']}`" if x["command"] else "(폼에서 더 적는다)",
             "파일을 고치나": "예" if x["changes"] else ""} for x in v["items"]]
    T = A._Tables()
    lead = (f"{what}로 할 수 있는 일 {len(rows)}가지 — 화면의 오른쪽 메뉴·객체 창과 같은 표입니다. "
            "명령은 처음 값을 채운 것이라 선택지(--…)를 바꿔 칠 수 있습니다.")
    return A.Result("할 수 있는 일", A._doc(f"할 수 있는 일 — {fname}", lead, [("할 일", T.table("할 수 있는 일", pd.DataFrame(rows)))]),
                    data=v)


# ---------------------------------------------------------------------------
# 사이드바의 객체 목록
# ---------------------------------------------------------------------------
def object_list(wf, path: str, ui=None) -> dict:
    """사이드바의 객체 목록 — 묶음(Series · Results · Group · Equation · … · Text)마다 이름 · 뜻(tip) · 항목(이름 · 아이콘 · 한 줄 설명 · 낡음).
    시리즈가 많으면(FOLD_SERIES) 그 묶음을 접어 둔다 — 화면은 위의 찾기 칸으로 거른다. 시나리오는 '모형:시나리오' 이름으로."""
    from ..workfile import actions as A
    from ..workfile import eqfile
    from ..workfile.cells import digests
    from ..workfile.objects import ModelObject
    from . import ui as U
    ui = ui or U.UI()
    stale = eqfile.stale(wf)
    prints = digests(wf, stale)                  # 0.13.0(D77) — 같으면 그 객체의 보기도 같다
    bad = {x["object"] for x in stale}
    bad_sc = {(x["object"], str(x.get("scenario") or "").lower()) for x in stale if x.get("scenario")}
    groups: Dict[str, List[dict]] = {k: [] for k, _ in SECTIONS}
    for r in A._series_rows(wf):
        k = "result" if r["result"] else "series"
        info = " · ".join(x for x in (r["desc"], f"단위 {r['unit']}" if r["unit"] else None,
                                      f"{r['first']}~{r['last']}" if r["first"] else "값 없음") if x)
        groups[k].append({"name": r["name"], "kind": k, "icon": U.icon(k, ui), "info": info, "digest": prints.get(r["name"])})
    for o in wf._objects.values():
        k = o.kind if o.kind in groups else "table"
        groups[k].append({"name": o.name, "kind": o.kind, "icon": U.icon(o.kind, ui), "info": A._object_info(o),
                          "stale": o.name in bad, "digest": prints.get(o.name)})
        if isinstance(o, ModelObject):
            for sc in o._scenarios.values():
                if sc.name.lower() == "baseline":
                    continue
                c = sc._sc
                info = " · ".join(f"{lab} {n}" for lab, n in (("충격", len(c.shocks)), ("고정", len(c.excludes)),
                                                              ("외생 경로", len(c.exo_overrides)), ("조정항", len(c.add_factors))) if n)
                groups["scenario"].append({"name": f"{o.name}:{sc.name}", "label": f"{o.name} · {sc.name}", "kind": "scenario",
                                           "icon": U.icon("scenario", ui), "info": f"별칭 {sc.alias}" + (f" · {info}" if info else ""),
                                           "stale": (o.name, sc.name.lower()) in bad_sc, "digest": prints.get(f"{o.name}:{sc.name}")})
    sections = [{"kind": k, "label": lab, "tip": MEANING[k], "count": len(groups[k]),
                 "folded": k == "result" or (k == "series" and len(groups[k]) > FOLD_SERIES), "items": groups[k]}
                for k, lab in SECTIONS if groups[k]]
    data = A._overview_data(wf, path)
    data["path"] = path
    return {"path": path, "title": wf.title or wf.name, "revision": (wf._source or {}).get("revision"), "head": U.head_text(data),
            "parts": U.head_parts(data), "stale": stale, "sections": sections, "select": "한 파일 안에서 Ctrl·Shift 로 여럿을 고른다 — 시리즈와 그룹은 함께 고를 수 있다"}


# ---------------------------------------------------------------------------
# 객체 화면
# ---------------------------------------------------------------------------
def _head_md(wf, names: List[str], kinds: List[str]) -> str:
    from ..workfile import actions as A
    if not names:
        return f"**{wf.title or wf.name}** — 파일 전체."
    if len(names) == 1:
        n, k = names[0], kinds[0]
        if k in ("series", "result"):
            row = next((r for r in A._series_rows(wf) if r["name"] == n), None) or {}
            bits = [row.get("desc"), f"단위 {row['unit']}" if row.get("unit") else None,
                    f"{row['first']}~{row['last']}" if row.get("first") else "값 없음",
                    f"풀이 결과({row['result']})" if row.get("result") else None]
            return f"**{LABEL[k]} {n}** — " + " · ".join(b for b in bits if b) + "."
        if k == "scenario":
            m, s = _scen([n])
            return f"**{LABEL[k]} {s}** — {LABEL['model']} {m}."
        o = wf._objects.get(n.lower())
        return f"**{LABEL.get(k, k)} {n}** — {A._object_info(o)}." if o is not None else f"**{n}**"
    if all(k in SERIESLIKE for k in kinds):
        mem = _members(wf, names)
        return f"**{LABEL['series']} {len(mem)}개** — {', '.join(mem)}."
    return f"**{len(names)}개** — " + ", ".join(f"{LABEL.get(k, k)} {n}" for n, k in zip(names, kinds)) + "."


def window_facts(facts: Optional[List[dict]], action: str, target: Any, names: Sequence[str], kinds: Sequence[str]) -> Optional[List[dict]]:
    """객체 창 안에서 보일 짝(D80) — 창의 머리(`_head_md`)가 이미 말한 것은 뺀다. 시리즈의 개요는 머리와 같은 말이라 하나도 남지 않는다."""
    if facts is None or action != "show" or len(names) != 1 or str(target or "").lower() != str(names[0]).lower():
        return facts
    if kinds[0] in SERIESLIKE and kinds[0] != "group":
        return []
    return [x for x in facts if not (kinds[0] == "group" and x["label"] == "구성원")]


def object_screen(wf, rel: str, full: str, names: Sequence[str], ui=None, who: str = "lectern", charts: bool = True) -> dict:
    """객체 화면 — 머리(무엇을 골랐나) · 보기 단추 · 할 일 단추 · 첫 보기(id 'view' 의 md — 보기 단추의 결과가 이 자리에 온다)."""
    from ..workfile import actions as A
    from . import ui as U
    ui = ui or U.UI()
    v = verbs_for(wf, rel, names, ui)
    names, kinds = v["names"], v["kinds"]
    blocks = [{"type": "md", "md": _head_md(wf, names, kinds)}]
    if v["message"]:
        blocks.append({"type": "md", "md": v["message"] + "."})

    def button(x):
        return {"id": x["id"], "label": x["label"], "tip": x["tip"], "do": x["do"], "changes": x["changes"],
                **({"primary": True} if x["default"] else {}), **({"into": "view"} if not x["form"] and not x["changes"] else {})}

    look = [button(x) for x in v["items"] if x["group"] == "보기"]
    act = [button(x) for x in v["items"] if x["group"] != "보기"]
    if look:
        blocks.append({"type": "buttons", "title": "보기", "items": look,
                       "note": "보기는 파일을 고치지 않습니다 — 결과는 아래에. 선택지가 있는 것은 폼이 열립니다."})
    if act:
        blocks.append({"type": "buttons", "title": "할 일", "items": act,
                       "note": "할 일은 폼에서 확인하고 실행합니다 — 파일을 고치면 '한 일'에 명령으로 남습니다."})
    first = next((x for x in v["items"] if x["default"]), None)
    view, facts = "", None
    if first is not None and not first["form"]:
        args, opts = U.request(first["action"], first["do"]["values"])
        try:
            res = A.view_action(wf, full, first["action"], args, opts, who=who, charts=charts)
            view, facts = res.md, window_facts(res.facts, first["action"], args.get("target"), names, kinds)
        except (A.ActionError, ValueError, KeyError) as e:
            view = f"보지 못했습니다: {e}"
    blocks.append({"type": "md", "id": "view", "md": view,
                   **({"facts": facts} if facts is not None and ui.has("features", "facts") else {})})
    title = names[0] if len(names) == 1 else (f"{len(names)}개" if names else (wf.title or wf.name))
    data = A._overview_data(wf, full)
    data["path"] = rel
    return {"name": "object", "title": title, "sub": U.head_text(data), "path": rel, "names": names, "kinds": kinds,
            "revision": (wf._source or {}).get("revision"),
            "blocks": [b for b in (U._block(x, ui) for x in blocks) if b]}


__all__ = ["SECTIONS", "VERBS", "Verb", "kind_of", "verbs_for", "verbs_result", "object_list", "object_screen", "window_facts"]
