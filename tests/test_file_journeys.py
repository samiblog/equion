#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_file_journeys.py — `.equion` 파일로 일하는 사람의 관점에서 본 시나리오(FJ1~FJ15, docs/TEST_SCENARIOS.md).

실행: uv run python tests/test_file_journeys.py   (종료코드 = 실패 수)

J1~J12(test_journeys)는 프로젝트 폴더의 운영을 본다. 여기서는 파일 하나로 하는 분석을, 예제 자료 '가상 나라'(macro_q·macro_m·macro_a —
공개 통계를 조금씩 바꾼 가상 자료, D71)로 다른 각도에서 본다.

  FJ1  주기를 헷갈린다 — 연 자료에 분기·월 표기·계절 더미
  FJ2  월 자료의 계절성 — 자기상관·계절 더미·월에서 분기로가 분기 자료와 맞는다
  FJ3  위기와 구조 변화 — 시점 더미·Chow·CUSUM·짧은 시리즈의 표본
  FJ4  넘겨받기 — 다른 폴더·다른 이름으로 온 파일을 이어서
  FJ5  git으로 관리 — 작은 고침은 작은 차이
  FJ6  손으로 고친 파일 — 값을 고치면 낡음, 깨지면 분명한 오류, 남겨 둔 명령으로 회복
  FJ7  열어 둔 워크파일과 명령줄이 엇갈린다
  FJ8  연 자료로 긴 전망과 시나리오
  FJ9  AI의 흔한 실수와 회복 — --json 오류
  FJ10 규모 — 시리즈 300개 × 360개월
  FJ11 한글·공백 경로와 제목 — 남긴 명령으로 다른 폴더에서 다시
  FJ12 읽기 전용 파일
  FJ13 식을 다시 추정하면 그 식을 쓴 풀이가 낡는다
  FJ14 객체를 골라 일하는 분석가 — 목록에서 고르고 오른쪽 메뉴 · 빠른 실행 줄 · 한 일로 다시 만든다(D76)
  FJ15 다른 프로그램 습관으로 친 줄 — 이름을 뺀 식 · series 이름 = 식 · 틀린 줄의 안내 · 파일은 그대로
