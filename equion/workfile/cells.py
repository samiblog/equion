#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""값 격자와 지문 (D77) — 시리즈 값을 구간으로 읽고(`read_values`), 칸 여럿을 한 번에 고치고(`edit_cells`), 객체가 그때와 달라졌는지를
글자 하나로 견준다(`digests`).

- 읽기는 반올림하지 않은 수 그대로다. 결측은 None, ±무한은 "Infinity"·"-Infinity"(파일 형식과 같다).
- 고치기는 파일 동작 `edit` 이 부른다 — 칸은 `이름=값@기간` 꼴의 글(명령줄)이나 {name, period, value}(화면)이고, 한 일에는 늘 글 꼴로 줄여
  남긴다(`log --script` 로 다시 돌린다). 하나라도 틀리면 아무것도 고치지 않는다.
- 지문은 둘이다. 열의 `values_digest` 는 값과 기간만, 객체의 `digest` 는 그 객체의 보기에 나올 수 있는 것 전부(값·설명·식·계수·가리키는 시리즈·표본·
  낡음)다. 같으면 다시 볼 필요가 없고, 다르면 다시 보아야 안다. '낡음'(결과가 지금 자료보다 옛것)과는 다른 물음이다.
"""

import hashlib
import json
import re
import shlex
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from ..data.periods import format_period, is_year_only, parse_period, to_period
from . import eqfile

DIGEST = "1"                  # 지문을 만드는 법의 판 — 앞 글자가 다르면 견줄 수 없다('모름')
MAX_EDIT = 1000               # 한 번에 고치는 칸
MAX_READ = 50_000             # 한 번에 돌려주는 칸(행 × 열)
MAX_COLUMNS = 200             # 한 번에 돌려주는 열
AHEAD_YEARS = 10              # 파일 끝 뒤로 한 번에 늘릴 수 있는 해
MISSING_WORDS = {"", "na", "n/a", "nan", "null", ".", "#n/a"}

_NUMBER = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$")
_THOUSANDS = re.compile(r"^[+-]?\d{1,3}(,\d{3})+(\.\d*)?$")
_CELL = re.compile(r"^\s*([^=@\s]+)\s*=\s*([^@]*?)\s*@\s*([^:@\s]+)\s*(?::\s*([^:@\s]+))?\s*$")


# ---------------------------------------------------------------------------
# 지문
# ---------------------------------------------------------------------------
def _hash(*parts) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p if isinstance(p, bytes) else str(p).encode("utf-8"))
        h.update(b"\x1f")
    return f"{DIGEST}-{h.hexdigest()[:16]}"


def values_digest(wf, values) -> str:
    """값과 기간의 지문 — 결측 표기와 -0.0 에 상관없이 같은 값이면 같다."""
    a = np.ascontiguousarray(np.asarray(values, dtype=float))
    a = np.where(np.isnan(a), np.nan, a) + 0.0
    first = wf._label(wf.index[0]) if len(wf.index) else "-"
    return _hash(wf.freq, first, len(a), a.tobytes())


def digests(wf, stale: Optional[List[dict]] = None) -> Dict[str, str]:
    """시리즈·객체·시나리오('모형:시나리오')마다의 지문 {이름: 지문} — 같으면 그 객체의 보기도 같다.

    보기에 나올 수 있는 것을 모두 넣는다: 시리즈는 값·기간·설명·표본, 객체는 저장하는 내용과 그것이 가리키는 시리즈·객체, 낡음 표시. 그래서 '다르다'는
    '달라졌을 수 있다'이고(다시 보면 안다), '같다'는 확실하다."""
    stale = eqfile.stale(wf) if stale is None else stale
    sample = "~".join(wf.smpl()) if len(wf.index) else "-"
    out: Dict[str, str] = {}
    low: Dict[str, str] = {}                                    # 소문자 이름 → 지문
    for c in wf.data.columns:
        meta = json.dumps(eqfile._plain(dict(wf._meta.get(c) or {})), sort_keys=True, ensure_ascii=False)
        d = _hash("series", c, values_digest(wf, wf.data[c].to_numpy(dtype=float)), meta, wf._results.get(str(c).lower()), sample)
        out[str(c)] = low[str(c).lower()] = d
    objs, resid = wf._dump_objects()
    text = {o["name"].lower(): json.dumps(eqfile._plain(o), sort_keys=True, ensure_ascii=False, default=str) for o in objs}
    raw = {o["name"].lower(): o for o in objs}
    marks: Dict[str, List[str]] = {}
    for x in stale:
        marks.setdefault(x["object"].lower(), []).append(f"{x['kind']}:{x.get('scenario') or ''}")

    def refs(o: dict) -> set:
        """그 객체가 가리키는 이름(소문자) — 글(메모)·표는 이름이 나와도 가리키는 것이 아니다."""
        kind = o["type"]
        if kind in ("text", "table"):
            return set()
        if kind == "graph":
            try:
                return {c.lower() for c in wf._objects[o["name"].lower()]._columns()}
            except KeyError:
                return set()
        if kind == "equation":
            sv = o.get("saved") or {}
            return eqfile._tokens(o.get("spec"), sv.get("equation_str"), list(sv.get("instruments") or []), sv.get("weights"),
                                  (o.get("origin") or {}).get("object"))     # 나온 곳이 낡으면 그 식의 보기도 달라진다
        got = eqfile._tokens(text[o["name"].lower()])
        if kind == "model":                                      # 풀이가 쓴 결과 시리즈도 이 모형의 것이다
            own = f"모델 {o['name']}·"
            got |= {k for k, who in wf._results.items() if str(who).startswith(own)}
        return got

    def one(name: str, seen: Tuple[str, ...]) -> str:
        if name in low:
            return low[name]
        o = raw[name]
        parts = [o["type"], text[name], sample, ",".join(sorted(marks.get(name, [])))]
        r = resid.get(o["name"])
        if r is not None:
            parts.append(np.ascontiguousarray(r.to_numpy(dtype=float)).tobytes())
        for k in sorted(refs(o)):
            if k == name or k in seen:
                continue
            if k in low or k in raw:
                parts.append(f"{k}={one(k, seen + (name,))}")
        d = _hash(*parts)
        if not seen:                                             # 안쪽에서 부른 것은 돌고 도는 참조를 끊은 값이라 기억하지 않는다
            low[name] = d
        return d

    for o in objs:
        out[o["name"]] = one(o["name"].lower(), ())
        if o["type"] == "model":
            for sc in o.get("scenarios") or []:
                out[f"{o['name']}:{sc['name']}"] = _hash("scenario", sc["name"], out[o["name"]])
    return out


# ---------------------------------------------------------------------------
# 읽기
# ---------------------------------------------------------------------------
def locked_reason(wf, col: str) -> Optional[str]:
    """그 시리즈를 손으로 고칠 수 없는 까닭(고칠 수 있으면 None) — 풀이가 쓴 결과."""
    who = wf._results.get(str(col).lower())
    if not who:
        return None
    return f"풀이 결과입니다({who}) — 다시 풀면 바뀝니다. 손으로 고친 경로가 필요하면 새 시리즈로 옮겨 고치세요(예: genr \"{col}_NEW = {col}\")"


def made_by(wf) -> Dict[str, str]:
    """식으로 만든 적이 있는 시리즈 {소문자 이름: '이름 = 식'} — 한 일에서 가장 나중의 genr."""
    out = {}
    for x in wf._log:
        cmd = str(x.get("cmd") or "")
        if not cmd.startswith("genr "):
            continue
        try:
            expr = " ".join(shlex.split(cmd)[1:])
        except ValueError:
            continue
        name = expr.split("=", 1)[0].strip()
        if name and "=" in expr:
            out[name.lower()] = expr
    return out


def _json_values(a) -> list:
    return eqfile.encode_values(a)


def ahead_labels(wf) -> List[str]:
    """파일 끝 다음의 기간들(한 번에 늘릴 수 있는 만큼) — 격자의 아래에 빈 줄로 보일 이름."""
    if not len(wf.index):
        return []
    last = to_period(wf.index[-1], wf.freq)
    n = AHEAD_YEARS * {"Q": 4, "M": 12, "A": 1}[wf.freq]
    return [format_period(last + i, wf.freq) for i in range(1, n + 1)]


def _unknown(wf, word: str, err: Exception) -> dict:
    """없는 이름 하나 — 이 이름으로 새 시리즈를 만들 수 있나(new)와 안 되는 까닭(why). 격자가 값을 치기 전에 가린다."""
    if re.search(r"[()+\-*/^@,\s]", word):
        return {"name": word, "new": False, "why": f"계산할 수 없는 식입니다 — {err.args[0] if err.args else err}"}
    try:
        wf._check_series_name(word)
    except ValueError as e:
        why = str(e)
        if why.startswith("시리즈 이름이 올바르지"):
            why = "시리즈 이름은 영문자나 밑줄로 시작하고 영문자 · 숫자 · 밑줄만 씁니다(예: D1 · TAX)"
        return {"name": word, "new": False, "why": why}
    return {"name": word, "new": True}


def read_values(wf, names: Sequence[str] = None, start: int = 0, count: int = None) -> dict:
    """시리즈 값을 구간으로 — 행은 기간, 열은 시리즈. 그룹은 구성원으로 펴고, 식(dlog(Y))은 계산해 고칠 수 없는 열로 준다.

    매개변수
        names: 시리즈·그룹 이름과 식(비면 파일의 시리즈 모두 — 풀이 결과는 빼고)
        start: 처음 줄(0부터, 음수면 끝에서 — -40 은 끝 40기)
        count: 줄 수(없으면 끝까지). 칸이 MAX_READ 를 넘으면 줄여 준다 — 돌려준 count 를 본다
    """
    from .actions import ActionError, _expand_groups
    T = len(wf.index)
    try:
        start = int(start or 0)
        count = None if count is None else int(count)
    except (TypeError, ValueError):
        raise ActionError("start·count 는 정수입니다(줄 번호와 줄 수)") from None
    if count is not None and count < 0:
        raise ActionError("count 는 0 이상입니다")
    asked = [str(n).strip() for n in names or [] if str(n).strip()]
    if asked:
        words = _expand_groups(wf, asked)
    else:
        words = [str(c) for c in wf.data.columns if str(c).lower() not in wf._results]
    cols, missing, unknown, seen = [], [], [], set()
    for w in words:
        c = wf._col(w)
        key = (c or w).lower()
        if key in seen:
            continue
        seen.add(key)
        if c is not None:
            cols.append((str(c), "result" if str(c).lower() in wf._results else "series", wf.data[c]))
            continue
        try:
            cols.append((str(w), "expr", wf._eval_series(w)))
        except Exception as e:  # noqa: BLE001 — 없는 이름·틀린 식
            missing.append(str(w))
            unknown.append(_unknown(wf, str(w), e))
    total_cols = len(cols)
    cols = cols[:MAX_COLUMNS]
    a = max(0, T + start) if start < 0 else min(start, T)
    b = T if count is None else min(T, a + count)
    b = min(b, a + max(1, MAX_READ // max(1, len(cols))))
    made = made_by(wf)
    s0, e0 = wf._bounds() if T else (0, -1)
    columns = []
    for name, kind, s in cols:
        v = s.to_numpy(dtype=float)
        meta = wf._meta.get(name) or {}
        why = (locked_reason(wf, name) if kind == "result" else
               "식으로 계산해 보이는 값입니다 — 고치려면 식에 든 시리즈를 고치세요" if kind == "expr" else None)
        col = {"name": name, "kind": kind, "editable": why is None, "unit": meta.get("unit"), "desc": meta.get("desc"),
               "values_digest": values_digest(wf, v), "values": _json_values(v[a:b])}
        if why:
            col["why"] = why
        elif name.lower() in made:
            col["made"] = made[name.lower()]
            col["note"] = f"식으로 만든 적이 있는 시리즈입니다({made[name.lower()]}) — 그 식을 다시 하면 여기서 고친 값은 덮입니다"
        columns.append(col)
    return {"revision": (wf._source or {}).get("revision"), "freq": wf.freq, "total": T, "start": a, "count": b - a,
            "sample": [s0, e0] if T else None, "periods": [wf._label(t) for t in wf.index[a:b]], "columns": columns,
            "columns_total": total_cols, "missing": missing, "unknown": unknown, "ahead": ahead_labels(wf) if b == T else [],
            "limits": {"edit": MAX_EDIT, "columns": MAX_COLUMNS}}


# ---------------------------------------------------------------------------
# 고치기
# ---------------------------------------------------------------------------
def parse_value(raw: Any) -> float:
    """칸에 친 값 → 수. 빈 글·NA 는 결측, 천 단위 쉼표는 뗀다. 수가 아니면 ValueError(까닭)."""
    if raw is None:
        return float("nan")
    if isinstance(raw, bool):
        raise ValueError("수가 아닙니다")
    if isinstance(raw, (int, float, np.integer, np.floating)):
        try:
            x = float(raw)
        except OverflowError:
            raise ValueError("너무 큰 수입니다") from None
        if np.isinf(x):
            raise ValueError("무한은 넣지 않습니다")
        return x
    s = str(raw).strip().replace("\u2212", "-")
    if s.lower() in MISSING_WORDS:
        return float("nan")
    if _THOUSANDS.match(s):
        s = s.replace(",", "")
    if not _NUMBER.match(s):
        raise ValueError("수가 아닙니다")
    x = float(s)
    if not np.isfinite(x):
        raise ValueError("너무 큰 수입니다")
    return x


def value_text(x: float) -> str:
    """수 → 명령에 적을 가장 짧은 글(되읽으면 같은 값). 결측은 NA."""
    if np.isnan(x):
        return "NA"
    if x == int(x) and abs(x) < 1e15:
        return str(int(x))
    return repr(float(x))


def _expand(wf, items) -> List[Tuple[str, int, float, str]]:
    """칸 목록(글이나 dict) → [(시리즈 이름, 줄 번호, 값, 기간)]. 틀린 칸은 모아 한 번에 알린다."""
    from .actions import ActionError
    if isinstance(items, (str, dict)):
        items = [items]
    if not items:
        raise ActionError("고칠 칸을 적으세요 — 이름=값@기간(예: CN=812.3@2019Q4)")
    base = to_period(wf.index[0], wf.freq)
    out: List[Tuple[str, int, float, str]] = []
    bad: List[dict] = []

    def fail(i, name, period, why):
        bad.append({"index": i, "name": name, "period": period, "why": why})

    def pos(token, end=False) -> int:
        return (parse_period(token, wf.freq, end=end) - base).n

    def put(name, k, x):
        if len(out) >= MAX_EDIT:
            raise ActionError(f"한 번에 {MAX_EDIT}칸까지 고칩니다 — 나눠 고치거나, 자료 파일이면 import 로 가져오세요")
        out.append((name, k, x, format_period(base + k, wf.freq)))

    for i, it in enumerate(items):
        if isinstance(it, dict):
            name, period = str(it.get("name") or "").strip(), str(it.get("period") if it.get("period") is not None else "").strip()
            extra = set(it) - {"name", "period", "value"}
            if not name or not period or extra or "value" not in it:
                fail(i, name, period, "칸은 {name, period, value} 입니다" + (f"(모르는 것: {', '.join(sorted(extra))})" if extra else ""))
                continue
            try:
                if wf.freq != "A" and is_year_only(period):
                    raise ValueError(f"기간을 {'분기' if wf.freq == 'Q' else '달'}까지 적으세요")
                k = pos(period)
                x = parse_value(it["value"])
            except ValueError as e:
                fail(i, name, period, str(e))
                continue
            put(name, k, x)
            continue
        m = _CELL.match(str(it))
        if not m:
            fail(i, str(it), "", "이름=값@기간 꼴이 아닙니다(예: CN=812.3@2019Q4 · 'CN=810 812 815@2019Q2' · G=0@2020Q1:2020Q4)")
            continue
        name, vals, a, b = m[1], m[2].split() or [""], m[3], m[4]
        try:
            k0 = pos(a)
            xs = [parse_value(v) for v in vals]
            if b is not None or (len(xs) == 1 and wf.freq != "A" and is_year_only(a)):
                n = pos(b if b is not None else a, end=True) - k0 + 1
                if n < 1:
                    raise ValueError("끝이 처음보다 앞입니다")
                if len(xs) == 1:
                    if n > MAX_EDIT:
                        raise ValueError(f"한 번에 {MAX_EDIT}칸까지 고칩니다")
                    xs = xs * n
                elif len(xs) != n:
                    raise ValueError(f"값은 {len(xs)}개인데 기간은 {n}기입니다")
        except ValueError as e:
            fail(i, name, a + (f":{b}" if b else ""), str(e))
            continue
        for j, x in enumerate(xs):
            put(name, k0 + j, x)
    if bad:
        raise ActionError(bad_text(bad), cells=bad)
    return out


def bad_text(bad: List[dict]) -> str:
    head = "; ".join(" ".join(x for x in (b["name"], b["period"]) if x) + f": {b['why']}" for b in bad[:5])
    return f"고치지 못한 칸 {len(bad)}개 — {head}" + (f" … 외 {len(bad) - 5}개" if len(bad) > 5 else "") + ". 아무것도 바꾸지 않았습니다"


def cells_text(cells: Sequence[Tuple[str, int, float, str]]) -> List[str]:
    """칸들 → 줄인 글 — 잇닿은 기간은 하나로('CN=810 812 815@2019Q2'), 같은 값이 이어지면 구간으로(G=0@2020Q1:2020Q4)."""
    by: Dict[str, List[Tuple[int, float, str]]] = {}
    for name, k, x, lab in cells:
        by.setdefault(name, []).append((k, x, lab))
    out = []
    for name, rows in by.items():
        rows.sort()
        run: List[Tuple[int, float, str]] = []

        def flush():
            if not run:
                return
            texts = [value_text(x) for _, x, _ in run]
            if len(run) > 1 and len(set(texts)) == 1:
                out.append(f"{name}={texts[0]}@{run[0][2]}:{run[-1][2]}")
            else:
                out.append(f"{name}={' '.join(texts)}@{run[0][2]}")

        for r in rows:
            if run and r[0] != run[-1][0] + 1:
                flush()
                run = []
            run.append(r)
        flush()
    return out


def edit_cells(wf, items, new: bool = False, extend: bool = False) -> dict:
    """칸 여럿을 한 번에 고친다 — 다 맞을 때만. 표본과 상관없이 적은 기간에 쓴다.

    매개변수
        items: '이름=값[ 값…]@처음[:끝]' 글이나 {name, period, value} 의 목록
        new: 없는 시리즈는 빈 시리즈로 만들어 쓴다
        extend: 파일 끝 뒤의 기간이면 파일의 기간을 거기까지 늘린다(다른 시리즈의 새 기간은 결측)

    돌려주는 것
        {changes: [{name, period, old, new}], given, series, created, extended, text(한 일에 남길 글), first, last}
    """
    from .actions import ActionError
    if not len(wf.index):
        raise ActionError("이 파일에는 기간이 없습니다")
    cells = _expand(wf, items)
    T = len(wf.index)
    limit = T - 1 + AHEAD_YEARS * {"Q": 4, "M": 12, "A": 1}[wf.freq]
    first, last = wf._label(wf.index[0]), wf._label(wf.index[-1])
    bad, seen, canon, created = [], set(), [], []
    for i, (name, k, x, lab) in enumerate(cells):
        col = wf._col(name)
        why = None
        if col is None:
            if wf._objects.get(name.lower()) is not None:
                why = f"시리즈가 아니라 객체({wf._objects[name.lower()].kind})입니다"
            elif not new:
                why = "없는 시리즈입니다 — 새로 만들려면 --new"
            else:
                try:
                    wf._check_series_name(name)
                except ValueError as e:
                    why = str(e)
                hit = next((c for c in created if c.lower() == name.lower()), None)
                if why is None and hit is None:
                    created.append(name)
                name = hit or name
        else:
            why = locked_reason(wf, col)
            name = str(col)
        if why is None and k < 0:
            why = f"파일의 처음({first})보다 앞입니다"
        elif why is None and k >= T and not extend:
            why = f"파일의 끝({last}) 뒤입니다 — 기간을 늘리려면 --extend"
        elif why is None and k > limit:
            why = f"파일의 끝({last})에서 {AHEAD_YEARS}년 넘게 뒤입니다"
        elif why is None and (name.lower(), k) in seen:
            why = "같은 칸이 두 번 있습니다"
        if why:
            bad.append({"index": i, "name": name, "period": lab, "why": why})
            continue
        seen.add((name.lower(), k))
        canon.append((name, k, x, lab))
    if bad:
        raise ActionError(bad_text(bad), cells=bad)
    top = max(k for _, k, _, _ in canon)
    extended = None
    if top >= T:
        label = next(lab for _, k, _, lab in canon if k == top)
        wf.extend(label)
        extended = [format_period(to_period(wf.index[T], wf.freq), wf.freq), label]
    changes, arrays = [], {}
    for name, k, x, lab in canon:
        if name not in arrays:
            arrays[name] = (np.full(len(wf.index), np.nan) if name in created else wf.data[name].to_numpy(dtype=float).copy())
        old = arrays[name][k]
        if not (old == x or (np.isnan(old) and np.isnan(x))):
            arrays[name][k] = x
            changes.append({"name": name, "period": lab, "old": None if np.isnan(old) else float(old), "new": None if np.isnan(x) else x})
    touched = {c["name"] for c in changes} | set(created)
    if touched:
        wf._data.set_user_columns({n: arrays[n] for n in arrays if n in touched})
    ks = sorted(k for _, k, _, _ in canon)
    return {"changes": changes, "given": len(canon), "series": [n for n in arrays if n in touched], "created": created, "extended": extended,
            "text": cells_text(canon), "first": wf._label(wf.index[ks[0]]), "last": wf._label(wf.index[ks[-1]])}


__all__ = ["read_values", "edit_cells", "digests", "values_digest", "parse_value", "MAX_EDIT", "MAX_READ", "MAX_COLUMNS", "AHEAD_YEARS"]
