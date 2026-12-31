#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VAR·VECM 객체 (DECISIONS D23).

    v = wf.var("v1", ["dlog(Y)", "dlog(CN)"], lags=2)              # 이름·식 모두 가능, trend 'n'·'c'·'ct'
    v.lag_order(8).show(); v.granger("dlog(CN)", "dlog(Y)")
    v.irf(12)  → DataFrame(열 = (반응, 충격)), v.fevd(12), v.forecast(8), v.stability()
    k = wf.vecm("k1", ["RL", "R"], lags_diff=1, rank=1, deterministic="ci")
    k.irf(12); k.fevd(12); k.stability()                            # 수준 VAR 로 바꿔 셈한다
    wf.model("m").merge(v)                                          # 추정 계수를 고정한 식으로 모델에

표본은 워크파일 smpl 안에서 모든 시리즈가 관측되는 가장 긴 연속 구간이다. 객체는 추정에 쓴 표본과 자료를 함께 갖고(D81) 파일에도 남긴다 — 그래서 자료나
파일의 표본이 바뀐 뒤에 열어도 결과가 그대로이고, 바뀐 자료로 다시 하는 것은 `.refresh()` 다.
"""

from typing import List, Optional, Sequence

import numpy as np
import pandas as pd

from ..stats import var as _var
from ..stats.result import TestResult
from . import joint
from .output import GraphOutput, TableOutput, say, spool


def _names(series) -> List[str]:
    return [s for s in series.split()] if isinstance(series, str) else [str(s) for s in series]


class _Base:
    def __init__(self, wf, name: str):
        self._wf, self.name = wf, name
        self.series: List[str] = []
        self.fit = None
        self.version = 0
        self.smpl: Optional[List[Optional[str]]] = None      # 추정할 때의 표본 [처음, 끝] — None 이면 전체
        self.inputs: Optional[str] = None                    # 추정에 쓴 자료의 지문(낡음 보기)
        self._used: Optional[pd.DataFrame] = None            # 추정에 쓴 자료(기간 × 시리즈)

    def _frame(self, series) -> pd.DataFrame:
        names = _names(series)
        if len(names) < 2:
            raise ValueError("VAR·VECM에는 시리즈가 둘 이상 필요합니다")
        low = [n.lower() for n in names]
        dup = sorted({n for n, l in zip(names, low) if low.count(l) > 1})
        if dup:
            raise ValueError(f"같은 시리즈가 두 번 있습니다: {dup}")
        return self._wf._test_frame(names)          # 표본 구간, 양끝 결측 제외, 안쪽 결측은 오류

    def _take(self, df: pd.DataFrame, fit) -> None:
        """추정이 된 뒤에 자료 · 표본 · 지문을 함께 바꾼다 — 추정이 실패하면 앞의 결과가 그대로 남는다. 나온 식의 계수도 새로."""
        self.series, self._used, self.fit = [str(c) for c in df.columns], df, fit
        self.smpl = joint.sample_of(self._wf)
        self.version += 1
        self.inputs = joint.fingerprint(self._wf, self)
        if self._wf._objects.get(self.name.lower()) is self:
            joint.sync(self)

    @property
    def _index(self) -> pd.DatetimeIndex:
        return self._used.index

    @property
    def _s0(self) -> int:
        """추정에 쓴 첫 기간의 자리(@trend 가 세는 수) — 파일의 기간이 앞으로 늘어도 맞게 그때그때 센다."""
        return joint.start_position(self._wf, self._index[0])

    @property
    def sample(self) -> List[str]:
        """추정에 쓴 기간 [처음, 끝] — 시차로 준 앞부분까지.

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> wf.var("v1", ["dlog(Y)", "R"], lags=2).sample
            ['1970Q2', '2019Q4']
        """
        self._require()
        return [self._wf._label(self._index[0]), self._wf._label(self._index[-1])]

    @property
    def equations(self) -> list:
        """모형에 넣으려고 만든 식들(방정식 객체) — 아직 만들지 않았으면 빈 목록."""
        return joint.derived(self._wf, self.name)

    def _sources(self) -> List[str]:
        """재료가 되는 이름들이 든 글 — 지문이 본다."""
        return list(self.series)

    def refresh(self):
        """지금 자료로 다시 추정한다 — 시차 · 결정항 · 표본은 처음 추정할 때의 것 그대로. 모형에 든 식의 계수도 함께 바뀐다.

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> v = wf.var("v1", ["dlog(Y)", "R"], lags=2)
            >>> _ = wf.model("m").merge(v)
            >>> wf["R"] = wf["R"] * 2
            >>> before = wf.obj("v1_eq1").coefs["(R).t(-1)"]
            >>> bool(abs(v.refresh().equations[0].coefs["(R).t(-1)"] * 2 - before) < 1e-12)
            True

        관련: Workfile.refresh
        """
        self._require()
        with joint.sampled(self._wf, self.smpl):
            return self.estimate(self.series, **self._settings(True))

    def make_equations(self) -> list:
        """추정 계수를 고정한 방정식 객체들(이름 객체이름_eq1 …) — 모델 merge가 쓴다. 이미 만들었으면 그 식의 계수만 새로 넣는다.

        식(dlog(Y) 등)으로 만든 VAR·VECM도 그 식을 종속변수로 쓴다. 이 객체를 다시 추정하면 식의 계수도 함께 바뀐다.

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> v = wf.var("v1", ["dlog(Y)", "R"], lags=2)
            >>> [o.eq.dependent_var for o in v.make_equations()]
            ['dlog(Y)', 'R']
            >>> _ = wf.smpl("1980Q1", "2019Q4")
            >>> k = wf.vecm("k1", ["RL", "R"], rank=1)
            >>> [o.eq.target for o in k.make_equations()]
            ['RL', 'R']
        """
        return joint.make_equations(self)

    # ---- 동학 -------------------------------------------------------------
    def _dynamics(self):
        """충격반응과 분산분해에 쓸 VAR 꼴 — VECM 은 수준 VAR 로 바꾼 것."""
        return self._require()

    def irf(self, periods: int = 10, orth: bool = True) -> pd.DataFrame:
        """충격반응 — 행 = 0…periods, 열 = (반응, 충격). orth=True면 촐레스키(변수 순서대로) 1 표준편차 충격, False면 단위 충격.
        VECM 은 수준의 반응이다 — 단위근이 있어 0 으로 돌아가지 않을 수 있다. 신뢰구간은 셈하지 않는다.

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> v = wf.var("v1", ["dlog(Y)", "R"], lags=2)
            >>> irf = v.irf(4)
            >>> irf.shape, float(irf[("dlog(Y)", "R")].iloc[0])
            ((5, 4), 0.0)
        """
        _steps(periods, 0, "periods")
        R = _var.irf(self._dynamics(), periods, orth)
        cols = pd.MultiIndex.from_product([self.series, self.series], names=["반응", "충격"])
        return pd.DataFrame(R.reshape(periods + 1, -1), index=pd.RangeIndex(periods + 1, name="기"), columns=cols)

    def irf_graph(self, impulse: str, periods: int = 10, orth: bool = True) -> GraphOutput:
        """한 충격에 대한 모든 변수의 반응 그림(GraphOutput)."""
        if impulse not in self.series:
            raise KeyError(f"{self.kind.upper()}에 없는 충격 변수 '{impulse}' (변수: {self.series})")
        df = self.irf(periods, orth).xs(impulse, axis=1, level="충격")
        return GraphOutput(df, title=f"{self.name}: {impulse} 충격의 반응", name=f"{self.name}_irf")

    def fevd(self, periods: int = 10) -> dict:
        """예측오차 분산분해 — {반응 변수: DataFrame(행 = 1…periods, 열 = 충격 변수, 행 합 = 1)}.

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> v = wf.var("v1", ["dlog(Y)", "R"], lags=2)
            >>> d = v.fevd(4)
            >>> float(d["dlog(Y)"].sum(axis=1).round(10).iloc[-1])
            1.0
        """
        _steps(periods, 1, "periods")
        D = _var.fevd(self._dynamics(), periods)
        idx = pd.RangeIndex(1, periods + 1, name="기")
        return {s: pd.DataFrame(D[i], index=idx, columns=self.series) for i, s in enumerate(self.series)}

    # ---- 저장 -------------------------------------------------------------
    def to_json(self) -> dict:
        """저장용 정의와 추정에 쓴 자료(dict) — 열 때 그 자료로 다시 추정하므로 자료나 파일의 표본이 바뀌었어도 결과가 같다."""
        d = {"type": self.kind, "name": self.name, "series": list(self.series), **self._settings(self.fit is not None)}
        if self.fit is not None:
            d["smpl"] = self.smpl
            if self.inputs:
                d["inputs"] = self.inputs
            d["sample"] = joint.span_to_json(self._wf, self._index)
            d["data"] = [[float(v) for v in self._used[c]] for c in self._used.columns]
        return d

    @classmethod
    def from_json(cls, wf, d):
        """저장한 것으로 되살린다(워크파일 열기가 쓴다). 자료를 함께 적지 않은 옛 파일은 지금 자료와 표본으로 다시 추정한다."""
        o = cls(wf, d["name"])
        keys = o._settings(False)
        if d.get(next(iter(keys))) is None:
            o.series = list(d.get("series") or [])
            return o
        opts = {k: d[k] for k in keys}
        if d.get("data") is None:
            o.estimate(d["series"], **opts)
            o.inputs = None                                # 지문은 풀이 결과의 이름까지 되살린 뒤에 만든다(joint.link)
            return o
        df = pd.DataFrame(np.column_stack([np.asarray(x, dtype=float) for x in d["data"]]), index=joint.span_from_json(wf, d["sample"]),
                          columns=list(d["series"]))
        o.series, o._used, o.fit = list(d["series"]), df, o._fit(df, **opts)
        o.smpl, o.inputs, o.version = d.get("smpl"), d.get("inputs"), 1
        return o

    def _require(self):
        if self.fit is None:
            raise RuntimeError(f"{self.kind} {self.name}이(가) 아직 추정되지 않았습니다")
        return self.fit

    def show(self):
        """계수 표를 보인다(`output()` 을 스풀에)."""
        spool.show(self.output())

    def _repr_html_(self):
        return self.output().html() if self.fit is not None else None

    def _lag(self, s: str, k: int) -> str:
        return f"({s}).t(-{k})"


def _steps(n, lo: int, what: str):
    if int(n) != n or n < lo:
        raise ValueError(f"{what}는 {lo} 이상의 정수여야 합니다(받은 값 {n})")


class VARObject(_Base):
    kind = "var"

    def _settings(self, fitted: bool = True) -> dict:
        f = self.fit if fitted else None
        return {"lags": f.p if f else None, "trend": f.trend if f else None}

    @staticmethod
    def _fit(df, lags, trend):
        return _var.fit_var(df.to_numpy(), int(lags), trend)

    def __repr__(self):
        return f"<VAR {self.name}: {' '.join(self.series)} · 시차 {self.fit.p if self.fit else '?'}>"

    def estimate(self, series, lags: int = 1, trend: str = "c"):
        """같은 객체를 다른 변수·시차로 다시 추정한다(보통은 wf.var가 부른다).

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> v = wf.var("v1", ["dlog(Y)", "R"], lags=2)
            >>> v.estimate(["dlog(Y)", "R"], lags=1).coefs.shape
            (3, 2)
        """
        if int(lags) != lags or lags < 1:
            raise ValueError(f"VAR 시차는 1 이상의 정수여야 합니다(받은 값 {lags}) — 시차 0과의 비교는 .lag_order()")
        df = self._frame(series)
        self._take(df, self._fit(df, lags, trend))
        f = self.fit
        say(f"[{self.name}] VAR({f.p}) 추정 — 변수 {f.k} · 관측치 {f.nobs} · AIC {f.info_criteria()['aic']:.4f}"
            + ("" if f.is_stable else " · ⚠ 불안정(근 모듈러스 ≥ 1)"))
        return self

    # ---- 결과 -------------------------------------------------------------
    def _reg_labels(self) -> List[str]:
        det = {"n": [], "c": ["c"], "ct": ["c", "@trend"]}[self.fit.trend]
        return det + [f"{s}(-{i})" for i in range(1, self.fit.p + 1) for s in self.series]

    @property
    def coefs(self) -> pd.DataFrame:
        """계수(행 = 회귀변수, 열 = 식)."""
        return pd.DataFrame(self._require().coefs, index=self._reg_labels(), columns=self.series)

    @property
    def stderrs(self) -> pd.DataFrame:
        """계수 표준오차(행 = 회귀변수, 열 = 식)."""
        f = self._require()
        se = np.sqrt(np.diag(f.cov_params)).reshape(f.k, -1).T
        return pd.DataFrame(se, index=self._reg_labels(), columns=self.series)

    @property
    def sigma(self) -> pd.DataFrame:
        """잔차 공분산 Σ̂(DataFrame)."""
        return pd.DataFrame(self._require().sigma_u, index=self.series, columns=self.series)

    @property
    def resid(self) -> pd.DataFrame:
        """잔차(DataFrame, 행 = 기간, 열 = 식)."""
        f = self._require()
        return pd.DataFrame(f.resid, index=self._index[f.p:], columns=self.series)

    def ic(self) -> dict:
        """정보기준 {aic, bic, hqic, fpe}."""
        return self._require().info_criteria()

    def _pos(self, names) -> List[int]:
        out = []
        for n in _names(names):
            if n not in self.series:
                raise KeyError(f"VAR에 없는 변수 {n!r} (변수: {self.series})")
            out.append(self.series.index(n))
        return out

    def lag_order(self, maxlags: int = 8) -> TableOutput:
        """시차 고르기 — 추정에 쓴 표본에서(처음 maxlags기 제외) 시차 0…maxlags의 AIC·BIC·HQ·FPE(*: 각 기준이 고른 시차).

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> v = wf.var("v1", ["dlog(Y)", "R"], lags=2)
            >>> t = v.lag_order(4)
            >>> len(t.data)
            5
        """
        _steps(maxlags, 1, "maxlags")
        r = _var.select_order(self._used.to_numpy(), int(maxlags), self._require().trend)
        tab = pd.DataFrame(r["table"], index=pd.Index(range(maxlags + 1), name="시차"))
        tab.columns = ["AIC", "BIC", "HQ", "FPE"]
        mark = pd.DataFrame("", index=tab.index, columns=[f"{c}*" for c in tab.columns])
        for c, k in zip(tab.columns, ("aic", "bic", "hqic", "fpe")):
            mark.loc[r["selected"][k], f"{c}*"] = "*"
        out = pd.concat([tab, mark], axis=1)[[x for c in tab.columns for x in (c, f"{c}*")]]
        sel = " · ".join(f"{c} {r['selected'][k]}" for c, k in zip(tab.columns, ("aic", "bic", "hqic", "fpe")))
        return TableOutput(out, title=f"VAR {self.name} 시차 선택", head=[f"고른 시차: {sel}"], name=f"{self.name}_lags")

    def granger(self, caused, causing) -> TestResult:
        """Granger 인과 — causing(변수 하나 또는 목록)의 모든 시차가 caused 식에서 0인가(Wald F).

        오류
            KeyError: VAR에 없는 변수

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> v = wf.var("v1", ["dlog(Y)", "R"], lags=2)
            >>> round(v.granger("dlog(Y)", "R").pvalue, 2)
            0.06
        """
        f = self._require()
        g = _var.granger(f, self._pos(caused), self._pos(causing))
        r = TestResult("Granger 인과 검정", g["F"], g["pvalue"],
                       null=f"{' · '.join(_names(causing))} → {' · '.join(_names(caused))} 인과 없음",
                       rows={"자유도": f"({g['df'][0]}, {g['df'][1]})", "χ²": g["chi2"], "χ² p값": g["chi2_p"]},
                       info={"VAR": f"{self.name}({f.p})"})
        say(f"[{self.name}] {r.name}: F {r.statistic:.4f}, p={r.pvalue:.4f}")
        return r

    def granger_table(self) -> TableOutput:
        """모든 변수 쌍의 Granger F p값 표(행 = 원인, 열 = 결과).

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> v = wf.var("v1", ["dlog(Y)", "R"], lags=2)
            >>> v.granger_table().data.shape
            (2, 2)
        """
        k = len(self.series)
        P = pd.DataFrame(np.nan, index=self.series, columns=self.series)
        for i in range(k):
            for j in range(k):
                if i != j:
                    P.iloc[i, j] = _var.granger(self._require(), [j], [i])["pvalue"]
        P.index.name = "원인 → 결과"
        return TableOutput(P, title=f"VAR {self.name} Granger 인과 p값", name=f"{self.name}_granger")

    def forecast(self, steps: int = 8) -> pd.DataFrame:
        """추정 표본 끝 다음부터 steps기 점 예측(행 = 기간 라벨).

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> v = wf.var("v1", ["dlog(Y)", "R"], lags=2)
            >>> list(v.forecast(2).index)
            ['2020Q1', '2020Q2']
        """
        _steps(steps, 1, "steps")
        f = self._require()
        fc = _var.forecast(f, steps)
        from ..data.periods import format_period, to_period
        last = to_period(self._index[-1], self._wf.freq)
        labels = [format_period(last + i, self._wf.freq) for i in range(1, steps + 1)]
        return pd.DataFrame(fc, index=pd.Index(labels, name="기간"), columns=self.series)

    def stability(self) -> TableOutput:
        """동반행렬 고윳값 표(모듈러스가 모두 1보다 작으면 안정).

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> v = wf.var("v1", ["dlog(Y)", "R"], lags=2)
            >>> "안정" in v.stability().text()
            True
        """
        ev = self._require().eigenvalues()
        order = np.argsort(-np.abs(ev))
        df = pd.DataFrame({"실수부": ev.real[order], "허수부": ev.imag[order], "모듈러스": np.abs(ev)[order]})
        ok = self.fit.is_stable
        return TableOutput(df, title=f"VAR {self.name} 안정성", index=False, name=f"{self.name}_stability",
                           head=["모든 근이 단위원 안 — 안정" if ok else "⚠ 단위원 밖의 근이 있음 — 불안정"])

    def output(self) -> TableOutput:
        """식별 계수·표준오차·t값 표와 정보기준."""
        f = self._require()
        c, se = self.coefs, self.stderrs
        tab = pd.concat({s: pd.DataFrame({"계수": c[s], "표준오차": se[s], "t값": c[s] / se[s]}) for s in self.series},
                        axis=1)
        ic = f.info_criteria()
        head = [f"VAR({f.p}) · 결정항 {f.trend} · 표본 {self._wf._label(self._index[f.p])}~{self._wf._label(self._index[-1])}"
                f" ({f.nobs}기)", f"AIC {ic['aic']:.4f} · BIC {ic['bic']:.4f} · HQ {ic['hqic']:.4f} · "
                f"log|Σ| {np.linalg.slogdet(f.sigma_mle)[1]:.4f} · " + ("안정" if f.is_stable else "⚠ 불안정")]
        return TableOutput(tab, title=f"VAR {self.name}", head=head, name=self.name)

    def _specs(self) -> list:
        """나온 식 — (변수, 이름, 식, 계수). 식마다 `Y c Y(-1) … @trend` 를 추정 계수로 고정한 꼴."""
        f = self._require()
        B, out = f.coefs, []
        terms = [self._lag(v, i) for i in range(1, f.p + 1) for v in self.series]
        for j, s in enumerate(self.series):
            head, hv = [], []
            if f.n_det >= 1:
                const = B[0, j] + (B[1, j] * (1 - self._s0) if f.n_det == 2 else 0.0)   # VAR 추세 = @trend − s0 + 1
                head, hv = ["c"], [const]
                if f.n_det == 2:
                    head.append("@trend")
                    hv.append(B[1, j])
            out.append((s, f"{self.name}_eq{j + 1}".lower(), f"{s} " + " ".join(head + terms), hv + list(B[f.n_det:, j])))
        return out


class VECMObject(_Base):
    kind = "vecm"

    def _settings(self, fitted: bool = True) -> dict:
        f = self.fit if fitted else None
        return {"lags_diff": f.k_diff if f else None, "rank": f.rank if f else None, "deterministic": f.det if f else None}

    @staticmethod
    def _fit(df, lags_diff, rank, deterministic):
        return _var.fit_vecm(df.to_numpy(), int(lags_diff), int(rank), deterministic)

    def _dynamics(self):
        return _var.vecm_to_var(self._require())

    def __repr__(self):
        return f"<VECM {self.name}: {' '.join(self.series)}>"

    def estimate(self, series, lags_diff: int = 1, rank: int = 1, deterministic: str = "ci"):
        """같은 객체를 다른 설정으로 다시 추정한다(보통은 wf.vecm이 부른다).

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> _ = wf.smpl("1980Q1", "2019Q4")
            >>> k = wf.vecm("k1", ["RL", "R"], rank=1)
            >>> k.estimate(["RL", "R"], lags_diff=2, rank=1).fit.k_diff
            2
        """
        df = self._frame(series)
        self._take(df, self._fit(df, lags_diff, rank, deterministic))
        say(f"[{self.name}] VECM — 변수 {len(self.series)} · 공적분 순위 {rank} · 차분 시차 {lags_diff} · "
            f"결정항 {deterministic} · 관측치 {self.fit.nobs}")
        return self

    @property
    def alpha(self) -> pd.DataFrame:
        """조정 속도 α(행 = 변수, 열 = 공적분 관계) — 균형 오차에 각 변수가 반응하는 크기."""
        f = self._require()
        return pd.DataFrame(f.alpha, index=self.series, columns=[f"EC{j + 1}" for j in range(f.rank)])

    @property
    def beta(self) -> pd.DataFrame:
        """공적분 벡터 β(행 = 변수(+관계 안 결정항), 열 = 관계, 위 r×r은 단위행렬로 정규화)."""
        f = self._require()
        toks = _var._det_tokens(f.det)
        rows = self.series + ["c"] * ("ci" in toks) + ["@trend"] * ("li" in toks)
        return pd.DataFrame(f.beta, index=rows, columns=[f"EC{j + 1}" for j in range(f.rank)])

    @property
    def gamma(self) -> pd.DataFrame:
        """단기 계수 Γ(차분 시차와 관계 밖 결정항)."""
        f = self._require()
        cols = [f"d({v})(-{i})" for i in range(1, f.k_diff + 1) for v in self.series]
        return pd.DataFrame(f.gamma, index=self.series, columns=cols)

    @property
    def sigma(self) -> pd.DataFrame:
        """잔차 공분산 Σ̂."""
        return pd.DataFrame(self._require().sigma_u, index=self.series, columns=self.series)

    def forecast(self, steps: int = 8) -> pd.DataFrame:
        """추정 표본 끝 다음부터 steps기 점 예측(수준, 행 = 기간 라벨).

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> _ = wf.smpl("1980Q1", "2019Q4")
            >>> k = wf.vecm("k1", ["RL", "R"], rank=1)
            >>> list(k.forecast(2).columns)
            ['RL', 'R']
        """
        from ..data.periods import format_period, to_period
        _steps(steps, 1, "steps")
        fc = _var.vecm_forecast(self._require(), steps)
        last = to_period(self._index[-1], self._wf.freq)
        labels = [format_period(last + i, self._wf.freq) for i in range(1, steps + 1)]
        return pd.DataFrame(fc, index=pd.Index(labels, name="기간"), columns=self.series)

    def output(self) -> TableOutput:
        """α·Γ 표와 공적분 벡터."""
        f = self._require()
        tab = pd.concat([self.alpha.add_prefix("α "), self.gamma], axis=1)
        head = [f"VECM · 공적분 순위 {f.rank} · 차분 시차 {f.k_diff} · 결정항 {f.det} · 관측치 {f.nobs}",
                "공적분 벡터 β(위 r×r = I): " + "; ".join(
                    f"EC{j + 1} = " + " + ".join(f"{v:.4f}·{n}" for n, v in self.beta.iloc[:, j].items())
                    for j in range(f.rank)),
                "Johansen 고윳값: " + ", ".join(f"{x:.4f}" for x in f.eigenvalues)]
        return TableOutput(tab, title=f"VECM {self.name}", head=head, name=self.name)

    def stability(self) -> TableOutput:
        """수준 VAR 로 바꾼 동반행렬의 고윳값 표 — 공적분 순위가 r 이면 단위근이 (변수 수 − r)개이고 나머지는 1 보다 작아야 한다.

        예
            >>> wf = eqn.datasets.load("toy_q")
            >>> _ = wf.smpl("1980Q1", "2019Q4")
            >>> t = wf.vecm("k1", ["RL", "R"], rank=1).stability()
            >>> float(t.data["모듈러스"].iloc[0].round(8)), bool(t.data["모듈러스"].iloc[1] < 1)
            (1.0, True)
        """
        f = self._require()
        ev = self._dynamics().eigenvalues()
        order = np.argsort(-np.abs(ev))
        df = pd.DataFrame({"실수부": ev.real[order], "허수부": ev.imag[order], "모듈러스": np.abs(ev)[order]})
        unit = len(self.series) - f.rank
        rest = np.abs(ev)[order][unit:]
        ok = not len(rest) or rest.max() < 1.0
        return TableOutput(df, title=f"VECM {self.name} 안정성", index=False, name=f"{self.name}_stability",
                           head=[f"단위근 {unit}개(변수 {len(self.series)} − 순위 {f.rank})를 뺀 나머지 근이 "
                                 + ("모두 단위원 안 — 균형으로 돌아온다" if ok else "단위원 밖에 있음 — ⚠ 불안정")])

    def _specs(self) -> list:
        """나온 식 — (변수, 이름, 식, 계수). 식마다 d(Y) = Σα·EC(-1) + ΣΓ·d(·)(-i) + 결정항."""
        f = self._require()
        toks = _var._det_tokens(f.det)
        out, k = [], len(self.series)
        ecs = []
        for j in range(f.rank):
            parts = [f"({float(f.beta[i, j])!r})*{self._lag(v, 1)}" for i, v in enumerate(self.series)]
            r = k
            if "ci" in toks:
                parts.append(f"({float(f.beta[r, j])!r})")
                r += 1
            if "li" in toks:      # 관계 안 추세 = @trend − s0 (statsmodels 시점 표기와 맞춤)
                parts.append(f"({float(f.beta[r, j])!r})*(@trend - {self._s0})")
            ecs.append("(" + " + ".join(parts) + ")")
        for i, s in enumerate(self.series):
            terms, vals = [], []
            for j, ec in enumerate(ecs):
                terms.append(ec)
                vals.append(f.alpha[i, j])
            for lag in range(1, f.k_diff + 1):
                for m, v in enumerate(self.series):
                    terms.append(f"d({v}).t(-{lag})")
                    vals.append(f.gamma[i, (lag - 1) * k + m])
            d = 0
            if "co" in toks:
                terms.append("1")
                vals.append(f.det_coef[i, d])
                d += 1
            if "lo" in toks:
                terms.append(f"(@trend - {self._s0} + 1)")
                vals.append(f.det_coef[i, d])
            out.append((s, f"{self.name}_eq{i + 1}".lower(), f"d({s}) = " + " + ".join(f"c({n + 1})*{t}" for n, t in enumerate(terms)),
                        {f"c({n + 1})": v for n, v in enumerate(vals)}))
        return out
