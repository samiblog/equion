#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""가상 나라 예제 자료(macro_m · macro_q · macro_a)를 만든다 — 공개 통계를 조금씩 바꿔서(D71).

    python equion/datasets/_make_macro.py --src <받은 CSV 폴더>

원자료는 미국 연방 정부 기관의 공개 통계(공공 저작물 — 아래 SOURCES)를 FRED(세인트루이스 연준)에서 받은 것이다. 받은 원자료는
저장소에 넣지 않는다 — 이 파일이 쓰는 것은 바꾼 결과(macro_*.csv)뿐이다. 폴더의 `<시리즈 ID>.csv`는 `date,value` 두 열(값이 '.'이면 결측).

바꾸는 방법(고정 시드 — 같은 원자료면 같은 결과):

1. 단위를 바꾼다 — 국민계정은 2015년 실질 GDP가 1,000이 되게 한 배율을 모든 구성 요소에 같이 곱하고, 지수는 2015년 평균 = 100,
   인구·취업자·주택은 인구 배율(2015년 인구 = 5,000만 명)로, 통화량은 2015년 = 1,000으로.
2. 로그 값에 작은 AR(1) 잡음(계수 0.5, 표준편차 = 그 시리즈 로그 차분 표준편차의 10%)을 더한다 — 경기 흐름·위기·계절성은 그대로이고
   값과 증가율은 조금씩 다르다. 금리·실업률은 0.03%p 크기의 AR(1) 잡음(0.01 아래로는 내려가지 않게).
3. 월 → 분기 → 연은 바꾼 값을 평균해 만든다 — 주기 변환을 해 보면 세 자료가 서로 맞는다.
4. 통계 불일치 SD = Y − (CP + I + G + X − M)를 바꾼 값에서 다시 계산한다 — 항등식 Y = CP + I + G + X − M + SD가 맞는다.

