#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_workfile.py — 워크파일 API(라이브러리 1단계) 테스트.

실행: uv run python tests/test_workfile.py   (종료코드 = 실패 수)

  A. 열기·표본·시리즈: wfopen/wfcreate, smpl, wf[...] 읽기·쓰기, genr(DSL·자기시차·Python 함수), read/write
  B. 방정식 객체: ls(표본 적용)·tsls·nls·fixed, 출력표, pandas 결과, 단일식 forecast
  C. 모델 객체: merge(파일·객체)·append·drop·blocks, solve → 별칭 시리즈(엔진 HS와 동일), 시나리오
  D. 전망·확률·control·승수, 그래프·표, params, 오류 메시지
  E. 저장/복원(.equion·옛 .eqw)·옛 Work Table 번들 가져오기
  F. 다시 계산(refresh)·이름 바꾸기(rename)·견주기(compare) — 처음부터 그렇게 만든 파일과 견준다(D79)
자료는 패키지의 예제 자료(eqn.datasets.toy_q — 참 모형을 아는 가상 자료)만 쓴다.
"""

import contextlib
import io
import json
import logging
import os
import sys
import tempfile
import time
import traceback

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("EQUION_UNDO", "0")                  # 사용자 폴더에 되돌리기용 내용을 남기지 않게
os.chdir(ROOT)

import equion as eqn  # noqa: E402
from equion.workfile import eqfile  # noqa: E402
from equion.worktable import WorkTable  # noqa: E402

PASS, FAIL = [], []
DATA = eqn.datasets.path("toy_q")
EQS = os.path.join(tempfile.mkdtemp(prefix="eqn-wf-"), "toy_model.txt")
with open(EQS, "w", encoding="utf-8") as _fh:
    _fh.write("I c Y(-1) R\nCN c Y CN(-1)\ndlog(P) c dlog(Y) dlog(POIL)\nRL c R RL(-1)\n"
              "log(M2) c log(P) log(Y) RL log(M2(-1))\ndlog(CNNSA) c dlog(CN) @seas\nY = CN + I + G\n")


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f"  — {detail}" if detail else ""))


def raises(fn, exc=Exception, contains=None):
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            fn()
    except exc as e:
        return contains is None or contains in str(e)
    except Exception:
        return False
    return False


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


def close(a, b, rtol=1e-8, atol=1e-12):
    """같은 모양(또는 b가 스칼라)이고 허용오차 안이면 True."""
    a, b = np.atleast_1d(np.asarray(a, dtype=float)), np.atleast_1d(np.asarray(b, dtype=float))
    if a.shape != b.shape and b.size != 1:
        return False
    return bool(np.allclose(a, b, rtol=rtol, atol=atol))


def main():
    t0 = time.time()
    tmp = tempfile.mkdtemp()
    print("=" * 80)
    print("A. 열기·표본·시리즈")
    print("=" * 80)
    wf = quiet(eqn.wfopen, DATA)
    check("wfopen: 주기 자동 추론(Q)", wf.freq == "Q" and len(wf.data) == 200)
    check("smpl 기본 = 전체", wf.smpl() == ("1970Q1", "2019Q4"))
    quiet(wf.smpl, "1980Q1 2019Q4")
    check("smpl 설정(한 문자열)", wf.smpl() == ("1980Q1", "2019Q4"))
    quiet(wf.smpl, "@all")
    check("smpl @all", wf.smpl() == ("1970Q1", "2019Q4"))
    # 해만 적은 끝은 그 해의 마지막 기(EViews 'smpl 2000 2019'처럼 — D66). 전에는 2019Q1에서 멈췄다
    quiet(wf.smpl, "2000", "2019")
    s_a = wf.smpl()
    quiet(wf.smpl, "2000 2019")
    s_b = wf.smpl()
    quiet(wf.smpl, 2000, 2025)                       # 자료 밖 끝은 자료 끝으로(전과 같음)
    s_c = wf.smpl()
    wm_ = quiet(eqn.datasets.load, "toy_m")
    quiet(wm_.smpl, "2018", "2019")
    wc_ = quiet(eqn.wfcreate, "yr", "Q", "2020", "2021")
    quiet(wc_.extend, "2023")
    check("smpl·wfcreate·extend: 해만 적은 끝 = 그 해의 마지막 기(분기 Q4·월 M12), 시작은 첫 기",
          s_a == ("2000Q1", "2019Q4") and s_b == s_a and s_c == ("2000Q1", "2019Q4")
          and wm_.smpl() == ("2018M1", "2019M12") and len(wc_.data) == 16 and wc_.smpl()[1] == "2023Q4",
          f"{s_a} {s_c} {wm_.smpl()} {len(wc_.data)}")
    quiet(wf.smpl, "@all")
    check("시리즈 읽기는 pandas Series(대소문자 무시)", isinstance(wf["cn"], pd.Series)
          and wf["cn"].name == "CN")
    wf["ONES"] = 1.0
    check("시리즈 쓰기(스칼라)", float(wf["ONES"].sum()) == len(wf.data))
    g4 = (wf["Y"] / wf["Y"].shift(4) - 1) * 100
    wf["G4"] = g4
    check("시리즈 쓰기(pandas 계산)", abs(wf["G4"].dropna().iloc[-1] - g4.dropna().iloc[-1]) < 1e-12)
    quiet(wf.smpl, "2010Q1", "2010Q4")
    quiet(wf.genr, "YD = Y - G/(P/100)")
    r = wf["YD"]
    t = wf._index_of("2010Q2")
    want = wf["Y"].iloc[t] - wf["G"].iloc[t] / (wf["P"].iloc[t] / 100)
    check("genr: DSL 식, 표본 안만", abs(r.iloc[t] - want) < 1e-9 and r.notna().sum() == 4)
    quiet(wf.genr, "LAGG = Y(-1) + Y.qoq")
    check("genr: EViews 시차·.qoq", abs(wf["LAGG"].iloc[t] - (wf["Y"].iloc[t - 1]
          + (wf["Y"].iloc[t] / wf["Y"].iloc[t - 1] - 1) * 100)) < 1e-9)
    wf["PATH"] = np.nan
    wf._data.data.loc[wf.data.index[wf._index_of("2009Q4")], "PATH"] = 100.0
    quiet(wf.genr, "PATH = PATH(-1) * 1.01")
    check("genr: 자기 시차는 차례로 계산", abs(wf["PATH"].iloc[wf._index_of("2010Q4")] - 100 * 1.01 ** 4) < 1e-9)
    quiet(wf.genr, "GAP", lambda d: d.Y / d.Y.rolling(8).mean() - 1)
    check("genr: Python 함수", wf["GAP"].notna().sum() == 4)
    quiet(wf.smpl, "@all")
    p = os.path.join(tmp, "out.csv")
    quiet(wf.write, p, ["Y", "P"])
    wf2 = quiet(eqn.wfcreate, "blank", "Q", "1970Q1", "2030Q4")
    names = quiet(wf2.read, p)
    check("wfcreate + read(csv)", names == ["Y", "P"] and len(wf2.data) == 244
          and abs(wf2["P"].iloc[10] - wf["P"].iloc[10]) < 1e-9)
    check("이름 오류: 시리즈 이름 검사", raises(lambda: wf.__setitem__("1BAD", 1.0), ValueError))
    check("없는 시리즈 genr → 오류", raises(lambda: wf.genr("Z = NOSUCH + 1"), ValueError, "NOSUCH"))

    print("\n" + "=" * 80)
    print("B. 방정식 객체")
    print("=" * 80)
    quiet(wf.smpl, "2003Q1", "2019Q4")
    eq = quiet(lambda: wf.equation("eq_cp").ls("log(CN) c log(Y) log(CN(-1))"))
    check("ls: 현재 표본으로 추정", eq.nobs == 68 and eq.method == "ols", f"n={eq.nobs}")
    check("결과는 pandas(coefs·resid·fitted)", isinstance(eq.coefs, pd.Series)
          and len(eq.resid) == 68 and np.allclose(eq.fitted + eq.resid, eq.actual.loc[eq.resid.index]))
    check("추정 결과 객체 노출(자체 Results)", isinstance(eq.results, eqn.stats.Results)
          and np.allclose(eq.results.params.to_numpy(), eq.coefs.to_numpy()))
    out = eq.output()
    check("출력표(text·html)", "방정식 eq_cp" in out.text() and "<table" in out.html())
    check("속성으로 객체 접근 wf.eq_cp", wf.eq_cp is eq)
    tq = quiet(lambda: wf.equation("eq_iv").tsls("log(CN) c log(Y) log(CN(-1))",
                                                  inst="log(Y(-1)) log(CN(-1)) log(G)"))
    check("tsls", tq.method == "tsls")
    nl = quiet(lambda: wf.equation("eq_nl").nls("log(CN) = c(1) + c(2)*log(Y) + c(3)*log(CN(-1))",
                                                start=[0, 0.5, 0.5]))
    check("nls(선형식) == ls (1e-10)", np.allclose(nl.coefs.to_numpy(), eq.coefs.to_numpy(), rtol=1e-10, atol=0))
    fx = quiet(lambda: wf.equation("eq_fx").fixed("log(CN) c log(Y) log(CN(-1))",
                                                  {"const": 0.5, "log(Y)": 0.2, "log(CN(-1))": 0.75}))
    check("fixed(외부 계수 dict)", fx.method == "fixed" and fx.coefs["log(Y)"] == 0.2)
    check("ls에 도구변수 → 오류", raises(lambda: wf.equation("bad").ls("Y c X @inst Z"), ValueError, "tsls"))
    fc = quiet(eq.forecast, None, "2018Q1", "2019Q4")
    t = wf._index_of("2019Q4")
    check("단일식 forecast → CNF 시리즈", "CNF" in wf and np.isfinite(fc.iloc[t])
          and abs(fc.iloc[t] / wf["CN"].iloc[t] - 1) < 0.1)

    print("\n" + "=" * 80)
    print("C. 모델 객체")
    print("=" * 80)
    quiet(wf.smpl, "@all")
    m = quiet(lambda: wf.model("toy").merge(EQS))
    check("merge(파일): 추정식 6 · 항등식 1", len(m.equations) == 6 and len(m.identities) == 1)
    b = m.blocks().data
    check("blocks: 6개, 동시 2(CN·Y)", len(b) == 6 and int(b["크기"].max()) == 2)
    quiet(wf.smpl, "1990Q1", "2019Q4")
    r0 = quiet(m.solve)
    with contextlib.redirect_stdout(io.StringIO()):
        wt = WorkTable(name="ref", freq="Q", register=False)
        wt.load_data(DATA)
        wt.load_equations(EQS)
        wt.estimate()
        wt.hs("1990Q1", "2019Q4", hs_id="h")
    ref = pd.DataFrame(wt.model.hs_solutions["h"]).T
    s, e = wt.index_of("1990Q1"), wt.index_of("2019Q4")
    mine = wf.to_pandas([c + "_0" for c in ref.columns]).iloc[s:e + 1].to_numpy()
    d = np.nanmax(np.abs(mine - ref.to_numpy()) / np.maximum(1e-9, np.abs(ref.to_numpy())))
    check("solve(기준선) = 엔진 HS, 별칭 _0 시리즈", d < 1e-12 and r0.counts()["ok"] == 120, f"{d:.1e}")
    check("풀이 구간 밖은 NaN", np.isnan(wf["Y_0"].iloc[s - 1]))
    poil = wf["POIL"].copy()
    poil.iloc[wf._index_of("2015Q1"):] *= 1.5                 # 2015Q1부터 유가 1.5배(전 구간 배율이면 dlog(POIL)이 그대로라 효과 없음)
    sc = m.scenario("high_oil").override("POIL", poil)
    quiet(m.solve)
    cmp = m.compare("P")
    check("시나리오 별칭 _1·compare", list(cmp.columns) == ["P", "P_0", "P_1"]
          and cmp["P_1"].iloc[-1] > cmp["P_0"].iloc[-1])
    quiet(lambda: m.scenario("baseline"))
    check("시나리오 다시 고르기", m.scenario().name == "baseline")
    m2 = quiet(lambda: wf.model("small").merge(eq).append("CI = CN + I"))
    check("merge(객체)+append", len(m2.equations) == 1 and m2.identities == ["CI = CN + I"])
    quiet(m2.drop, "CI")
    check("drop(항등식 목표변수)", m2.identities == [])
    check("append에 추정식 → 오류", raises(lambda: m2.append("log(Y) c X"), ValueError, "merge"))
    quiet(lambda: wf.model("dup").merge(eq, "eq_iv"))
    check("중복 정의 모델 → 구조 오류", raises(lambda: wf.dup.solve(), Exception, "둘 이상"))

    print("\n" + "=" * 80)
    print("D. 전망·확률·control·승수·그래프·표·params")
    print("=" * 80)
    check("전망: 외생 경로 없으면 진단", raises(lambda: m.forecast("2020Q1", "2021Q4"), ValueError, "외생변수"))
    fr = quiet(lambda: m.forecast("2020Q1", "2023Q4", exog_fill="last", scenario="baseline"))
    check("전망(기간 확장·외생 채움) → _0 시리즈", fr.counts()["ok"] == 16 and len(wf.data) == 216
          and np.isfinite(wf["Y_0"].iloc[-1]))
    quiet(wf.smpl, "2010Q1", "2011Q4")
    sto = quiet(lambda: m.stochastic(reps=10, seed=3, scenario="baseline"))
    check("stochastic", sto.reps == 10 and (sto.band("Y")["p5"] <= sto.band("Y")["p95"]).all())
    ctrl = quiet(lambda: m.control("Y", "G", {"2010Q1": 600.0, "2010Q2": 600.0}, "2010Q1", "2010Q2",
                                   scenario="baseline"))
    check("control → G_C 시리즈", "G_C" in wf and np.isfinite(ctrl.iloc[wf._index_of("2010Q1")]))
    mu = quiet(lambda: m.multipliers("R", 1.0, scenario="baseline"))
    check("multipliers(금리 +1 → 투자 감소)", mu.level["I"].iloc[-1] < 0)
    g = wf.graph("g1", "P P_*")
    check("그래프(와일드카드)·그림 정의(spec)", list(g.data().columns) == ["P", "P_0", "P_1"]
          and len(g.output().spec()["data"]) == 3)
    gl = wf.graph("g2", "Y R I", kind="stacked", look={"transform": "pct", "set": {"R": {"axis": "right", "transform": "level", "kind": "line"}},
                  "right": {"range": [0, 20]}, "lines": [{"at": "2010Q1", "text": "여기"}, {"value": 0}], "forecast": "2011Q1"})
    sp, y = gl.output().spec(), wf["Y"]
    k = gl.plot().labels.index("2010Q1")
    check("그래프의 모양(D77) — 값은 구간 앞의 시차까지 써서 바꾸고, 축 둘·범위·기준선·전망 구간이 plotly 그림에",
          abs(gl.plot().series[0]["values"][k] - (y["2010Q1"].iloc[0] / y["2009Q4"].iloc[0] - 1) * 100) < 1e-9
          and [t.get("yaxis") for t in sp["data"]] == [None, "y2", None] and [t["type"] for t in sp["data"]] == ["bar", "scatter", "bar"]
          and sp["layout"]["yaxis2"]["range"] == [0, 20] and sp["layout"]["barmode"] == "relative" and len(sp["layout"]["shapes"]) == 3
          and sp["layout"]["annotations"][0]["text"] == "여기", f"{sp['layout']}")
    tb = wf.table("t1", eq)
    check("표 객체(방정식 → 계수표)", tb.frame.shape[0] == 3)
    eqn.spool.mode = "silent"
    eqn.spool.clear()
    eqn.show(eq, m.blocks(), g)
    check("eqn.show → 스풀에 모음", len(eqn.spool.items) == 3)
    eqn.spool.mode = "auto"
    eqn.spool.clear()
    os.environ["EQUION_PARAMS"] = '{"oil": "1.5", "flag": "yes"}'
    pr = eqn.params(oil=1.0, flag=False, name="x")
    del os.environ["EQUION_PARAMS"]
    check("params: 덮어쓰기·형 변환", pr.oil == 1.5 and pr.flag is True and pr.name == "x")
    check("객체 이름 = 시리즈 이름 → 오류", raises(lambda: wf.equation("CN"), ValueError, "시리즈"))

    print("\n" + "=" * 80)
    print("E. 저장/복원·옛 번들")
    print("=" * 80)
    path = quiet(wf.save, os.path.join(tmp, "toy"))
    w2 = quiet(eqn.wfopen, path)
    check("저장 기본은 .equion 파일 하나(D69)", path.endswith("toy.equion") and os.path.isfile(path))
    check("저장/복원: 시리즈·객체·표본", w2.data.shape == wf.data.shape and set(w2._objects) == set(wf._objects)
          and w2.smpl() == wf.smpl())
    check("복원: 방정식 계수 그대로(재추정 없음)", np.allclose(w2.eq_cp.coefs.to_numpy(), eq.coefs.to_numpy()))
    check("복원: 시나리오 정의", "high_oil" in w2.toy.scenarios
          and "POIL" in w2.toy.scenarios["high_oil"]._sc.exo_overrides)
    quiet(w2.smpl, "1990Q1", "2019Q4")
    quiet(lambda: w2.toy.solve(scenario="baseline"))
    a = w2.to_pandas(["Y_0"]).iloc[s:e + 1].to_numpy()
    check("복원한 모델로 다시 풀어도 같은 결과", np.nanmax(np.abs(a - mine[:, list(ref.columns).index("Y")][:, None])
                                         / np.abs(a)) < 1e-12)
    bpath = quiet(wt.save, os.path.join(tmp, "legacy"))
    w3 = quiet(eqn.wfopen, bpath)
    check("옛 Work Table 번들 가져오기", len(w3.obj("ref").equations) == 6 and len(w3.obj("ref").identities) == 1)

    # 패키지 이름 변경(0.5.0) 이전에 만든 파일도 읽는다
    import json as _json
    import pickle as _pickle
    import shutil as _shutil
    from equion._compat import load_pickle
    old = "macro" + "model"
    legacy = os.path.join(tmp, "legacy_wf.mmw")
    _shutil.copytree(quiet(wf.save, os.path.join(tmp, "toy_folder.eqw")), legacy)
    mj = os.path.join(legacy, "workfile.json")
    with open(mj, encoding="utf-8") as fh:
        man = _json.load(fh)
    man["format"] = f"{old}-workfile"
    _json.dump(man, open(mj, "w", encoding="utf-8"))
    w4 = quiet(eqn.wfopen, os.path.join(tmp, "legacy_wf"))
    check("옛 워크파일(.mmw·옛 형식 이름) 열기", w4.data.shape == wf.data.shape and "toy" in w4._objects)
    raw = _pickle.dumps(eqn.Scenario("old"), protocol=0).replace(b"cequion.", f"c{old}.".encode())
    sc_old = load_pickle(io.BytesIO(raw))
    check("옛 패키지 경로 pickle 읽기(이름 바꿔 찾기)", f"{old}.".encode() in raw
          and type(sc_old).__module__.startswith("equion.") and sc_old.name == "old")
    os.environ[f"{old.upper()}_PARAMS"] = '{"oil": "2.0"}'
    p_old = eqn.params(oil=1.0)
    del os.environ[f"{old.upper()}_PARAMS"]
    check("옛 환경변수 이름(매개변수)도 읽기", p_old.oil == 2.0)

    print("\n" + "=" * 80)
    print("F. 로그 (print 대신 logging)")
    print("=" * 80)
    import logging
    from equion import log as eqlog
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        eqlog.engine.info("엔진 메시지")
    check("기본 처리기: 찍는 순간의 stdout으로(메시지만)", buf.getvalue() == "엔진 메시지\n")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        eqn.verbose(1)
        wf.smpl("2001Q1 2002Q4")
        eqn.verbose(0)
        wf.smpl("2001Q1 2003Q4")
        eqn.verbose(1)
    check("verbose 1은 워크파일 요약, 0은 감춤", "smpl 2001Q1 ~ 2002Q4" in buf.getvalue()
          and "2003Q4" not in buf.getvalue())
    from equion.workfile.runtime import quiet as eq_quiet
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        eq_quiet(lambda: eqlog.engine.info("감춰질 메시지"))
        eq_quiet(lambda: eqlog.engine.warning("경고는 보임"))
    check("quiet: 엔진 정보는 감추고 경고는 남김", "감춰질" not in buf.getvalue() and "경고는 보임" in buf.getvalue())
    records = []

    class _Grab(logging.Handler):
        def emit(self, r):
            records.append(r.getMessage())
    root = logging.getLogger()
    h = _Grab()
    root.addHandler(h)
    old_level = root.level
    root.setLevel(logging.INFO)
    eqlog.use_own_handler(False)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        eqlog.engine.info("앱 로깅으로")
    eqlog.use_own_handler(True)
    root.removeHandler(h)
    root.setLevel(old_level)
    check("use_own_handler(False): 앱의 logging 설정으로 넘김", "앱 로깅으로" in records and "앱 로깅으로" not in buf.getvalue())

    print("\n" + "=" * 80)
    print("G. 저장 형식(npz)·선택 의존성(pyarrow·plotly 없이도 동작)")
    print("=" * 80)
    import importlib.util
    import json
    import subprocess
    from equion.data.store import read_frame, write_frame
    from equion.workfile.output import GraphOutput
    has_arrow = importlib.util.find_spec("pyarrow") is not None
    has_plotly = importlib.util.find_spec("plotly") is not None
    with tempfile.TemporaryDirectory() as d:
        frames = {
            "dt_us": pd.DataFrame({"A": [1.0, np.nan, 3.0]},
                                  index=pd.DatetimeIndex(["2000-01-01", "2000-04-01", "2000-07-01"]).as_unit("us")),
            "dt_ns": pd.DataFrame({"A": [1.0, 2.0]}, index=pd.DatetimeIndex(["1995-01-01", "2025-04-01"]).as_unit("ns")),
            "int": pd.DataFrame({"B": [0.5, 1.5]}, index=pd.Index([2001, 2002], name="year")),
            "str": pd.DataFrame({"C": [1.0], "D": [2.0]}, index=pd.Index(["x"])),
        }
        ok = True
        for stem, df in frames.items():
            write_frame(d, stem, df)
            back = read_frame(d, stem)
            ok &= (back.index.equals(df.index) and list(back.columns) == list(df.columns)
                   and np.allclose(back.to_numpy(), df.to_numpy(), equal_nan=True) and back.index.name == df.index.name)
        check("npz 표 저장·읽기: 날짜(us·ns)·정수·문자 인덱스, 결측", ok)
        with np.load(os.path.join(d, "dt_us.npz"), allow_pickle=False) as z:
            check("npz: 객체 배열 없음(allow_pickle=False로 열림)", all(z[k].dtype != object for k in z.files))
        check("없는 표 → None", read_frame(d, "nothing") is None)
        legacy = os.path.join(d, "old.parquet")
        if has_arrow:
            frames["dt_us"].to_parquet(legacy)
            check("0.6.0 parquet 표 읽기(pyarrow 있을 때)", read_frame(d, "old").equals(frames["dt_us"]))
        else:
            open(legacy, "wb").close()
            check("0.6.0 parquet 표: pyarrow 없으면 설치 안내", raises(lambda: read_frame(d, "old"), ImportError,
                                                                 "equion[parquet]"))
    go_ = GraphOutput(pd.DataFrame({"A": [1.0, np.nan], "B": [2.0, 3.0]},
                                   index=pd.DatetimeIndex(["2000-01-01", "2000-04-01"])),
                      title="t</script><script>alert(1)</script>")
    sp = go_.spec()
    check("그림 정의: JSON 그대로(결측 → null), 날짜 x", json.loads(json.dumps(sp, allow_nan=False))["data"][0]["y"]
          == [1.0, None] and sp["data"][0]["x"] == ["2000-01-01", "2000-04-01"])
    h = go_.html(include_js=None)
    check("그래프 html: 제목의 </script>가 태그를 끝내지 못함", h.count("</script>") == 1 and "alert(1)</script>" not in h)
    check("figure(): plotly 있으면 Figure, 없으면 설치 안내",
          len(go_.figure().data) == 2 if has_plotly else raises(go_.figure, ImportError, "equion[plot]"))
    code = ("import sys; sys.modules['plotly'] = None; sys.modules['plotly.graph_objects'] = None\n"
            "import os, tempfile, pandas as pd\n"
            "from equion.workfile.output import GraphOutput\n"
            "g = GraphOutput(pd.DataFrame({'A': [1.0, 2.0]}), title='x')\n"
            "d = tempfile.mkdtemp(); p = g.save(os.path.join(d, 'g.html'))\n"
            "assert 'Plotly.newPlot' in open(p, encoding='utf-8').read()\n"
            "assert set(g._repr_mimebundle_()) == {'text/html', 'text/plain'}\n"
            "try:\n    g.figure(); print('no error')\nexcept ImportError as e:\n    print('hint' if 'equion[plot]' in str(e) else e)\n")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", cwd=ROOT,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    check("plotly 없이: save('.html')·노트북 표시 동작, figure()는 설치 안내", r.returncode == 0 and r.stdout.strip() == "hint",
          (r.stdout + r.stderr)[-300:])
    from equion.assets import PLOTLY_JS_VERSION, plotly_js
    check("내장 plotly.js(MIT) 버전 일치", plotly_js()[:40].decode().find(f"plotly.js v{PLOTLY_JS_VERSION}") >= 0)

    print("\n" + "=" * 80)
    print("H. 자료 — 메타데이터·페이지·주기 변환·Denton/Chow-Lin·계절조정 (D26)")
    print("=" * 80)
    import json
    from equion.data import transform as TR
    with open(os.path.join(ROOT, "tests", "fixtures", "data_reference.json"), encoding="utf-8") as fh:
        DR = json.load(fh)
    w = quiet(eqn.wfopen, DATA)
    m_ = w.meta("CNNSA", desc="소비(원계열)", unit="조원", agg="sum")
    check("메타데이터: 쓰기·읽기·지우기(None)", m_ == {"desc": "소비(원계열)", "unit": "조원", "agg": "sum"}
          and w.meta("CNNSA", unit=None) == {"desc": "소비(원계열)", "agg": "sum"})
    check("메타데이터: 잘못된 agg → 오류 · 없는 시리즈 → 오류", raises(lambda: w.meta("CNNSA", agg="median"), ValueError)
          and raises(lambda: w.meta("NOPE", desc="x"), KeyError))
    tabm = w.metadata("CNN*").data
    check("메타데이터 표(설명·관측 구간)", tabm.loc["CNNSA", "설명"] == "소비(원계열)" and tabm.loc["CNNSA", "끝"] == "2019Q4")
    q = w["CNNSA"]
    yr = q.groupby(q.index.year)
    ann = quiet(w.convert, "CNNSA", "A")                         # agg=sum (메타데이터)
    exp_sum = yr.sum(min_count=4).where(yr.count() == 4)
    w["CNX"] = q.where(q.index < pd.Timestamp("2019-07-01"))      # 마지막 해가 반만 있는 시리즈
    annx = quiet(w.convert, "CNX", "A", method="sum")
    check("Q→A 합(메타데이터 agg) = 연도별 합, 부분연도는 결측", close(ann.dropna().to_numpy(), exp_sum.dropna().to_numpy(), 1e-14)
          and len(ann) == 50 and np.isnan(annx.loc["2019-01-01"]) and np.isfinite(annx.loc["2018-01-01"]))
    cpi_a = quiet(w.convert, "P", "A", method="mean")
    check("Q→A 평균·첫/끝 값", close(cpi_a.dropna().to_numpy(), w["P"].groupby(w.index.year).mean().to_numpy(), 1e-14)
          and close(quiet(w.convert, "P", "A", method="last").loc["2000-01-01"], w["P"].loc["2000-10-01"], 1e-15))
    pg = quiet(w.page, "annual", "A")
    quiet(w.convert, "CNNSA", pg)
    check("페이지: 만들기·다시 얻기·주기 불일치 오류, convert(to=페이지)가 쓰고 메모를 남김",
          w.page("annual") is pg and raises(lambda: w.page("annual", "M"), ValueError)
          and close(pg["CNNSA"].dropna(), exp_sum.dropna().to_numpy(), 1e-14) and "sum(Q→A)" in pg.meta("CNNSA")["notes"])
    qp = quiet(pg.page, "q", "Q")
    a_ser = pg["CNNSA"].dropna()
    quiet(pg.convert, "CNNSA", qp, method="split", name="RS")
    quiet(pg.convert, "CNNSA", qp, method="constant", name="RC")
    quiet(pg.convert, "CNNSA", qp, method="linear", name="RLIN")
    rs_, rc_, rl_ = (qp[n].dropna() for n in ("RS", "RC", "RLIN"))
    check("A→Q split(합 보존)·constant(반복)·linear(마지막 분기 = 연 값)",
          close(rs_.groupby(rs_.index.year).sum().to_numpy(), a_ser.to_numpy(), 1e-12)
          and close(rc_.groupby(rc_.index.year).mean().to_numpy(), a_ser.to_numpy(), 1e-12)
          and close(rl_[rl_.index.month == 10].to_numpy(), a_ser.to_numpy(), 1e-12))
    dd = DR["denton"]
    xd = TR.denton(dd["annual"], 4, dd["indicator"], "sum")
    check("Denton(비례, 1차 차분) = 기준값(statsmodels dentonm)", close(xd, dd["x"], 1e-8)
          and close(TR.denton(dd["annual"], 4, dd["indicator_ext"], "sum"), dd["x_ext"], 1e-8))
    ok = True
    for conv in ("sum", "average", "first", "last"):
        x_ = TR.denton(dd["annual"], 4, dd["indicator"], conv)
        agg_ = x_.reshape(-1, 4)
        got_ = {"sum": agg_.sum(1), "average": agg_.mean(1), "first": agg_[:, 0], "last": agg_[:, 3]}[conv]
        ok &= close(got_, dd["annual"], 1e-10)
    check("Denton 제약 4종(sum·average·first·last) 정확히 만족", ok)
    quiet(pg.convert, "CNNSA", qp, method="denton", name="RD")
    rd_ = qp["RD"].dropna()
    check("convert denton(지표 없음, agg=sum → 합 제약)", close(rd_.groupby(rd_.index.year).sum().to_numpy(), a_ser.to_numpy(), 1e-9))
    ind = w["CN"]
    cl = quiet(pg.convert, "CNNSA", qp, method="chow-lin", indicator=ind, name="RCL")
    rcl = qp["RCL"].dropna()
    yv, Xv = a_ser.to_numpy(), np.column_stack([np.ones(len(rcl)), ind.reindex(rcl.index).to_numpy()])
    Cm = np.kron(np.eye(len(yv)), np.ones((1, 4)))
    rho_ = cl.attrs["convert"]["rho"]

    def cl_fixed(r):
        jj = np.arange(len(rcl))
        V = r ** np.abs(jj[:, None] - jj[None, :]) / (1 - r * r)
        W = Cm @ V @ Cm.T
        Wi = np.linalg.inv(W)
        b = np.linalg.solve((Cm @ Xv).T @ Wi @ (Cm @ Xv), (Cm @ Xv).T @ Wi @ yv)
        u = yv - Cm @ Xv @ b
        s2 = u @ Wi @ u / len(yv)
        return Xv @ b + V @ Cm.T @ Wi @ u, -0.5 * len(yv) * (np.log(2 * np.pi * s2) + 1) - 0.5 * np.linalg.slogdet(W)[1]
    grid = np.linspace(-0.99, 0.99, 1981)
    rbest = grid[int(np.argmax([cl_fixed(r)[1] for r in grid]))]
    check("Chow-Lin: 합 제약 정확, 고정 ρ의 GLS 식 그대로(독립 계산), ρ = 로그우도 최대(촘촘한 격자)",
          close(rcl.groupby(rcl.index.year).sum().to_numpy(), yv, 1e-9) and close(rcl.to_numpy(), cl_fixed(rho_)[0], 1e-9)
          and abs(rho_ - rbest) < 2e-3, f"ρ = {rho_:.4f}")
    check("chow-lin 지표 없음 → 오류", raises(lambda: pg.convert("CNNSA", qp, method="chow-lin"), ValueError, "indicator"))
    y_ = w["CNNSA"].dropna().to_numpy()
    ok = True
    for key, d_ in DR["stl_log"].items():
        S_, T_, R_, W_ = TR.stl(np.log(y_), 4, **d_["kw"])
        ok &= close(S_, d_["seasonal"], 1e-9, 1e-12) and close(T_, d_["trend"], 1e-9) and close(W_, d_["weights"], 1e-8, 1e-10)
        if not ok:
            print("     STL 불일치:", key)
    check("STL(기본·강건·창 지정 4종) 계절·추세·강건 가중치 = 기준값(statsmodels)", ok)
    ok = True
    for model, d_ in DR["classical"].items():
        S_, T_, R_ = TR.classical(y_, 4, model)
        tr_ = np.array([np.nan if v is None else v for v in d_["trend"]])
        ok &= close(S_, d_["seasonal"], 1e-12) and np.array_equal(np.isnan(T_), np.isnan(tr_)) \
            and close(T_[~np.isnan(T_)], tr_[~np.isnan(tr_)], 1e-12)
    check("고전 분해(가법·승법) = 기준값(statsmodels seasonal_decompose)", ok)
    r_ = quiet(w.seas, "CNNSA", model="multiplicative")
    S_, _, _, _ = TR.stl(np.log(y_), 4)
    check("wf.seas 승법 STL: 로그 분해의 exp가 계절 요인, 조정 = 실측/요인, _SA·_SF 씀",
          close(w["CNNSA_SF"].dropna(), np.exp(S_), 1e-12) and close(w["CNNSA_SA"].dropna(), y_ / np.exp(S_), 1e-12)
          and close(r_.table["조정"], y_ / np.exp(S_), 1e-12))
    r2_ = quiet(w.seas, "CNNSA", method="classical", name="CNC", write=True)
    check("wf.seas 고전 가법: 조정 = 실측 − 계절", close(w["CNC_SA"].dropna(), y_ - TR.classical(y_, 4)[0], 1e-12)
          and len(r2_.table) == len(y_))
    check("연간 계절조정 → 오류", raises(lambda: pg.seas("CNNSA"), ValueError, "연간"))
    with tempfile.TemporaryDirectory() as tmp:
        quiet(w.save, os.path.join(tmp, "pg.eqw"))
        w5 = quiet(eqn.wfopen, os.path.join(tmp, "pg.eqw"))
        check("저장·열기: 메타데이터·페이지(페이지 안 페이지까지)", w5.meta("CNNSA")["agg"] == "sum"
              and "annual" in w5.pages and "q" in w5.page("annual").pages
              and close(w5.page("annual").page("q")["RD"].dropna(), rd_, 1e-15))

    print("\n" + "=" * 80)
    print("비선형 추정 — 식 하나의 NL-2SLS · 비선형 시스템 객체 (D64)")
    print("=" * 80)
    wn = eqn.datasets.load("toy_q")
    lin_ = quiet(wn.equation("lin_").tsls, "CN c Y CN(-1) @inst G R CN(-1) Y(-1)")
    cn_ = quiet(wn.equation("cn_").tsls, "CN = c(1) + c(2)*Y + c(3)*CN(-1) @inst G R CN(-1) Y(-1)")
    check("NL-2SLS: c(n) 꼴로 쓴 선형 식을 tsls하면 선형 TSLS와 같은 계수·표준오차, 추정법 이름 NL-TSLS · Sargan",
          close(cn_.coefs.to_numpy(), lin_.coefs.to_numpy(), 1e-8) and close(cn_.stderrs.to_numpy(), lin_.stderrs.to_numpy(), 1e-6)
          and cn_.stats["method"] == "NL-TSLS" and cn_.stats["sargan_df"] == 2)
    nl_ = quiet(wn.equation("nl_").tsls, "CN = c(1) + c(2)*Y^c(3) + c(4)*CN(-1) @start 10 0.5 1 0.2 @inst G R CN(-1) Y(-1) POIL")
    txt_ = nl_.output().text() if hasattr(nl_.output(), "text") else str(nl_.output())
    check("NL-2SLS: 계수에 비선형인 식 · 결과 표에 Sargan 과대식별 검정 · c(n) 식은 nls·tsls·fixed만",
          nl_.method == "tsls" and abs(float(nl_.coefs["c(3)"]) - 1) < 0.05 and "Sargan" in txt_
          and raises(lambda: quiet(wn.equation("g_").gmm, "CN = c(1) + c(2)*Y @inst G R"), Exception, "c(n)"))
    sn = wn.system("nlsys")
    quiet(sn.append, "CN = c(1) + c(2)*Y^c(3) + c(4)*CN(-1) @start 10 0.5 1 0.2", "I = c(5) + c(6)*Y(-1)^c(3) + c(7)*R",
          "@inst G R CN(-1) Y(-1) POIL")
    got = {}
    for meth in ("ols", "sur", "tsls", "three_sls", "fiml"):
        quiet(getattr(sn, meth))
        got[meth] = sn.coefs.copy()
    check("비선형 시스템 객체: 다섯 추정법이 모두 풀리고 공유 계수 c(3)은 하나(두 식의 표에 함께), nonlinear 표시",
          sn.nonlinear and all(len(v) == 7 for v in got.values()) and all(abs(float(v["c(3)"]) - 1) < 0.05 for v in got.values())
          and "식1:c(3) · 식2:c(3)" in sn.output().data.to_string(), str({k: round(float(v["c(3)"]), 4) for k, v in got.items()}))
    quiet(sn.sur, start={"c(1)": 10, "c(2)": 0.5, "c(3)": 1.0, "c(4)": 0.2, "c(5)": 4, "c(6)": 0.15, "c(7)": -1})
    w_ = sn.wald("c(4) = 0")
    eqs_ = quiet(sn.make_equations)
    check("비선형 시스템: start 사전 · Wald 검정 · 계수를 고정한 식으로 모델에(make_equations)",
          w_.statistic > 10 and [e.name for e in eqs_] == ["nlsys_cn", "nlsys_i"] and eqs_[0].method == "fixed"
          and close(float(eqs_[0].coefs["c(3)"]), float(sn.coefs["c(3)"]), 1e-12))
    bad = wn.system("bad")
    quiet(bad.append, "CN = c(1) + c(2)*Y^c(3) @start 1 2", "I c Y(-1) R")
    bad2 = wn.system("bad2")
    quiet(bad2.append, "CN = c(1) + c(2)*Y^c(3)", "I c Y(-1) R @start 1 2 3")
    check("비선형 시스템: @start 수가 계수와 다르면 · 추정식 꼴에 @start면 오류 · 없는 계수의 시작값",
          raises(lambda: quiet(bad.sur), ValueError, "@start") and raises(lambda: quiet(bad2.sur), ValueError, "@start")
          and raises(lambda: quiet(sn.sur, start={"c(9)": 1}), ValueError, "없는 계수"))
    with tempfile.TemporaryDirectory() as tmp:
        quiet(wn.save, os.path.join(tmp, "nl.eqw"))
        wn2 = quiet(eqn.wfopen, os.path.join(tmp, "nl.eqw"))
        check("비선형 시스템: 저장·열기 — 같은 설정(start 포함)으로 다시 추정해 같은 계수",
              close(wn2.system("nlsys").coefs.to_numpy(), sn.coefs.to_numpy(), 1e-8))

    # 출시 전 점검(QA)에서 고친 것
    rng_ = np.random.default_rng(7)
    wq = quiet(eqn.wfcreate, "qa", "Q", "1700Q1", "1899Q4")
    if wq is not None:
        n_ = len(wq.data)
        x1 = rng_.uniform(1, 3, n_)
        x2 = rng_.normal(size=n_)
        y1 = 1 + 0.8 * x1 ** 0.5 + 0.3 * x2 + rng_.normal(scale=0.05, size=n_)
        yp = np.exp(1.5 + 0.5 * x2 + rng_.normal(scale=0.05, size=n_))
        yp[::40] = -1.0                                             # 표본 안 20기: log(YP)가 수가 아니다
        wq["X1"], wq["X2"], wq["Y1"], wq["YP"] = x1, x2, y1, yp
        sq_ = wq.system("dom")
        quiet(sq_.append, "Y1 = c(1) + c(2)*X1^c(3) + c(4)*X2 @start 1 1 1 0", "log(YP) = c(5) + c(6)*X2")
        quiet(sq_.sur)
        check("비선형 시스템: 식이 수가 아닌 기간(log(음수))은 표본에서 뺀다 — 참값 가까이, 표준오차가 있다(QA)",
              len(sq_._index) == n_ - 20 and abs(float(sq_.coefs["c(3)"]) - 0.5) < 0.1 and np.isfinite(sq_.stderrs.to_numpy()).all(),
              f"{len(sq_._index)} {sq_.coefs.round(3).tolist()}")
        su_ = wq.system("unid")
        quiet(su_.append, "Y1 = c(1) + c(2)*c(3)*X1 + c(4)*X2 @start 1 1 1 0", "log(YP) = c(5) + c(6)*X2")
        quiet(su_.ols)
        check("비선형 시스템: 곱으로만 든 계수(c(2)*c(3))는 식별되지 않음 — 표준오차를 내지 않고 알린다(QA)",
              not su_.fit.extra["identified"] and np.isnan(su_.stderrs["c(2)"]) and not su_.fit.extra["converged"])
        sr_ = wq.system("rs")
        quiet(sr_.append, "Y1 = c(1) + c(2)*X1^c(3) + c(4)*X2 @start 1 1 1 0", "log(YP) = c(5) + c(6)*X2")
        quiet(sr_.sur, restrict="c(4) = c(6)")
        check("restrict를 글자로 줘도 저장되는 설정은 제약 목록(QA)", sr_.options["restrict"] == ["c(4) = c(6)"]
              and abs(float(sr_.coefs["c(4)"]) - float(sr_.coefs["c(6)"])) < 1e-10)
        bad_lines = {"@smpl": "Y1 = c(1) + c(2)*X1 @smpl 1750Q1 1800Q4", "ar": "Y1 = c(1) + c(2)*X1 + ar(1)", "pdl": "Y1 c pdl(X1,4,2)"}
        errs = {}
        for key, line in bad_lines.items():
            sb = wq.system(f"bad_{key.strip('@')}")
            quiet(sb.append, line, "log(YP) = c(5) + c(6)*X2")
            errs[key] = raises(lambda sb=sb: quiet(sb.ols), ValueError, key.strip("@"))
        check("시스템 식의 @smpl · ar(…) · pdl(…)은 알기 쉬운 오류(말없이 무시하거나 엉뚱한 오류가 아니라)(QA)", all(errs.values()), str(errs))
        check("시작값의 계수 이름은 'c(3)'·번호 — 'c3'은 알기 쉬운 오류 · 선형 FIML도 start 사전을 받는다(QA)",
              raises(lambda: quiet(sq_.sur, start={"c3": 1}), ValueError, "계수 이름")
              and quiet(wn.system("s2lin").append("I c Y(-1) R", "RL c R").fiml, start={"c(1)": 4}).method == "fiml")
        wq["YX"] = 3 + 2 * x2
        sz_ = wq.system("zero")
        quiet(sz_.append, "YX c X2", "Y1 c X1 X2")
        check("잔차가 0인 식(완전히 맞는 식)이 든 SUR은 0 계수·0 표준오차 대신 오류(QA)", raises(lambda: quiet(sz_.sur), ValueError, "잔차가 0"))
        wq["XN"] = x1 - 2.0                                         # 음수가 섞인 설명변수의 분수 거듭제곱
        check("식 하나의 NLS: 추정한 계수에서 식이 수가 아닌 관측치가 있으면 시작값을 그대로 돌려주지 않고 오류(QA)",
              raises(lambda: quiet(wq.equation("neg").ls, "Y1 = c(1) + c(2)*XN^c(3) @start 1 0.8 0.5"), ValueError, "수가 아닌"))

    print("\n" + "=" * 80)
    print("사용자 자료 지키기·일관성 — 지시자 열 이름·글자 칸·별칭 시리즈·@INST·AR 진단·적합값·메시지 (0.9.0 뒤 점검)")
    print("=" * 80)
    tmpz = tempfile.mkdtemp(prefix="eqn-wf-z-")
    wz = eqn.datasets.load("toy_q")
    dfz = wz.to_pandas(["CN", "Y"])
    dfz["TREND"] = wz["Y"].rolling(8, min_periods=1).mean()           # 사용자의 '추세' 시리즈
    pz = os.path.join(tmpz, "with_trend.csv")
    dfz.to_csv(pz)
    wt_ = quiet(eqn.wfopen, pz)
    user_t = wt_["TREND"].copy()
    err_t = raises(lambda: quiet(wt_.equation("e").ls, "CN c @trend"), ValueError, "'TREND' 열")
    quiet(wt_.extend, "2020Q4")
    check("자료의 TREND 열 → @trend가 몰래 쓰지 않고 이름을 바꾸라는 오류 · extend가 사용자 열을 덮지 않는다",
          err_t and close(wt_["TREND"].iloc[:200], user_t.to_numpy()) and np.isnan(wt_["TREND"].iloc[-1]))
    wd_ = eqn.datasets.load("toy_q")
    wd_["D_2008Q4"] = wd_["Y"]
    wd_["_q2"] = wd_["CN"]
    check("@d(P)·@seas도 같은 이름(대소문자 무시)의 사용자 열이면 오류", raises(lambda: wd_.eval("@d(2008Q4)"), ValueError, "D_2008Q4")
          and raises(lambda: quiet(wd_.equation("s").ls, "CNNSA c @seas"), ValueError, "'_q2'"))
    wr_ = eqn.datasets.load("toy_q")
    e_r = quiet(wr_.equation("e").ls, "CN c @trend @seas(2) @d(2008Q4) @step(2010Q1)")
    pr_ = quiet(wr_.write, os.path.join(tmpz, "ind.csv"), smpl=False)
    wr2 = quiet(eqn.wfopen, pr_)
    e_r2 = quiet(wr2.equation("e").ls, "CN c @trend @seas(2) @d(2008Q4) @step(2010Q1)")
    quiet(wr2.extend, "2020Q4")
    wr_["TREND"] = 5.0
    quiet(wr_.extend, "2020Q4")
    check("지시자 열을 내보냈다 다시 열면(값이 같다) 지시자로 받는다 · 대입한 지시자 열은 사용자 자료(기간을 늘려도 다시 계산 안 함)",
          close(e_r.coefs.to_numpy(), e_r2.coefs.to_numpy()) and wr2.elem("TREND", "2020Q4") == 203.0
          and np.isnan(wr_.elem("TREND", "2020Q4")) and "TREND" not in wr_._data.indicators)
    wc_ = eqn.datasets.load("toy_q")
    check("지시자 이름·시차범위 TO는 대소문자 무시 · ls 글자의 # 뒤는 주석",
          list(quiet(wc_.equation("u").ls, "CN c @TREND @STEP(2008Q4) Y(-1 TO -2)  # 주석").coefs.index)
          == ["const", "TREND", "STEP_2008Q4", "Y.t(-1)", "Y.t(-2)"])
    a_ = quiet(wc_.equation("i1").tsls, "CN c Y @INST G R CN(-1)").coefs
    b_ = quiet(wc_.equation("i2").tsls, "CN c Y @inst G R CN(-1)").coefs
    check("@INST(대문자): tsls는 받고 ls는 TSLS로 몰래 바꾸지 않고 거절", close(a_.to_numpy(), b_.to_numpy())
          and raises(lambda: wc_.equation("i3").ls("CN c Y @INST G R"), ValueError, ".tsls"))
    dft = wz.to_pandas(["Y", "CN"]).astype(object)
    dft.iloc[3, 0] = "n.a."
    dft["NOTE"] = "메모"
    ptx = os.path.join(tmpz, "textcell.csv")
    dft.to_csv(ptx)
    logs = io.StringIO()
    hnd = logging.StreamHandler(logs)
    logging.getLogger("equion").addHandler(hnd)
    try:
        wtx = quiet(eqn.wfopen, ptx)
    finally:
        logging.getLogger("equion").removeHandler(hnd)
    warn_ = logs.getvalue()
    check("csv의 숫자가 아닌 칸('n.a.') → 열 전체가 글자형이 아니라 그 칸만 결측 · 열·시점·값을 경고 · 추정이 된다",
          all(str(t) == "float64" for t in wtx.data.dtypes) and np.isnan(wtx.elem("Y", "1970Q4"))
          and "Y: 1970-10-01 'n.a.'" in warn_ and "NOTE(200칸)" in warn_ and quiet(wtx.equation("e").ls, "Y c CN").nobs == 199,
          warn_[:160])
    wa_ = eqn.datasets.load("toy_q")
    ma_ = wa_.model("m").merge("I c Y(-1) R", "CN c Y CN(-1)").append("Y = CN + I + G")
    quiet(ma_.solve, "2000Q1", "2000Q4")
    quiet(ma_.solve, "2010Q1", "2010Q4")
    sc_ = quiet(ma_.scenario, "hi").override("G", wa_["G"] * 1.2)
    quiet(ma_.solve, "2000Q1", "2000Q4")
    sc_.clear()
    quiet(ma_.solve, "2010Q1", "2010Q4")
    check("별칭 시리즈는 마지막 풀이만(구간 밖은 빈 칸) — 앞 풀이·지운 시나리오의 값이 남지 않는다",
          int(wa_["Y_0"].notna().sum()) == 4 and np.isnan(wa_.elem("Y_0", "2000Q1")) and np.isnan(wa_.elem("Y_1", "2000Q1"))
          and int(wa_["Y_1"].notna().sum()) == 4)
    wu_ = eqn.datasets.load("toy_q")
    wu_["I_1"] = 123.0
    wu_["G_C"] = 5.0
    mu_ = wu_.model("m").merge("I c Y(-1) R", "CN c Y CN(-1)").append("Y = CN + I + G")
    quiet(mu_.scenario, "s1")
    check("별칭과 이름이 같은 사용자 시리즈(I_1·G_C)는 덮어쓰지 않고 오류", raises(lambda: mu_.solve("2010Q1", "2010Q4"), ValueError, "I_1")
          and raises(lambda: mu_.control("Y", "G", 600.0, "2010Q1", "2010Q2"), ValueError, "G_C")
          and (wu_["I_1"] == 123.0).all() and (wu_["G_C"] == 5.0).all())
    ws_ = eqn.datasets.load("toy_q")
    ms_ = ws_.model("m").merge("I c Y(-1) R", "CN c Y CN(-1)").append("Y = CN + I + G")
    quiet(ms_.solve, "2010Q1", "2010Q4")
    p_s = quiet(ws_.save, os.path.join(tmpz, "results.eqw"))   # 옛 폴더 — 목록이 없는 옛 워크파일을 흉내 낸다
    ws2 = quiet(eqn.wfopen, p_s)
    quiet(ws2.obj("m").solve, "2011Q1", "2011Q4")
    man_ = json.loads(open(os.path.join(p_s, "workfile.json"), encoding="utf-8").read())
    man_.pop("results")
    with open(os.path.join(p_s, "workfile.json"), "w", encoding="utf-8") as fh_:
        json.dump(man_, fh_)
    ws3 = quiet(eqn.wfopen, p_s)
    quiet(ws3.obj("m").solve, "2012Q1", "2012Q4")
    check("저장한 워크파일을 다시 열어 풀어도 된다(결과 시리즈 목록 'results') · 목록이 없는 옛 워크파일도",
          np.isnan(ws2.elem("Y_0", "2010Q1")) and np.isfinite(ws2.elem("Y_0", "2011Q1")) and np.isfinite(ws3.elem("Y_0", "2012Q1")))
    wg_ = eqn.datasets.load("toy_q")
    e_ar = quiet(wg_.equation("e_ar").ls, "RL c R ar(1)")
    d_ar = e_ar.diagnostics()
    check("AR 오차식: 낱개 검정(serial_lm·white·reset)과 diagnostics()가 같은 기준 — 잔차 검정만, 맞는 거절 문구",
          raises(lambda: e_ar.serial_lm(2), ValueError, "AR 오차가 없는 OLS 식에만") and raises(lambda: e_ar.white(), ValueError, "ar(1)")
          and list(d_ar.data.index) == ["Ljung-Box Q(4)", "ARCH LM(1)", "Jarque-Bera"] and "AR 오차식이라" in d_ar.text())
    e_f = quiet(wg_.equation("e_f").ls, "-CN c Y")
    f0 = e_f.fitted.copy()
    cn0 = wg_["CN"]
    wg_["CN"] = cn0 * 2
    f1 = e_f.fitted.copy()
    wg_["CN"] = cn0
    check("적합값은 추정할 때의 값 — 추정 뒤 자료를 바꿔도 달라지지 않는다", close(f0.to_numpy(), f1.to_numpy(), 0, 0))
    wm_ = eqn.datasets.load("toy_q")
    mm_ = wm_.model("m").merge("I c Y(-1) R", "CN c Y CN(-1)").append("Y = CN + I + G")
    wy_ = eqn.datasets.load("toy_a")
    check("메시지: 빈 구간은 기간 라벨로 · reps·window는 1 이상 · 연간 elem의 정수 해는 글자로",
          raises(lambda: mm_.solve("2012Q4", "2010Q1"), ValueError, "시작 2012Q4")
          and raises(lambda: mm_.forecast("2021Q4", "2020Q1"), ValueError, "시작 2021Q4")
          and raises(lambda: mm_.stochastic("2015Q1", "2015Q4", reps=0), ValueError, "reps는 1 이상")
          and raises(lambda: wm_.fill("I", method="growth", window=0), ValueError, "window는 1 이상")
          and raises(lambda: wy_.elem("Y", 2000), IndexError, "wf.elem('Y', '2000')"))

    # ==================================================================
    # F. 다시 계산 · 이름 바꾸기 · 견주기 (0.14.0, D79)
    # ==================================================================
    print("\n" + "=" * 80)
    print("  F. 다시 계산 · 이름 바꾸기 · 견주기 (D79)")
    print("=" * 80)

    def world(cn="CN", r="R", scale=1.0, smpl=("1980Q1", "2012Q4")):
        """여러 추정법 · 모형 · 시나리오 · 그 밖의 객체가 든 워크파일 — 이름과 자료를 바꾸어 가며 같은 것을 만든다."""
        w = eqn.datasets.load("toy_q")
        if cn != "CN" or r != "R":
            w._wt.data.data = w.data.rename(columns={"CN": cn, "R": r})
            w._meta = {{"CN": cn, "R": r}.get(k, k): v for k, v in w._meta.items()}
        path_ = w[r] + 1                                  # 시나리오의 경로는 자료를 바꾸어도 그대로인 값
        w[r] = w[r] * scale
        w.smpl(*smpl)
        q = {
            "e_ols": lambda e: e.ls(f"I c Y(-1) {r}"),
            "e_hac": lambda e: e.ls(f"dlog({cn}) c dlog(Y) dlog({cn}(-1)) @seas", cov="hac", lags=3),
            "e_yoy": lambda e: e.ls(f"{cn}.yoy c Y.yoy {r}(-1 to -2) @smpl 1990Q1 2009Q4", cov="hc1"),
            "e_iv": lambda e: e.tsls(f"{cn} c Y {cn}(-1) @inst G {r} {cn}(-1) Y(-1)"),
            "e_iv2": lambda e: e.tsls(f"{cn} c Y {cn}(-1)", inst=["G", r, f"{cn}(-1)", "Y(-1)"]),
            "e_wls": lambda e: e.wls(f"I c Y(-1) {r}", weights=f"1/{cn}"),
            "e_gmm": lambda e: e.gmm(f"{cn} c Y {cn}(-1) @inst G G(-1) {r} {cn}(-1) Y(-1)"),
            "e_liml": lambda e: e.liml(f"{cn} c Y {cn}(-1) @inst G G(-1) {r} {cn}(-1) Y(-1)"),
            "e_nls": lambda e: e.nls(f"I = c(1) + c(2)*Y(-1) + c(3)*{r}"),
            "e_ar": lambda e: e.ls(f"I c Y(-1) {r} ar(1)"),
            "e_pdl": lambda e: e.ls(f"I c pdl({r}, 4, 2)"),
            "e_fix": lambda e: e.fixed(f"I c Y(-1) {r}", [5.0, 0.15, -1.0]),
        }
        for k, fn in q.items():
            quiet(fn, w.equation(k))
        m_ = w.model("m").merge(w.obj("e_ols"), w.obj("e_iv")).append(f"Y = {cn} + I + G")
        m_.scenario("hi", alias="_h").override(r, path_).exclude("I", "2010Q1", "2010Q4").add_factor(cn, 2.0)
        quiet(m_.solve, "2008Q1", "2011Q4", scenario="baseline")
        quiet(m_.solve, "2008Q1", "2011Q4", scenario="hi", mode="static")
        w.group("grp", cn, "I", f"{cn}_0")
        w.graph("gr", [cn, r], look={"set": {r: {"axis": "right"}}})
        quiet(w.system("s").append(f"I c Y(-1) {r}", f"{cn} c Y {cn}(-1)", f"@inst G {r} {cn}(-1) Y(-1)").three_sls)
        quiet(w.var, "v", [f"dlog({cn})", r], lags=2)
        w.text("t", f"{cn} 를 설명하는 글")
        return w

    def body(w, skip=()):
        d = eqfile.to_document(w)
        for o_ in d["objects"]:
            for s_ in o_.get("solved") or []:
                s_.pop("at", None)
        d["objects"] = [o_ for o_ in d["objects"] if o_["name"] not in skip]
        return json.loads(eqfile.dumps({k: v for k, v in d.items() if k not in ("revision", "written_by", "created", "modified", "log", "name", "title")}))

    wa, wb = world(), world(cn="CONS")
    e_held, m_held = wa.obj("e_iv"), wa.obj("m")
    got_ = wa.rename("cn", "CONS")
    da_, db_ = body(wa, skip=("t",)), body(wb, skip=("t",))
    off_ = [k for k in da_ if da_[k] != db_[k]]
    check("이름 바꾸기: 처음부터 그 이름으로 만든 파일과 저장한 내용이 같다(열두 추정법 · 모형 · 시나리오 · 시스템 · VAR · 그룹 · 그래프)",
          not off_ and wa.stale() == [], str(off_))
    check("이름 바꾸기: 바뀐 것을 알린다 — 풀이 결과 시리즈까지, 메모의 글은 그대로 두고 이름을 댄다",
          got_["renamed"] == [["CN", "CONS"], ["CN_0", "CONS_0"], ["CN_h", "CONS_h"]] and got_["texts"] == ["t"]
          and "CN 를" in wa.obj("t").md and {"kind": "model", "name": "m"} in got_["changed"]
          and not any(x["name"] == "e_ols" for x in got_["changed"]))
    check("이름 바꾸기: 들고 있던 객체가 그대로 이 워크파일의 것 — 이어서 풀린다",
          wa.obj("e_iv") is e_held and wa.obj("m") is m_held and "CONS(-1)" in e_held.coefs.index
          and quiet(m_held.solve, "2009Q1", "2009Q4").counts()["ok"] == 4)
    wa["R"] = wa["R"] * 1.01
    old_ = {(x["object"], x.get("scenario")) for x in wa.stale()}
    wa.rename("R", "RATE")
    check("이름 바꾸기: 낡은 것은 낡은 채로, 낡지 않은 것은 낡지 않은 채로",
          {(x["object"], x.get("scenario")) for x in wa.stale()} == old_ and ("e_ols", None) in old_ and ("e_hac", None) not in old_)
    wa.rename("e_iv", "cons_eq")
    wa.rename("m", "nara")
    check("객체의 이름 바꾸기: 모형이 쓰는 식 · 결과 시리즈의 임자도", wa.obj("nara")._eq_names == ["e_ols", "cons_eq"]
          and all(v.startswith("모델 nara·") for v in wa._results.values()) and "m" not in wa
          and quiet(wa.obj("nara").solve, "2009Q1", "2009Q4").counts()["ok"] == 4)
    was_ = body(wa)
    bad_ = [("Y", "I", "이미 시리즈"), ("Y", "log", "함수"), ("Y", "nara", "이미 model"), ("Y_0", "Z", "풀이 결과"), ("nope", "Z", "아닙니다"),
            ("Y", "Y", "같습니다"), ("Y", "1a", "쓸 수 없는"), ("nara:hi", "z", "시나리오"), ("nara", "Y", "이미 시리즈"), ("nara", "grp", "이미 group")]
    check("이름 바꾸기: 못 바꾸는 이름은 까닭을 말하고 아무것도 바뀌지 않는다",
          all(raises(lambda a=a, b=b: wa.rename(a, b), ValueError, c) for a, b, c in bad_) and body(wa) == was_)
    wa.rename("Y", "y")
    check("대소문자만 바꾸기", "y" in wa.data.columns and "Y" not in wa.data.columns and wa.obj("cons_eq").spec.split()[2] == "y")
    wn_ = eqn.datasets.load("toy_q")
    wn_["COV"] = wn_["R"]
    wn_["HAC"] = wn_["R"] + 1
    quiet(wn_.equation("e").ls, "I c Y(-1) HAC COV", cov="hac")
    wn_.graph("g_all", ["C*"])
    before_ = [str(c) for c in wn_.obj("g_all")._columns()]
    wn_.rename("HAC", "H2")
    wn_.rename("COV", "ZZ")
    check("설정 낱말과 같은 시리즈 이름(HAC · COV)도 설정은 건드리지 않는다 · 무늬로 적은 그래프는 그리던 시리즈 그대로",
          wn_.obj("e").eq.cov_type == "hac" and wn_.obj("e").spec == "I c Y(-1) H2 ZZ" and quiet(wn_.obj("e").refresh).eq.cov_type == "hac"
          and [str(c) for c in wn_.obj("g_all")._columns()] == ["ZZ" if c == "COV" else c for c in before_])

    wk_ = eqn.datasets.load("toy_q")
    wk_._wt.data.data = wk_.data.rename(columns={"CN": "민간 소비", "I": "투자"})     # 가져온 파일의 한글 열 이름
    wk_.graph("g_k", ["민간 소비", "투자", "Y"])
    wk_.text("t_k", "투자는 Y를 따라간다")
    r1_, r2_, r3_ = wk_.rename("민간 소비", "CN"), wk_.rename("투자", "I"), wk_.rename("Y", "GDP")
    check("한글이거나 빈칸이 든 열 이름도 바꾼다 — 그래프까지, 메모에는 토씨가 붙은 이름도 찾아 알린다", wk_.obj("g_k").series == ["CN", "I", "GDP"]
          and r1_["texts"] == [] and r3_["texts"] == ["t_k"] and quiet(wk_.equation("e_k").ls, "CN c GDP I").nobs == 200, f"{r1_} {r2_} {r3_}")

    wr, wq = world(), world(scale=1.02)
    wr["R"] = wr["R"] * 1.02
    wr.smpl("2000Q1", "2005Q4")                          # 지금 표본은 다시 계산과 상관이 없어야 한다
    n_old = len(wr.stale())
    res_ = quiet(wr.refresh)
    wr.smpl("1980Q1", "2012Q4")
    skip_ = ("s", "v", "m")
    da_, db_ = body(wr, skip_), body(wq, skip_)
    check("다시 계산: 바뀐 자료로 처음부터 만든 것과 추정 결과가 비트까지 같다(열두 추정법, 지금 표본과 상관없이)",
          n_old > 5 and da_["objects"] == db_["objects"] and res_.left == [] and res_.failed == [], str(res_))
    check("다시 계산: 풀이도 같은 구간 · 방식으로 — 결과 시리즈가 같다",
          all(np.array_equal(wr[c].to_numpy(), wq[c].to_numpy(), equal_nan=True) for c in ("Y_0", "I_0", "CN_0", "Y_h", "CN_h"))
          and wr.obj("m")._solved["hi"]["options"]["mode"] == "static")
    ent_ = {x["object"]: x for x in res_.done if x["kind"] == "equation"}
    check("다시 계산: 앞뒤를 알린다 — 관련 없는 식은 건드리지 않고, 낡은 것이 없으면 아무것도 하지 않는다",
          "e_hac" not in ent_ and ent_["e_ols"]["largest"]["name"] == "R" and ent_["e_ols"]["n_obs"][0] == ent_["e_ols"]["n_obs"][1]
          and [x["scenario"] for x in res_.done if x["kind"] == "solution"] == ["baseline", "hi"]
          and not quiet(wr.refresh).done and quiet(wr.refresh).text() == "")
    wr["R"] = wr["R"] + 0.01
    one_ = quiet(wr.refresh, "e_ols")
    check("다시 계산: 이름을 주면 그것만 · 모르는 이름은 오류", [x["object"] for x in one_.done] == ["e_ols"] and any(x["object"] == "m" for x in one_.left)
          and raises(lambda: wr.refresh("nope"), ValueError, "없습니다") and raises(lambda: wr.refresh("gr"), ValueError, "낡음"))
    keep_ = wr["R"]
    wr["R"] = np.nan
    lost_ = quiet(wr.refresh)
    why_ = {(x["object"], x.get("scenario")): x["why"] for x in lost_.failed}
    check("다시 계산: 추정하지 못한 식은 까닭과 함께 그대로 두고, 그것을 쓰는 모형은 풀지 않는다",
          ("e_ols", None) in why_ and "e_ols" in why_[("m", "baseline")] and wr.obj("e_ols").eq is not None
          and np.isfinite(wr.obj("e_ols").coefs).all() and np.isfinite(wr.elem("Y_0", "2009Q1")), str(lost_))
    wr["R"] = keep_
    wf_ = eqn.datasets.load("toy_q")
    quiet(wf_.equation("a").ls, "I c Y(-1) R")
    quiet(wf_.equation("b").ls, "CN c Y CN(-1)")
    mf_ = wf_.model("m").merge(wf_.obj("a"), wf_.obj("b")).append("Y = CN + I + G")
    quiet(mf_.forecast, "2020Q1", "2020Q4", exog_fill="last")
    wf_.data.loc[wf_.data.index[-2]:, "G"] = 700.0         # 전망 구간의 외생값을 손으로 적었다
    wf_["R"] = wf_["R"] * 1.001
    r_f = quiet(wf_.refresh)
    check("전망은 전망으로 다시 — 손으로 적은 외생 경로는 그대로", (wf_["G"].iloc[-2:] == 700.0).all() and mf_._solved["baseline"]["action"] == "forecast"
          and [x["forecast"] for x in r_f.done if x["kind"] == "solution"] == [True] and r_f.left == [])

    wc_, wd_ = world(), world()
    same_ = wc_.compare(wd_)
    check("견주기: 같은 파일은 같다", same_["equal"] and same_["series"]["same"] > 5 and same_["objects"]["same"] == len(wc_._objects), str(same_)[:300])
    wd_["G"] = wd_["G"].where(wd_.data.index != wd_.data.index[10], 999.0)
    wd_["NEW"] = 1.0
    quiet(wd_.equation("e_ols").ls, "I c Y(-1)")
    quiet(wd_.equation("e_hac").ls, "dlog(CN) c dlog(Y) dlog(CN(-1)) @seas")
    wd_.model("m").append("Q = Y - G")
    wd_.obj("m").scenario("hi").override("R", 3.0)
    wd_.delete("gr")
    df_ = wc_.compare(wd_)
    eqs_ = {x["name"]: x for x in df_["equations"]}
    sets_ = {k: {s["what"]: (s["a"], s["b"]) for s in v["settings"]} for k, v in eqs_.items()}
    check("견주기: 값이 다른 시리즈(처음 다른 기간 · 가장 큰 차이) · 한쪽에만 있는 것",
          not df_["equal"] and [x["name"] for x in df_["series"]["diff"]] == ["G"] and df_["series"]["diff"][0]["n"] == 1
          and df_["series"]["diff"][0]["largest"]["b"] == 999.0 and df_["series"]["only_b"] == ["NEW"]
          and df_["objects"]["only_a"] == [{"name": "gr", "kind": "graph"}])
    check("견주기: 식의 글과 계수 · 표준오차 방식만 다른 식 · 모형의 항등식과 시나리오",
          sets_["e_ols"]["식"] == ("I c Y(-1) R", "I c Y(-1)") and any(c["name"] == "R" and c["b"] is None for c in eqs_["e_ols"]["coefs"])
          and sets_["e_hac"] == {"공분산": ("hac(3)", "보통")} and eqs_["e_hac"]["coefs"] == [] and set(eqs_) == {"e_ols", "e_hac"}
          and {p_["what"] for p_ in df_["models"][0]["parts"]} == {"항등식", "시나리오 hi의 내용"}, str(df_["models"]))
    check("견주기: 주기가 다르면 값은 견주지 않는다", not wc_.compare(eqn.datasets.load("toy_a"))["comparable"]
          and wc_.compare(eqn.datasets.load("toy_a"))["file"][0] == {"what": "주기", "a": "Q", "b": "A"})

    print("\n[G] 함께 추정한 것을 모형의 부품으로 (0.15.0, D81)")
    ga = eqn.datasets.load("toy_q")
    ga.smpl("1980Q1", "2015Q4")
    gv, gk = quiet(ga.var, "v1", ["dlog(P)", "R"], lags=2), quiet(ga.vecm, "k1", ["RL", "R"], rank=1)
    gs = ga.system("s1")
    gs.append("I c Y(-1) R", "CN c Y CN(-1)")
    quiet(gs.sur)
    gm = ga.model("m1").merge("v1", "s1").append("Y = CN + I + G")
    check("이름으로 넣는다 — 식의 계수는 그 객체의 것, 식마다 어디서 나왔는지", gm._eq_names == ["v1_eq1", "v1_eq2", "s1_i", "s1_cn"]
          and [e.origin["object"] for e in gm.equations] == ["v1", "v1", "s1", "s1"] and gv.equations == gm.equations[:2]
          and close(ga.obj("v1_eq2").coefs["(R).t(-1)"], gv.coefs.loc["R(-1)", "R"]) and quiet(gm.solve, "2010Q1", "2012Q4").counts()["ok"] == 12)
    check("같은 것을 두 번 넣어도 식은 그대로 · 없는 이름은 까닭", quiet(gm.merge, "v1")._eq_names == ["v1_eq1", "v1_eq2", "s1_i", "s1_cn"] and raises(lambda: gm.merge("nope"), Exception))
    quiet(gv.estimate, ["dlog(P)", "R"], lags=1)
    check("다시 추정하면 모형 속의 식도 — 푼 결과는 낡은 것으로", len(ga.obj("v1_eq2").coefs) == 3 and close(ga.obj("v1_eq2").coefs["(R).t(-1)"], gv.coefs.loc["R(-1)", "R"])
          and [(x["object"], x["kind"]) for x in ga.stale()] == [("m1", "solution")])
    n_ = ga.data["R"].copy()
    ga["R"] = np.nan
    old_ = gv.coefs.copy()
    bad_ = quiet(ga.refresh)
    check("다시 추정하지 못하면 앞의 결과가 그대로 — 나온 식도, 그것을 쓰는 모형은 풀지 않는다", gv.coefs.equals(old_) and {x["object"] for x in bad_.failed} >= {"v1", "k1", "s1", "m1"}
          and not any(x["object"] in ("v1_eq1", "m1") for x in bad_.done), str(bad_.failed)[:400])
    ga["R"] = n_
    quiet(ga.refresh)
    check("자료를 되돌리면 낡은 것이 없다", ga.stale() == [], str(ga.stale()))
    ge = quiet(ga.ecm, "e1", "log(CN)", ["log(Y)"], lags=1)
    ga.model("m_e").merge("e1").append("Y = CN + I + G")
    a0_ = ga.obj("e1").coefs.iloc[2]
    ga["CN"] = ga["CN"] * (1 + 0.004 * np.cos(np.arange(len(ga.index))))
    r_ = quiet(ga.refresh, "e1")
    check("단기식만 골라도 장기식부터 다시 — 조정 속도가 새 장기 계수로", [x["object"] for x in r_.done][:2] == ["e1_lr", "e1"] and ga.obj("e1").coefs.iloc[2] != a0_
          and repr(float(ga.obj("e1_lr").coefs["log(Y)"])) in ga.obj("e1").spec and ge.shortrun is ga.obj("e1"), str(r_.done)[:300])
    ga.delete("v1", "k1")
    check("지우면 — 모형이 쓰는 식은 남고, 아무도 쓰지 않는 것은 함께 사라진다", ga.obj("v1_eq1").origin is None and gm._eq_names[0] == "v1_eq1"
          and not any(n.startswith("k1") for n in ga._objects))
    check("주기 바꾸기는 시리즈에 정해 둔 집계 방식으로", close(ga.convert("CN", "A").iloc[5], ga["CN"].iloc[20:24].sum()))

    print("\n" + "=" * 80)
    total = len(PASS) + len(FAIL)
    print(f"  RESULT: {len(PASS)} PASS / {len(FAIL)} FAIL  (total {total})  — {time.time() - t0:.1f}s")
    print("  " + ("[OK] ALL PASSED!" if not FAIL else "실패: " + ", ".join(FAIL)))
    print("=" * 80)
    return len(FAIL)


def test_suite():
    """pytest 진입점 — 이 파일의 검사 묶음 전체(하나라도 실패하면 실패). `python tests/test_workfile.py`와 같은 검사."""
    assert main() == 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        sys.exit(99)
