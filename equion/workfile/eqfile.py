#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""".equion 파일 — 한 분석을 글 파일 하나에 (D69).

EViews 워크파일처럼 자료·식과 추정 결과·모형·시나리오·풀이 결과·그래프·표·메모·한 일 기록을 한 파일에 담는다. 바탕은 JSON —
equion은 표준 라이브러리로, Lectern 화면은 브라우저 기본 기능으로, Claude는 그대로 읽는다.

쓰는 모양은 하나다(같은 내용이면 같은 글자): UTF-8 · LF · BOM 없음, 열쇠 차례 고정, 들여쓰기 2칸, 시리즈 하나의 값은 한 줄.
구역 차례는 머리 → 워크파일 → 객체 → 한 일 → 시리즈 → 잔차 → 페이지(큰 숫자는 끝 — 앞부분만 읽어도 무엇이 들었는지 안다).
실수는 되읽으면 같은 값이 되는 가장 짧은 표기(repr)라 저장·열기를 거쳐도 계산이 비트까지 같다. 결측은 null, 시리즈 값의 ±무한은
"Infinity"·"-Infinity", 객체 안의 NaN·무한은 {"$float": "NaN"} 꼴(표준 JSON에는 NaN이 없다).

결과의 지문: 추정·풀이 결과에 그것을 만든 입력(식·자료·설정)의 지문(sha256)을 붙인다. 손으로 고쳐 맞지 않으면 `stale()`이 알린다 —
몰래 다시 계산하지 않는다.

함께 쓰기: `write`는 옆의 숨은 자물쇠 파일(`.<이름>.lock`)을 잡고, 머리의 `revision`으로 그사이 다른 쪽(Lectern·Claude·터미널)이
고쳤는지 본 뒤, 임시 파일에 다 쓰고 바꿔 끼운다(반쪽 파일이 남지 않는다).