그래서 이 자료는 실제 통계가 아니다(값을 바꿨다). 숫자를 인용하거나 정책 판단에 쓰지 않는다 — 예제와 시험에만.
"""

import argparse
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SEED = 20261220
VINTAGE = "2026-12-20"      # 원자료를 받은 날

# 시리즈 ID → (기관, 원래 이름) — 모두 미국 연방 정부 기관의 공개 통계(공공 저작물)
SOURCES = {
    "GDPC1": ("U.S. Bureau of Economic Analysis", "Real Gross Domestic Product"),
    "PCECC96": ("U.S. Bureau of Economic Analysis", "Real Personal Consumption Expenditures"),
    "GPDIC1": ("U.S. Bureau of Economic Analysis", "Real Gross Private Domestic Investment"),
    "GCEC1": ("U.S. Bureau of Economic Analysis", "Real Government Consumption Expenditures and Gross Investment"),
    "EXPGSC1": ("U.S. Bureau of Economic Analysis", "Real Exports of Goods and Services"),
    "IMPGSC1": ("U.S. Bureau of Economic Analysis", "Real Imports of Goods and Services"),
    "GDPDEF": ("U.S. Bureau of Economic Analysis", "Gross Domestic Product: Implicit Price Deflator"),
    "POPTHM": ("U.S. Bureau of Economic Analysis", "Population"),
    "CPIAUCSL": ("U.S. Bureau of Labor Statistics", "Consumer Price Index for All Urban Consumers: All Items (SA)"),
    "CPILFENS": ("U.S. Bureau of Labor Statistics", "CPI: All Items Less Food and Energy (NSA)"),
    "UNRATE": ("U.S. Bureau of Labor Statistics", "Unemployment Rate (SA)"),
    "UNRATENSA": ("U.S. Bureau of Labor Statistics", "Unemployment Rate (NSA)"),
    "LNU02000000": ("U.S. Bureau of Labor Statistics", "Employment Level (NSA)"),
    "FEDFUNDS": ("Board of Governors of the Federal Reserve System", "Federal Funds Effective Rate"),
    "GS10": ("Board of Governors of the Federal Reserve System", "10-Year Treasury Constant Maturity Rate"),
    "M2SL": ("Board of Governors of the Federal Reserve System", "M2 (SA)"),
    "IPGMFN": ("Board of Governors of the Federal Reserve System", "Industrial Production: Manufacturing (NSA)"),
    "MCOILWTICO": ("U.S. Energy Information Administration", "Crude Oil Prices: West Texas Intermediate"),
    "HOUSTNSA": ("U.S. Census Bureau", "New Privately-Owned Housing Units Started (NSA)"),
    "RSAFSNA": ("U.S. Census Bureau", "Advance Retail Sales: Retail Trade and Food Services (NSA)"),
}

MONTHLY = {"CPI": "CPIAUCSL", "CPICORE": "CPILFENS", "U": "UNRATE", "UNSA": "UNRATENSA", "EMP": "LNU02000000",
           "R": "FEDFUNDS", "RL": "GS10", "M2": "M2SL", "IP": "IPGMFN", "POIL": "MCOILWTICO", "HOUSE": "HOUSTNSA",
           "SALES": "RSAFSNA", "POP": "POPTHM"}
QUARTERLY = {"Y": "GDPC1", "CP": "PCECC96", "I": "GPDIC1", "G": "GCEC1", "X": "EXPGSC1", "M": "IMPGSC1", "P": "GDPDEF"}
RATES = {"R", "RL", "U", "UNSA"}
INDEX = {"CPI", "CPICORE", "IP", "P", "POIL", "SALES"}          # 2015년 평균 = 100
NATIONAL = ["Y", "CP", "I", "G", "X", "M"]                      # 같은 배율(2015년 Y = 1,000)

M_SPAN = ("1995-01-01", "2024-12-01")
Q_SPAN = ("1980-01-01", "2024-10-01")
A_SPAN = ("1960-01-01", "2024-01-01")


def _read(src, sid) -> pd.Series:
    df = pd.read_csv(os.path.join(src, f"{sid}.csv"), na_values=["."])
    s = pd.Series(df["value"].to_numpy(dtype=float), index=pd.to_datetime(df["date"]), name=sid)
    return s.dropna()


def _noise(n, sd, rng, rho=0.5):
    e = np.zeros(n)
    eta = rng.normal(0.0, sd, n)
    for t in range(n):
        e[t] = (rho * e[t - 1] if t else 0.0) + eta[t]
    return e


def _perturb_level(s: pd.Series, rng, scale=1.0) -> pd.Series:
    ls = np.log(s.to_numpy())
    sd = 0.10 * float(np.nanstd(np.diff(ls)))
    return pd.Series(np.exp(ls + np.log(scale) + _noise(len(s), sd, rng)), index=s.index)


def _perturb_rate(s: pd.Series, rng) -> pd.Series:
    return pd.Series(np.maximum(s.to_numpy() + _noise(len(s), 0.03, rng), 0.01), index=s.index)


def _year_mean(s: pd.Series, year=2015) -> float:
    return float(s[s.index.year == year].mean())


def build(src: str):
    rng = np.random.default_rng(SEED)
    raw = {sid: _read(src, sid) for sid in SOURCES}
    # 1) 배율
    q = {k: raw[v] for k, v in QUARTERLY.items()}
    m = {k: raw[v] for k, v in MONTHLY.items()}
    ya = _year_mean(q["Y"])
    pop_scale = 50.0 / (_year_mean(m["POP"]) / 1000.0)          # 2015년 인구 = 50(백만 명)
    out_m, out_q = {}, {}
    for k in sorted(m):                                          # 이름 순서로 — 시드가 같으면 같은 잡음
        s = m[k]
        if k in RATES:
            out_m[k] = _perturb_rate(s, rng)
        elif k in INDEX:
            out_m[k] = _perturb_level(s, rng, 100.0 / _year_mean(s))
        elif k in ("POP", "EMP"):
            out_m[k] = _perturb_level(s, rng, pop_scale / 1000.0)          # 천 명 → 백만 명(가상)
        elif k == "HOUSE":
            out_m[k] = _perturb_level(s, rng, pop_scale)                   # 천 호(가상)
        elif k == "M2":
            out_m[k] = _perturb_level(s, rng, 1000.0 / _year_mean(s))
        else:
            raise KeyError(k)
    for k in sorted(q):
        s = q[k]
        out_q[k] = _perturb_level(s, rng, 100.0 / _year_mean(s) if k in INDEX else 1000.0 / ya)
    # 2) 반올림 — 금리·실업률 2자리, 그 밖 3자리
    def rnd(k, s):
        return s.round(2 if k in RATES else 3)
    out_m = {k: rnd(k, s) for k, s in out_m.items()}
    out_q = {k: rnd(k, s) for k, s in out_q.items()}
    # 3) 월 → 분기(평균)
    for k, s in out_m.items():
        if k in ("HOUSE", "SALES", "IP", "CPICORE", "UNSA", "EMP"):
            continue                      # 계절조정 전 월 자료는 월간에만
        qs = s.groupby(s.index.to_period("Q")).agg(["mean", "count"])
        qs = qs[qs["count"] == 3]["mean"]
        qs.index = qs.index.to_timestamp()
        out_q[k] = rnd(k, qs)
    # 4) 통계 불일치(분기)
    qdf = pd.DataFrame(out_q)
    qdf["SD"] = (qdf["Y"] - (qdf["CP"] + qdf["I"] + qdf["G"] + qdf["X"] - qdf["M"])).round(3)
    # 5) 분기 → 연(평균 — 연율 국민계정의 연평균 = 연간 값)
    adf = qdf.groupby(qdf.index.year).agg(lambda x: x.mean() if x.count() == 4 else np.nan)
    adf.index = pd.to_datetime([f"{y}-01-01" for y in adf.index])
    for k in adf.columns:
        adf[k] = rnd(k, adf[k])
    adf["SD"] = (adf["Y"] - (adf["CP"] + adf["I"] + adf["G"] + adf["X"] - adf["M"])).round(3)
    mdf = pd.DataFrame(out_m)
    # 구간과 열 순서
    mcols = ["IP", "CPI", "CPICORE", "U", "UNSA", "EMP", "R", "RL", "M2", "POIL", "HOUSE", "SALES"]
    qcols = ["Y", "CP", "I", "G", "X", "M", "SD", "P", "CPI", "R", "RL", "U", "M2", "POIL", "POP"]
    acols = qcols
    mdf = mdf.loc[M_SPAN[0]:M_SPAN[1], mcols]
    qdf = qdf.loc[Q_SPAN[0]:Q_SPAN[1], qcols]
    adf = adf.loc[A_SPAN[0]:A_SPAN[1], acols]
    return mdf, qdf, adf


def _write(df: pd.DataFrame, path: str, freq: str):
    if freq == "M":
        idx = [f"{t.year}M{t.month}" for t in df.index]
    elif freq == "Q":
        idx = [f"{t.year}Q{(t.month - 1) // 3 + 1}" for t in df.index]
    else:
        idx = [str(t.year) for t in df.index]
    out = df.copy()
    out.index = pd.Index(idx, name="date")
    out.to_csv(path, lineterminator="\n", float_format="%.10g")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--src", required=True, help="받은 원자료 CSV 폴더(<시리즈 ID>.csv — date,value)")
    ap.add_argument("--out", default=HERE)
    a = ap.parse_args()
    mdf, qdf, adf = build(a.src)
    _write(mdf, os.path.join(a.out, "macro_m.csv"), "M")
    _write(qdf, os.path.join(a.out, "macro_q.csv"), "Q")
    _write(adf, os.path.join(a.out, "macro_a.csv"), "A")
    for n, df in (("macro_m", mdf), ("macro_q", qdf), ("macro_a", adf)):
        print(f"{n}: {df.shape[0]}행 × {df.shape[1]}열 · 결측 {int(df.isna().sum().sum())}")


if __name__ == "__main__":
    main()