"""

import contextlib
import difflib
import io
import json
import os
import shlex
import shutil
import stat
import sys
import tempfile
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("EQUION_UNDO", "0")                  # 사용자 폴더에 되돌리기용 내용을 남기지 않게
os.chdir(ROOT)

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import equion as eqn  # noqa: E402
from equion.cli import main as cli  # noqa: E402
from equion.workfile import eqfile  # noqa: E402

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f"  — {detail}" if detail and not cond else ""))


def run(args, where=None):
    out, err = io.StringIO(), io.StringIO()
    old = os.getcwd()
    os.chdir(where or old)
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli(list(args))
    finally:
        os.chdir(old)
    return code, out.getvalue(), err.getvalue()


def js(args, where=None):
    code, out, err = run(list(args) + ["--json"], where)
    try:
        return code, json.loads(out or err)
    except ValueError:
        return code, {"_raw": out + err}


def doc(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def raw(path) -> bytes:
    with open(path, "rb") as f:
        return f.read()


def coefs(path, name):
    """파일의 식 객체 계수 {이름: 값}."""
    for o in doc(path)["objects"]:
        if o["name"] == name:
            return o["saved"]["regression_results"]["coefficients"]
    return None


def obj(path, name):
    return next((o for o in doc(path)["objects"] if o["name"] == name), None)


def table(data, column):
    """--json 결과의 표 가운데 그 열이 있는 것 → DataFrame."""
    for t in data.get("tables", []):
        fr = t["frame"]
        if column in fr["columns"]:
            return pd.DataFrame(fr["data"], index=fr["index"], columns=fr["columns"])
    return None


# ---------------------------------------------------------------------------
def fj1(tmp):
    print("\n[FJ1] 주기를 헷갈린다 — 연 자료에 분기·월 표기·계절 더미")
    f = os.path.join(tmp, "연.equion")
    run(["new", f, "--example", "macro_a"])
    before = raw(f)
    cases = [
        (["est", "e", "Y c Y.qoq"], ".yoy"),
        (["est", "e", "Y c @seas"], "연간"),
        (["genr", "Z = @seas"], "연간"),
        (["smpl", "2000Q1", "2010Q4"], "2000 꼴"),
        (["series", "Y", "--start", "2000M1"], "2000 꼴"),
    ]
    got = [(run([f] + a), want) for a, want in cases]
    check("FJ1.1 분기 증가율(.qoq)·계절 더미(@seas)·분기·월 시점 표기 — 모두 종료 코드 3과 고칠 말(.yoy · 연간 · '2000 꼴')",
          all(c == 3 and want in err for (c, _, err), want in got), [(c, err.strip()[:80]) for (c, _, err), _ in got])
    check("FJ1.2 틀린 명령 다섯 번 뒤에도 파일은 한 글자도 바뀌지 않았다(revision·한 일 그대로)", raw(f) == before)
    code, d = js([f, "genr", "GY = Y.yoy"])
    y = doc(f)
    vals = {s["name"]: s["values"] for s in y["series"]}
    ok = code == 0 and abs(vals["GY"][-1] - 100 * (vals["Y"][-1] / vals["Y"][-2] - 1)) < 1e-9
    check("FJ1.3 연 자료의 .yoy는 전년 대비(%) — 2024년 값이 손으로 계산한 것과 같다", ok, (code, d))


def fj2(tmp):
    print("\n[FJ2] 월 자료의 계절성 — 자기상관 · 계절 더미 · 월에서 분기로")
    f = os.path.join(tmp, "월.equion")
    run(["new", f, "--example", "macro_m"])
    code, d = js([f, "an", "acf", "dlog(IP)", "--lags", "24"])
    t = table(d, "자기상관")
    ac = {int(k): float(v) for k, v in zip(t.index, t["자기상관"])} if t is not None else {}
    if t is not None and "시차" in t.columns:
        ac = {int(k): float(v) for k, v in zip(t["시차"], t["자기상관"])}
    check("FJ2.1 계절조정 전 제조업 생산의 월 증가율 — 시차 12·24의 자기상관이 0.5를 넘고 시차 1은 음수(같은 달끼리 닮음)",
          code == 0 and ac.get(12, 0) > 0.5 and ac.get(24, 0) > 0.5 and ac.get(1, 0) < 0, {k: ac.get(k) for k in (1, 12, 24)})
    c1, plain = js([f, "est", "eq_a", "dlog(IP) c dlog(IP(-1))"])
    c2, seas = js([f, "est", "eq_b", "dlog(IP) c dlog(IP(-1)) @seas"])
    dummies = [k for k in seas.get("coefficients", {}) if k.startswith("_M")]
    check("FJ2.2 계절 더미(@seas)는 상수항이 있으면 2~12월 11개 — R²가 크게 오른다(더미 없이 < 0.2, 있으면 > 0.5)",
          c1 == c2 == 0 and len(dummies) == 11 and "_M1" not in dummies
          and plain["statistics"]["r_squared"] < 0.2 < 0.5 < seas["statistics"]["r_squared"],
          (dummies, plain.get("statistics", {}).get("r_squared"), seas.get("statistics", {}).get("r_squared")))
    before = raw(f)
    code, d = js([f, "an", "convert", "CPI", "U", "R", "--to", "Q", "--smpl", "1995M1:2024M12"])
    t = table(d, "CPI")
    q = pd.read_csv(eqn.datasets.path("macro_q"), index_col=0)
    ok = code == 0 and t is not None and len(t) == 120
    if ok:
        diff = max(float(np.max(np.abs(t[c].to_numpy(dtype=float) - q.loc["1995Q1":"2024Q4", c].to_numpy(dtype=float)))) for c in ("CPI", "U", "R"))
        ok = diff < 0.01
    else:
        diff = None
    check("FJ2.3 월 → 분기 평균(주기 변환)이 같은 나라의 분기 자료(macro_q)와 맞는다 — 1995Q1~2024Q4 120기, 차이는 반올림만(금리 두 자리 → < 0.01)",
          ok, (code, diff))
    check("FJ2.4 주기 변환 분석은 보기만 — 파일은 그대로", raw(f) == before)


def fj3(tmp):
    print("\n[FJ3] 위기와 구조 변화 — 시점 더미 · Chow · CUSUM · 짧은 시리즈")
    f = os.path.join(tmp, "분기.equion")
    run(["new", f, "--example", "macro_q"])
    c0, base = js([f, "est", "eq_a", "dlog(CP) c dlog(Y)"])
    c1, dum = js([f, "est", "eq_b", "dlog(CP) c dlog(Y) @d(2020Q2) @d(2020Q3)"])
    t = dum.get("coefficients", {})
    tv = {k: dum["coefficients"][k] / dum["std_errors"][k] for k in t if k.startswith("D_")} if t else {}
    check("FJ3.1 코로나 두 분기 더미(@d) — 두 계수 모두 |t| > 3, 회귀 표준오차가 더미 없을 때보다 작다",
          c0 == c1 == 0 and len(tv) == 2 and all(abs(v) > 3 for v in tv.values())
          and dum["statistics"]["se_regression"] < base["statistics"]["se_regression"], tv)
    code, _, err = run([f, "est", "eq_c", "dlog(CP) c dlog(Y) @d(2030Q1)"])
    check("FJ3.2 자료 밖 시점의 더미 — 종료 코드 3, 자료 기간을 함께 알린다", code == 3 and "1980Q1~2024Q4" in err, err.strip())
    code, d = js([f, "an", "diag", "eq_a", "--chow", "2008Q3"])
    lines = " ".join(d.get("lines", []))
    check("FJ3.3 OLS 식의 진단 — Chow 2008Q3과 CUSUM이 결과에 있다", code == 0 and "Chow 2008Q3" in lines and "CUSUM" in lines, lines[:200])
    run([f, "est", "eq_t", "dlog(CP) c dlog(Y) @inst dlog(G) dlog(X)"])
    code, _, err = run([f, "an", "diag", "eq_t", "--chow", "2008Q3"])
    check("FJ3.4 2SLS 식에 Chow — 종료 코드 3, 'OLS 식에만'과 쓸 수 있는 검정을 알린다", code == 3 and "OLS 식에만" in err and "잔차 검정" in err,
          err.strip()[:160])
    code, d = js([f, "est", "eq_p", "dlog(CP) c dlog(Y) dlog(POIL)"])
    code2, out, _ = run([f, "show", "eq_p"])
    check("FJ3.5 1986년부터 있는 유가를 넣으면 표본이 저절로 1986Q2부터 — 결과에 실제로 쓴 표본이 적힌다",
          code == 0 and d.get("sample") == ["1986Q2", "2024Q4"] and "표본 1986Q2~2024Q4" in out, d.get("sample"))


def fj4(tmp):
    print("\n[FJ4] 넘겨받기 — 다른 폴더 · 다른 이름으로 온 파일")
    src = os.path.join(tmp, "보낸 사람")
    os.makedirs(src)
    f = os.path.join(src, "분석.equion")
    run(["new", f, "--example", "macro_q"])
    run([f, "est", "eq_cp", "dlog(CP) c dlog(Y) dlog(CP(-1))"])
    run([f, "model", "nara", "--add", "eq_cp", "--identity", "Y = CP + I + G + X - M + SD"])
    run([f, "solve", "nara", "--start", "2015Q1", "--end", "2019Q4"])
    original = raw(f)
    rev = doc(f)["revision"]
    dst = os.path.join(tmp, "받은 사람 폴더")
    os.makedirs(dst)
    g = os.path.join(dst, "받은 분석 (최종).equion")
    shutil.copyfile(f, g)
    c1, show = js([g, "show"])
    c2, log = js([g, "log"])
    c3, chk = js([g, "check"])
    check("FJ4.1 받은 파일(한글·공백·괄호 이름) — 개요·한 일·검사가 그대로, 낡은 결과 없음(지문은 경로와 무관)",
          c1 == c2 == c3 == 0 and len(log.get("entries", log.get("log", []))) == 4 and chk.get("ok") and not chk.get("stale"),
          (c1, c2, c3, chk.get("stale")))
    os.environ["EQUION_WHO"] = "lectern"
    try:
        c4, d = js([g, "memo", "handoff", "받아서 이어 봄"])
    finally:
        os.environ["EQUION_WHO"] = "terminal"
    c5, out, _ = run([g, "log"])
    check("FJ4.2 이어서 고치면 고친 차례가 이어지고(+1) 한 일에 누가(Lectern)가 남는다",
          c4 == 0 and d.get("revision") == rev + 1 and "Lectern" in out, (d.get("revision"), rev))
    check("FJ4.3 보낸 쪽 파일은 그대로", raw(f) == original)


def fj5(tmp):
    print("\n[FJ5] git으로 관리 — 작은 고침은 작은 차이")
    f = os.path.join(tmp, "깃.equion")
    run(["new", f, "--example", "macro_q"])
    a = raw(f).decode("utf-8").splitlines()
    run([f, "genr", "S = 1 - CP/Y"])
    b = raw(f).decode("utf-8").splitlines()
    changed = [ln for ln in difflib.unified_diff(a, b, lineterm="", n=0) if ln[:1] in "+-" and not ln.startswith(("+++", "---"))]
    ylines = [ln for ln in a if ln.lstrip().startswith('"values"')]
    check("FJ5.1 시리즈 하나를 더하면 바뀐 줄은 몇 줄뿐(머리·한 일·새 시리즈) — 다른 시리즈의 줄은 그대로",
          len(changed) <= 30 and all(ln in b for ln in ylines), len(changed))
    run([f, "meta", "S", "--unit", "비율"])
    c = raw(f).decode("utf-8").splitlines()
    changed2 = [ln for ln in difflib.unified_diff(b, c, lineterm="", n=0) if ln[:1] in "+-" and not ln.startswith(("+++", "---"))]
    check("FJ5.2 단위 하나를 고치면 바뀐 줄은 열 줄 남짓", len(changed2) <= 16, len(changed2))
    before = raw(f)
    run([f, "show"])
    run([f, "an", "stats", "S"])
    check("FJ5.3 보는 동작(개요·분석)은 파일을 바꾸지 않는다 — git 차이 없음", raw(f) == before)
    data = raw(f)
    check("FJ5.4 줄바꿈 LF · BOM 없음 · 끝은 줄바꿈 — OS가 달라도 같은 글자", b"\r\n" not in data and not data.startswith(b"\xef\xbb\xbf")
          and data.endswith(b"\n"))


def fj6(tmp):
    print("\n[FJ6] 손으로 고친 파일 — 낡음 · 깨짐 · 회복")
    f = os.path.join(tmp, "손.equion")
    run(["new", f, "--example", "macro_q"])
    run([f, "est", "eq_cp", "dlog(CP) c dlog(Y)"])
    run([f, "est", "eq_g", "dlog(G) c dlog(G(-1))"])
    code, script = js([f, "log", "--script"])
    lines = script.get("script") or script.get("lines") or []
    coef = {n: coefs(f, n) for n in ("eq_cp", "eq_g")}
    text = raw(f).decode("utf-8")
    i = text.index('"name": "Y"')
    j = text.index('"values": [', i) + len('"values": [')
    k = text.index(",", j)
    edited = text[:j] + str(float(text[j:k]) + 5.0) + text[k:]
    with open(f, "w", encoding="utf-8", newline="\n") as h:
        h.write(edited)
    c1, chk = js([f, "check"])
    stale = [x["object"] for x in chk.get("stale", [])]
    check("FJ6.1 Y 값 하나를 손으로 고치면 — 형식은 맞고, Y를 쓴 식(eq_cp)만 낡음(eq_g는 아님)",
          c1 == 0 and chk.get("ok") and "eq_cp" in stale and "eq_g" not in stale, (c1, stale))
    run([f, "est", "eq_cp", "dlog(CP) c dlog(Y)"])
    c2, chk2 = js([f, "check"])
    check("FJ6.2 다시 추정하면 낡음이 사라진다", c2 == 0 and not chk2.get("stale"), chk2.get("stale"))
    with open(f, "w", encoding="utf-8", newline="\n") as h:
        h.write(edited[:len(edited) // 3])
    c3, out, err = run([f, "show"])
    check("FJ6.3 잘린 파일 — 종료 코드 3, 'JSON이 아닙니다'와 되돌리는 길(git·백업·log --script), 내부 오류 표시 없음",
          c3 == 3 and "JSON이 아닙니다" in err and "log --script" in err and "Traceback" not in err, err.strip()[:200])
    with open(f, "w", encoding="utf-8", newline="\n") as h:
        h.write(edited.replace('"format": "equion"', '"format": "something"', 1))
    c4, _, err = run([f, "show"])
    check("FJ6.4 머리의 format이 다른 JSON — 종료 코드 3, '.equion 파일이 아닙니다'", c4 == 3 and ".equion 파일이 아닙니다" in err, err.strip()[:120])
    new = os.path.join(tmp, "회복")
    os.makedirs(new)
    codes = []
    for ln in lines:
        words = shlex.split(ln)
        if words and words[0] == "equion":
            codes.append(run(words[1:], where=new)[0])
    back = {n: coefs(os.path.join(new, "손.equion"), n) for n in ("eq_cp", "eq_g")}
    same = bool(codes) and all(abs(back[n][k] - coef[n][k]) < 1e-12 for n in coef for k in coef[n])
    check("FJ6.5 깨지기 전에 남겨 둔 명령(log --script)을 새 폴더에서 차례로 치면 같은 계수로 회복", codes and all(c == 0 for c in codes) and same,
          codes)


def fj7(tmp):
    print("\n[FJ7] 열어 둔 워크파일과 명령줄이 엇갈린다")
    f = os.path.join(tmp, "엇갈림.equion")
    run(["new", f, "--example", "macro_q"])
    wf = eqn.wfopen(f)
    r0 = doc(f)["revision"]
    run([f, "genr", "CLI = Y * 2"])
    wf.genr("API = Y * 3")
    try:
        wf.save(f)
        conflict = False
    except eqfile.ConflictError:
        conflict = True
    d = doc(f)
    names = [s["name"] for s in d["series"]]
    check("FJ7.1 열어 둔 사이 명령줄이 고쳤으면 저장은 거절(ConflictError) — 명령줄의 고침은 남는다",
          conflict and "CLI" in names and "API" not in names and d["revision"] == r0 + 1)
    wf.save(f, force=True)
    d = doc(f)
    names = [s["name"] for s in d["series"]]
    check("FJ7.2 force=True면 덮어쓴다 — 고친 차례는 이어지고(+1) 명령줄의 시리즈는 사라진다(알고 고른 일)",
          d["revision"] == r0 + 2 and "API" in names and "CLI" not in names, (d["revision"], r0))
    wf2 = eqn.wfopen(f)
    wf2.genr("API2 = API + 1")
    wf2.save(f)
    check("FJ7.3 다시 열어 고치면 그냥 저장된다", "API2" in [s["name"] for s in doc(f)["series"]])


def fj8(tmp):
    print("\n[FJ8] 연 자료로 긴 전망과 시나리오")
    f = os.path.join(tmp, "전망.equion")
    run(["new", f, "--example", "macro_a"])
    run([f, "est", "eq_cp", "dlog(CP) c dlog(Y) log(CP(-1)) log(Y(-1))"])
    run([f, "est", "eq_m", "dlog(M) c dlog(Y) dlog(X)"])
    run([f, "model", "nara", "--add", "eq_cp", "--add", "eq_m", "--identity", "Y = CP + I + G + X - M + SD"])
    code, _, err = run([f, "forecast", "nara", "2025", "2030"])
    check("FJ8.1 외생 경로 없이 전망 — 종료 코드 3, 빈 외생변수와 채우는 길(exog_fill)을 알린다", code == 3 and "외생" in err and "exog_fill" in err,
          err.strip()[:160])
    code, d = js([f, "forecast", "nara", "2025", "2030", "--exog-fill", "growth"])
    check("FJ8.2 증가율로 채워 2030년까지 — 6기 모두 정상, 음수가 있는 통계 불일치(SD)는 마지막 값으로 채웠다고 알린다",
          code == 0 and d.get("counts", {}).get("ok") == 6 and d.get("fill_fallback") == ["SD"], (code, d.get("counts"), d.get("fill_fallback")))
    run([f, "scenario", "nara", "x_down", "--shock", "X=-10%@2026:2030"])
    code, d = js([f, "forecast", "nara", "2025", "2030", "--scenario", "x_down", "--exog-fill", "growth"])
    wf = eqn.wfopen(f)
    y0, y1 = wf.data["Y_0"].loc["2025":"2030"].to_numpy(), wf.data["Y_1"].loc["2025":"2030"].to_numpy()
    gap = 100 * (y1 / y0 - 1)
    check("FJ8.3 수출 10% 감소 — 2025년은 같고 2026~2030년은 기준보다 낮다, 첫해 차이는 수출 비중(약 1.4%) 안팎",
          code == 0 and abs(gap[0]) < 1e-9 and np.all(gap[1:] < 0) and -3 < gap[1] < -0.5, np.round(gap, 3).tolist())
    end = eqn.wfopen(f).smpl()[1]
    check("FJ8.4 파일의 기간이 2030년까지 늘었다", end == "2030", end)


def fj9(tmp):
    print("\n[FJ9] AI의 흔한 실수와 회복 — --json 오류")
    f = os.path.join(tmp, "ai.equion")
    run(["new", f, "--example", "macro_q"])
    rev = doc(f)["revision"]
    tries = [
        ([f, "est", "eq_x", "dlog(CP) c dlog(YY)"], "YY"),
        ([f, "est", "소비식", "dlog(CP) c dlog(Y)"], "영문자"),
        ([f, "model", "m", "--add", "eq_x"], "m_model"),
        ([f, "est", "eq_y", "dlog(CP) c", "--bogus", "1"], "--bogus"),
        ([f, "solve", "nothing"], "모형이 아닙니다"),
        ([f, "an", "nosuch", "Y"], "nosuch"),
    ]
    res = [(js(a), want) for a, want in tries]
    ok = all(c == 3 and isinstance(d.get("error"), dict) and want in d["error"].get("message", "") + d["error"].get("usage", "")
             for (c, d), want in res)
    check("FJ9.1 흔한 실수 여섯(없는 변수·한글 객체 이름·시리즈와 겹친 모형 이름·모르는 선택지·없는 모형·없는 분석) — 모두 JSON 오류 하나, 종료 코드 3, 고칠 실마리",
          ok, [(c, (d.get("error") or {}).get("message", d)[:70] if isinstance(d.get("error"), dict) else d) for (c, d), _ in res])
    check("FJ9.2 실수하는 동안 파일은 그대로(고친 차례 같음)", doc(f)["revision"] == rev)
    code, d = js([f, "est", "eq_x", "dlog(CP) c dlog(Y)"])
    check("FJ9.3 고친 명령은 바로 된다(고친 차례 +1)", code == 0 and d.get("revision") == rev + 1, d.get("revision"))


def fj10(tmp):
    print("\n[FJ10] 규모 — 시리즈 300개 × 360개월")
    rng = np.random.default_rng(7)
    lab = [f"{y}M{m}" for y in range(1995, 2025) for m in range(1, 13)]
    big = pd.DataFrame({f"S{i:03d}": 100 * np.exp(np.cumsum(rng.normal(0, 0.01, len(lab)))) for i in range(300)}, index=lab)
    big.index.name = "date"
    csv = os.path.join(tmp, "big.csv")
    big.to_csv(csv)
    f = os.path.join(tmp, "big.equion")
    t = time.time()
    c1, _, _ = run(["new", f, "--data", csv])
    t_new = time.time() - t
    t = time.time()
    c2, out, _ = run([f, "show"])
    t_show = time.time() - t
    t = time.time()
    c3, _, _ = run([f, "genr", "T = S001 + S002"])
    c4, _, _ = run([f, "est", "eq_s", "dlog(S001) c dlog(S002)"])
    t_two = time.time() - t
    size = os.path.getsize(f)
    check("FJ10.1 새 파일 < 10초 · 개요 < 5초 · genr와 추정 둘 < 10초 · 파일 < 5MB",
          c1 == c2 == c3 == c4 == 0 and t_new < 10 and t_show < 5 and t_two < 10 and size < 5_000_000,
          (round(t_new, 2), round(t_show, 2), round(t_two, 2), size))
    check("FJ10.2 개요는 시리즈를 40개까지만 보이고 나머지는 어디서 보는지 알린다(AI가 읽을 분량)",
          "처음 40개" in out and out.count("\n| S") <= 41, out.count("\n| S"))


def fj11(tmp):
    print("\n[FJ11] 한글·공백 경로와 제목 — 남긴 명령으로 다른 폴더에서 다시")
    d1 = os.path.join(tmp, "작업 폴더 2026")
    os.makedirs(d1)
    name = "가상 나라 분석 (2026).equion"
    f = os.path.join(d1, name)
    run(["new", name, "--example", "macro_q", "--title", "가상 나라 — 분기"], where=d1)
    run([name, "est", "eq_cp", "dlog(CP) c dlog(Y) @inst dlog(G) dlog(X)"], where=d1)
    run([name, "memo", "note", "# 판단\\n\\n소비함수는 '2SLS'로 — \"도구\"는 G·X"], where=d1)
    code, d = js([name, "log", "--script"], where=d1)
    lines = d.get("script") or d.get("lines") or []
    d2 = os.path.join(tmp, "다른 PC")
    os.makedirs(d2)
    codes = [run(shlex.split(ln)[1:], where=d2)[0] for ln in lines if ln.startswith("equion ")]
    a, b = doc(f), doc(os.path.join(d2, name))
    ma, mb = (obj(f, "note") or {}).get("md", ""), (obj(os.path.join(d2, name), "note") or {}).get("md", "")
    same = (a["title"] == b["title"] == "가상 나라 — 분기"
            and coefs(f, "eq_cp") == coefs(os.path.join(d2, name), "eq_cp") is not None
            and ma == mb and "'2SLS'" in ma and '"도구"' in ma and "\n\n" in ma)
    check("FJ11.1 한글·공백·괄호 경로, 따옴표가 든 메모 — 남긴 명령을 다른 폴더에서 차례로 치면 제목·계수·메모가 같다",
          code == 0 and codes and all(c == 0 for c in codes) and same, (codes, a.get("title"), b.get("title")))


def fj12(tmp):
    print("\n[FJ12] 읽기 전용 파일")
    f = os.path.join(tmp, "읽기전용.equion")
    run(["new", f, "--example", "macro_q"])
    before = raw(f)
    os.chmod(f, stat.S_IREAD)
    try:
        c1, _, err = run([f, "genr", "Z = Y * 2"])
        c2, out, _ = run([f, "show"])
        left = [n for n in os.listdir(tmp) if n.endswith(".tmp-equion")]
        check("FJ12.1 고치는 동작 — 종료 코드 3, '읽기 전용 파일'이라고(다른 프로그램 탓으로 잘못 알리지 않는다), 파일·임시 파일 그대로",
              c1 == 3 and "읽기 전용" in err and "다른 프로그램" not in err and raw(f) == before and not left, err.strip()[:120])
        check("FJ12.2 보는 동작은 된다", c2 == 0 and out.startswith("# "))
    finally:
        os.chmod(f, stat.S_IREAD | stat.S_IWRITE)
    c3, d = js([f, "genr", "Z = Y * 2"])
    check("FJ12.3 읽기 전용을 풀면 바로 고쳐진다(고친 차례 +1)", c3 == 0 and d.get("revision") == doc(f)["revision"] == 2, d.get("revision"))
    lock = os.path.join(tmp, ".읽기전용.equion.lock")
    hidden = True
    if os.name == "nt":
        import ctypes
        attrs = ctypes.windll.kernel32.GetFileAttributesW(lock)
        hidden = attrs != -1 and bool(attrs & 0x2)
    check("FJ12.4 자물쇠 파일은 숨김(Windows — 탐색기에 .equion만 보이게)", os.path.exists(lock) and hidden)


def fj13(tmp):
    print("\n[FJ13] 식을 다시 추정하면 그 식을 쓴 풀이가 낡는다")
    f = os.path.join(tmp, "낡음.equion")
    run(["new", f, "--example", "macro_q"])
    run([f, "est", "eq_cp", "dlog(CP) c dlog(Y) dlog(CP(-1))"])
    run([f, "est", "eq_m", "dlog(M) c dlog(Y)"])
    run([f, "model", "nara", "--add", "eq_cp", "--add", "eq_m", "--identity", "Y = CP + I + G + X - M + SD"])
    run([f, "solve", "nara", "--start", "2010Q1", "--end", "2019Q4"])
    _, c0 = js([f, "check"])
    run([f, "est", "eq_cp", "dlog(CP) c dlog(Y)"])
    _, c1 = js([f, "check"])
    stale = [(x["object"], x.get("scenario")) for x in c1.get("stale", [])]
    check("FJ13.1 풀이 뒤 식 하나를 다시 추정 — 모형의 풀이(nara · baseline)가 낡음, 다시 추정한 식은 낡지 않음",
          not c0.get("stale") and ("nara", "baseline") in stale and not any(o == "eq_cp" for o, _ in stale), stale)
    run([f, "solve", "nara", "--start", "2010Q1", "--end", "2019Q4"])
    _, c2 = js([f, "check"])
    check("FJ13.2 다시 풀면 낡음이 사라진다", not c2.get("stale"), c2.get("stale"))


def fj14(tmp):
    print("\n[FJ14] 객체를 골라 일하는 분석가 — 목록 · 오른쪽 메뉴 · 빠른 실행 줄 · 한 일로 다시 만든다")
    from equion.cli.serve import Server
    run(["new", os.path.join(tmp, "나라.equion"), "--example", "macro_q"])
    srv = Server(tmp, who="lectern")
    seq = [0]

    def ask(op, **args):
        seq[0] += 1
        return srv.handle({"id": seq[0], "op": op, "args": args})

    from equion.cli import ui as U
    ask("hello", protocol=2, client="Lectern", ui={k: list(v) for k, v in U.VOCAB.items()})
    f = "나라.equion"
    lines = ["smpl 1985Q1 2019Q4", "YD = Y - G", "group demand dlog(CP) dlog(I) dlog(Y)"]
    rs = [ask("line", path=f, text=t) for t in lines]
    ko = ask("line", path=f, text="group 수요 CP I")
    o = ask("objects", path=f)["result"]
    grp = next((x for x in o["sections"] if x["kind"] == "group"), {"items": []})["items"]
    check("FJ14.1 빠른 실행 줄로 표본·새 시리즈·그룹 — 목록에 그룹이 보인다 · 한글 객체 이름은 고칠 꼴을 알린다",
          all(r["ok"] for r in rs) and [x["name"] for x in grp] == ["demand"] and not ko["ok"] and "영문자" in ko["error"],
          [r.get("error") for r in rs + [ko]])
    v = ask("verbs", path=f, names=["demand"])["result"]
    gr = next((x for x in v["items"] if x["id"] == "many.granger"), None)
    vals = dict(gr["do"]["values"], **{"x:lags": 4}) if gr else {}
    r = ask("run", action="an", path=f, values=vals) if gr else {"ok": False}
    md = r["result"]["md"] if r["ok"] else ""
    check("FJ14.2 그룹을 고르고 오른쪽 메뉴의 Granger 인과(시차 4) — 쌍마다 결과", gr is not None and gr["form"] and r["ok"]
          and "dlog(CP)" in md and "dlog(I)" in md, (r.get("error") or "")[:200])
    v = ask("verbs", path=f, names=["CP"])["result"]
    est = next(x for x in v["items"] if x["id"] == "series.est")
    vals = dict(est["do"]["values"], **{"a:spec": "dlog(CP) c dlog(YD) dlog(CP(-1))"})
    r = ask("run", action="est", path=f, values=vals)
    check("FJ14.3 시리즈 CP 를 고르고 '식 추정' — 이름은 저절로(eq_cp) · 식을 고쳐 실행", r["ok"] and est["do"]["values"]["a:name"] == "eq_cp"
          and "eq_cp" in eqn.wfopen(os.path.join(tmp, f))._objects, (r.get("error") or "")[:200])
    for t in ("ls dlog(I) c dlog(Y) dlog(I(-1))", "ls dlog(M) c dlog(Y) dlog(M(-1))"):
        ask("line", path=f, text=t)
    v = ask("verbs", path=f, names=["eq_cp", "eq_i", "eq_m"])["result"]
    mdl = next(x for x in v["items"] if x["id"] == "eqs.model")
    r = ask("run", action="model", path=f, values=dict(mdl["do"]["values"], **{"o:identity": ["Y = CP + I + G + X - M + SD", "YD = Y - G"]}))
    name = mdl["do"]["values"]["a:name"]
    r2 = ask("line", path=f, text=f"solve {name} --start 2010Q1 --end 2019Q4")
    check("FJ14.4 식 셋을 함께 고르고 '모형 만들기'(이름 m1) → 빠른 실행 줄로 풀기 — 실패 없음",
          r["ok"] and r2["ok"] and name == "m1" and r2["result"]["data"]["counts"]["failed"] == 0,
          (r.get("error") or "") + (r2.get("error") or ""))
    sc = ask("screen", name="object", context={"path": f, "names": [name]})["result"]
    labels = [b["label"] for blk in sc["blocks"] if blk["type"] == "buttons" for b in blk["items"]]
    check("FJ14.5 모형 화면 — 구조(첫 보기)와 할 일(풀기·시나리오·전망·안정성)", "구조" in labels and "풀기" in labels and "시나리오 만들기" in labels
          and "동태 안정성" in labels and "m1" in sc["blocks"][-1]["md"], f"{labels}")
    r = ask("line", path=f, text=f"scenario {name} s1 --override G=G*1.05@2015Q1:2019Q4")
    r2 = ask("line", path=f, text=f"solve {name} --scenario s1 --start 2010Q1 --end 2019Q4")
    w = eqn.wfopen(os.path.join(tmp, f))
    gap = float((w["Y_1"] - w["Y_0"]).dropna().iloc[-1]) if r["ok"] and r2["ok"] else 0.0
    check("FJ14.6 시나리오(정부지출 5% — 식으로 쓴 외생 경로) → 생산이 늘어난다", gap > 0, (r.get("error") or "") + (r2.get("error") or ""))
    code, out, _ = run([os.path.join(tmp, f), "log", "--script"])
    script = [ln for ln in out.splitlines() if ln.startswith("equion ")]
    redo = os.path.join(tmp, "다시")
    os.makedirs(redo)
    bad = []
    for ln in script:
        words = shlex.split(ln)
        c, _, e = run(words[1:], redo)
        if c != 0:
            bad.append((ln, e[:120]))
    a, b = coefs(os.path.join(tmp, f), "eq_cp"), coefs(os.path.join(redo, f), "eq_cp")
    same = a is not None and b is not None and all(abs(a[k] - b[k]) < 1e-10 for k in a)
    check("FJ14.7 화면·빠른 실행 줄로 한 일이 명령으로 남아, 새 폴더에서 차례로 치면 같은 파일(계수·풀이)",
          code == 0 and not bad and same and len(script) >= 10, f"{bad[:3]} {len(script)}")


def fj15(tmp):
    print("\n[FJ15] 다른 프로그램 습관으로 친 줄 — 이름을 뺀 식 · series 이름 = 식 · 틀린 줄의 안내")
    from equion.cli.serve import Server
    run(["new", os.path.join(tmp, "나라.equion"), "--example", "macro_q"])
    srv = Server(tmp, who="lectern")
    f = "나라.equion"

    def line(t, **kw):
        return srv.handle({"id": 1, "op": "line", "args": {"path": f, "text": t, **kw}})

    r1, r2 = line("ls CP c Y"), line("ls CP c Y G")
    check("FJ15.1 이름을 뺀 식 — 목표변수로 이름(eq_cp · 두 번째는 eq_cp2) · 앞의 식을 덮지 않는다",
          r1["ok"] and r2["ok"] and r1["result"]["command"].startswith("est eq_cp ") and r2["result"]["command"].startswith("est eq_cp2 "),
          f"{r1.get('error')} {r2.get('error')}")
    r = line("series YD = Y - G")
    check("FJ15.2 series 이름 = 식 — 새 시리즈(genr)로", r["ok"] and r["result"]["command"] == "genr 'YD = Y - G'", r.get("error"))
    rev = doc(os.path.join(tmp, f))["revision"]
    tries = {"equation eq1.ls CP c Y": "모르는 명령", "ls": "ls 이름 식", "smpl 1985Q1": "끝 기간", "show NOPE": "NOPE",
             "an granger": "", "scenario m9 s1": "m9"}
    got = {t: line(t) for t in tries}
    ok = all(not r["ok"] and r["kind"] == "input" and want in r["error"] for (t, want), r in zip(tries.items(), got.values()))
    check("FJ15.3 틀린 줄은 까닭과 고칠 꼴을 알리고 파일은 그대로", ok and doc(os.path.join(tmp, f))["revision"] == rev,
          f"{[(t, r.get('error', '')[:60]) for t, r in got.items() if r['ok'] or not r.get('error')]}"
          + f" {[(t, r.get('error', '')[:70]) for t, r in got.items()]}")
    d = line("ls CP c Y X", dry=True)
    check("FJ15.4 칠 때 미리보기(dry) — 읽은 명령과 지을 이름(eq_cp3) · 파일 그대로",
          d["ok"] and d["result"]["command"].startswith("est eq_cp3 ") and doc(os.path.join(tmp, f))["revision"] == rev, f"{d}")


def fj16(tmp):
    print("\n[FJ16] 분기마다 새 값을 손으로 적는 사람 — 격자에서 붙여 넣고, Claude 는 터미널에서 같은 파일로")
    from equion.cli.serve import Server
    path = os.path.join(tmp, "나라.equion")
    run(["new", path, "--example", "macro_q"])
    srv = Server(tmp, who="lectern")
    f = "나라.equion"

    def ask(op, **a):
        r = srv.handle({"id": 1, "op": op, "args": {"path": f, **a}})
        return r["result"] if r["ok"] else r

    for t in ("smpl 1985Q1 2024Q4", "ls eq_cp dlog(CP) c dlog(Y) dlog(CP(-1))"):
        ask("line", text=t)
    grid = ask("values", names=["Y", "CP", "I"], start=-8)
    check("FJ16.1 격자를 연다 — 끝 8기와 다음에 적을 기간", grid["periods"][-1] == "2024Q4" and grid["ahead"][0] == "2025Q1", f"{grid}"[:200])
    run([path, "memo", "todo", "2025Q1 속보를 넣는다"])                      # 그사이 Claude 가 메모를
    paste = [{"name": n, "period": "2025Q1", "value": v} for n, v in (("Y", "1,262.9"), ("CP", "871.4"), ("I", ""))]
    r = ask("run", action="edit", args={"cells": paste}, opts={"extend": True}, revision=grid["revision"])
    now = ask("values", names=["Y", "CP", "I"], start=-8)
    same = [a["values_digest"] == b["values_digest"] for a, b in zip(grid["columns"], now["columns"])]
    check("FJ16.2 Claude 가 메모를 적어 conflict — 다시 읽으니 세 열의 값은 그대로라, 새 차례로 다시 보내면 된다", r.get("kind") == "conflict" and all(same), f"{r}")
    r = ask("run", action="edit", args={"cells": paste}, opts={"extend": True}, revision=now["revision"])
    d = doc(path)
    check("FJ16.3 새 분기가 붙었다 — 한 일에 둘 다(Claude 의 메모, 사람의 값) · 추정은 아직 낡지 않다(뒤에 붙인 기간)",
          r["changed"] and r["data"]["extended"] == ["2025Q1", "2025Q1"] and d["log"][-1]["who"] == "lectern" and d["log"][-2]["cmd"].startswith("memo")
          and not r["data"]["stale"], f"{r}"[:300])
    r = ask("run", action="edit", args={"cells": [{"name": "Y", "period": "2024Q4", "value": 1255.0}, {"name": "Y", "period": "2025Q1", "value": 1262.4}]})
    check("FJ16.4 지난 분기의 개정 — 이번에는 추정이 낡았다고 알린다(몰래 다시 추정하지 않는다)",
          [x["object"] for x in r["data"]["stale"]] == ["eq_cp"] and [c["old"] for c in r["data"]["changes"]] == [1256.552, 1262.9], f"{r['data']}"[:300])
    r = ask("run", action="edit", args={"cells": [{"name": "Y", "period": "2025Q1", "value": "1262.4 "}, {"name": "CP", "period": "2025Q1", "value": "871,4"}]})
    check("FJ16.5 붙여 넣은 글에 소수점이 쉼표(871,4) — 짐작하지 않고 그 칸을 짚는다", r.get("kind") == "input" and [x["index"] for x in r["cells"]] == [1], f"{r}"[:300])
    c, o, e = run([path, "log", "--last", "3"])
    check("FJ16.6 Claude 가 한 일을 보면 무엇이 언제 바뀌었는지 안다", c == 0 and "edit" in o and "Lectern" in o and "2024Q4" in o, o[:400])


def fj17(tmp):
    print("\n[FJ17] 바깥 변수의 앞날을 VAR 로, 소비는 오차수정모형으로 — 모형에 넣어 전망하고, 자료가 고쳐지면 한 번에 다시")
    import shlex
    path = os.path.join(tmp, "나라.equion")
    steps = [["smpl", "1985Q1", "2024Q4"], ["var", "ext", "dlog(G)", "dlog(X)", "--lags", "2"], ["ecm", "ecm_cp", "log(CP)", "log(Y)", "--lags", "1"],
             ["est", "eq_m", "dlog(M) c dlog(Y) dlog(X)"], ["est", "eq_i", "dlog(I) c dlog(Y(-1)) d(RL(-1))"],
             ["model", "nara", "--add", "ext", "--add", "ecm_cp", "--add", "eq_m", "--add", "eq_i", "--identity", "Y = CP + I + G + X - M + SD"],
             ["meta", "G", "X", "--source", "가상 나라 국민계정"], ["meta", "G", "--rename", "GOV", "--agg", "sum"]]
    run(["new", path, "--example", "macro_q"])
    bad = [(s, r[2]) for s, r in ((s, run([path, *s])) for s in steps) if r[0]]
    d = {o["name"]: o for o in doc(path)["objects"]}
    check("FJ17.1 VAR · 오차수정모형 · 보통 식이 한 모형에 — 이름을 바꿔도 이어진다", not bad and d["nara"]["equations"] == ["ext_eq1", "ext_eq2", "ecm_cp", "eq_m", "eq_i"]
          and d["ext"]["series"] == ["dlog(GOV)", "dlog(X)"] and d["ext_eq1"]["origin"] == {"object": "ext", "series": "dlog(GOV)"}, f"{bad}")
    c, r = js([path, "solve", "nara", "--start", "2010Q1", "--end", "2024Q4"])
    c2, r2 = js([path, "forecast", "nara", "2025Q1", "2026Q4", "--exog-fill", "last"])
    vf = js([path, "varview", "ext", "--what", "forecast", "--periods", "8"])[1]["forecast"]["dlog(GOV)"]
    g = js([path, "series", "dlog(GOV_0)", "--start", "2025Q1", "--end", "2026Q4"])[1]
    got = g["series"]["dlog(GOV_0)"]                       # 첫 기는 앞 기의 풀이 값이 없어 비어 있다
    check("FJ17.2 과거 재현과 전망이 풀린다 — 모형 속의 정부지출은 VAR 의 전망 그대로 간다", c == c2 == 0 and r["counts"]["ok"] == 60 and r2["counts"]["ok"] == 8
          and len(got) == 8 and max(abs(a - b) for a, b in zip(got[1:], vf[1:])) < 1e-6, f"{r.get('counts')} {r2.get('counts')} {str(g)[:300]} {vf}")
    run([path, "edit", "GOV=230@2020Q2", "Y=1100@2020Q2"])
    st = {x["object"] for x in js([path, "check"])[1]["stale"]}
    before = {o["name"]: o for o in doc(path)["objects"]}
    c, r = js([path, "refresh"])
    after = {o["name"]: o for o in doc(path)["objects"]}
    order = [x["object"] for x in r["done"]]
    check("FJ17.3 지난 자료가 고쳐졌다 — 무엇이 낡았는지 모두 알리고, 다시 계산은 VAR → 식 → 단기식 → 풀이 차례로", {"ext", "ext_eq1", "ecm_cp_lr", "ecm_cp", "eq_m", "eq_i", "nara"} <= st
          and c == 0 and not r["failed"] and order[0] == "ext" and order.index("ecm_cp_lr") < order.index("ecm_cp") < order.index("nara")
          and before["ext_eq1"]["saved"] != after["ext_eq1"]["saved"] and before["ecm_cp"]["spec"] != after["ecm_cp"]["spec"]
          and not js([path, "check"])[1]["stale"], f"{st} {order} {r['failed']}")
    lines = [x for x in run([path, "log", "--script"])[1].splitlines() if x.startswith("equion ")]
    again = os.path.join(tmp, "다시.equion")
    codes = []
    for x in lines:
        a = [again if w.endswith("나라.equion") else w for w in shlex.split(x)[1:]]
        codes.append(run(a)[0])
    c, r = js([path, "compare", again])
    check("FJ17.4 한 일의 명령을 차례로 다시 치면 같은 파일이 된다(VAR · 오차수정 · 속성 · 다시 계산까지)", len(lines) >= 12 and not any(codes) and c == 0
          and r.get("same", r.get("equal")) is True, f"{codes} {str(r)[:600]}")
    rev = doc(path)["revision"]
    c, r = js([path, "meta", "GOV"])
    check("FJ17.5 지우기 전에 어디에 쓰는지 속성에서 본다 — 파일은 그대로", c == 0 and r["properties"][0]["used_by"] == {"equation": ["ext_eq1", "ext_eq2"], "var": ["ext"], "model": ["nara"]}
          and r["properties"][0]["source"] == "가상 나라 국민계정" and doc(path)["revision"] == rev, f"{r}"[:600])


def test_suite():
    assert main() == 0


def main():
    os.environ["EQUION_WHO"] = "terminal"
    eqn.verbose(0)
    tmp = tempfile.mkdtemp(prefix="equion_fj_")
    t0 = time.time()
    try:
        for fn in (fj1, fj2, fj3, fj4, fj5, fj6, fj7, fj8, fj9, fj10, fj11, fj12, fj13, fj14, fj15, fj16, fj17):
            sub = os.path.join(tmp, fn.__name__)
            os.makedirs(sub)
            try:
                fn(sub)
            except Exception:
                FAIL.append(fn.__name__)
                print(f"  [FAIL] {fn.__name__} 예외\n" + traceback.format_exc())
    finally:
        for dp, _, names in os.walk(tmp):
            for n in names:
                try:
                    os.chmod(os.path.join(dp, n), stat.S_IREAD | stat.S_IWRITE)
                except OSError:
                    pass
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n결과: {len(PASS)}/{len(PASS) + len(FAIL)} 통과 ({time.time() - t0:.1f}초)")
    if FAIL:
        print("실패: " + ", ".join(FAIL))
    return len(FAIL)


if __name__ == "__main__":
    sys.exit(main())
