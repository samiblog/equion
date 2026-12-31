#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""워크파일 — 시계열 데이터·표본·이름 붙은 객체를 담는 작업 단위 (라이브러리 1단계, D2).

    import equion as eqn
    wf = eqn.wfopen("data.xlsx")                         # 주기는 자동 추론(예제 자료: eqn.datasets.load("toy_q"))
    wf.smpl("1975Q1", "2019Q4")                          # 추정·풀이·genr의 기본 구간
    wf.genr("YD = Y - G")                                # 방정식 DSL 식 그대로
    wf["GAP"] = some_pandas_series                       # 아무 Python 계산이나
    eq = wf.equation("eq_cn").ls("CN c YD CN(-1)")
    m = wf.model("toy").merge(eq).append("…")
    m.solve()                                            # → CN_0 … 시리즈
    wf.save("toy")                                       # → toy.eqw/

작업 흐름은 EViews 사용자에게 익숙하게 만든 독립 구현이다(DECISIONS D13).
"""

import io
import json
import math
import os
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
import pandas as pd

from ..data.dataset import Data
from ..data.store import read_frame, write_frame
from ..estimation.equation import Equation, expand_indicators
from ..formula import ir
from ..formula.ast_formula import canonicalize_columns
from ..formula.parser import (DSLError, UnknownVariableError, convert_at_functions, normalize, reserved_name_error,
                              split_equation)
from ..version import ENGINE_VERSION
from ..data.periods import FREQ_LABEL as _FREQ_LABEL
from ..data.periods import (PERIODS_PER_YEAR, format_period, infer_freq_code, normalize_freq, parse_period,
                            period_starts, to_period)
from ..worktable.worktable import WorkTable
from ..worktable._serial import _jsonable, _read_json, _write_json
from .objects import EquationObject, GraphObject, GroupObject, ModelObject, ScenarioObject, TableObject, TextObject
from .sysobj import SystemObject
from .varobj import VARObject, VECMObject
from .output import TableOutput, say, spool
from .runtime import apply_default_smpl, quiet, record_input, record_output

FORMAT = "equion-workfile"
LEGACY_FORMATS = ("macromodel-workfile",)  # 0.5.0 이전(패키지 이름 변경 전) 워크파일
FORMAT_VERSION = 2  # 2: 자료를 .npz로(1: parquet — 계속 읽음)
EXT = ".eqw"
LEGACY_EXTS = (".mmw",)  # 0.5.0 이전 확장자 — 읽기만
_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class Workfile:
    """시계열(시리즈)·표본·객체(방정식·모델·그래프·표)를 담는 작업 단위."""

    def __init__(self, wt: WorkTable, name: str = None):
        self._wt = wt
        self.name = name or wt.name
        self._objects: Dict[str, Any] = {}
        self._smpl: Optional[Tuple[Optional[pd.Period], Optional[pd.Period]]] = None
        self._meta: Dict[str, Dict[str, Any]] = {}      # 시리즈 → 메타데이터(desc·unit·source·notes·agg …)
        self._pages: Dict[str, "Workfile"] = {}          # 다른 주기 페이지(이름 → 워크파일)
        self._results: Dict[str, str] = {}               # 풀이가 쓴 결과 시리즈(소문자 이름 → 누가: '모델·시나리오(_1)')
        self.title: Optional[str] = None                  # 제목·메모(.equion 머리 — 없으면 이름)
        self.note: str = ""
        self._log: List[dict] = []                       # 한 일(.equion의 log — 파일 명령이 더한다)
        self._source: Optional[dict] = None              # 연 .equion 파일 {path, revision, created} — 저장할 때 다른 쪽의 고침을 본다

    # ------------------------------------------------------------------
    # 기본 정보
    # ------------------------------------------------------------------
    @property
    def freq(self) -> str:
        """주기 코드: 'Q'(분기) · 'M'(월) · 'A'(연)."""
        return self._wt.freq

    @property
    def _data(self) -> Data:
        return self._wt.data

    @property
    def data(self) -> pd.DataFrame:
        """전체 시리즈 DataFrame(읽기 용도 — 바꿀 때는 wf['X'] = … 또는 genr)."""
        return self._wt.data.data

    @property
    def index(self) -> pd.DatetimeIndex:
        """기간 첫날의 날짜 인덱스(pandas DatetimeIndex, freq 없음)."""
        return self.data.index

    def _label(self, ts) -> str:
        return format_period(ts, self.freq)

    def __repr__(self):
        idx = self.index
        span = f"{self._label(idx[0])}~{self._label(idx[-1])}" if len(idx) else "-"
        s = self.smpl()
        return (f"<워크파일 {self.name}: {_FREQ_LABEL[self.freq]} {span} · 시리즈 {len(self.data.columns)} · "
                f"객체 {len(self._objects)} · smpl {s[0]}~{s[1]}>")

    def _repr_html_(self):
        return self.objects().html()

    # ------------------------------------------------------------------
    # 표본(smpl)
    # ------------------------------------------------------------------
    def smpl(self, start=None, end=None):
        """표본 설정·조회 — 추정(ls 등)·풀이(solve)·genr·그래프의 기본 구간.

        `wf.smpl("2000Q1", "2019Q4")` · `wf.smpl("2000Q1 2019Q4")` · `wf.smpl("@all")` · `wf.smpl("@first", "2010Q4")` ·
        `wf.smpl("1990Q1", "@last")`. 인자 없이 부르면 (시작, 끝) 라벨을, 설정하면 워크파일을 돌려준다.

        오류
            ValueError: 시점 표기가 주기와 맞지 않음(연간에 '2000Q1' 등) · 시작이 끝보다 뒤

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> wf.smpl("2000Q1", "2019Q4")                  # 설정하면 워크파일을 돌려준다(이어 부르기)
            <워크파일 toy_q: ... smpl 2000Q1~2019Q4>
            >>> wf.smpl()
            ('2000Q1', '2019Q4')
            >>> wf.smpl("@all").smpl()
            ('1970Q1', '2019Q4')
        """
        if start is None and end is None:
            s, e = self._bounds()
            return (self._label(self.index[s]), self._label(self.index[e]))
        if isinstance(start, str) and end is None:
            tok = start.strip()
            if tok.lower() in ("@all", "all"):
                self._smpl = None
                say(f"[{self.name}] smpl 전체")
                return self
            parts = tok.split()
            if len(parts) == 2:
                start, end = parts
        p0 = None if start is None or str(start).lower() == "@first" else parse_period(start, self.freq)
        p1 = None if end is None or str(end).lower() == "@last" else parse_period(end, self.freq, end=True)
        if p0 is not None and p1 is not None and p0 > p1:
            raise ValueError(f"표본 시작이 끝보다 뒤입니다: {start} > {end}")
        self._smpl = (p0, p1)
        s, e = self._bounds()
        say(f"[{self.name}] smpl {self._label(self.index[s])} ~ {self._label(self.index[e])}")
        return self

    def _index_of(self, p, end: bool = False) -> int:
        if isinstance(p, (int, np.integer)):
            return int(p)
        return self._wt.index_of(p, end=end)

    def _bounds(self, start=None, end=None) -> Tuple[int, int]:
        """(start, end) 인자 → 정수 위치. 없으면 표본, 그것도 없으면 데이터 전체."""
        T = len(self.data)
        if T == 0:
            raise ValueError("워크파일에 기간이 없습니다.")
        if start is not None:
            s = self._index_of(start)
        elif self._smpl and self._smpl[0] is not None:
            s = self._wt._period_to_index(self._smpl[0], side="start")
        else:
            s = 0
        if end is not None:
            e = self._index_of(end, end=True)
        elif self._smpl and self._smpl[1] is not None:
            e = self._wt._period_to_index(self._smpl[1], side="end")
        else:
            e = T - 1
        if s > e:
            if 0 <= s < T and 0 <= e < T:
                raise ValueError(f"구간이 비었습니다: 시작 {self._label(self.index[s])}이(가) 끝 {self._label(self.index[e])}보다 "
                                 "뒤입니다")
            raise ValueError(f"구간이 비었습니다: 시작 위치 {s} > 끝 위치 {e}")
        return s, e

    def _smpl_tokens(self) -> Tuple[Optional[str], Optional[str]]:
        """방정식 @smpl에 넘길 시점 문자열(설정 안 된 쪽은 None)."""
        if not self._smpl:
            return None, None
        return tuple(str(p) if p is not None else None for p in self._smpl)

    def _smpl_mask(self) -> np.ndarray:
        s, e = self._bounds()
        mask = np.zeros(len(self.data), dtype=bool)
        mask[s:e + 1] = True
        return mask

    # ------------------------------------------------------------------
    # 시리즈
    # ------------------------------------------------------------------
    def _col(self, name: str) -> Optional[str]:
        if name in self.data.columns:
            return name
        low = str(name).lower()
        for c in self.data.columns:
            if str(c).lower() == low:
                return c
        return None

    def __contains__(self, name) -> bool:
        return self._col(name) is not None

    def __getitem__(self, name) -> pd.Series:
        if isinstance(name, (list, tuple)):
            return self.to_pandas(list(name))
        col = self._col(name)
        if col is None:
            raise KeyError(f"시리즈 '{name}'이(가) 없습니다.")
        return self.data[col].copy()

    def __setitem__(self, name: str, value):
        """시리즈 전체를 쓴다(Python 대입 — 표본과 무관). 표본 안만 바꾸려면 genr."""
        self._check_series_name(name)
        col = self._col(name) or name
        self._data.set_user_columns({col: self._as_array(value)})

    def __delitem__(self, name: str):
        self.delete(name)

    def _as_array(self, value) -> np.ndarray:
        T = len(self.data)
        if isinstance(value, pd.Series):
            if isinstance(value.index, pd.DatetimeIndex):
                return value.reindex(self.index).to_numpy(dtype=float)
            if len(value) == T:
                return value.to_numpy(dtype=float)
            raise ValueError(f"Series 길이 {len(value)} ≠ 워크파일 기간 {T} (날짜 인덱스를 쓰면 맞춰집니다)")
        if isinstance(value, pd.DataFrame):
            raise TypeError("DataFrame은 열마다 wf['이름'] = df['열'] 로 넣으세요.")
        arr = np.asarray(value, dtype=float)
        if arr.ndim == 0:
            return np.full(T, float(arr))
        if len(arr) != T:
            raise ValueError(f"배열 길이 {len(arr)} ≠ 워크파일 기간 {T}")
        return arr

    def _check_series_name(self, name: str):
        if not isinstance(name, str) or not _NAME_RE.match(name):
            raise ValueError(f"시리즈 이름이 올바르지 않습니다: {name!r}")
        why = reserved_name_error(name)
        if why:
            raise ValueError(why)
        if name.lower() in self._objects:
            raise ValueError(f"'{name}'은(는) 이미 {self._objects[name.lower()].kind} 객체 이름입니다.")

    def series(self, pattern: str = "*") -> List[str]:
        """시리즈 이름 목록 — 와일드카드(`*` `?` `[…]`, 대소문자 무시)로 고를 수 있다.

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> wf.series("C*")
            ['CN', 'CNNSA']
            >>> len(wf.series())
            10
        """
        import fnmatch
        return [c for c in self.data.columns if fnmatch.fnmatchcase(str(c).upper(), pattern.upper())]

    def delete(self, *names: str):
        """시리즈 또는 객체를 지운다(이름 여러 개).

        오류
            KeyError: 그런 시리즈나 객체가 없음

        시스템·VAR·VECM 을 지우면 그것에서 나온 식도 함께 지운다. 다만 모형이 쓰는 식은 지금 계수를 정해 둔 식으로 남긴다.

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> wf["TMP"] = 1.0
            >>> _ = wf.delete("TMP")
            >>> "TMP" in wf
            False
        """
        from . import joint
        gone = set()
        for nm in names:
            low = nm.lower()
            if low in gone:                                # 앞에서 함께 지운 식
                continue
            if low in self._objects:
                o = self._objects.pop(low)
                if o.kind in joint.JOINT:
                    gone |= {n.lower() for n in joint.release(self, o)[0]}
                continue
            col = self._col(nm)
            if col is None:
                raise KeyError(f"'{nm}'이(가) 없습니다.")
            self._wt.data.data = self.data.drop(columns=[col])
            self._data.indicators.pop(col, None)
            self._meta.pop(col, None)
            self._results.pop(col.lower(), None)
        return self

    # ------------------------------------------------------------------
    # 메타데이터 · 페이지 · 주기 변환 · 계절조정 (D26)
    # ------------------------------------------------------------------
    META_FIELDS = ("desc", "unit", "source", "notes", "agg")

    def meta(self, name: str, **fields) -> dict:
        """시리즈 메타데이터 읽기·쓰기 — 설명·단위·출처·집계 방식 등. 워크파일과 함께 저장된다.

        `agg`(mean·sum·first·last·max·min)는 낮은 주기로 바꿀 때(convert) 기본 집계다. 값을 None으로 주면 그 항목을 지운다.

        매개변수
            name: 시리즈 이름
            **fields: desc · unit · source · agg · notes 등

        돌려주는 것
            그 시리즈의 메타데이터 dict

        오류
            KeyError: 없는 시리즈 · ValueError: agg 값이 틀림

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> wf.meta("Y")["agg"]
            'sum'
            >>> wf.meta("R", notes="정책금리 — 분기 평균")["notes"]
            '정책금리 — 분기 평균'
        """
        col = self._col(name)
        if col is None:
            raise KeyError(f"시리즈 '{name}'이(가) 없습니다.")
        m = self._meta.setdefault(col, {})
        for k, v in fields.items():
            if k == "agg" and v is not None:
                from ..data.transform import AGG_METHODS
                if v not in AGG_METHODS:
                    raise ValueError(f"agg는 {AGG_METHODS} 중 하나")
            if v is None:
                m.pop(k, None)
            else:
                m[k] = v
        if not m:
            self._meta.pop(col, None)
        return dict(m)

    def metadata(self, pattern: str = "*") -> TableOutput:
        """시리즈 목록과 메타데이터·관측 구간 표(.data는 DataFrame). pattern으로 고를 수 있다.

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> t = wf.metadata("R*")
            >>> list(t.data.index)
            ['R', 'RL']
            >>> t.data.loc["RL", "처음"]
            '1980Q1'
        """
        rows = []
        for c in self.series(pattern):
            v = self.data[c]
            ok = v.notna()
            first = self._label(v.index[ok.argmax()]) if ok.any() else ""
            last = self._label(v.index[len(ok) - 1 - ok[::-1].argmax()]) if ok.any() else ""
            m = self._meta.get(c, {})
            rows.append({"시리즈": c, "설명": m.get("desc", ""), "단위": m.get("unit", ""), "출처": m.get("source", ""),
                         "집계": m.get("agg", ""), "처음": first, "끝": last, "관측치": int(ok.sum()),
                         "메모": m.get("notes", "")})
        df = pd.DataFrame(rows).set_index("시리즈") if rows else pd.DataFrame()
        return TableOutput(df, title=f"워크파일 {self.name} 시리즈", name=f"{self.name}_series")

    def page(self, name: str, freq: str = None, start=None, end=None) -> "Workfile":
        """다른 주기의 페이지(없으면 만든다 — freq 필요). 기간은 이 워크파일 전체를 덮는 범위(또는 start·end).
        페이지는 워크파일과 함께 저장되고, `wf.convert(…, to=페이지)`로 시리즈를 옮긴다."""
        key = name.lower()
        if key in self._pages:
            pg = self._pages[key]
            if freq and normalize_freq(freq) != pg.freq:
                raise ValueError(f"페이지 '{name}'의 주기는 {pg.freq}입니다")
            return pg
        if not freq:
            raise KeyError(f"페이지 '{name}'이(가) 없습니다 — 만들려면 freq를 주세요: wf.page('{name}', 'A')")
        f = normalize_freq(freq)
        p0 = to_period(self.index[0], f) if start is None else parse_period(start, f)
        p1 = to_period(to_period(self.index[-1], self.freq).end_time, f) if end is None else parse_period(end, f, end=True)
        pg = quiet(wfcreate, name, f, p0, p1)
        pg._parent = self
        self._pages[key] = pg
        say(f"[{self.name}] 페이지 {name} — {_FREQ_LABEL[f]} {pg._label(pg.index[0])}~{pg._label(pg.index[-1])}")
        return pg

    @property
    def pages(self) -> Dict[str, "Workfile"]:
        """이 워크파일에 딸린 다른 주기의 페이지 {이름: Workfile}."""
        return dict(self._pages)

    def _block(self, name: str, v: pd.Series = None) -> pd.Series:
        """시리즈(또는 그 일부 v)의 처음~끝 관측 구간(안쪽 결측은 오류)."""
        v = self[name] if v is None else v
        ok = v.notna().to_numpy()
        if not ok.any():
            raise ValueError(f"'{name}'에 관측치가 없습니다")
        a, b = int(np.argmax(ok)), len(ok) - 1 - int(np.argmax(ok[::-1]))
        blk = v.iloc[a:b + 1]
        if blk.isna().any():
            raise ValueError(f"'{name}' 안쪽에 결측({self._label(blk.index[blk.isna()][0])})이 있습니다 — 먼저 채우세요")
        return blk

    def convert(self, series, to, method: str = None, name: str = None, indicator=None, conversion: str = None,
                complete: bool = True, start=None, end=None):
        """주기 변환 — 이 워크파일의 시리즈를 다른 주기로 바꿔 돌려주거나 페이지에 쓴다.

        높은 → 낮은 주기(예: 분기 → 연): method는 mean·sum·first·last·max·min(기본은 메타데이터 agg, 없으면 mean).
        complete=True면 하위 기간이 하나라도 비면 그 기간은 결측(부분 연도 방지).
        낮은 → 높은 주기(예: 분기 → 월): constant(반복, 기본)·split(합을 나눔)·linear·denton·chow-lin.
        denton·chow-lin은 낮은 주기 값(conversion: sum·average·first·last — 기본은 agg가 sum이면 sum, 아니면 average)을
        정확히 지키면서 indicator(대상 페이지의 높은 주기 시리즈 이름 또는 Series)를 따라 나눈다(chow-lin은 지표가 필수).
        지표가 낮은 주기 끝보다 길면 그 뒤를 외삽한다.

        매개변수
            series: 시리즈 이름(또는 목록 — 그러면 {이름: 결과})
            to: 주기 'A'·'Q'·'M'(돌려주기만) 또는 페이지·페이지 이름(그 페이지에 쓴다)
            name: 페이지에 쓸 이름(기본: 같은 이름)
            start, end: 바꿀 원래 구간(지표가 더 짧을 때 맞춘다)

        돌려주는 것
            변환한 pandas Series(.attrs['convert']에 방법·변환 정보)

        오류
            ValueError: 방법·변환 이름이 틀림, 지표가 구간을 다 덮지 않음, 안쪽 결측

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> ya = wf.convert("Y", "A")                         # Y의 agg는 sum → 연간 합
            >>> round(float(ya.iloc[0]), 1) == round(float(wf["Y"].iloc[:4].sum()), 1)
            True
            >>> round(float(wf.convert("R", "A", method="last").iloc[0]), 3) == round(wf.elem("R", "1970Q4"), 3)
            True

        관련: page · datasets.load("toy_m")(월간 지표)
        """
        from ..data import transform as tr
        names = series.split() if isinstance(series, str) and " " in series.strip() else (
            [series] if isinstance(series, str) else list(series))
        if isinstance(to, Workfile):
            page = to
        elif isinstance(to, str) and to.lower() in self._pages:
            page = self._pages[to.lower()]
        else:
            page = None
        f_to = page.freq if page is not None else normalize_freq(to)
        if len(names) > 1:
            if name is not None:
                raise ValueError("시리즈가 여럿이면 name을 줄 수 없습니다")
            return {n: self.convert(n, to, method, None, indicator, conversion, complete, start, end) for n in names}
        src = names[0]
        col = self._col(src)
        if col is None:
            raise KeyError(f"시리즈 '{src}'이(가) 없습니다.")
        agg = self._meta.get(col, {}).get("agg")
        hi, lo = PERIODS_PER_YEAR[self.freq], PERIODS_PER_YEAR[f_to]
        info = {"from": self.freq, "to": f_to}
        ser = self[col]
        if start is not None or end is not None:
            a, b = self._index_of(start) if start is not None else 0, \
                self._index_of(end, end=True) if end is not None else len(self.index) - 1
            if a > b:
                raise ValueError(f"구간이 비었습니다: {start} > {end}")
            ser = ser.iloc[a:b + 1]
        if hi > lo:
            how = method or agg or "mean"
            out = tr.aggregate(ser, self.freq, f_to, how, complete)
            info["method"] = how
        elif hi == lo:
            out = ser
            info["method"] = "copy"
        else:
            how = method or "constant"
            blk = self._block(col, ser)
            if how in ("constant", "split", "linear"):
                out = tr.expand(blk, self.freq, f_to, how)
            elif how in ("denton", "chow-lin"):
                k = tr.ratio(self.freq, f_to)
                conv = conversion or ("sum" if agg == "sum" else "average")
                hidx = tr.expand(blk, self.freq, f_to, "constant").index
                ind = None
                if indicator is not None:
                    if isinstance(indicator, pd.Series):
                        iser = indicator
                    elif page is not None:
                        iser = page[indicator]
                    else:
                        raise ValueError("indicator가 이름이면 to에 페이지를 주세요(또는 pandas Series)")
                    iser = iser.dropna()
                    tail = iser.loc[iser.index > hidx[-1]]
                    hidx = hidx.append(tail.index)
                    ind = iser.reindex(hidx).to_numpy(dtype=float)
                    if not np.all(np.isfinite(ind)):
                        lab = lambda ts, f: format_period(to_period(ts, f), f)  # noqa: E731
                        span = f"{lab(blk.index[0], self.freq)}~{lab(blk.index[-1], self.freq)}"
                        ispan = f"{lab(iser.index[0], f_to)}~{lab(iser.index[-1], f_to)}" if len(iser) else "관측 없음"
                        raise ValueError(f"지표가 변환 구간을 다 덮지 않습니다 — 바꿀 구간 {span}, 지표 {ispan}. "
                                         "start·end로 구간을 좁히세요")
                if how == "denton":
                    vals = tr.denton(blk.to_numpy(dtype=float), k, ind, conv)
                else:
                    if ind is None:
                        raise ValueError("chow-lin에는 indicator(높은 주기 지표)가 필요합니다")
                    r = tr.chow_lin(blk.to_numpy(dtype=float), np.column_stack([np.ones(len(ind)), ind]), k, conv)
                    vals = r["x"]
                    info.update({"rho": r["rho"], "beta": [float(b) for b in r["beta"]], "loglik": r["loglik"]})
                out = pd.Series(vals, index=hidx, name=col)
                info["conversion"] = conv
            else:
                raise ValueError(f"method는 {tr.EXPAND_METHODS} 중 하나(낮은 → 높은 주기)")
            info["method"] = how
        out = out.rename(name or col)
        out.attrs["convert"] = info
        if page is not None:
            tgt = name or col
            page._check_series_name(tgt)
            page[tgt] = out.reindex(page.index)
            m = dict(self._meta.get(col, {}))
            m["notes"] = (m.get("notes", "") + " · " if m.get("notes") else "") + \
                f"{self.name}.{col}에서 {info['method']}({self.freq}→{f_to})"
            page._meta[page._col(tgt)] = m
            say(f"[{self.name}] {col} → {page.name}.{tgt} ({info['method']}, {self.freq}→{f_to})")
        return out

    def seas(self, series: str, method: str = "stl", model: str = "additive", name: str = None, write: bool = True,
             **kw):
        """계절조정 — STL(기본) 또는 고전 분해로 계절 성분을 떼어 조정 계열을 만든다.

        STL 옵션(seasonal·trend·low_pass·robust 등)은 **kw로. model='multiplicative'면 로그에서 분해해 되돌린다(계절 요인 = 비율).
        표본 안의 관측 구간을 쓴다. write=True면 `이름_SA`(조정 계열)와 `이름_SF`(계절 성분: 가법은 차이, 승법은 요인)를 쓴다.

        매개변수
            series: 시리즈 이름
            method: 'stl' · 'classical'
            model: 'additive' · 'multiplicative'
            name: 결과 시리즈 이름의 앞부분(기본: series)

        돌려주는 것
            SeasonalResult — .table(실측·계절·추세·불규칙·조정) · .output() · .graph()

        오류
            ValueError: 연간 자료, 안쪽 결측, 너무 짧은 계열, 승법인데 0 이하 값

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> r = wf.seas("CNNSA")
            >>> wf.series("CNNSA*")
            ['CNNSA', 'CNNSA_SA', 'CNNSA_SF']
            >>> abs(float(wf["CNNSA_SF"].iloc[-4:].sum())) < 3
            True
        """
        from ..data import transform as tr
        if self.freq == "A":
            raise ValueError("연간 자료에는 계절조정이 없습니다")
        period = PERIODS_PER_YEAR[self.freq]
        col = self._col(series)
        if col is None:
            raise KeyError(f"시리즈 '{series}'이(가) 없습니다(식이면 먼저 genr로 시리즈를 만드세요)")
        s, e = self._bounds()
        v = self[col].iloc[s:e + 1]
        ok = v.notna().to_numpy()
        a, b = int(np.argmax(ok)), len(ok) - 1 - int(np.argmax(ok[::-1]))
        blk = v.iloc[a:b + 1]
        if blk.isna().any():
            raise ValueError(f"'{col}' 안쪽에 결측이 있습니다 — 먼저 채우세요")
        y = blk.to_numpy(dtype=float)
        mult = model == "multiplicative"
        if model not in ("additive", "multiplicative"):
            raise ValueError("model은 'additive' 또는 'multiplicative'")
        if method == "stl":
            if mult and np.any(y <= 0):
                raise ValueError("승법 STL에는 양수 자료만 됩니다(로그 분해)")
            S, T, R, _ = tr.stl(np.log(y) if mult else y, period, **kw)
            if mult:
                S, T, R = np.exp(S), np.exp(T), np.exp(R)
        elif method == "classical":
            S, T, R = tr.classical(y, period, model)
        else:
            raise ValueError("method는 'stl' 또는 'classical'")
        sa = y / S if mult else y - S
        tab = pd.DataFrame({"실측": y, "계절": S, "추세": T, "불규칙": R, "조정": sa}, index=blk.index)
        base = name or col
        if write:
            for suf, vals in (("_SA", sa), ("_SF", S)):
                arr = np.full(len(self.data), np.nan)
                arr[s + a:s + b + 1] = vals
                self._check_series_name(base + suf)
                self[base + suf] = arr
            self._meta[self._col(base + "_SA")] = {"notes": f"{col}의 계절조정({method}, {model})"}
        say(f"[{self.name}] 계절조정 {col} — {method}·{model} → {base}_SA·{base}_SF" if write else
            f"[{self.name}] 계절조정 {col} — {method}·{model}")
        return SeasonalResult(self, col, method, model, tab)


    def genr(self, expr: str, func=None, smpl: bool = True) -> pd.Series:
        """시리즈 만들기·고치기 — **표본 안만** 계산해 쓴다(표본 밖 값은 그대로).

        식은 방정식과 같은 문법이다: 시차 `X(-1)` · `log`·`dlog`·`d` · `.yoy`·`.qoq` · `@pcy` · `@trend`·`@seas(n)`·`@d(P)`·`@step(P)`.
        자기 시차가 있는 식(`Z = Z(-1)*1.02`)은 앞에서부터 한 기씩 계산한다. 함수를 주면 `func(시리즈 DataFrame)`의 결과를 쓴다.

        매개변수
            expr: "이름 = 식" 또는 (func을 줄 때) 이름
            func: DataFrame → 값(배열·Series)인 Python 함수
            smpl: False면 표본을 무시하고 전 기간

        돌려주는 것
            만든 시리즈(pandas Series)

        오류
            DSLError: 식 문법 · ValueError: 없는 시리즈, 예약 이름(C·LOG 등)

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> _ = wf.genr("YD = Y - G")
            >>> round(wf.elem("YD", "2010Q1"), 2) == round(wf.elem("Y", "2010Q1") - wf.elem("G", "2010Q1"), 2)
            True
            >>> _ = wf.genr("T2 = @trend ^ 2")
            >>> wf.elem("T2", "1970Q3")
            4.0
            >>> _ = wf.genr("GAP", lambda d: d.Y / d.Y.rolling(4).mean() - 1)

        관련: eval · smpl
        """
        if func is not None:
            name = expr.strip()
            self._check_series_name(name)
            vals = self._as_array(func(self.data))
        else:
            name, vals, _ = self._genr_values(expr, smpl)
        col = self._col(name) or name
        mask = self._smpl_mask() if smpl else np.ones(len(self.data), dtype=bool)
        old = self.data[col].to_numpy(dtype=float) if col in self.data.columns else np.full(len(self.data), np.nan)
        self._data.set_user_columns({col: np.where(mask, vals, old)})
        return self[col]

    def _genr_values(self, expr: str, smpl: bool = True) -> Tuple[str, np.ndarray, bool]:
        """'이름 = 식' 을 셈한다(쓰지 않는다) → (이름, 값, 같은 기의 자기 값을 쓰는 식인가 — 다시 하면 두 번 고쳐진다)."""
        lhs, rhs = split_equation(normalize(expr))
        name = lhs.strip()
        self._check_series_name(name)
        rhs = canonicalize_columns(quiet(expand_indicators, self._data, rhs, bare_seas=False), self.data.columns)
        freq = self.freq
        ctx = ir.BuildContext(yoy_periods={"Q": 4, "A": 1, "M": 12}.get(freq, 4),
                              disable_qoq=(freq == "A"))
        node = ir.build(convert_at_functions(rhs), ctx)
        target = self._col(name) or name
        unknown = sorted(v for v in ir.variables(node) if self._col(v) is None and v != target)
        if unknown:
            raise UnknownVariableError(f"워크파일에 없는 시리즈 {unknown}: {expr}")
        node = _rename_vars(node, {v: self._col(v) or v for v in ir.variables(node)})
        lags = [lag for n, lag in ir.leaves(node) if n == target]
        if any(lag < 0 for lag in lags):
            vals = self._genr_sequential(node, target, smpl)
        else:
            vals = ir.evaluate(node, lambda n: self.data[n].to_numpy(dtype=float), length=len(self.data))
        return name, vals, any(lag >= 0 for lag in lags)

    def _genr_sequential(self, node, target, smpl) -> np.ndarray:
        """자기 시차가 있는 식: 표본 안을 앞에서부터 한 기씩 계산(앞 결과를 다음 기가 읽음)."""
        T = len(self.data)
        arrays = {n: self.data[n].to_numpy(dtype=float).copy() for n in ir.variables(node) if n in self.data.columns}
        if target not in arrays:
            arrays[target] = np.full(T, np.nan)
        rows = np.where(self._smpl_mask() if smpl else np.ones(T, dtype=bool))[0]
        for t in rows:
            arrays[target][t] = _eval_scalar(node, arrays, t, T)
        return arrays[target]

    # ------------------------------------------------------------------
    # 식 평가·단위근·공적분 검정
    # ------------------------------------------------------------------
    def eval(self, expr: str) -> pd.Series:
        """방정식 식 문법으로 계산한 시리즈 — 워크파일에 쓰지 않는다.

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> g = wf.eval("dlog(Y) * 400")                     # 연율 성장률(%)
            >>> int(g.notna().sum())
            199
            >>> wf.eval("@seas(1)").iloc[:4].tolist()
            [1.0, 0.0, 0.0, 0.0]

        오류
            DSLError: 문법 · ValueError: 없는 시리즈 · 번호 없는 @seas

        관련: genr
        """
        text = canonicalize_columns(quiet(expand_indicators, self._data, normalize(expr), bare_seas=False),
                                    self.data.columns)
        freq = self.freq
        ctx = ir.BuildContext(yoy_periods={"Q": 4, "A": 1, "M": 12}.get(freq, 4), disable_qoq=(freq == "A"))
        node = ir.build(convert_at_functions(text), ctx)
        unknown = sorted(v for v in ir.variables(node) if self._col(v) is None)
        if unknown:
            raise UnknownVariableError(f"워크파일에 없는 시리즈 {unknown}: {expr}")
        node = _rename_vars(node, {v: self._col(v) for v in ir.variables(node)})
        vals = ir.evaluate(node, lambda n: self.data[n].to_numpy(dtype=float), length=len(self.data))
        return pd.Series(vals, index=self.index, name=expr)

    def _test_frame(self, items) -> pd.DataFrame:
        """검정할 시리즈들(이름·식·pandas Series) → 표본 구간, 양끝 결측을 뺀 DataFrame(안쪽 결측은 오류)."""
        cols = {}
        for it in items:
            if isinstance(it, pd.Series):
                cols[str(it.name or f"x{len(cols) + 1}")] = it.reindex(self.index)
            else:
                cols[str(it)] = self[it] if self._col(str(it)) else self.eval(str(it))
        df = pd.DataFrame(cols, index=self.index)
        s, e = self._bounds()
        df = df.iloc[s:e + 1]
        ok = df.notna().all(axis=1).to_numpy()
        if not ok.any():
            raise ValueError("표본 안에 모든 시리즈가 관측된 기간이 없습니다")
        first, last = int(np.argmax(ok)), len(ok) - 1 - int(np.argmax(ok[::-1]))
        df = df.iloc[first:last + 1]
        if df.isna().any().any():
            gap = df.index[df.isna().any(axis=1)][0]
            raise ValueError(f"표본 안쪽에 결측이 있습니다({self._label(gap)}) — smpl을 좁히거나 결측을 채우세요")
        return df

    def _span(self, df) -> str:
        return f"{self._label(df.index[0])}~{self._label(df.index[-1])}"

    def adf(self, x, trend: str = "c", lags: int = None, ic: str = "bic", maxlag: int = None):
        """ADF 단위근 검정(표본 구간). 귀무가설: 단위근이 있다.

        매개변수
            x: 시리즈 이름 · 식(`"log(Y)"`) · pandas Series
            trend: 'n'(결정항 없음) · 'c'(상수) · 'ct'(상수 + 추세)
            lags: 차분 시차 수(None이면 ic로 고른다)
            ic: 'bic' · 'aic' · 't-stat'

        돌려주는 것
            TestResult(.statistic = ADF t, .pvalue = MacKinnon 근사 p값, .rows = 임계값)

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> wf.adf("log(Y)", trend="ct").pvalue > 0.05        # 수준: 단위근을 기각하지 못한다
            True
            >>> wf.adf("dlog(Y)").pvalue < 0.01                   # 차분: 정상
            True

        관련: kpss · coint
        """
        from ..stats.unitroot import adf as _adf
        df = self._test_frame([x])
        r = _adf(df.iloc[:, 0].to_numpy(), trend, lags, ic, maxlag, name=str(df.columns[0]))
        r.info["표본"] = self._span(df)
        say(f"[{self.name}] {r.name}: ADF {r.statistic:.4f}, p={r.pvalue:.4f} (시차 {r.details['lags']})")
        return r

    def kpss(self, x, trend: str = "c", lags="auto"):
        """KPSS 정상성 검정(표본 구간). 귀무가설이 '정상'이라 ADF와 반대 방향이다. p값은 표 보간(0.01~0.10).

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> wf.kpss("dlog(Y)").pvalue >= 0.05
            True

        관련: adf
        """
        from ..stats.unitroot import kpss as _kpss
        df = self._test_frame([x])
        r = _kpss(df.iloc[:, 0].to_numpy(), trend, lags, name=str(df.columns[0]))
        r.info["표본"] = self._span(df)
        say(f"[{self.name}] {r.name}: KPSS {r.statistic:.4f}, p={r.pvalue:.3f}")
        return r

    def coint(self, y, x, trend: str = "c", lags: int = None, ic: str = "bic", maxlag: int = None):
        """Engle-Granger 공적분 검정 — y를 x(이름 목록 또는 공백 구분 글자)에 회귀한 잔차의 단위근 검정.

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> wf.coint("RL", "R").pvalue < 0.01                 # RL = 1 + R + 정상 오차
            True

        관련: johansen · ecm
        """
        from ..stats.unitroot import engle_granger
        xs = x.split() if isinstance(x, str) else list(x)
        df = self._test_frame([y, *xs])
        r = engle_granger(df.iloc[:, 0].to_numpy(), df.iloc[:, 1:].to_numpy(), trend, lags, ic, maxlag,
                          names=[str(c) for c in df.columns])
        r.info["표본"] = self._span(df)
        say(f"[{self.name}] {r.name}: τ {r.statistic:.4f}, p={r.pvalue:.4f}")
        return r

    def johansen(self, series, det: int = 0, lags: int = 1):
        """Johansen 공적분 순위 검정(트레이스·최대 고유값, 표본 구간).

        매개변수
            series: 이름·식 목록 또는 공백 구분 글자
            det: −1 결정항 없음 · 0 상수 · 1 상수 + 추세
            lags: 차분 시차 수

        돌려주는 것
            TestResult — .table(순위별 통계량·5% 임계값), .rows(고른 순위)

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> j = wf.johansen("RL R")
            >>> j.rows["트레이스 기준 순위(5%)"]
            1

        관련: vecm · coint
        """
        from ..stats.unitroot import johansen as _johansen
        items = series.split() if isinstance(series, str) else list(series)
        df = self._test_frame(items)
        r = _johansen(df.to_numpy(), det, lags, names=[str(c) for c in df.columns])
        r.info["표본"] = self._span(df)
        say(f"[{self.name}] {r.name}: 순위(트레이스 5%) {r.details['rank_trace']} · 최대 고유값 {r.details['rank_maxeig']}")
        return r

    # ------------------------------------------------------------------
    # 예측 평가 · 오차수정모형
    # ------------------------------------------------------------------
    def _eval_series(self, x) -> pd.Series:
        if isinstance(x, pd.Series):
            return x.reindex(self.index)
        return self[x] if self._col(str(x)) else self.eval(str(x))

    def forecast_eval(self, actual, *forecasts, start=None, end=None) -> TableOutput:
        """예측 평가 표 — RMSE·MAE·MAPE·Theil U1·MSE 분해(편의·분산·공분산)·Theil U2(표본 구간 또는 start~end).

        예측마다 실측과 함께 관측된 기간만 쓴다.

        매개변수
            actual: 실측(시리즈 이름·식·Series)
            *forecasts: 예측들(이름·식·Series)

        돌려주는 것
            TableOutput(.data는 DataFrame, 행 = 예측)

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> t = wf.forecast_eval("Y", "Y(-1)", "Y(-4)")
            >>> list(t.data.index)
            ['Y(-1)', 'Y(-4)']
            >>> bool(t.data.loc["Y(-1)", "RMSE"] < t.data.loc["Y(-4)", "RMSE"])
            True

        관련: dm_test
        """
        from ..stats.forecast import evaluate_many
        if not forecasts:
            raise ValueError("예측 시리즈를 하나 이상 주세요")
        s, e = self._bounds(start, end)
        a = self._eval_series(actual).iloc[s:e + 1]
        fs = {}
        for f in forecasts:
            nm = str(f.name) if isinstance(f, pd.Series) else str(f)
            fs[nm] = self._eval_series(f).iloc[s:e + 1]
        df = evaluate_many(a, fs)
        name = str(actual.name) if isinstance(actual, pd.Series) else str(actual)
        return TableOutput(df, title=f"예측 평가 — 실측 {name}", digits=4, name=f"{self.name}_fceval",
                           head=[f"구간 {self._label(self.index[s])}~{self._label(self.index[e])} (실측·예측이 함께 있는 기간)"],
                           foot=["Theil U1: 0 완벽 ~ 1 · 편의+분산+공분산 비중 = 1(편의·분산이 작을수록 좋음) · "
                                 "Theil U2 < 1이면 '변화 없음' 예측보다 낫다"])

    def dm_test(self, actual, f1, f2, h: int = 1, loss: str = "squared", start=None, end=None):
        """Diebold-Mariano 검정 — 두 예측(f1·f2)의 정확도가 같은가.

        Harvey-Leybourne-Newbold 작은 표본 보정과 t 분포를 쓴다. 통계량이 음수면 f1이 더 정확하다.

        매개변수
            actual, f1, f2: 실측과 두 예측(이름·식·Series)
            h: 몇 기 앞 예측인가(오차의 MA(h−1) 구조)
            loss: 'squared' · 'absolute'

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> r = wf.dm_test("Y", "Y(-1)", "Y(-4)")
            >>> r.statistic < 0 and r.pvalue < 0.05
            True

        관련: forecast_eval
        """
        from ..stats.forecast import diebold_mariano
        s, e = self._bounds(start, end)
        r = diebold_mariano(self._eval_series(actual).iloc[s:e + 1], self._eval_series(f1).iloc[s:e + 1],
                            self._eval_series(f2).iloc[s:e + 1], h=h, loss=loss)
        r.info["비교"] = f"{f1} 대 {f2}"
        say(f"[{self.name}] {r.name}: DM {r.statistic:.4f}, p={r.pvalue:.4f}")
        return r

    def ecm(self, name: str, y: str, x, method: str = "two-step", lags: int = 0, const: bool = True):
        """오차수정모형(ECM) — 공적분 관계(장기식)와 균형 오차로 돌아오는 단기식을 한 번에 추정한다.

        method='two-step'(Engle-Granger): ① 장기식 `y c x…`(객체 이름 name_lr)을 OLS로, ② 단기식
        `d(y) c d(x)… EC(-1)`을 OLS로. EC(-1) = (y − a − b·x)(-1)은 장기 계수를 숫자로 넣은 식이라 연립 풀이에서도
        y·x에 따라 움직인다. 장기 잔차의 Engle-Granger 검정을 함께 보인다.
        method='nls': `d(y) = c(1)*(y(-1) − c(2) − c(3)*x(-1) …) + …`를 한 번에 NLS로 — 장기 계수의 표준오차를 바로 얻는다.

        매개변수
            name: 단기식 방정식 객체 이름(모델에 넣을 수 있다)
            y, x: 시리즈 이름이나 식(보통 로그 수준), x는 목록
            lags: 단기식에 넣을 d(y)·d(x)의 시차 수
            const: 장기식의 상수항

        돌려주는 것
            ECMResult — .longrun() · .adjustment(α) · .half_life · .shortrun(방정식 객체) · .output()

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> e = wf.ecm("ecm_rl", "RL", ["R"])
            >>> bool(-0.6 < e.adjustment["계수"] < -0.1)
            True
            >>> wf.obj("ecm_rl").method
            'ols'

        관련: coint · model.merge
        """
        from . import joint
        from .objects import ECMResult
        xs = x.split() if isinstance(x, str) and "(" not in x else ([x] if isinstance(x, str) else list(x))
        method = method.lower().replace("_", "-")
        if method not in ("two-step", "nls"):
            raise ValueError("method는 'two-step' 또는 'nls'")
        lr = self.equation(f"{name}_lr").ls(f"{y} {'c ' if const else ''}{' '.join(xs)}")
        b = lr.coefs
        coint = self.coint(y, xs, trend="c" if const else "n")
        a = float(b["const"]) if const else 0.0
        dterms = [f"d({xi})" for xi in xs]
        lagterms = [f"d({v}).t(-{i})" for i in range(1, lags + 1) for v in [y, *xs]]
        two = joint.ecm_spec(lr, y, xs, lags, const)
        origin = {"object": lr.name, "ecm": {"method": method, "y": y, "xs": list(xs), "lags": int(lags), "const": bool(const)}}
        if method == "two-step":
            sr = self.equation(name).ls(two)
            sr.origin = origin                          # 장기식을 다시 추정하면 균형 오차를 새 계수로 다시 만든다(refresh)
            return ECMResult(self, name, "two-step", y, xs, sr, lr, coint, const=const)
        tmp = EquationObject(self, "_ecm_start")._make(two)
        tv = list(tmp.coef_vector())                    # 위치로: [c] d(x)… EC(-1) 시차항…
        i_ec = (1 if const else 0) + len(xs)
        k = 1
        lr_part = f"({y}).t(-1)"
        start = [tv[i_ec]]
        if const:
            k += 1
            lr_part += f" - c({k})"
            start.append(a)
        for xi in xs:
            k += 1
            lr_part += f" - c({k})*({xi}).t(-1)"
            start.append(float(b[xi]))
        sr_terms = []
        rest = tv[(1 if const else 0):i_ec] + tv[i_ec + 1:]
        for t, v in zip(dterms + lagterms, rest):
            k += 1
            sr_terms.append(f"c({k})*{t}")
            start.append(v)
        spec = f"d({y}) = c(1)*({lr_part})" + "".join(f" + {t}" for t in sr_terms)
        sr = self.equation(name).nls(spec, start=start)
        sr.origin = origin
        return ECMResult(self, name, "nls", y, xs, sr, lr, coint, const=const)

    def elem(self, name: str, period) -> float:
        """한 기간의 값 — `wf.elem("Y", "2010Q1")`(기간 라벨 또는 정수 위치).

        기간 라벨로 pandas `.loc["2010Q1"]`을 쓰지 않아도 된다(pandas 3.1부터 날짜 인덱스의 분기 문자열 해석은 사라질 예정).

        오류
            KeyError: 없는 시리즈 · ValueError: 없는 기간

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> round(wf.elem("R", "2019Q4"), 4)
            3.1552
            >>> wf.elem("Y", 0) == float(wf["Y"].iloc[0])
            True
        """
        t = self._index_of(period)
        if not 0 <= t < len(self.data):
            hint = ""
            if isinstance(period, (int, np.integer)) and self.freq == "A" and str(int(period)) in {self._label(i) for i in self.index}:
                hint = f" — 정수는 위치입니다. 해 {int(period)}은(는) 글자로: wf.elem({name!r}, '{int(period)}')"
            raise IndexError(f"{period!r}은(는) 워크파일 기간({self._label(self.index[0])}~{self._label(self.index[-1])}) 밖입니다"
                             + hint)
        return float(self[name].iloc[t])

    def to_pandas(self, names: Sequence[str] = None, smpl: bool = False, labels: bool = False) -> pd.DataFrame:
        """시리즈들을 DataFrame으로(복사본). smpl=True면 표본 구간만, labels=True면 인덱스를 기간 라벨('2019Q4')로.

        라벨 인덱스는 기간 라벨로 자를 때 쓴다(`.loc["2010Q1":"2010Q4"]`).

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> df = wf.to_pandas(["Y", "CN"], labels=True)
            >>> list(df.index[:2]), list(df.columns)
            (['1970Q1', '1970Q2'], ['Y', 'CN'])
            >>> len(df.loc["2010Q1":"2010Q4"])
            4
        """
        cols = list(self.data.columns) if names is None else [self._col(n) or n for n in names]
        missing = [c for c in cols if c not in self.data.columns]
        if missing:
            raise KeyError(f"시리즈 {missing}이(가) 없습니다.")
        df = self.data[cols].copy()
        df.index.name = None
        if smpl:
            s, e = self._bounds()
            df = df.iloc[s:e + 1]
        if labels:
            df.index = pd.Index([self._label(ts) for ts in df.index])
        return df

    def _write_range(self, name: str, values: np.ndarray, s: int, e: int):
        self._write_block({name: values}, s, e)

    def _write_block(self, columns: Dict[str, np.ndarray], s: int, e: int):
        """여러 시리즈의 s..e 구간을 한 번에 쓴다(밖은 기존 값, 새 시리즈면 NaN)."""
        T = len(self.data)
        out = {}
        for name, vals in columns.items():
            if name.lower() in self._objects:
                raise ValueError(f"'{name}'은(는) 객체 이름이라 시리즈로 쓸 수 없습니다.")
            col = self._col(name) or name
            arr = self.data[col].to_numpy(dtype=float).copy() if col in self.data.columns else np.full(T, np.nan)
            arr[s:e + 1] = np.asarray(vals, dtype=float)
            out[col] = arr
        self._data.set_user_columns(out)

    def _write_results(self, columns: Dict[str, np.ndarray], s: int, e: int, owner: str, hint: str):
        """풀이 결과 시리즈(별칭 X_0 · control의 G_C)를 쓴다 — 구간 밖은 빈 칸(앞 풀이의 값이 남지 않게).

        같은 이름(대소문자 무시)의 시리즈가 있는데 풀이가 쓴 결과가 아니면(사용자 시리즈) 아무것도 쓰지 않고 멈춘다 —
        사용자 자료를 결과로 몰래 덮어쓰지 않는다. hint는 그때 알려 줄 피하는 법."""
        T = len(self.data)
        clash = [c for c in (self._col(n) for n in columns) if c is not None and c.lower() not in self._results]
        if clash:
            names = ", ".join(clash[:6]) + (f" 외 {len(clash) - 6}개" if len(clash) > 6 else "")
            raise ValueError(f"시리즈 {names}이(가) 이미 있어 {owner}의 결과를 쓸 수 없습니다 — 풀이가 쓴 결과가 아니라 "
                             f"덮어쓰지 않습니다. {hint}")
        out = {}
        for name, vals in columns.items():
            if name.lower() in self._objects:
                raise ValueError(f"'{name}'은(는) 객체 이름이라 시리즈로 쓸 수 없습니다.")
            arr = np.full(T, np.nan)
            arr[s:e + 1] = np.asarray(vals, dtype=float)
            out[self._col(name) or name] = arr
        self._data.set_user_columns(out)
        for c in out:
            self._results[c.lower()] = owner

    # ------------------------------------------------------------------
    # 데이터 입출력·기간
    # ------------------------------------------------------------------
    def read(self, path: str, names: Sequence[str] = None) -> List[str]:
        """파일(xlsx·csv)의 시리즈를 이 워크파일로 가져온다.

        파일의 날짜가 워크파일 끝보다 뒤면 기간을 늘리고, 시작보다 앞의 값은 읽지 않고 경고한다. 주기가 다른 파일은 오류다
        (그 주기의 페이지에 읽은 뒤 convert로 옮긴다). names를 주지 않으면 예약 이름(C·LOG 등) 열은 건너뛴다.

        매개변수
            path: 파일 경로
            names: 가져올 열(기본: 전부)

        돌려주는 것
            가져온 시리즈 이름 목록

        예
            >>> wf = eqn.wfcreate("w", "M", "2000M1", "2019M12")
            >>> wf.read(eqn.datasets.path("toy_m"))
            ['IP', 'CPIM', 'RM']

        관련: write · wfopen · page
        """
        from ..data.io import read_dataframe
        df = read_dataframe(path)
        record_input(path, "data")
        if not isinstance(df.index, pd.DatetimeIndex):
            raise ValueError("첫 열이 날짜여야 합니다.")
        f_file = infer_freq_code(df.index, allow_gaps=True)
        if f_file is not None and f_file != self.freq:
            raise ValueError(f"{os.path.basename(path)}은(는) {_FREQ_LABEL[f_file]} 자료입니다 — 워크파일은 "
                             f"{_FREQ_LABEL[self.freq]}입니다(그 주기의 페이지에 읽은 뒤 convert로 옮기세요)")
        per = [to_period(ts, self.freq) for ts in df.index]
        if len(set(per)) < len(per):
            dup = next(p for p in per if per.count(p) > 1)
            raise ValueError(f"같은 기간({format_period(dup, self.freq)})의 행이 둘 이상입니다 — {os.path.basename(path)}")
        last = max(per)
        if last > to_period(self.index[-1], self.freq):
            quiet(self._data.extend, str(last))
        pos = {to_period(ts, self.freq): i for i, ts in enumerate(self.index)}
        rows = [(r, pos[p]) for r, p in enumerate(per) if p in pos]
        before = sum(1 for p in per if p not in pos)
        cols = list(df.columns) if names is None else list(names)
        missing = [c for c in cols if c not in df.columns]
        if missing:
            raise KeyError(f"파일에 없는 열: {missing}")
        skipped = [str(c) for c in cols if names is None and reserved_name_error(str(c))]
        cols = [c for c in cols if str(c) not in skipped]       # 이름을 직접 주면 _check_series_name이 알린다
        out = {}
        for c in cols:
            self._check_series_name(str(c))
            vals = np.full(len(self.index), np.nan)
            src = pd.to_numeric(df[c], errors="coerce").to_numpy(dtype=float)
            for r, i in rows:
                vals[i] = src[r]
            out[self._col(c) or c] = vals
        self._data.set_user_columns(out)
        say(f"[{self.name}] read {os.path.basename(path)} — 시리즈 {len(out)}")
        if skipped:
            from ..log import workfile as _wlog
            _wlog.warning(f"[WARN] {os.path.basename(path)}: 시리즈 이름으로 쓸 수 없는 열은 읽지 않았습니다: {', '.join(skipped)} "
                          "(C는 상수항, LOG·EXP·ABS·SQRT·D·DLOG는 함수 이름)")
        if before:
            from ..log import workfile as _wlog
            _wlog.warning(f"[WARN] {os.path.basename(path)}: 워크파일 시작({self._label(self.index[0])}) 앞의 {before}기 값은 "
                          "읽지 않았습니다 — 그 기간이 필요하면 더 이른 시작으로 워크파일을 만드세요")
        return list(out)

    def write(self, path: str, names: Sequence[str] = None, smpl: bool = True) -> str:
        """시리즈를 xlsx·csv로 내보낸다(기본: 표본 구간). 없는 폴더는 만든다.

        매개변수
            path: .xlsx 또는 .csv
            names: 내보낼 시리즈(기본: 전부)
            smpl: False면 전 기간

        돌려주는 것
            쓴 경로

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> wf.write("toy_y.csv", ["Y", "CN"])
            'toy_y.csv'
            >>> eqn.wfopen("toy_y.csv").series()
            ['Y', 'CN']

        관련: read · to_pandas
        """
        ext = os.path.splitext(path)[1].lower()
        if ext not in (".xlsx", ".csv"):
            raise ValueError(f"쓸 수 있는 형식은 .xlsx·.csv입니다(받은 것: {ext or '확장자 없음'})")
        df = self.to_pandas(names, smpl=smpl)
        if os.path.dirname(path):
            os.makedirs(os.path.dirname(path), exist_ok=True)
        if ext == ".xlsx":
            df.to_excel(path)
        else:
            df.to_csv(path, encoding="utf-8-sig")
        record_output(path, "series")
        say(f"[{self.name}] write {path} — {df.shape[1]}열 {df.shape[0]}행")
        return path

    def extend(self, end) -> int:
        """기간을 end까지 늘린다(새 기간은 빈 칸, @trend·계절 더미·@d 등 지시자 열은 저절로 이어진다). 줄이지는 않는다.

        돌려주는 것
            늘어난 기간 수(이미 그만큼 있으면 0)

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> wf.extend("2021Q4")
            8
            >>> wf.smpl()[1], bool(wf["Y"].iloc[-1] != wf["Y"].iloc[-1])
            ('2021Q4', True)

        관련: fill · ModelObject.forecast
        """
        n = quiet(self._data.extend, end)
        if n:
            say(f"[{self.name}] 기간 확장 → {self._label(self.index[-1])} (+{n})")
        else:
            say(f"[{self.name}] 이미 {self._label(self.index[-1])}까지 있습니다 — 기간을 줄이지는 않습니다")
        return n

    def fill(self, names, method: str = "last", window: int = None, start=None, end=None) -> Dict[str, int]:
        """마지막 관측 다음의 빈 칸을 규칙으로 채운다 — 전망의 외생 가정 초안.

        매개변수
            names: 시리즈 이름(공백 구분 글자·목록·와일드카드)
            method: 'last'(마지막 값 유지) · 'growth'(최근 window기 평균 성장률) · 'trend'(최근 window기 평균 증분)
            window: 평균을 낼 기간 수(기본: 1년)
            start, end: 채울 구간(기본: 마지막 관측 다음 ~ 워크파일 끝)

        돌려주는 것
            {시리즈: 채운 기간 수}

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> _ = wf.extend("2020Q4")
            >>> wf.fill("G R", method="last")
            {'G': 4, 'R': 4}
            >>> wf.elem("R", "2020Q4") == wf.elem("R", "2019Q4")
            True
        """
        if isinstance(names, str):
            names = self.series(names) if any(ch in names for ch in "*?[") else names.split()
        cols = [self._col(n) or n for n in names]
        return self._data.fill_series(cols, method=method, window=window, start=start, end=end)

    # ------------------------------------------------------------------
    # 객체
    # ------------------------------------------------------------------
    def _restore_object(self, d: dict, resid, models: list):
        """저장된 객체 하나를 되살린다(모델은 방정식 뒤에 따로 — models에 모은다)."""
        wf = self
        t = d["type"]
        if t == "equation":
            obj = wf._register(EquationObject(wf, d["name"]))
            if d.get("saved"):
                eq = quiet(Equation.restore, d["saved"], wf._data)
                eq.wt = wf._wt
                if resid is not None and d["name"] in resid.columns:
                    r = resid[d["name"]].dropna()
                    r.index = pd.to_datetime(r.index)
                    eq.residuals = r
                obj._adopt(eq, d.get("spec"), loud=False, inputs=d.get("inputs"), origin=d.get("origin"))
        elif t == "model":
            models.append(d)
        elif t == "system":
            wf._register(SystemObject.from_json(wf, d))
        elif t in ("var", "vecm"):
            cls = VARObject if t == "var" else VECMObject
            wf._register(quiet(cls.from_json, wf, d))
        elif t == "graph":
            wf._register(GraphObject(wf, d["name"], d["series"], kind=d.get("kind", "line"),
                                     title=d.get("title"), start=d.get("start"), end=d.get("end"), look=d.get("look")))
        elif t == "table":
            fr = pd.read_json(io.StringIO(json.dumps(d["frame"])), orient="split")
            wf._register(TableObject(wf, d["name"], fr, title=d.get("title")))
        elif t == "text":
            wf._register(TextObject(wf, d["name"], d.get("md") or ""))
        elif t == "group":
            wf._register(GroupObject(wf, d["name"], d.get("members") or []))

    def _replace_object(self, obj):
        old = self._objects.pop(obj.name.lower(), None)
        try:
            return self._register(obj)
        except Exception:
            if old is not None:
                self._objects[obj.name.lower()] = old
            raise

    def _register(self, obj):
        if not _NAME_RE.match(obj.name):
            raise ValueError(f"객체 이름이 올바르지 않습니다: {obj.name!r} — 영문자나 밑줄로 시작하고 영문자·숫자·밑줄만(예: eq_cn · memo_1)")
        if self._col(obj.name) is not None:
            raise ValueError(f"'{obj.name}'은(는) 이미 시리즈 이름입니다(시리즈 {self._col(obj.name)} — 이름은 대소문자를 "
                             f"가리지 않고 시리즈·객체가 함께 씁니다. 객체 이름에 접두사를 붙이세요: 예 eq_{obj.name})")
        self._objects[obj.name.lower()] = obj
        return obj

    def obj(self, name: str):
        """이름으로 객체(방정식·모델·시스템·VAR·그래프·표 …)를 찾는다(대소문자 무시).

        오류
            KeyError: 그런 객체가 없음

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> _ = wf.equation("eq_i").ls("I c Y(-1) R")
            >>> wf.obj("EQ_I").kind
            'equation'
        """
        try:
            return self._objects[name.lower()]
        except KeyError:
            raise KeyError(f"객체 '{name}'이(가) 없습니다: {sorted(o.name for o in self._objects.values())}") from None

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        objs = self.__dict__.get("_objects", {})
        if name.lower() in objs:
            return objs[name.lower()]
        raise AttributeError(f"워크파일에 '{name}' 속성·객체가 없습니다 (시리즈는 wf['{name}'])")

    def _get_or_new(self, name, cls):
        low = name.lower()
        if low in self._objects:
            obj = self._objects[low]
            if not isinstance(obj, cls):
                raise ValueError(f"'{name}'은(는) {obj.kind} 객체입니다.")
            return obj
        return self._register(cls(self, name))

    def equation(self, name: str) -> EquationObject:
        """방정식 객체(없으면 만든다) — 이어서 .ls · .tsls · .nls · .gmm · .liml · .wls · .fixed로 추정한다.

        이름은 시리즈 이름과 겹칠 수 없다(대소문자 무시 — 시리즈 G가 있으면 객체 이름 'g'도 안 된다).

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> eq = wf.equation("eq_i").ls("I c Y(-1) R")
            >>> round(float(eq.coefs["R"]), 2)
            -0.96

        관련: model · system
        """
        return self._get_or_new(name, EquationObject)

    def _new_equation_auto(self, spec: str, loud: bool = True) -> EquationObject:
        """식만 주어졌을 때 eq_<목표변수> 이름으로 추정·등록한다(모델 merge용)."""
        tmp = EquationObject(self, "_tmp")
        eq = tmp._make(spec)
        base = f"eq_{eq.target.lower()}"
        name, k = base, 2
        while name in self._objects:
            name, k = f"{base}_{k}", k + 1
        tmp.name = name
        self._register(tmp)
        return tmp._adopt(eq, spec, loud=loud)

    def system(self, name: str) -> SystemObject:
        """시스템 객체(없으면 만든다) — 여러 식을 함께 추정: .append(식…) → .ols · .sur · .tsls · .three_sls · .fiml.

        예
            >>> wf = eqn.datasets.load("klein_like")
            >>> s = wf.system("kl")
            >>> _ = s.append("CONS c PR PR(-1) WP+WG", "I c PR PR(-1) K(-1)", "@inst G T WG A PR(-1) K(-1) X(-1)")
            >>> _ = s.three_sls()
            >>> len(s.coefs)
            8
        """
        return self._get_or_new(name, SystemObject)

    def var(self, name: str, series, lags: int = 1, trend: str = "c") -> VARObject:
        """VAR(p)을 추정한 객체를 만든다(같은 이름이 있으면 바꾼다 — 추정이 실패하면 이전 객체를 그대로 둔다).

        매개변수
            name: 객체 이름
            series: 이름·식 목록 또는 공백 구분 글자(둘 이상, 겹치면 오류)
            lags: 시차(1 이상)
            trend: 'n' · 'c'(상수) · 'ct'(상수 + 추세)

        돌려주는 것
            VARObject — .coefs · .lag_order() · .granger() · .irf() · .fevd() · .forecast() · .stability() · .refresh(), model.merge(var).
            같은 이름으로 다시 추정하면 모형에 든 식의 계수도 함께 바뀐다

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> v = wf.var("v1", ["dlog(Y)", "R"], lags=2)
            >>> v.coefs.shape
            (5, 2)
        """
        return self._joint(VARObject(self, name).estimate(series, lags, trend))     # 추정이 성공해야 등록(실패하면 이전 객체 유지)

    def _joint(self, obj):
        """새로 추정한 VAR·VECM 을 같은 이름의 것과 바꾸고, 앞의 것에서 나온 식(모형에 든 것)의 계수를 새로 넣는다."""
        from . import joint
        self._replace_object(obj)
        joint.sync(obj)
        return obj

    def vecm(self, name: str, series, lags_diff: int = 1, rank: int = 1, deterministic: str = "ci") -> VECMObject:
        """VECM(Johansen 최우)을 추정한 객체를 만든다(추정이 실패하면 이전 객체를 그대로 둔다).

        매개변수
            series: 이름·식 목록(둘 이상)
            lags_diff: 차분 시차 수(0 이상)
            rank: 공적분 순위(1 ~ 변수 수 − 1 — wf.johansen으로 정한다)
            deterministic: 'n' 또는 co·ci·lo·li 조합(관계 밖·안의 상수·선형추세, 예: 'ci' · 'colo' · 'ci lo')

        돌려주는 것
            VECMObject — .alpha · .beta · .gamma · .irf() · .fevd() · .forecast() · .stability() · .refresh(), model.merge(vecm)

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> _ = wf.smpl("1980Q1", "2019Q4")              # RL이 있는 구간
            >>> k = wf.vecm("k1", ["RL", "R"], rank=1)
            >>> round(float(k.beta.loc["R", "EC1"]), 1)
            -1.0
        """
        return self._joint(VECMObject(self, name).estimate(series, lags_diff, rank, deterministic))

    def model(self, name: str) -> ModelObject:
        """모델 객체(없으면 만든다) — 이어서 .merge(추정식) · .append(항등식) · .solve().

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> eq = wf.equation("eq_i").ls("I c Y(-1) R")
            >>> m = wf.model("toy").merge(eq, "CN c Y CN(-1)").append("Y = CN + I + G")
            >>> m.endogenous
            ['CN', 'I', 'Y']
        """
        return self._get_or_new(name, ModelObject)

    def graph(self, name: str, series, kind: str = "line", title: str = None, start=None, end=None,
              look: dict = None) -> GraphObject:
        """그래프 객체 — 시리즈 여럿을 한 그림에. 같은 이름이면 바꾼다.

        매개변수
            series: 이름 목록 또는 공백 구분 문자열(와일드카드 가능)
            kind: 'line'(선) · 'bar'(막대) · 'stacked'(쌓은 막대) · 'area'(영역) · 'point'(점)
            title: 제목 / start, end: 구간(없으면 표본)
            look: 모양(0.13.0, D77) — 정한 것만 적고 나머지는 자동이다. 색·글꼴은 없다.
                transform 'level'·'log'·'diff'·'pct'(전기 대비 %)·'yoy'(전년 같은 기 대비 %)·'index'(base 기간 = 100) ·
                set 시리즈마다 {'R': {'axis': 'right', 'kind': 'bar', 'transform': 'level'}} ·
                left·right 축마다 {'title', 'range': [0, None], 'scale': 'log'} · legend 'bottom'·'top'·'right'·'none' ·
                lines 기준선 [{'at': '2020Q1', 'text': '충격'}, {'value': 2, 'axis': 'left'}] · forecast 전망의 처음 기간

        오류
            KeyError: 없는 시리즈
            ValueError: 모르는 모양, 그릴 수 없는 모양(0 이하의 값에 로그 눈금 등), 빈 구간

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> g = wf.graph("g_y", "Y R", look={"transform": "yoy", "set": {"R": {"axis": "right", "transform": "level"}}})
            >>> [(s["label"], s["axis"], s["transform"]) for s in g.plot().series]
            [('Y', 'left', 'yoy'), ('R (오른쪽)', 'right', 'level')]
        """
        from . import look as L
        g = GraphObject(self, name, series, kind=kind, title=title, start=start, end=end, look=look)
        g.look = L.check(self, g._columns(), kind, g.look)
        self._bounds(start, end)
        if g.look:
            g.plot()                           # 그릴 수 없는 모양은 만들 때 알린다
        self._objects.pop(name.lower(), None)
        return self._register(g)

    def group(self, name: str, *members) -> GroupObject:
        """그룹 객체 — 시리즈·식 여럿에 붙인 이름(D76). 구성원을 주면 그것으로 정하고(있으면 바꾼다), 주지 않으면 있는 그룹을 돌려준다.

        구성원은 시리즈 이름이나 식(`dlog(Y)`)이고, 목록 하나로 줘도 된다. 값은 갖지 않는다 — 시리즈가 바뀌면 따라간다.

        오류
            ValueError: 계산할 수 없는 구성원, 같은 구성원이 두 번, 그 이름이 시리즈이거나 다른 종류의 객체, 없는 그룹을 구성원 없이

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> wf.group("g_dem", "CN", "I", "dlog(Y)").members
            ['CN', 'I', 'dlog(Y)']
            >>> wf.obj("g_dem").kind
            'group'
        """
        items = []
        for m in members:
            items += [str(x) for x in m] if isinstance(m, (list, tuple)) else [str(m)]
        items = [x.strip() for x in items if str(x).strip()]
        low = name.lower()
        if not items:
            if low in self._objects and isinstance(self._objects[low], GroupObject):
                return self._objects[low]
            raise ValueError(f"그룹 '{name}'이(가) 없습니다 — 만들려면 구성원을 주세요: wf.group('{name}', 'Y', 'CN')")
        seen = set()
        for x in items:
            key = x.replace(" ", "").lower()
            if key in seen:
                raise ValueError(f"그룹 구성원이 두 번 나옵니다: {x}")
            seen.add(key)
            try:
                self._eval_series(x)
            except Exception as e:  # noqa: BLE001 — 없는 시리즈·틀린 식
                raise ValueError(f"그룹 구성원 {x!r}을(를) 계산할 수 없습니다: {e}") from None
        old = self._objects.get(low)
        if old is not None and not isinstance(old, GroupObject):
            raise ValueError(f"'{name}'은(는) {old.kind} 객체입니다.")
        g = GroupObject(self, name, items)
        self._objects.pop(low, None)
        return self._register(g)

    def table(self, name: str, data, title: str = None) -> TableObject:
        """표 객체(DataFrame·출력 객체·방정식 등)."""
        t = TableObject(self, name, data, title=title)
        self._objects.pop(name.lower(), None)
        return self._register(t)

    def text(self, name: str, md: str = None) -> TextObject:
        """메모 객체 — Markdown 글 하나(분석의 설명·판단·할 일). 워크파일과 함께 저장된다.

        md를 주면 그 글로 쓰고(있으면 바꾼다), 주지 않으면 있는 메모를 돌려준다(없으면 빈 메모를 만든다).

        오류
            ValueError: 그 이름이 시리즈이거나 다른 종류의 객체임

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> wf.text("memo", "# 메모\\n\\n소비함수는 2SLS로 추정했다.").md.splitlines()[0]
            '# 메모'
            >>> wf.obj("memo").kind
            'text'
        """
        obj = self._get_or_new(name, TextObject)
        if md is not None:
            obj.md = str(md)
        return obj

    def refresh(self, *names, series: bool = False):
        """낡은 결과를 다시 계산한다 — 낡은 식을 다시 추정하고, 그것을 쓰는 풀이까지 다시 푼다.

        두 단계 오차수정모형(ecm)은 단기식의 글에 장기 계수의 값이 들어 있어, 장기 계수까지 새로 하려면 ecm을 다시 부른다.

        설정은 처음 계산할 때의 것이다: 추정법 · 표본 · 공분산 · 가중치 · 도구변수, 풀이의 구간 · 방식 · 시나리오, 전망의 외생 채우기 규칙.
        워크파일의 지금 표본은 쓰지 않는다(지금 표본으로 하려면 다시 ls·solve). 하나가 안 되어도 나머지는 한다. 다만 식을 다시 추정하지
        못하면 그 식을 쓰는 모형은 풀지 않는다.

        매개변수
            *names: 식 · 모형(그 모형의 낡은 풀이 모두) · '모형:시나리오' — 없으면 낡은 것 모두
            series: True면 식(genr)으로 만든 시리즈 가운데 지금 재료와 맞지 않는 것도 만든 식으로 다시 만든다

        돌려주는 것
            RefreshResult — .done(다시 계산한 것 · 앞뒤) · .failed(못 한 것과 까닭) · .left(아직 낡은 것) · .series(재료와 맞지 않는 시리즈)

        오류
            ValueError: 모르는 이름 · 아직 추정하거나 풀지 않은 것

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> eq_i = wf.equation("eq_i").ls("I c Y(-1) R")
            >>> eq_cn = wf.equation("eq_cn").tsls("CN c Y CN(-1) @inst G R CN(-1) Y(-1)")
            >>> m = wf.model("toy").merge(eq_i, eq_cn).append("Y = CN + I + G")
            >>> _ = m.solve("2010Q1", "2019Q4")
            >>> _ = wf.genr("R = R + 0.5*@d(2015Q1)")
            >>> [x["object"] for x in wf.stale()]
            ['eq_i', 'eq_cn', 'toy']
            >>> r = wf.refresh()
            >>> r.text(), wf.stale()
            ('식 2 · 풀이 1 다시 계산', [])

        관련: stale
        """
        from .refresh import refresh
        return refresh(self, names, series=series)

    def rename(self, old: str, new: str) -> dict:
        """시리즈나 객체의 이름을 바꾸고, 그 이름을 쓰는 것을 모두 함께 바꾼다 — 값과 추정 결과는 그대로이고 이름만 바뀐다.

        시리즈면 식(계수 이름까지) · 항등식 · 시나리오 · 풀이 결과 시리즈(CP_0 …) · 그룹 · 그래프 · 시스템 · VAR 가, 식이면 그것을 쓰는 모형이
        함께 바뀐다. 메모와 제목 · 설명의 글은 바꾸지 않는다.

        매개변수
            old: 지금 이름(대소문자는 가리지 않는다)
            new: 새 이름 — 영문자 · 숫자 · 밑줄

        돌려주는 것
            {old, new, kind, renamed: [[옛 이름, 새 이름] …], changed: 함께 바뀐 객체, texts: 옛 이름이 나오는 메모}

        오류
            ValueError: 없는 이름 · 이미 쓰는 이름 · 함수 이름 · 풀이 결과 시리즈나 시나리오(따로 바꿀 수 없다) — 아무것도 바뀌지 않는다

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> eq = wf.equation("eq_i").ls("I c Y(-1) R")
            >>> wf.rename("R", "RATE")["changed"]
            [{'kind': 'equation', 'name': 'eq_i'}]
            >>> eq.spec, list(eq.coefs.index), wf.stale()
            ('I c Y(-1) RATE', ['const', 'Y(-1)', 'RATE'], [])
        """
        from .rename import rename
        return rename(self, old, new)

    def compare(self, other) -> dict:
        """다른 워크파일과 견준다 — 한쪽에만 있는 것, 값이 다른 시리즈, 설정이나 계수가 다른 식, 구성이 다른 모형. 이 워크파일이 a, 다른 쪽이 b.

        이름으로 짝을 짓고 같은 기간끼리 견준다. 상대 차이가 1e-9보다 작으면 같은 것으로 본다(컴퓨터마다 끝자리가 다를 수 있다).

        매개변수
            other: 워크파일이나 .equion 파일의 경로

        돌려주는 것
            {equal, file, series, results, objects, equations, models, others} — series 와 results 는 {only_a, only_b, same, diff}

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> _ = wf.equation("eq_i").ls("I c Y(-1) R")
            >>> other = eqn.datasets.load("toy_q")
            >>> _ = other.equation("eq_i").ls("I c Y(-1)")
            >>> r = wf.compare(other)
            >>> r["series"]["same"], [x["settings"][0]["b"] for x in r["equations"]]
            (10, ['I c Y(-1)'])
        """
        from .compare import compare
        if isinstance(other, str):
            from . import eqfile
            other = eqfile.read(other)
        return compare(self, other)

    def stale(self) -> List[dict]:
        """낡은 결과 — 추정하거나 푼 뒤에 쓴 자료 · 식 · 시나리오가 바뀐 것들. 저절로 다시 계산하지 않는다.

        돌려주는 것
            [{object, kind('equation' · 'solution'), scenario(풀이면), detail(한 문장)}] — 없으면 []

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> _ = wf.equation("eq_i").ls("I c Y(-1) R")
            >>> wf["R"] = wf["R"] + 0.1
            >>> [(x["object"], x["kind"]) for x in wf.stale()]
            [('eq_i', 'equation')]

        관련: refresh
        """
        from .eqfile import stale
        return stale(self)

    def objects(self) -> TableOutput:
        """워크파일 객체 목록 표(종류·이름·요약, 시리즈 수 포함).

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> _ = wf.equation("eq_i").ls("I c Y(-1) R")
            >>> t = wf.objects()
            >>> "eq_i" in t.text()
            True
        """
        rows = []
        for o in self._objects.values():
            if isinstance(o, EquationObject):
                info = f"{o.eq.method.upper()} {o.eq.dependent_var}" if o.eq else "(추정 전)"
            elif isinstance(o, ModelObject):
                info = f"방정식 {len(o._eq_names)} · 항등식 {len(o._identities)} · 시나리오 {len(o._scenarios)}"
            elif isinstance(o, GraphObject):
                info = " ".join(o.series)
            elif isinstance(o, SystemObject):
                info = f"식 {len(o._lines)}" + (f" · {o.method}" if o.method else " · (추정 전)")
            elif isinstance(o, (VARObject, VECMObject)):
                info = " ".join(o.series)
            elif isinstance(o, TextObject):
                info = next((ln.strip() for ln in o.md.splitlines() if ln.strip()), "(빈 메모)")[:60]
            else:
                info = f"{o.frame.shape[0]}×{o.frame.shape[1]}"
            rows.append({"이름": o.name, "종류": o.kind, "내용": info})
        df = pd.DataFrame(rows, columns=["이름", "종류", "내용"])
        s = self.smpl()
        return TableOutput(df, title=f"워크파일 {self.name}", index=False, name=f"{self.name}_objects",
                           head=[f"{_FREQ_LABEL[self.freq]} · {self._label(self.index[0])}~{self._label(self.index[-1])}"
                                 f" · 시리즈 {len(self.data.columns)} · smpl {s[0]}~{s[1]}"])

    def show(self):
        """워크파일 요약(시리즈·객체 목록)을 보인다."""
        spool.show(self.objects())

    # ------------------------------------------------------------------
    # 저장 / 복원
    # ------------------------------------------------------------------
    def _dump_objects(self):
        """객체 → (JSON 목록, 잔차 {방정식 이름: Series}) — .equion 파일과 옛 .eqw 폴더가 함께 쓴다."""
        objs, resid = [], {}
        for o in self._objects.values():
            if isinstance(o, EquationObject):
                d = {"type": "equation", "name": o.name, "spec": o.spec}
                if o.eq is not None and o.inputs:
                    d["inputs"] = o.inputs
                if o.origin:
                    d["origin"] = dict(o.origin)
                d["saved"] = o.eq.to_saved() if o.eq else None
                if o.eq is not None and o.eq.residuals is not None:
                    resid[o.name] = o.eq.residuals
                objs.append(d)
            elif isinstance(o, ModelObject):
                d = {"type": "model", "name": o.name, "equations": list(o._eq_names),
                     "identities": list(o._identities), "active": o._active,
                     "scenarios": [_scenario_to_json(s, self) for s in o._scenarios.values()]}
                if o._solved:
                    d["solved"] = [dict(r) for r in o._solved.values()]
                objs.append(d)
            elif isinstance(o, (SystemObject, VARObject, VECMObject)):
                objs.append(o.to_json())
            elif isinstance(o, GraphObject):
                objs.append({"type": "graph", "name": o.name, "series": o.series, "kind": o.chart,
                             "title": o.title, "start": _s(o.start), "end": _s(o.end), **({"look": o.look} if o.look else {})})
            elif isinstance(o, TableObject):
                objs.append({"type": "table", "name": o.name, "title": o.title,
                             "frame": json.loads(o.frame.to_json(orient="split", date_format="iso"))})
            elif isinstance(o, TextObject):
                objs.append({"type": "text", "name": o.name, "md": o.md})
            elif isinstance(o, GroupObject):
                objs.append({"type": "group", "name": o.name, "members": list(o.members)})
        return objs, resid

    def save(self, path: str = None, force: bool = False) -> str:
        """워크파일을 `.equion` 파일 하나로 저장한다 — 시리즈·표본·메타데이터·페이지와 방정식(계수·잔차)·모델·시나리오·풀이 결과·
        시스템·VAR·VECM·그래프·표·메모. 다시 열면 재추정 없이 그대로 돌아온다(D69 — 글 파일, JSON).

        `.eqw`로 끝나는 경로를 주면 옛 폴더 형식(`.eqw/`)으로 쓴다. 이 워크파일을 그 파일에서 연 뒤 다른 쪽(Lectern·Claude·
        터미널)이 그 파일을 고쳤으면 덮어쓰지 않는다(ConflictError — force=True면 덮어쓴다).

        매개변수
            path: 파일 경로(확장자가 없으면 .equion을 붙인다, 기본: 워크파일 이름) · `.eqw`로 끝나면 폴더
            force: 다른 쪽이 고친 파일도 덮어쓴다

        돌려주는 것
            저장한 경로

        오류
            ConflictError: 연 뒤 다른 쪽이 그 파일을 고쳤음 · ValueError: 기간이 이어지지 않음·경로가 폴더(.equion)나 파일(.eqw)임 ·
            ProjectBusy: 다른 쪽이 그 파일을 쓰는 중이라 기다렸지만 끝나지 않음

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> _ = wf.equation("eq_i").ls("I c Y(-1) R")
            >>> wf.save("doc_save")
            'doc_save.equion'
            >>> eqn.wfopen("doc_save.equion").obj("eq_i").coefs.round(2).tolist()
            [4.48, 0.15, -0.96]

        관련: wfopen · docs/reference/formats.md
        """
        from . import eqfile
        out = path or self.name
        bare = out.rstrip("/\\")
        if bare.lower().endswith((EXT, *LEGACY_EXTS)) or \
                (os.path.isdir(bare) and os.path.isfile(os.path.join(bare, "workfile.json"))):
            return self._save_folder(bare)
        if not bare.lower().endswith(eqfile.EXT):
            bare += eqfile.EXT
        eqfile.write(self, bare, force=force)
        record_output(bare, "workfile")
        say(f"[{self.name}] 저장 → {bare} (시리즈 {len(self.data.columns)} · 객체 {len(self._objects)}"
            f" · revision {self._source['revision']})")
        return bare

    def _save_folder(self, out: str) -> str:
        """옛 폴더 형식(.eqw/ — workfile.json + data.npz + residuals.npz + pages/)."""
        if os.path.exists(out) and not os.path.isdir(out):
            raise ValueError(f"저장 경로 {out}이(가) 파일입니다 — .eqw 워크파일은 폴더로 저장합니다. 다른 경로를 주세요")
        os.makedirs(out, exist_ok=True)
        write_frame(out, "data", self.data)
        objs, resid = self._dump_objects()
        if resid:
            write_frame(out, "residuals", pd.DataFrame(resid))
        manifest = {
            "format": FORMAT, "format_version": FORMAT_VERSION, "engine_version": ENGINE_VERSION,
            "saved_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "name": self.name, "freq": self.freq,
            "smpl": [_s(p) for p in self._smpl] if self._smpl else None,
            "indicators": dict(self._data.indicators),
            "objects": objs,
            "metadata": {k: dict(v) for k, v in self._meta.items()},
            "results": dict(sorted(self._results.items())),
            "pages": sorted(self._pages),
        }
        for key, pg in self._pages.items():
            quiet(pg._save_folder, os.path.join(out, "pages", key + EXT))
        _write_json(os.path.join(out, "workfile.json"), _jsonable(manifest))
        record_output(out, "workfile")
        say(f"[{self.name}] 저장 → {out} (시리즈 {len(self.data.columns)} · 객체 {len(objs)})")
        return out

    @staticmethod
    def load(path: str) -> "Workfile":
        """저장한 워크파일(.equion 파일 · 옛 .eqw 폴더)을 연다 — 보통은 `eqn.wfopen(path)`를 쓴다.

        복원하지 못한 객체(망가진 정의 등)는 건너뛰고 경고한다.

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> p = wf.save("doc_load")
            >>> eqn.Workfile.load(p).name
            'toy_q'

        관련: wfopen · save
        """
        if os.path.isfile(path):
            from . import eqfile
            wf = eqfile.read(path)
            record_input(path, "workfile")
            say(f"[{wf.name}] 열기 {path} (시리즈 {len(wf.data.columns)} · 객체 {len(wf._objects)}"
                + (f" · 페이지 {len(wf._pages)}" if wf._pages else "") + f" · revision {wf._source['revision']})")
            return wf
        man = _read_json(os.path.join(path, "workfile.json"))
        if man.get("format") not in (FORMAT, *LEGACY_FORMATS):
            raise ValueError(f"워크파일 형식이 아닙니다: {path}")
        record_input(path, "workfile")
        df = read_frame(path, "data")
        if df is None:
            raise ValueError(f"워크파일 자료(data.npz)가 없습니다: {path}")
        pages = {key: quiet(Workfile.load, os.path.join(path, "pages", key + EXT)) for key in man.get("pages") or []}
        wf = Workfile._from_parts(df, man["freq"], man["name"], indicators=man.get("indicators"), smpl=man.get("smpl"),
                                  objects=man.get("objects", []), resid=read_frame(path, "residuals"),
                                  metadata=man.get("metadata"),
                                  results=man.get("results") if "results" in man else None, pages=pages)
        say(f"[{wf.name}] 열기 {path} (시리즈 {len(wf.data.columns)} · 객체 {len(wf._objects)}"
            + (f" · 페이지 {len(wf._pages)}" if wf._pages else "") + ")")
        return wf

    @staticmethod
    def _from_parts(df: pd.DataFrame, freq: str, name: str, indicators: dict = None, smpl=None, objects=(),
                    resid: pd.DataFrame = None, metadata: dict = None, results: dict = None, pages: dict = None,
                    log: list = None) -> "Workfile":
        """저장한 조각 → 워크파일(.equion 파일과 옛 .eqw 폴더가 함께 쓴다). 망가진 객체는 건너뛰고 경고한다.

        results가 None이면 결과 시리즈를 적어 두기 전(0.9.0까지)의 워크파일 — 그 판이 쓸 수 있던 이름을 결과로 본다."""
        wf = _from_frame(df, freq, name, check=False)
        wf._data._indicators = dict(indicators or {})
        if smpl:
            a, b = smpl
            wf._smpl = (parse_period(a, wf.freq) if a else None, parse_period(b, wf.freq, end=True) if b else None)
        models, skipped = [], []
        for d in objects or []:
            try:
                wf._restore_object(d, resid, models)
            except Exception as e:  # noqa: BLE001 — 객체 하나가 망가져도 워크파일은 연다
                skipped.append(f"{d.get('type')} {d.get('name')}: {str(e)[:120]}")
                wf._objects.pop(str(d.get("name", "")).lower(), None)
        for d in models:
            try:
                wf._restore_model(d)
            except Exception as e:  # noqa: BLE001
                skipped.append(f"model {d.get('name')}: {str(e)[:120]}")
                wf._objects.pop(str(d.get("name", "")).lower(), None)
        if skipped:
            from ..log import workfile as _wlog
            _wlog.warning("[WARN] 복원하지 못한 객체(건너뜀):\n  " + "\n  ".join(skipped))
        order = [str(d.get("name", "")).lower() for d in objects or []]       # 모델을 뒤에 되살려도 차례는 저장한 대로
        wf._objects = {k: wf._objects[k] for k in sorted(wf._objects, key=lambda k: order.index(k) if k in order else len(order))}
        wf._meta = {k: dict(v) for k, v in (metadata or {}).items()}
        if results is not None:
            wf._results = {str(k).lower(): str(v) for k, v in results.items()}
        else:
            wf._results = _legacy_results(wf)
        from . import joint
        joint.link(wf)                                     # 옛 파일 — 어디서 나온 식인지 이름과 꼴로 잇는다
        for key, pg in (pages or {}).items():
            pg._parent = wf
            wf._pages[key] = pg
        wf._log = list(log or [])
        return wf

    def _restore_model(self, d: dict):
        m = self._register(ModelObject(self, d["name"]))
        m._eq_names = list(d.get("equations", []))
        m._identities = list(d.get("identities", []))
        m._scenarios = {}
        for sd in d.get("scenarios", []):
            m._scenarios[sd["name"].lower()] = _scenario_from_json(m, sd, self)
        if "baseline" not in m._scenarios:
            m._scenarios["baseline"] = ScenarioObject(m, "baseline", "_0")
        m._active = d.get("active", "baseline")
        m._solved = {str(r["scenario"]).lower(): dict(r) for r in d.get("solved") or []
                     if isinstance(r, dict) and r.get("scenario")}
        return m


class SeasonalResult:
    """wf.seas(...) 결과: .table(DataFrame — 실측·계절·추세·불규칙·조정)·.output()·.graph()·.show()."""

    def __init__(self, wf, series, method, model, table):
        self._wf, self.series, self.method, self.model, self.table = wf, series, method, model, table

    def __repr__(self):
        return f"<계절조정 {self.series}: {self.method}·{self.model} · {len(self.table)}기>"

    def output(self) -> TableOutput:
        """실측·계절·추세·불규칙·조정 표."""
        df = self.table.copy()
        df.index = pd.Index([self._wf._label(i) for i in df.index], name="기간")
        return TableOutput(df, title=f"{self.series} 계절조정({self.method}, {self.model})", name=f"{self.series}_seas")

    def graph(self):
        """실측·조정·추세 그림(GraphOutput)."""
        from .output import GraphOutput
        return GraphOutput(self.table[["실측", "조정", "추세"]], title=f"{self.series} 계절조정", name=f"{self.series}_seas_g")

    def show(self):
        """결과 표를 보인다."""
        spool.show(self.output())

    def _repr_html_(self):
        return self.output().html()


# ---------------------------------------------------------------------------
# 만들기 / 열기
# ---------------------------------------------------------------------------
def _legacy_results(wf: Workfile) -> Dict[str, str]:
    """옛 워크파일에서 풀이 결과로 볼 시리즈 — 시리즈 X가 있고 X + 시나리오 별칭(또는 control의 '_C')인 이름."""
    suffixes = {"_C"}
    for o in wf._objects.values():
        if isinstance(o, ModelObject):
            suffixes.update(sc.alias for sc in o._scenarios.values())
    cols = {str(c).lower() for c in wf.data.columns}
    out = {}
    for c in wf.data.columns:
        low = str(c).lower()
        for suf in suffixes:
            if low.endswith(suf.lower()) and len(low) > len(suf) and low[:-len(suf)] in cols:
                out[low] = "옛 워크파일의 풀이 결과"
                break
    return out


def _from_frame(df: pd.DataFrame, freq: str, name: str, check: bool = True) -> Workfile:
    def build():
        wt = WorkTable(name=name, freq=freq, register=False)
        d = Data()
        d.data = df
        d.metadata = {"loaded_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                      "n_rows": len(df), "n_cols": len(df.columns), "columns": list(df.columns),
                      "index_name": df.index.name or "N/A"}
        wt.set_data(d, check_freq=check)
        return wt
    return Workfile(quiet(build), name)


def wfcreate(name: str, freq: str, start, end) -> Workfile:
    """빈 워크파일을 만든다(모의 실험·가정 경로 만들기).

    매개변수
        name: 워크파일 이름(저장할 때 기본 파일 이름)
        freq: 주기 'Q'(분기) · 'M'(월) · 'A'(연)
        start, end: 처음·끝 기간('2000Q1' · '2000M1' · '2000')

    돌려주는 것
        Workfile — 시리즈 없음, 표본은 전체 기간.

    오류
        ValueError: 시점 표기가 주기와 맞지 않거나 start > end

    예
        >>> sim = eqn.wfcreate("sim", "Q", "2020Q1", "2021Q4")
        >>> sim["X"] = 1.0
        >>> sim.freq, len(sim.data), sim.smpl()
        ('Q', 8, ('2020Q1', '2021Q4'))

    관련: wfopen · datasets.load
    """
    f = normalize_freq(freq)
    p0, p1 = parse_period(start, f), parse_period(end, f, end=True)
    if p0 > p1:
        raise ValueError(f"시작({start})이 끝({end})보다 뒤입니다")
    idx = period_starts(p0, p1, f)
    df = pd.DataFrame(index=pd.DatetimeIndex(idx, name="date"))
    wf = _from_frame(df, f, name, check=False)
    say(f"[{name}] 새 워크파일 — {_FREQ_LABEL[f]} {format_period(p0, f)}~{format_period(p1, f)} ({len(idx)}기)")
    return apply_default_smpl(wf)


def wfopen(path: str, freq: str = None, name: str = None) -> Workfile:
    """워크파일 열기 — 데이터 파일(xlsx·csv), 저장한 워크파일(`.equion` 파일, 옛 `.eqw/`·`.mmw/` 폴더), 옛 Work Table 번들(`.wt/`).

    데이터 파일은 첫 열을 날짜(2000-01-01)나 기간 라벨(2000Q1 · 2000M3 · 2000-03 · 2000)로 읽고 주기를 추론한다.
    빠진 기간은 빈 행(NaN)으로 채우고, 같은 날짜가 두 번이면 오류다. 저장한 워크파일은 재추정 없이 그대로 돌아온다.

    매개변수
        path: 파일(데이터·`.equion`) 또는 `.eqw` 폴더 경로 — 확장자 없이 주면 `.equion`·`.eqw`를 차례로 찾는다
        freq: 주기를 직접 정할 때 'Q' · 'M' · 'A'
        name: 워크파일 이름(기본: 파일 이름)

    돌려주는 것
        Workfile

    오류
        FileNotFoundError: 파일이 없음 · ValueError: 날짜 열을 읽지 못하거나 주기를 추론하지 못함

    예
        >>> wf = eqn.wfopen(eqn.datasets.path("toy_q"))
        >>> wf.freq, wf.smpl()
        ('Q', ('1970Q1', '2019Q4'))

    관련: wfcreate · Workfile.save · Workfile.read
    """
    p = path.rstrip("/\\")
    from .eqfile import EXT as _NEW_EXT
    if os.path.isfile(p) and p.lower().endswith(_NEW_EXT):
        return apply_default_smpl(Workfile.load(p))
    if not os.path.exists(p) and os.path.isfile(p + _NEW_EXT):
        return apply_default_smpl(Workfile.load(p + _NEW_EXT))
    if os.path.isdir(p) and os.path.exists(os.path.join(p, "workfile.json")):
        return apply_default_smpl(Workfile.load(p))
    for ext in (EXT, *LEGACY_EXTS):
        if not os.path.isdir(p) and os.path.isdir(p + ext):
            return apply_default_smpl(Workfile.load(p + ext))
    if (os.path.isdir(p) and os.path.exists(os.path.join(p, "worktable.json"))) or \
            (not os.path.exists(p) and os.path.isdir(p + ".wt")):
        return apply_default_smpl(_from_worktable(p if os.path.isdir(p) else p + ".wt", name))
    data = quiet(Data, p)
    if not isinstance(data.data.index, pd.DatetimeIndex):
        raise ValueError(f"첫 열을 날짜·기간으로 읽지 못했습니다(예: 2000-01-01 · 2000Q1 · 2000M3 · 2000): {p}")
    if len(data.data) == 0:
        raise ValueError(f"자료 행이 없습니다: {p}")
    f = normalize_freq(freq) if freq else infer_freq_code(data.data.index, allow_gaps=True)
    if f is None:
        raise ValueError("데이터 주기를 추론하지 못했습니다 — freq='Q'|'M'|'A' 로 지정하세요.")
    from ..data.periods import regularize
    frame = regularize(data.data, f)          # 기간 첫날 · 빠진 기간은 빈 행
    added = len(frame) - len(data.data)
    nm = name or os.path.splitext(os.path.basename(p))[0]
    wf = _from_frame(frame, f, nm, check=True)
    wf._wt.data.file_path = p
    record_input(p, "data")
    say(f"[{nm}] 열기 {os.path.basename(p)} — {_FREQ_LABEL[f]} "
        f"{wf._label(wf.index[0])}~{wf._label(wf.index[-1])} · 시리즈 {len(wf.data.columns)}"
        + (f" · 빠진 기간 {added}개는 빈 칸으로" if added else ""))
    return apply_default_smpl(wf)


def _from_worktable(path: str, name: str = None, allow_pickle: bool = False) -> Workfile:
    """옛 Work Table 번들(또는 allow_pickle=True면 레거시 pickle) → 워크파일(방정식 eq_<목표변수>, 모델 1개)."""
    wt = quiet(WorkTable.load, path, False, False, allow_pickle)
    record_input(path, "worktable")
    return _from_wt(wt, name)


def _from_wt(wt: WorkTable, name: str = None) -> Workfile:
    wf = Workfile(wt, name or wt.name)
    m = wf._register(ModelObject(wf, wt.name if _NAME_RE.match(wt.name) and wt.name not in wf else "model1"))
    for eq in wt.equations:
        base = f"eq_{eq.target.lower()}"
        nm, k = base, 2
        while nm in wf._objects:
            nm, k = f"{base}_{k}", k + 1
        obj = wf._register(EquationObject(wf, nm))
        obj._adopt(eq, eq.original_input or eq.equation_str, loud=False)
        m._eq_names.append(nm)
    m._identities = list(wt.identity_strings)
    say(f"[{wf.name}] Work Table 번들 가져오기 — 방정식 {len(wt.equations)} · 항등식 {len(m._identities)} → 모델 {m.name}")
    return wf


# ---------------------------------------------------------------------------
# 보조
# ---------------------------------------------------------------------------
def _s(v):
    return None if v is None else str(v)


def _rename_vars(node, mapping):
    if isinstance(node, ir.Var):
        return ir.Var(mapping.get(node.name, node.name), node.lag)
    if isinstance(node, (ir.Const, ir.Coef)):
        return node
    if isinstance(node, ir.Neg):
        return ir.Neg(_rename_vars(node.arg, mapping))
    if isinstance(node, ir.Bin):
        return ir.Bin(node.op, _rename_vars(node.a, mapping), _rename_vars(node.b, mapping))
    if isinstance(node, ir.Func):
        return ir.Func(node.name, _rename_vars(node.arg, mapping))
    raise TypeError(node)


def _eval_scalar(node, arrays, t, T) -> float:
    def ev(n):
        if isinstance(n, ir.Const):
            return n.value
        if isinstance(n, ir.Var):
            r = t + n.lag
            return float(arrays[n.name][r]) if 0 <= r < T else math.nan
        if isinstance(n, ir.Neg):
            return -ev(n.arg)
        if isinstance(n, ir.Bin):
            a, b = ev(n.a), ev(n.b)
            try:
                if n.op == "+":
                    return a + b
                if n.op == "-":
                    return a - b
                if n.op == "*":
                    return a * b
                if n.op == "/":
                    return a / b
                return math.pow(a, b)
            except (ZeroDivisionError, ValueError, OverflowError):
                return math.nan
        if isinstance(n, ir.Func):
            v = ev(n.arg)
            try:
                return ir._SCALAR_FUNCS[n.name](v)
            except (ValueError, OverflowError):
                return math.nan
        raise TypeError(n)
    return ev(node)


def _period_run(s: pd.Series, freq: str) -> Optional[dict]:
    """기간이 빠짐없이 이어진 시리즈 → {"start": "2010Q1", "values": [...]}(한 줄로 읽힌다). 아니면 None."""
    if not len(s) or not isinstance(s.index, pd.DatetimeIndex):
        return None
    try:
        p0, p1 = format_period(s.index[0], freq), format_period(s.index[-1], freq)
        full = pd.DatetimeIndex(period_starts(parse_period(p0, freq), parse_period(p1, freq, end=True), freq))
    except (ValueError, TypeError, KeyError):
        return None
    if len(full) != len(s) or not (full == s.index).all():
        return None
    return {"start": p0, "values": [float(v) for v in s.to_numpy(dtype=float)]}


def _path_json(path, wf: Workfile):
    """시나리오 경로(Series·dict·스칼라) → JSON. 기간이 이어진 Series는 {"start", "values"}, 아니면 날짜별 {"series"}."""
    if isinstance(path, pd.Series):
        s = path.dropna()
        run = _period_run(s, wf.freq)
        if run is not None:
            return run
        return {"series": {str(pd.Timestamp(k).date()) if isinstance(k, (pd.Timestamp, np.datetime64)) else str(k): float(v)
                           for k, v in s.items()}}
    if isinstance(path, dict):
        return {"dict": {str(k): float(v) for k, v in path.items()}}
    if isinstance(path, (list, tuple)) and len(path) == 2:
        return {"range": [_s(path[0]), _s(path[1])]}
    if path is True or path is None:
        return {"all": True}
    return {"scalar": float(path)}


def _path_from_json(d, freq: str = None):
    if "start" in d and "values" in d and freq:              # 기간이 이어진 경로(.equion — 0.10부터)
        vals = [np.nan if v is None else float(v) for v in d["values"]]
        if not vals:
            return pd.Series([], index=pd.DatetimeIndex([]), dtype=float)
        p0 = parse_period(d["start"], freq)
        return pd.Series(vals, index=pd.DatetimeIndex(period_starts(p0, p0 + (len(vals) - 1), freq)), dtype=float)
    if "series" in d:
        from ..data.periods import parse_dates
        items = d["series"]
        idx = parse_dates(list(items))           # ISO 날짜·기간 라벨('2010Q1') → 기간 첫날(pandas 시간 API를 직접 쓰지 않는다)
        return pd.Series(list(items.values()), index=idx if idx is not None else list(items), dtype=float)
    if "dict" in d:
        return dict(d["dict"])
    if "range" in d:
        return tuple(d["range"])
    if "all" in d:
        return True
    return d["scalar"]


def _scenario_to_json(so: ScenarioObject, wf: Workfile) -> dict:
    sc = so._sc
    return {
        "name": so.name, "alias": so.alias,
        "overrides": {k: _path_json(v, wf) for k, v in sc.exo_overrides.items()},
        "excludes": {k: _path_json(v, wf) for k, v in sc.excludes.items()},
        "add_factors": {k: _path_json(v, wf) for k, v in sc.add_factors.items()},
        "add_factor_inits": [[v, _s(b), h] for v, b, h in sc.add_factor_inits],
        "shocks": [[v, val, _s(a), _s(b), k] for v, val, a, b, k in sc.shocks],
        "controls": [[t, i, _path_json(p, wf)] for t, i, p in sc.controls],
        "residual_af": bool(getattr(sc, "residual_af", False)),
    }


def _scenario_from_json(m: ModelObject, d: dict, wf: Workfile) -> ScenarioObject:
    so = ScenarioObject(m, d["name"], d["alias"])
    sc = so._sc
    sc.exo_overrides = {k: _path_from_json(v, wf.freq) for k, v in d.get("overrides", {}).items()}
    sc.excludes = {k: _path_from_json(v, wf.freq) for k, v in d.get("excludes", {}).items()}
    sc.add_factors = {k: _path_from_json(v, wf.freq) for k, v in d.get("add_factors", {}).items()}
    sc.add_factor_inits = [tuple(x) for x in d.get("add_factor_inits", [])]
    sc.shocks = [tuple(x) for x in d.get("shocks", [])]
    sc.controls = [(t, i, _path_from_json(p, wf.freq)) for t, i, p in d.get("controls", [])]
    sc.residual_af = bool(d.get("residual_af", False))
    return so