파일은 데이터뿐이다 — pickle·코드가 없어 열어도 아무것도 실행되지 않는다. 식 글은 파서의 허용 목록을 거쳐야 계산에 쓰인다.
"""

import hashlib
import json
import math
import os
import re
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

FORMAT = "equion"
FORMAT_VERSION = 4      # 읽을 수 있는 가장 새 판. 판 2 = 그룹 객체(D76) · 판 3 = 모양을 정한 그래프(D77) · 판 4 = 결과를 함께 적은 시스템·VAR·VECM(D81) — 쓰지 않은 파일은 낮은 판 그대로(옛 equion 도 연다)
EXT = ".equion"
SCHEMA_FILE = os.path.join(os.path.dirname(__file__), "equion.schema.json")

OBJECT_TYPES = ("equation", "model", "system", "var", "vecm", "graph", "table", "text", "group")
LOG_WHO = ("terminal", "claude", "lectern", "python", "script")
_INLINE_WIDTH = 100
_TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_NONFINITE = {"NaN": float("nan"), "Infinity": float("inf"), "-Infinity": float("-inf")}


class EquionFileError(ValueError):
    """.equion 파일이 아니거나 형식이 맞지 않는다(입력 오류 — 종료 코드 3)."""


class ConflictError(EquionFileError):
    """읽은 뒤 다른 쪽이 그 파일을 고쳤다 — 덮어쓰지 않았다. 다시 열거나 force=True로."""


# ---------------------------------------------------------------------------
# 값 바꾸기
# ---------------------------------------------------------------------------
def encode_values(values) -> list:
    """숫자 배열 → JSON 목록(결측 null, ±무한 "Infinity"·"-Infinity", 실수는 그대로 — json이 repr로 쓴다)."""
    a = np.asarray(values, dtype=float)
    out = []
    for x in a.tolist():
        if x != x:
            out.append(None)
        elif x in (math.inf, -math.inf):
            out.append("Infinity" if x > 0 else "-Infinity")
        else:
            out.append(x)
    return out


def decode_values(values: list, n: int = None, where: str = "") -> np.ndarray:
    """JSON 목록 → float 배열. 길이가 n과 다르거나 숫자가 아닌 값이 있으면 EquionFileError."""
    if not isinstance(values, list):
        raise EquionFileError(f"{where}: values는 목록이어야 합니다")
    if n is not None and len(values) != n:
        raise EquionFileError(f"{where}: 값이 {len(values)}개입니다 — 워크파일 기간 수({n})와 같아야 합니다")
    out = np.empty(len(values), dtype=float)
    for i, v in enumerate(values):
        if v is None:
            out[i] = np.nan
        elif isinstance(v, bool):
            raise EquionFileError(f"{where}: {i + 1}번째 값이 참·거짓입니다 — 숫자나 null이어야 합니다")
        elif isinstance(v, (int, float)):
            out[i] = float(v)
        elif isinstance(v, str) and v in ("Infinity", "-Infinity"):
            out[i] = _NONFINITE[v]
        else:
            raise EquionFileError(f"{where}: {i + 1}번째 값 {v!r}이(가) 숫자가 아닙니다")
    return out


def _plain(obj):
    """객체 구역의 값을 표준 JSON으로 — numpy 스칼라는 파이썬 값, NaN·무한은 {"$float": …}."""
    if isinstance(obj, dict):
        return {str(k): _plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_plain(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return [_plain(v) for v in obj.tolist()]
    if isinstance(obj, (bool, np.bool_)):
        return bool(obj)
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        x = float(obj)
        if x != x:
            return {"$float": "NaN"}
        if x in (math.inf, -math.inf):
            return {"$float": "Infinity" if x > 0 else "-Infinity"}
        return x
    return obj


def _unplain(obj):
    """_plain을 되돌린다 — {"$float": "NaN"} → nan."""
    if isinstance(obj, dict):
        if len(obj) == 1 and "$float" in obj and obj["$float"] in _NONFINITE:
            return _NONFINITE[obj["$float"]]
        return {k: _unplain(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_unplain(v) for v in obj]
    return obj


# ---------------------------------------------------------------------------
# 한 모양으로 쓰기
# ---------------------------------------------------------------------------
def _scalar(v) -> bool:
    return v is None or isinstance(v, (str, int, float, bool))


def _one_line(v) -> str:
    return json.dumps(v, ensure_ascii=False, allow_nan=False, separators=(", ", ": "))


def _fmt(v, indent: int) -> str:
    pad = " " * indent
    if isinstance(v, dict):
        if not v:
            return "{}"
        flat = all(_scalar(x) or (isinstance(x, list) and all(_scalar(y) for y in x) and len(x) <= 8) for x in v.values())
        if flat:
            line = _one_line(v)
            if indent + len(line) <= _INLINE_WIDTH:
                return line
        items = [f"{pad}  {json.dumps(str(k), ensure_ascii=False)}: {_fmt(x, indent + 2)}" for k, x in v.items()]
        return "{\n" + ",\n".join(items) + "\n" + pad + "}"
    if isinstance(v, list):
        if not v:
            return "[]"
        if all(_scalar(x) for x in v):
            return _one_line(v)
        items = [f"{pad}  {_fmt(x, indent + 2)}" for x in v]
        return "[\n" + ",\n".join(items) + "\n" + pad + "]"
    return json.dumps(v, ensure_ascii=False, allow_nan=False)


def dumps(doc: dict) -> str:
    """문서(dict) → .equion 글. 같은 내용이면 같은 글자다(열쇠 차례는 문서의 차례 — to_document가 정한다)."""
    return _fmt(doc, 0) + "\n"


def loads(text: str, where: str = "") -> dict:
    """.equion 글 → 문서(dict). JSON이 아니거나 형식 머리가 맞지 않으면 EquionFileError."""
    if text.startswith("\ufeff"):
        text = text[1:]
    try:
        doc = json.loads(text, parse_constant=_bad_constant)
    except ValueError as e:
        raise EquionFileError(f"{where or '파일'}이(가) JSON이 아닙니다: {e} — 손으로 고치다 틀렸다면 버전 관리(git)나 백업으로 되돌리거나, "
                              "남겨 둔 명령(log --script)으로 다시 만드세요") from None
    if not isinstance(doc, dict) or doc.get("format") != FORMAT:
        raise EquionFileError(f"{where or '파일'}은(는) .equion 파일이 아닙니다(머리의 format이 \"equion\"이어야 합니다)")
    v = doc.get("format_version")
    if not isinstance(v, int) or v < 1:
        raise EquionFileError(f"{where}: format_version이 없거나 틀렸습니다")
    if v > FORMAT_VERSION:
        # Lectern Studio 가 이 글의 '형식 판 숫자 … 새것' 꼴을 보고 'Lectern Studio 를 새 판으로'를 덧붙인다 — 바꾸면 그쪽에 알린다
        raise EquionFileError(f"{where}: 형식 판 {v}은(는) 이 equion이 아는 판({FORMAT_VERSION})보다 새것입니다 — equion을 올리세요")
    return doc


def _bad_constant(name):
    raise ValueError(f"{name}은(는) 표준 JSON 값이 아닙니다(결측은 null)")


# ---------------------------------------------------------------------------
# 지문 — 결과를 만든 입력
# ---------------------------------------------------------------------------
def _tokens(*texts) -> set:
    out = set()
    for t in texts:
        if isinstance(t, (list, tuple)):
            out |= _tokens(*t)
        elif t:
            out.update(x.lower() for x in _TOKEN.findall(str(t)))
    return out


def _digest_columns(h, wf, names, skip=(), upto=None) -> None:
    """이름(소문자)이 맞는 시리즈의 값과 기간을 지문에 더한다 — 이름 차례·결측 표기에 상관없이 같은 값이면 같은 지문.

    upto(기간 첫날 Timestamp)를 주면 그 기간까지만 본다 — 뒤로 기간을 늘리거나 뒤 기간 값을 채워도 그 결과는 낡지 않는다."""
    idx = wf.data.index
    n = len(idx) if upto is None else int(idx.searchsorted(pd.Timestamp(upto), side="right"))
    h.update(f"|index:{wf._label(idx[0]) if len(idx) else '-'}:{n}".encode())
    cols = {str(c).lower(): c for c in wf.data.columns}
    skip = {s.lower() for s in skip}
    for low in sorted(x for x in names if x in cols and x not in skip):
        a = np.ascontiguousarray(wf.data[cols[low]].to_numpy(dtype=float)[:n])
        a = np.where(np.isnan(a), np.nan, a) + 0.0          # NaN 표기·-0.0을 하나로
        h.update(f"|{low}:".encode())
        h.update(a.tobytes())


_EQ_FIELDS = (("equation_str", "equation_str"), ("method", "method"), ("kind", "kind"), ("instruments", "instruments"),
              ("weights", "weights_expr"), ("wtype", "wtype"), ("smpl_start", "smpl_start"), ("smpl_end", "smpl_end"),
              ("cov_type", "cov_type"), ("cov_lags", "cov_lags"), ("gmm_weight", "gmm_weight"),
              ("gmm_iterate", "gmm_iterate"), ("start_values", "start_values"), ("target_override", "target_override"))


def equation_inputs(wf, eq, spec: str = None) -> Optional[str]:
    """방정식 결과의 지문 — 식·추정법·설정·표본과 식에 나오는 시리즈의 값(추정에 쓴 마지막 기간까지). 만들 수 없으면 None."""
    try:
        parts = {k: getattr(eq, a, None) for k, a in _EQ_FIELDS}
        parts["instruments"] = list(parts["instruments"] or [])
        parts["spec"] = spec
        h = hashlib.sha256(json.dumps(_plain(parts), sort_keys=True, ensure_ascii=False, default=str).encode("utf-8"))
        r = getattr(eq, "residuals", None)
        upto = r.index[-1] if r is not None and len(r) else None
        _digest_columns(h, wf, _tokens(spec, parts["equation_str"], parts["instruments"], parts["weights"]),
                        skip=wf._results.keys(), upto=upto)
        return "sha256:" + h.hexdigest()
    except Exception:  # noqa: BLE001 — 지문은 돕는 것: 만들지 못하면 낡음을 보지 않는다
        return None


def model_inputs(wf, model, scenario: str, options: dict) -> Optional[str]:
    """모형 풀이 결과의 지문 — 식(글·계수)·항등식·시나리오·풀이 설정과 그것들에 나오는 시리즈(풀이 결과는 빼고)의 값(푼 끝 기간까지)."""
    try:
        eqs, texts = [], []
        for n in model._eq_names:
            o = wf._objects.get(n.lower())
            e = getattr(o, "eq", None)
            coefs = (e.regression_results or {}).get("coefficients", {}) if e is not None else {}
            eqs.append([n.lower(), getattr(o, "spec", None), {str(k): coefs[k] for k in sorted(coefs)}])
            texts += [getattr(o, "spec", None), getattr(e, "equation_str", None)]
        sc = model._scenarios.get(str(scenario).lower())
        from .workfile import _scenario_to_json
        scj = _scenario_to_json(sc, wf) if sc is not None else None
        parts = {"equations": eqs, "identities": list(model._identities), "scenario": scj, "options": options}
        h = hashlib.sha256(json.dumps(_plain(parts), sort_keys=True, ensure_ascii=False).encode("utf-8"))
        upto = None
        if options.get("end"):
            from ..data.periods import parse_period, period_starts
            p = parse_period(options["end"], wf.freq)
            upto = period_starts(p, p, wf.freq)[0]
        _digest_columns(h, wf, _tokens(texts, model._identities, json.dumps(_plain(scj), ensure_ascii=False)),
                        skip=wf._results.keys(), upto=upto)
        return "sha256:" + h.hexdigest()
    except Exception:  # noqa: BLE001
        return None


def stale(wf) -> List[dict]:
    """지문이 맞지 않는 결과 — [{object, kind, detail}]. kind 는 'equation' · 'solution'(시나리오와 함께) · 'system' · 'var' · 'vecm'.
    지문이 없는 결과는 보지 않는다."""
    from . import joint
    from .objects import EquationObject, ModelObject
    out = []
    old: Dict[str, bool] = {}                                  # 함께 추정한 객체와 장기식 — 한 번만 본다

    def changed(o) -> bool:
        low = o.name.lower()
        if low not in old:
            now = joint.fingerprint(wf, o) if o.kind in joint.JOINT else equation_inputs(wf, o.eq, o.spec)
            old[low] = bool(o.inputs) and now != o.inputs
        return old[low]

    def why(o) -> Optional[str]:
        src, lr = joint.source_of(wf, o), joint.longrun_of(wf, o)
        if src is not None and src.fit is not None:
            what = f"{src.kind.upper() if src.kind != 'system' else '시스템'} {src.name}"
            if changed(src):
                return f"{o.name}: {what}을(를) 추정한 뒤 자료가 바뀌었습니다 — 다시 계산하면 함께 맞습니다"
            if changed(o) or not joint.follows(src, o):
                return f"{o.name}: 계수가 {what}의 지금 추정값과 다릅니다 — 다시 계산하면 맞습니다"
            return None
        if changed(o):
            return f"{o.name}: 추정한 뒤 식이나 자료가 바뀌었습니다 — 다시 추정하면 맞습니다"
        if lr is not None and (changed(lr) or not joint.same_text(joint.ecm_text(wf, o) or o.spec, o.spec)):
            return f"{o.name}: 장기식 {lr.name}이(가) 바뀌었습니다 — 다시 계산하면 균형 오차를 새 장기 계수로 만듭니다"
        return None

    for o in wf._objects.values():
        if isinstance(o, EquationObject) and o.eq is not None and getattr(o, "inputs", None):
            text = why(o)
            if text:
                out.append({"object": o.name, "kind": "equation", "detail": text})
        elif o.kind in joint.JOINT and o.fit is not None:
            if changed(o):
                out.append({"object": o.name, "kind": o.kind, "detail": f"{o.name}: 추정한 뒤 자료가 바뀌었습니다 — 다시 추정하면 맞습니다"})
        elif isinstance(o, ModelObject):
            for rec in getattr(o, "_solved", {}).values():
                fp = model_inputs(wf, o, rec.get("scenario"), rec.get("options") or {})
                if rec.get("inputs") and fp != rec["inputs"]:
                    out.append({"object": o.name, "kind": "solution", "scenario": rec.get("scenario"),
                                "detail": f"{o.name}·{rec.get('scenario')}({rec.get('alias')}): 푼 뒤 식·계수·시나리오·자료가 "
                                          "바뀌었습니다 — 다시 풀면 맞습니다"})
    return out


# ---------------------------------------------------------------------------
# 워크파일 ↔ 문서
# ---------------------------------------------------------------------------
def now_iso() -> str:
    """지금 시각(지역 시간대, 초까지) — 머리의 created·modified·한 일의 at."""
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _body(wf) -> dict:
    """머리를 뺀 몸(워크파일·객체·한 일·시리즈·잔차·페이지) — 페이지도 같은 모양."""
    from ..data.periods import format_period, parse_period, period_starts
    objs, resid = wf._dump_objects()
    idx = wf.data.index
    n = len(idx)
    start = format_period(idx[0], wf.freq) if n else None
    end = format_period(idx[-1], wf.freq) if n else None
    if n:
        full = period_starts(parse_period(start, wf.freq), parse_period(end, wf.freq, end=True), wf.freq)
        if len(full) != n or not (pd.DatetimeIndex(full) == idx).all():
            raise EquionFileError(f"[{wf.name}] 기간이 이어지지 않습니다({start}~{end}에 {n}기) — 빠진 기간을 채운 뒤 저장하세요")
    smpl = [format_period(p, wf.freq) if p is not None else None for p in wf._smpl] if wf._smpl else None
    workfile = {"name": wf.name, "freq": wf.freq, "start": start, "end": end, "smpl": smpl,
                "indicators": _plain(dict(wf._data.indicators))}
    series = []
    results = {str(k).lower(): v for k, v in wf._results.items()}
    for c in wf.data.columns:
        col = wf.data[c]
        try:
            vals = encode_values(col.to_numpy(dtype=float))
        except (TypeError, ValueError):
            raise EquionFileError(f"[{wf.name}] 시리즈 {c}에 숫자가 아닌 값이 있습니다 — 숫자로 바꾼 뒤 저장하세요") from None
        entry = {"name": str(c)}
        meta = wf._meta.get(c)
        if meta:
            entry["meta"] = _plain(dict(meta))
        who = results.get(str(c).lower())
        if who:
            entry["result"] = who
        entry["values"] = vals
        series.append(entry)
    residuals = []
    for name, r in resid.items():
        s = pd.Series(np.asarray(r, dtype=float), index=pd.to_datetime(r.index)).reindex(idx)
        residuals.append({"equation": name, "values": encode_values(s.to_numpy(dtype=float))})
    body = {"workfile": workfile, "objects": [_plain(o) for o in objs], "log": [_plain(x) for x in wf._log]}
    body["series"] = series
    body["residuals"] = residuals
    body["pages"] = [dict({"key": key}, **_body(pg)) for key, pg in sorted(wf._pages.items())]
    return body


def needed_version(wf) -> int:
    """이 워크파일을 쓰는 데 필요한 형식 판 — 추정한 시스템·VAR·VECM 이나 그것에서 나온 식 · 오차수정모형이 있으면 4(D81), 모양을 정한 그래프가
    있으면 3(D77), 그룹 객체가 있으면 2(D76), 아니면 1. 페이지 안도 본다.
    옛 equion 이 모르는 것을 말없이 버리고 다시 쓰지 않게, 꼭 필요한 만큼만 올린다."""
    from .look import NEW_KINDS

    def need(o) -> int:
        kind = getattr(o, "kind", None)
        if kind in ("system", "var", "vecm") and o.fit is not None or getattr(o, "origin", None):
            return 4
        if kind == "graph" and (getattr(o, "look", None) or o.chart in NEW_KINDS):
            return 3
        return 2 if kind == "group" else 1
    return max([1, *(need(o) for o in wf._objects.values()), *(needed_version(p) for p in getattr(wf, "_pages", {}).values())])


def to_document(wf, revision: int = 1, created: str = None, modified: str = None) -> dict:
    """워크파일 → 문서(dict). 머리의 시각은 주지 않으면 지금."""
    from ..version import project_version
    t = modified or now_iso()
    head = {"format": FORMAT, "format_version": needed_version(wf), "revision": int(revision),
            "written_by": f"equion {project_version()}", "created": created or t, "modified": t,
            "title": wf.title or wf.name, "note": wf.note or ""}
    head.update(_body(wf))
    return head


def from_document(doc: dict, where: str = "", name: str = None):
    """문서(dict) → 워크파일. 망가진 객체는 건너뛰고 경고한다(워크파일은 연다)."""
    problems = check_document(doc, deep=False)
    if problems:
        raise EquionFileError(f"{where or '파일'}의 형식이 맞지 않습니다:\n  " + "\n  ".join(problems[:12]))
    wf = _restore_body(doc, where)
    if name:
        wf.name = name
    wf.title = doc.get("title") or None
    wf.note = doc.get("note") or ""
    return wf


def _restore_body(body: dict, where: str):
    from ..data.periods import parse_period, period_starts
    from .workfile import Workfile, _from_frame
    w = body["workfile"]
    freq = w["freq"]
    if w.get("start"):
        idx = pd.DatetimeIndex(period_starts(parse_period(w["start"], freq), parse_period(w["end"], freq, end=True), freq),
                               name="date")
    else:
        idx = pd.DatetimeIndex([], name="date")
    n = len(idx)
    cols, meta, results = {}, {}, {}
    for i, s in enumerate(body.get("series") or []):
        nm = s["name"]
        cols[nm] = decode_values(s.get("values"), n, f"{where} 시리즈 {nm}")
        if s.get("meta"):
            meta[nm] = _unplain(s["meta"])
        if s.get("result"):
            results[nm.lower()] = str(s["result"])
    df = pd.DataFrame(cols, index=idx) if cols else pd.DataFrame(index=idx)
    resid = None
    if body.get("residuals"):
        resid = pd.DataFrame({r["equation"]: decode_values(r.get("values"), n, f"{where} 잔차 {r['equation']}")
                              for r in body["residuals"]}, index=idx)
    pages = {}
    for pg in body.get("pages") or []:
        pages[pg["key"]] = _restore_body(pg, f"{where} 페이지 {pg['key']}")
    return Workfile._from_parts(df, freq, w.get("name") or "workfile", indicators=_unplain(w.get("indicators") or {}),
                                smpl=w.get("smpl"), objects=_unplain(body.get("objects") or []), resid=resid,
                                metadata=meta, results=results, pages=pages, log=_unplain(body.get("log") or []))


# ---------------------------------------------------------------------------
# 형식 검사
# ---------------------------------------------------------------------------
def check_document(doc: dict, deep: bool = True) -> List[str]:
    """문서의 모양을 본다 → 문제 목록(빈 목록이면 맞음). deep이면 시리즈 값의 길이·숫자까지."""
    out: List[str] = []
    if not isinstance(doc, dict):
        return ["문서가 JSON 객체가 아닙니다"]
    if doc.get("format") != FORMAT:
        out.append('format이 "equion"이 아닙니다')
    for k, t in (("format_version", int), ("revision", int)):
        if not isinstance(doc.get(k), t) or isinstance(doc.get(k), bool):
            out.append(f"머리의 {k}가 정수가 아닙니다")
    for k in ("title", "note", "created", "modified", "written_by"):
        if k in doc and not isinstance(doc[k], str):
            out.append(f"머리의 {k}가 글이 아닙니다")
    out += _check_body(doc, "", deep)
    return out


def _check_body(b: dict, where: str, deep: bool) -> List[str]:
    from ..data.periods import normalize_freq, parse_period, period_starts
    out: List[str] = []
    w = b.get("workfile")
    if not isinstance(w, dict):
        return out + [f"{where}workfile 구역이 없습니다"]
    n = None
    try:
        f = normalize_freq(w.get("freq"))
        if w.get("start") is not None:
            n = len(period_starts(parse_period(w["start"], f), parse_period(w["end"], f, end=True), f))
        else:
            n = 0
        if w.get("smpl") is not None:
            if not (isinstance(w["smpl"], list) and len(w["smpl"]) == 2):
                out.append(f"{where}workfile.smpl은 [시작, 끝]이어야 합니다")
            else:
                for p in w["smpl"]:
                    if p is not None:
                        parse_period(p, f)
    except Exception as e:  # noqa: BLE001
        out.append(f"{where}workfile의 주기·기간이 틀렸습니다: {str(e)[:120]}")
    for k, kind in (("objects", list), ("log", list), ("series", list), ("residuals", list), ("pages", list)):
        if k in b and not isinstance(b[k], kind):
            out.append(f"{where}{k}는 목록이어야 합니다")
    names = set()
    for i, s in enumerate(b.get("series") or []):
        if not isinstance(s, dict) or not isinstance(s.get("name"), str) or not s["name"]:
            out.append(f"{where}series[{i}]에 이름이 없습니다")
            continue
        low = s["name"].lower()
        if low in names:
            out.append(f"{where}시리즈 {s['name']}이(가) 두 번 나옵니다(이름은 대소문자를 가리지 않습니다)")
        names.add(low)
        if deep and n is not None:
            try:
                decode_values(s.get("values"), n, f"{where}시리즈 {s['name']}")
            except EquionFileError as e:
                out.append(str(e))
        elif not isinstance(s.get("values"), list):
            out.append(f"{where}시리즈 {s['name']}의 values가 목록이 아닙니다")
    onames = set()
    for i, o in enumerate(b.get("objects") or []):
        if not isinstance(o, dict) or o.get("type") not in OBJECT_TYPES:
            out.append(f"{where}objects[{i}]의 type이 {', '.join(OBJECT_TYPES)} 가운데 하나가 아닙니다")
            continue
        nm = o.get("name")
        if not isinstance(nm, str) or not _NAME.match(nm):
            out.append(f"{where}objects[{i}]({o['type']})의 이름이 올바르지 않습니다: {nm!r}")
            continue
        if o["type"] == "group" and (not isinstance(o.get("members"), list) or not o["members"]
                                     or not all(isinstance(x, str) and x.strip() for x in o["members"])):
            out.append(f"{where}그룹 {nm}의 members가 글 목록이 아닙니다")
        if o["type"] == "graph" and "look" in o:
            from .look import clean
            try:
                clean(o["look"])
            except ValueError as e:
                out.append(f"{where}그래프 {nm}: {e}")
        if o["type"] in ("equation", "system", "var", "vecm"):
            out += [f"{where}{o['type']} {nm}: {x}" for x in _check_joint(o)]
        if nm.lower() in onames:
            out.append(f"{where}객체 {nm}이(가) 두 번 나옵니다")
        if nm.lower() in names:
            out.append(f"{where}객체 {nm}이(가) 시리즈 이름과 같습니다(이름은 시리즈·객체가 함께 씁니다)")
        onames.add(nm.lower())
    for i, x in enumerate(b.get("log") or []):
        if not isinstance(x, dict) or not isinstance(x.get("cmd", ""), str):
            out.append(f"{where}log[{i}]이(가) 올바르지 않습니다")
    if deep and n is not None:
        for r in b.get("residuals") or []:
            try:
                decode_values(r.get("values"), n, f"{where}잔차 {r.get('equation')}")
            except EquionFileError as e:
                out.append(str(e))
    for pg in b.get("pages") or []:
        if not isinstance(pg, dict) or not isinstance(pg.get("key"), str):
            out.append(f"{where}pages의 항목에 key가 없습니다")
            continue
        out += _check_body(pg, f"페이지 {pg['key']}: ", deep)
    return out


def _check_joint(o: dict) -> List[str]:
    """함께 적은 결과(D81)의 모양 — 자료의 길이와 기간."""
    og = o.get("origin")
    if og is not None and (not isinstance(og, dict) or not (isinstance(og.get("series"), str) and isinstance(og.get("object"), str) or isinstance(og.get("ecm"), dict))):
        return ["어디서 나온 식인지(origin)의 모양이 틀렸습니다"]
    data, fit, span = o.get("data"), o.get("fit"), o.get("sample")
    if data is None and fit is None:
        return []
    if not isinstance(span, dict) or not isinstance(span.get("start"), str) or not isinstance(span.get("end"), str):
        return ["추정에 쓴 기간(sample)이 없습니다"]
    if data is not None:
        n = {len(x) if isinstance(x, list) else -1 for x in data} if isinstance(data, list) else {-1}
        if -1 in n or len(n) != 1 or len(data) != len(o.get("series") or []):
            return ["추정에 쓴 자료(data)가 시리즈마다 같은 길이의 수 목록이 아닙니다"]
        if any(not isinstance(v, (int, float)) or isinstance(v, bool) for x in data for v in x):
            return ["추정에 쓴 자료(data)에 수가 아닌 값이 있습니다"]
    if fit is not None and (not isinstance(fit, dict) or any(not isinstance(fit.get(k), list) for k in ("coefs", "params", "cov", "sigma", "resid"))):
        return ["추정 결과(fit)의 모양이 틀렸습니다"]
    return []


# ---------------------------------------------------------------------------
# 파일 읽기·쓰기
# ---------------------------------------------------------------------------
def read_document(path: str) -> dict:
    """파일 → 문서(dict). 다른 프로그램이 쥐고 있으면 FileBusy."""
    from ..work.lock import read_bytes
    data = read_bytes(path)
    if data is None:
        raise FileNotFoundError(f"파일이 없습니다: {path}")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise EquionFileError(f"{path}이(가) UTF-8 글이 아닙니다") from None
    return loads(text, path)


def read(path: str, name: str = None):
    """.equion 파일 → 워크파일(재추정 없이 그대로). 어디서 몇 번째 판을 읽었는지 기억한다(write가 다른 쪽의 고침을 알아본다)."""
    doc = read_document(path)
    wf = from_document(doc, path, name=name)
    wf._source = {"path": os.path.abspath(path), "revision": doc.get("revision"), "created": doc.get("created")}
    return wf


def lock_path(path: str) -> str:
    """그 파일의 자물쇠 — 같은 폴더의 숨은 파일 `.<이름>.lock`(Lectern·탐색기 목록에 보이지 않는다)."""
    d, n = os.path.split(os.path.abspath(path))
    return os.path.join(d, f".{n}.lock")


@contextmanager
def locked(path: str, wait: float = None):
    """그 .equion 파일의 자물쇠를 쥔다 — 읽고 고쳐 쓰는 동안 다른 쪽이 끼어들지 못하게."""
    from ..work.lock import file_lock
    with file_lock(lock_path(path), os.path.basename(path), wait=wait):
        yield


def current_revision(path: str) -> Optional[int]:
    """그 파일의 지금 revision(없거나 읽을 수 없으면 None) — 머리만 본다(revision은 제목·메모보다 앞에 있다)."""
    try:
        with open(path, "rb") as f:
            head = f.read(1024).decode("utf-8", errors="replace")
    except OSError:
        return None
    m = re.search(r'"revision"\s*:\s*(\d+)', head)
    if m:
        return int(m.group(1))
    try:                                   # 손으로 고쳐 차례가 바뀐 파일
        v = read_document(path).get("revision")
        return v if isinstance(v, int) else None
    except (OSError, ValueError):
        return None


def check_writable(path: str) -> None:
    """있는 파일이 읽기 전용이면 EquionFileError — '다른 프로그램이 쥐고 있다'로 잘못 알리지 않게 먼저 본다."""
    if os.path.isfile(path) and not os.access(path, os.W_OK):
        raise EquionFileError(f"{os.path.basename(path)}은(는) 읽기 전용 파일입니다 — 파일 속성에서 읽기 전용을 끄거나 복사본을 만들어 고치세요. "
                              "아무것도 바꾸지 않았습니다")


def write(wf, path: str, force: bool = False) -> str:
    """워크파일 → .equion 파일. 자물쇠를 쥐고, 이 워크파일을 그 파일에서 연 뒤 다른 쪽이 고쳤으면 ConflictError(force면 덮어쓴다),
    revision을 하나 올려 임시 파일에 쓰고 바꿔 끼운다. 그 파일에서 열지 않은 워크파일(다른 자료·새 워크파일)로 저장하면 덮어쓰고
    revision은 이어진다 — 그 파일을 열어 둔 다른 쪽이 알아본다. 돌려주는 것: 쓴 경로(절대 경로)."""
    from ..work.lock import write_bytes
    path = os.path.abspath(path)
    if os.path.isdir(path):
        raise EquionFileError(f"{path}은(는) 폴더입니다 — .equion은 파일 하나로 저장합니다. 다른 경로를 주세요")
    check_writable(path)
    with locked(path):
        now = current_revision(path) if os.path.exists(path) else None
        src = getattr(wf, "_source", None) or {}
        same = bool(src.get("path")) and os.path.normcase(src["path"]) == os.path.normcase(path)
        if same and now is not None and src.get("revision") != now and not force:
            raise ConflictError(f"{os.path.basename(path)}을(를) 연 뒤(revision {src.get('revision')}) 다른 쪽이 고쳤습니다"
                                f"(지금 {now}) — 덮어쓰지 않았습니다. 다시 열어 고치거나 force=True로 덮어쓰세요")
        rev = (now or 0) + 1
        created = src.get("created") if same else None
        if created is None and now is not None:
            try:
                created = read_document(path).get("created")
            except (OSError, ValueError):
                created = None
        doc = to_document(wf, revision=rev, created=created)
        write_bytes(path, dumps(doc).encode("utf-8"))
        wf._source = {"path": path, "revision": rev, "created": doc["created"]}
    return path


def check_file(path: str) -> dict:
    """그 .equion 파일을 검사한다 → {ok, path, problems, stale, revision, series, objects}.

    모양이 틀리면 ok=False(problems), 열 수 있으면 낡은 결과(stale — 지문이 맞지 않는 추정·풀이)까지 본다."""
    out = {"ok": False, "path": path, "problems": [], "stale": [], "revision": None, "series": 0, "objects": 0}
    try:
        doc = read_document(path)
    except (OSError, ValueError) as e:
        out["problems"] = [str(e)]
        return out
    out["revision"] = doc.get("revision")
    probs = check_document(doc, deep=True)
    if probs:
        out["problems"] = probs
        return out
    from .output import verbose
    old = verbose()
    verbose(0)
    try:
        wf = from_document(doc, path)
    except Exception as e:  # noqa: BLE001 — 모양은 맞지만 열리지 않는 파일
        out["problems"] = [str(e)]
        return out
    finally:
        verbose(old)
    out.update(ok=True, stale=stale(wf), series=len(wf.data.columns), objects=len(wf._objects))
    return out


def check_text(rep: dict) -> str:
    """check_file 결과 → 사람이 읽을 글."""
    name = os.path.basename(rep["path"])
    if not rep["ok"]:
        return f"{name}: 형식 문제 {len(rep['problems'])}개\n  " + "\n  ".join(rep["problems"][:20])
    lines = [f"{name}: 문제 없음 — revision {rep['revision']} · 시리즈 {rep['series']} · 객체 {rep['objects']}"]
    if rep["stale"]:
        lines.append(f"낡은 결과 {len(rep['stale'])}개(지문이 맞지 않음 — `equion 파일 refresh` 로 한꺼번에 다시 계산):")
        lines += [f"  {x['detail']}" for x in rep["stale"]]
    return "\n".join(lines)
