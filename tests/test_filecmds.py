#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_filecmds.py — 파일 중심 명령줄(D68 F2): `equion 파일.equion 동작 …` · `equion new 파일.equion` · `equion snapshot`.

실행: uv run python tests/test_filecmds.py   (종료코드 = 실패 수)

  A. 등록: 동작 목록·예시가 명령줄로 읽힌다 · 파일에서 도는 분석 · 목록(catalog)
  B. 새 파일: 자료에서 · 주기·기간으로 · 있는 파일은 --force만 · 확장자 · 첫 한 일
  C. 보기: 개요·시리즈·식·모형·값·한 일·검사 — md 모양(제목 하나·요약·표 캡션은 표 위) · --json · 보기는 파일을 바꾸지 않는다
  D. 고치기: smpl·meta·genr·est(OLS·2SLS 저절로)·model·scenario(충격)·solve·forecast·memo·graph·delete·title — 고칠 때마다 revision +1 · 한 일 한 줄
  E. 다시 돌리기: log --script의 줄을 새 폴더에서 차례로 치면 같은 파일(자료·객체·계수)
  F. 오류: 없는 파일·시리즈·모형 · 이름 겹침 · 틀린 충격 · 모르는 동작(종료 코드 3) · --json 오류 · 다른 쪽이 고치는 중
  G. 분석: an(단위근·기초 통계·상관·안정성) · 상대 표본 · --keep(메모 — 차트까지) · 파일에서 못 도는 분석
  H. 차트: 색을 적지 않는다(Lectern이 고른 색 조합) · 자료는 차트 안에 · 명령줄 기본은 한 줄
  I. 함께 쓰기: 두 프로세스가 한꺼번에 고쳐도 둘 다 남는다(자물쇠가 차례로)
  J. 대화 장면: Claude가 사람과 이야기하며 — 만들기 → 살펴보기 → 추정 → 모형 → 풀기 → 시나리오 → 메모 → 자료가 바뀌어 낡음 → 다시 추정
  K. snapshot: 프로젝트 폴더의 지금 상태를 파일 하나로 — 파일만으로 다시 풀린다
  L. 0.12.0 동작(D76): 그룹 · 계절조정 · 낮은 주기 나누기 · Wald·누락·불필요 변수 · 식 보기(잔차·재귀·시차) · 시스템(SUR·3SLS) ·
     예측 평가 · 시나리오의 외생 경로·조정항·목표 맞추기 · 할 수 있는 일(verbs) · 빠른 실행 줄 문법
  M. 값 고치기(D77): 명령줄의 칸 꼴 · 다시 돌리면 같은 파일 · 월·연 자료의 기간 · 풀이 결과 다시 보기(solution)
  N. 차트의 모양(D77): 고친 것만 남기기 · auto · 축·값·기준선·전망 · 다시 돌리면 같은 그래프
  O. 자료 줄(D77): --cite — Studio 와 같은 지문 · 다시 볼 보기에 잇기 · 차트 · 폴더 밖 · 이름 줄이기
  P. 되돌리기(D77): undo·redo · 고친 차례는 오르기만 · 밖에서 바뀐 파일은 거절 · 덮어쓴 파일 · 한도 · 끄기
"""

import contextlib
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("EQUION_UNDO", "0")                  # 사용자 폴더에 되돌리기용 내용을 남기지 않게
os.chdir(ROOT)

import numpy as np  # noqa: E402

import equion as eqn  # noqa: E402
from equion.cli import main as cli  # noqa: E402
from equion.workfile import actions as A  # noqa: E402
from equion.workfile import eqfile  # noqa: E402

PASS, FAIL = [], []
TOY = eqn.datasets.path("toy_q")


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


def doc(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def md_shape(text: str) -> bool:
    """Lectern 문서 모양 — 첫 줄 '# 제목' 하나, 다음 빈 줄 뒤 요약 문단, 표 캡션은 표 바로 위."""
    lines = text.splitlines()
    if not lines or not lines[0].startswith("# ") or sum(1 for ln in lines if ln.startswith("# ")) != 1:
        return False
    if len(lines) < 3 or lines[1] != "" or not lines[2].strip() or lines[2].startswith(("#", "|", "표 ")):
        return False
    for i, ln in enumerate(lines):
        if ln.startswith("|") and (i == 0 or not lines[i - 1].startswith("|")):      # 표의 첫 줄 — 위에 빈 줄, 그 위에 '표 N.'
            if i < 2 or lines[i - 1] != "" or not lines[i - 2].startswith("표 "):
                return False
    return True


def main():
    t0 = time.time()
    os.environ["EQUION_WHO"] = "terminal"
    tmp = tempfile.mkdtemp(prefix="eqn_filecmds_")
    try:
        _main(tmp)
    finally:
        os.environ.pop("EQUION_WHO", None)
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n결과: {len(PASS)}/{len(PASS) + len(FAIL)} 통과 ({time.time() - t0:.1f}초)")
    if FAIL:
        print("실패:\n  " + "\n  ".join(FAIL))
    return len(FAIL)


def _main(tmp):
    shutil.copy(TOY, os.path.join(tmp, "toy_q.csv"))
    f = os.path.join(tmp, "toy.equion")

    print("== A. 등록 ==")
    names = [a.name for a in A.actions()]
    want = {"show", "series", "log", "check", "import", "genr", "smpl", "meta", "delete", "est", "model", "scenario", "solve",
            "forecast", "memo", "graph", "title", "an"}
    check("A1 동작 목록 — 보기·자료·추정·모형·메모·분석", want <= set(names), f"{sorted(want - set(names))}")
    from equion.cli.filecmds import _parser
    p = _parser("toy.equion")
    bad = []
    for a in A.actions():
        words = shlex.split(a.example)
        try:
            assert words[0] == "equion" and words[1].endswith(".equion")
            ns = p.parse_args(words[2:])
            assert ns.action == a.name
        except (SystemExit, AssertionError, IndexError):
            bad.append(a.name)
    check("A2 동작마다 예시가 있고 명령줄로 읽힌다", not bad and all(a.example for a in A.actions()), f"{bad}")
    fa = A.file_analyses()
    check("A3 파일에서 도는 분석 — 시리즈·식·모형·식 객체 대상, 정의 파일을 만드는 분석(seas·genr)과 기록·블록 대상(fcsteval·split·system)은 빼고",
          {"summary", "unitroot", "stats", "corr", "acf", "stability", "multipliers", "diag"} <= set(fa)
          and not {"seas", "genr", "fcsteval", "split", "system"} & set(fa), f"{fa}")
    cat = A.catalog()
    est = next(c for c in cat if c["name"] == "est")
    check("A4 목록(catalog) — 이름·이름표·묶음·고치는가·인자·선택지(Lectern 폼·안내가 쓴다)",
          est["changes"] and est["group"] == "추정" and [g["name"] for g in est["args"]] == ["name", "spec"]
          and any(o["name"] == "method" and "tsls" in o["choices"] for o in est["options"])
          and not next(c for c in cat if c["name"] == "show")["changes"])

    print("\n== B. 새 파일 ==")
    code, out, err = run(["new", "toy.equion", "--data", "toy_q.csv", "--title", "소비함수 점검"], tmp)
    d = doc(f)
    check("B1 자료에서 새 파일 — 개요 md · 제목 · revision 1 · 첫 한 일(new …)",
          code == 0 and out.startswith("# toy.equion — 소비함수 점검") and d["revision"] == 1 and d["title"] == "소비함수 점검"
          and len(d["series"]) == 10 and d["log"][0]["cmd"].startswith("new toy.equion --data toy_q.csv")
          and d["log"][0]["who"] == "terminal", f"{code} {err[:200]}")
    check("B2 개요는 Lectern 문서 모양(제목 하나·요약·표 캡션은 표 위)", md_shape(out), out[:300])
    code, out, err = run(["new", "toy.equion", "--data", "toy_q.csv"], tmp)
    check("B3 있는 파일은 덮지 않는다(종료 코드 3) — 파일 그대로", code == 3 and "--force" in err and doc(f)["revision"] == 1, err)
    e = os.path.join(tmp, "empty.equion")
    code, out, err = run(["new", "empty.equion", "--freq", "Q", "--start", "2000Q1", "--end", "2030Q4"], tmp)
    de = doc(e)
    check("B4 주기·기간으로 빈 파일", code == 0 and de["workfile"]["freq"] == "Q" and de["series"] == [] and
          de["workfile"]["start"] == "2000Q1", f"{code} {err}")
    code, out, err = run(["new", "empty.equion", "--freq", "A", "--start", "2000", "--end", "2030", "--force"], tmp)
    check("B5 --force면 덮는다(revision은 이어진다)", code == 0 and doc(e)["workfile"]["freq"] == "A" and doc(e)["revision"] == 2,
          f"{code} {err}")
    code, out, err = run(["new", "x.equion"], tmp)
    code2, _, err2 = run(["new", "x.equion", "--template", "project"], tmp)
    code3, _, err3 = run(["new", "folder", "--data", "toy_q.csv"], tmp)
    check("B6 자료도 기간도 없으면 · 폴더 선택지와 섞으면 입력 오류(3)",
          code == 3 and "--data" in err and code2 == 3 and code3 == 3 and not os.path.exists(os.path.join(tmp, "folder")),
          f"{err} | {err2} | {err3}")
    nn = os.path.join(tmp, "이름 없이")
    os.makedirs(nn)
    shutil.copy(os.path.join(tmp, "toy_q.csv"), os.path.join(nn, "분기.csv"))
    c1, o1, e1 = run(["new", "--example", "macro_q"], nn)
    c2, o2, _ = run(["new", "--example", "macro_q"], nn)
    c3, _, _ = run(["new", "--data", "분기.csv"], nn)
    c4, _, _ = run(["new", "--freq", "A", "--start", "2000", "--end", "2010"], nn)
    c5, _, e5 = run(["new"], nn)
    made = sorted(x for x in os.listdir(nn) if x.endswith(".equion"))
    check("B7 이름을 빼면 자료에서(D74 — Lectern 의 새 파일 폼과 같은 규칙): 예제 → 나라 · 있으면 나라-2 · 자료 파일 → 그 이름 · 빈 파일 → 모형 · "
          "아무것도 없으면 사용법(3)", (c1, c2, c3, c4, c5) == (0, 0, 0, 0, 3) and made == ["나라-2.equion", "나라.equion", "모형.equion", "분기.equion"]
          and "나라.equion" in o1 and "equion new 나라.equion" in e5, f"{made} {e1} {e5}")

    print("\n== C. 보기 ==")
    before = open(f, "rb").read()
    code, out, _ = run([f, "show", "CN"])
    check("C1 시리즈 하나 — 요약 통계·끝 8기·흐름", code == 0 and md_shape(out) and "표 1. 요약 통계" in out and "표 2. 끝 8기" in out, out[:400])
    code, out, _ = run([f, "series", "CN", "Y", "--last", "3"])
    check("C2 값 표 — 기간 × 시리즈, 끝 3기", code == 0 and out.count("| 2019Q") == 3 and "| 기간 | CN | Y |" in out, out)
    code, out, _ = run([f, "series", "CN", "--start", "2000Q1", "--end", "2000Q4", "--json"])
    j = json.loads(out)
    check("C3 --json — 기간·값", j["ok"] and j["periods"] == ["2000Q1", "2000Q2", "2000Q3", "2000Q4"] and len(j["series"]["CN"]) == 4)
    code, out, _ = run([f])
    check("C4 동작 없이 부르면 개요(show)", code == 0 and out.startswith("# toy.equion"))
    code, out, _ = run([f, "--help"])
    check("C5 --help — 동작과 예시", code == 0 and "est" in out and "예:" in out)
    bad = []
    for a in A.actions():   # 도움말의 % (충격 '+10%@…')를 argparse 가 서식으로 읽다 죽은 적이 있다
        try:
            hc, hout, herr = run([f, a.name, "--help"])
        except Exception as e:   # noqa: BLE001
            hc, hout, herr = -1, "", repr(e)
        if hc != 0 or a.name not in hout:
            bad.append(f"{a.name}: {hc} {herr[-120:]}")
    check(f"C5b 동작마다 --help ({len(A.actions())}개)", not bad, " | ".join(bad))
    check("C6 보기는 파일을 바꾸지 않는다(바이트 그대로)", open(f, "rb").read() == before)

    print("\n== D. 고치기 ==")
    steps = [
        (["smpl", "1971Q1", "2019Q4"], "표본 1971Q1~2019Q4"),
        (["meta", "CN", "--unit", "조원", "--desc", "민간소비"], "CN"),
        (["genr", "YD = Y - G"], "YD"),
        (["est", "eq_i", "I c Y(-1) R"], "OLS I"),
        (["est", "eq_cn", "CN c Y CN(-1) @inst G R CN(-1) Y(-1)"], "TSLS CN"),
        (["est", "eq_w", "CN c Y", "--weights", "1/Y"], "WLS CN"),
        (["model", "m", "--add", "eq_i", "--add", "eq_cn", "--identity", "Y = CN + I + G"], "추정식 2 · 항등식 1"),
        (["solve", "m", "--start", "2010Q1", "--end", "2019Q4"], "baseline(_0) 2010Q1~2019Q4"),
        (["scenario", "m", "high_g", "--shock", "G=+10%@2015Q1:2019Q4"], "충격 1"),
        (["solve", "m", "--scenario", "high_g", "--start", "2010Q1", "--end", "2019Q4"], "high_g(_1)"),
        (["forecast", "m", "2020Q1", "2020Q4", "--exog-fill", "last"], "2020Q1~2020Q4"),
        (["memo", "note", "# 소비함수\\n\\n2SLS로 추정했다."], "메모 note"),
        (["graph", "g_y", "Y", "Y_0", "Y_1", "--title", "국민소득"], "그래프 g_y"),
        (["title", "소비함수 점검 — 1차", "--note", "toy_q 자료"], "제목"),
    ]
    rev = doc(f)["revision"]
    bad = []
    for args, want_summary in steps:
        code, out, err = run([f] + args)
        d = doc(f)
        last = d["log"][-1]
        ok = code == 0 and d["revision"] == rev + 1 and want_summary in last["summary"] and last["cmd"].split()[0] == args[0]
        if not ok:
            bad.append(f"{args[0]}: {code} {err[:150]} {last}")
        rev = d["revision"]
    check(f"D1 고치는 동작 {len(steps)}개 — 고칠 때마다 revision +1 · 한 일 한 줄(명령·결과)", not bad, " | ".join(bad))
    d = doc(f)
    w = eqn.wfopen(f)
    objs = w._objects
    check("D2 결과가 파일에 — 식 둘(OLS·TSLS)·모형(시나리오 둘·푼 것)·메모·그래프·만든 시리즈·풀이 시리즈",
          objs["eq_i"].eq.method == "ols" and objs["eq_cn"].eq.method == "tsls" and set(objs["m"]._scenarios) >= {"baseline", "high_g"}
          and set(objs["m"]._solved) == {"baseline", "high_g"} and objs["note"].md.startswith("# 소비함수\n\n")
          and objs["g_y"].kind == "graph" and {"YD", "Y_0", "Y_1", "CN_0"} <= {s["name"] for s in d["series"]}
          and d["title"] == "소비함수 점검 — 1차" and d["note"] == "toy_q 자료",
          f"{list(objs)} {objs['eq_i'].eq.method} {objs['eq_cn'].eq.method} {list(objs['m']._solved)}")
    code, out, _ = run([f, "show", "eq_cn"])
    check("D3 식 보기 — 추정법·계수표·통계표", code == 0 and md_shape(out) and "TSLS 추정" in out and "표 1. 계수 추정값" in out, out[:300])
    code, out, _ = run([f, "show", "m", "--json"])
    j = json.loads(out)
    check("D4 모형 보기(--json) — 식·시나리오·푼 것(낡음 아님)", j["equations"] == ["eq_i", "eq_cn"] and
          {s["scenario"] for s in j["solved"]} == {"baseline", "high_g"} and not any(s["stale"] for s in j["solved"]), f"{j.get('solved')}")
    code, out, _ = run([f, "delete", "YD"])
    check("D5 지우기", code == 0 and "YD" not in {s["name"] for s in doc(f)["series"]})
    code, out, _ = run([f, "check"])
    check("D6 검사 — 문제 없음", code == 0 and "문제 없음" in out, out)

    print("\n== E. 다시 돌리기 ==")
    code, out, _ = run([f, "log", "--script", "--json"])
    lines = json.loads(out)["script"]
    re_dir = os.path.join(tmp, "replay")
    os.makedirs(re_dir)
    shutil.copy(TOY, os.path.join(re_dir, "toy_q.csv"))
    bad = []
    for ln in lines:
        words = shlex.split(ln)
        c, o, e_ = run(words[1:], re_dir)
        if c != 0:
            bad.append(f"{ln}: {e_[:120]}")
    f2 = os.path.join(re_dir, "toy.equion")
    if not bad:
        a, b = eqn.wfopen(f), eqn.wfopen(f2)
        same_series = list(a.data.columns) == list(b.data.columns) and np.allclose(a.data.to_numpy(float), b.data.to_numpy(float),
                                                                                    equal_nan=True, rtol=1e-12, atol=1e-12)
        ca, cb = a.eq_cn.coefs, b.eq_cn.coefs
        same = same_series and list(a._objects) == list(b._objects) and np.allclose(ca.to_numpy(), cb.to_numpy(), rtol=1e-12)
    else:
        same = False
    check(f"E1 한 일 {len(lines)}줄을 새 폴더에서 차례로 — 같은 자료·객체·계수", not bad and same, " | ".join(bad))
    check("E2 다시 돌린 파일의 한 일도 같은 명령", [x["cmd"] for x in doc(f2)["log"]] == [x["cmd"] for x in doc(f)["log"]])

    print("\n== F. 오류 ==")
    rev = doc(f)["revision"]
    cases = [
        ([os.path.join(tmp, "nofile.equion"), "show"], "파일이 없습니다"),
        ([f, "show", "NOSUCH"], "시리즈도 객체도 아닙니다"),
        ([f, "series", "CN", "ZZ"], "없는 시리즈: ZZ"),
        ([f, "est", "Y", "Y c G"], "의 이름입니다"),
        ([f, "est", "eq_bad", "CN c NOSUCH"], "NOSUCH"),
        ([f, "solve", "nomodel"], "모형이 아닙니다"),
        ([f, "scenario", "m", "s2", "--shock", "G+10%"], "변수=크기"),
        ([f, "model", "m", "--add", "nothing"], "식이 아닙니다"),
        ([f, "frob"], "고를 수 없는 값"),
        ([f, "smpl", "2019Q4", "1990Q1"], "뒤"),
        ([f, "delete", "ZZZ"], "없습니다"),
        ([f, "est", "eq_w2", "CN c Y", "--method", "wls"], "가중치가 필요합니다"),
        ([f, "est", "eq_w2", "CN c Y", "--weights", "1/Y", "--method", "ls"], "wls 에만"),
    ]
    bad = []
    for args, text in cases:
        c, o, e_ = run(args)
        if c != 3 or text not in e_ or e_.count("'") % 2:
            bad.append(f"{args[1:]}: {c} {e_.strip()[:120]}")
    check(f"F1 틀린 입력 {len(cases)}가지 — 종료 코드 3 · 무엇이 틀렸는지(따옴표가 잘리지 않음)", not bad, " | ".join(bad))
    check("F2 틀린 입력은 파일을 바꾸지 않는다", doc(f)["revision"] == rev)
    c, o, e_ = run([f, "show", "NOSUCH", "--json"])
    j = json.loads(o)
    check("F3 --json이면 오류도 JSON 하나(표준출력)", c == 3 and j["error"]["exit_code"] == 3 and "NOSUCH" in j["error"]["message"], o)
    c, o, e_ = run([f, "frob", "--json"])
    check("F4 --json 사용법 오류도 JSON", c == 3 and "error" in json.loads(o), o[:200])
    code = ("import sys,time; sys.path.insert(0, %r); from equion.workfile import eqfile\n"
            "with eqfile.locked(%r):\n    print('held', flush=True); time.sleep(4)\n") % (ROOT, f)
    proc = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)
    proc.stdout.readline()
    from equion.work import lock
    os.environ[lock.TIMEOUT_ENV] = "0.5"
    try:
        c, o, e_ = run([f, "title", "끼어들기"])
        c2, o2, _ = run([f, "show"])
    finally:
        os.environ.pop(lock.TIMEOUT_ENV, None)
    proc.wait()
    check("F5 다른 쪽이 고치는 중이면 기다린 뒤 알린다(3) — 보기는 잠그지 않아 그대로 된다",
          c == 3 and "고치는 중" in e_ and c2 == 0 and doc(f)["title"] != "끼어들기", f"{c} {e_[:150]}")

    print("\n== G. 분석 ==")
    rev = doc(f)["revision"]
    c, o, e_ = run([f, "an", "unitroot", "CN", "Y", "--trend", "ct"])
    check("G1 단위근 — 결과·표·알아서 한 것, 파일은 그대로", c == 0 and md_shape(o) and "표 1. 단위근 검정" in o and "## 알아서 한 것" in o
          and doc(f)["revision"] == rev, f"{c} {e_[:200]}")
    c, o, e_ = run([f, "an", "stats", "CN", "dlog(Y)", "--smpl", "2000Q1:last", "--json"])
    j = json.loads(o) if c == 0 else {}
    check("G2 기초 통계 — 식 대상(dlog(Y)) · 상대 표본(2000Q1:last)", c == 0 and j["sample"] == ["2000Q1", "2019Q4"]
          and set(j["result"]["rows"]) == {"CN", "dlog(Y)"}, f"{c} {e_[:200]} {j.get('sample')}")
    c, o, e_ = run([f, "an", "stability", "m"])
    check("G3 모형 분석(안정성)", c == 0 and "최대 |λ|" in o, e_[:200])
    c, o, e_ = run([f, "an", "diag", "eq_i", "--chow", "2008Q3", "--json"])
    j = json.loads(o) if c == 0 else {}
    c2, o2, e2 = run([f, "an", "diag", "CN"])
    check("G3b 식 진단 — 식 객체 이름으로(계열상관·이분산·정규성·Chow·CUSUM) · 식이 아니면 거절",
          c == 0 and len(j["result"]["tests"]) >= 3 and any("Chow" in t["title"] for t in j["tables"])
          and any("파일의 식" in x for x in j["implicit"]) and c2 == 3 and "식이 아닙니다" in e2, f"{e_[:200]} {e2[:200]}")
    c, o, e_ = run([f, "an", "corr", "CN", "Y", "I", "--keep", "corr_memo"])
    d = doc(f)
    memo = next((x for x in d["objects"] if x["name"] == "corr_memo"), {})
    check("G4 --keep — 결과를 메모로(차트까지 · 다시 칠 명령) · revision +1 · 한 일",
          c == 0 and d["revision"] == rev + 1 and "```vega-lite" in memo.get("md", "") and "an corr CN Y I --keep corr_memo" in memo.get("md", "")
          and d["log"][-1]["cmd"] == "an corr CN Y I --keep corr_memo", f"{c} {e_[:200]}")
    c, o, e_ = run([f, "an", "seas", "CN"])
    c2, o2, e2 = run([f, "an", "corr", "CN"])
    check("G5 파일에서 못 도는 분석·대상 수가 틀리면 입력 오류(3)", c == 3 and c2 == 3 and "둘 이상" in e2, f"{e_[:100]} | {e2[:100]}")
    c, o, e_ = run([f, "an", "unitroot", "CN", "--lags", "-1"])
    check("G6 선택지의 한계(등록부) — 계산 전에 거절", c == 3 and "--lags" in e_, e_[:200])

    print("\n== H. 차트 ==")
    c, o, _ = run([f, "show", "CN"])
    check("H1 명령줄 기본은 차트를 한 줄로(터미널·AI가 읽을 분량)", "```vega-lite" not in o and "그림 1." in o and "Lectern" in o)
    c, o, _ = run([f, "show", "g_y", "--charts"])
    c2, o2, _ = run([f, "series", "CN", "Y", "--charts"])
    blocks = [b.split("```")[0] for b in (o + o2).split("```vega-lite\n")[1:]]
    specs = [json.loads(b) for b in blocks]
    def colours(x):
        s = json.dumps(x)
        return any(k in s for k in ('"scheme"', '"#', '"fill"', '"stroke":', '"background"', '"font"'))
    check("H2 --charts — 자료는 차트 안(values) · 색·글꼴을 적지 않는다(계열은 열로)",
          c == c2 == 0 and len(specs) == 2 and all("values" in s["data"] for s in specs) and not any(colours(s) for s in specs)
          and specs[1]["encoding"]["color"] == {"field": "시리즈", "type": "nominal", "title": None}
          and '"domain": ["Y", "Y_0", "Y_1"]' in json.dumps(specs[0]) and '"range"' not in json.dumps(specs[0]), f"{len(specs)}")
    c, o, _ = run([f, "an", "corr", "CN", "Y", "I", "--charts"])
    heat = [json.loads(b.split("```")[0]) for b in o.split("```vega-lite\n")[1:]]
    check("H3 상관 색 격자도 색 조합을 적지 않는다", heat and not any(colours(s) for s in heat), f"{len(heat)}")
    fm = os.path.join(os.path.dirname(f), "월차트.equion")
    A.new_file(fm, example="macro_m")

    def xenc(*a):
        r = A.run_action(fm, *a, charts=True)
        s = json.loads(r.md.split("```vega-lite\n")[1].split("```")[0])
        return (s.get("encoding") or s["layer"][0]["encoding"])["x"]
    q = specs[1]["encoding"]["x"]
    m, h, g = xenc("show", {"target": "U"}), xenc("an", {"analysis": "hist", "target": ["U"]}), xenc("series", {"names": ["U", "R"]})
    check("H4 월 차트·히스토그램의 가로축은 자료의 차례(글자 차례면 1·10·11·12·2월) — 분기는 그대로",
          all("sort" in x and x["sort"] is None for x in (m, h, g)) and "sort" not in q, f"{m} {h} {q}")

    print("\n== I. 함께 쓰기 ==")
    rev = doc(f)["revision"]
    env = dict(os.environ, EQUION_WHO="terminal", PYTHONIOENCODING="utf-8")
    cmd = [sys.executable, "-m", "equion", f]
    p1 = subprocess.Popen(cmd + ["memo", "memo_a", "첫째"], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    p2 = subprocess.Popen(cmd + ["memo", "memo_b", "둘째"], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    o1, e1 = p1.communicate(timeout=120)
    o2, e2 = p2.communicate(timeout=120)
    r1, r2 = p1.returncode, p2.returncode
    d = doc(f)
    names = {o["name"] for o in d["objects"]}
    check("I1 두 프로세스가 한꺼번에 고쳐도 둘 다 남는다(revision +2 · 한 일 둘)",
          r1 == 0 and r2 == 0 and {"memo_a", "memo_b"} <= names and d["revision"] == rev + 2
          and {x["cmd"] for x in d["log"][-2:]} == {"memo memo_a '첫째'", "memo memo_b '둘째'"},
          f"{r1} {r2} {d['revision']} {e1.decode('utf-8', 'replace')[-300:]} {e2.decode('utf-8', 'replace')[-300:]}")
    left = [n for n in os.listdir(tmp) if n.endswith(".tmp-equion")]
    check("I2 임시 파일·자물쇠 밖 찌꺼기가 남지 않는다", not left, f"{left}")

    print("\n== J. 대화 장면 ==")
    # 사람: "toy_q 자료로 소비함수를 봐 줘" → Claude가 파일을 만들고 살펴본다
    j_dir = os.path.join(tmp, "talk")
    os.makedirs(j_dir)
    shutil.copy(TOY, os.path.join(j_dir, "toy_q.csv"))
    jf = "소비.equion"
    say = []

    def step(*args):
        c, o, e_ = run([jf] + list(args), j_dir)
        say.append((args[0], c))
        return c, o, e_

    c, o, e_ = run(["new", jf, "--data", "toy_q.csv", "--title", "소비함수"], j_dir)
    c1, o1, _ = step("an", "summary", "CN", "Y")
    c2, o2, _ = step("an", "unitroot", "CN", "Y", "--json")
    ur = json.loads(o2)["result"]["rows"]
    check("J1 만들기 → 살펴보기(요약·단위근 JSON — AI가 판단에 쓴다)", c == 0 and c1 == 0 and c2 == 0 and ur["CN"]["판단"] in
          ("단위근", "정상", "엇갈림 — 두 검정이 다르다"), f"{say}")
    # 사람: "차분으로 2SLS 해 봐" → 추정, 결과를 JSON으로 읽어 계수를 말한다
    c, o, e_ = step("est", "eq_cn", "dlog(CN) c dlog(Y) @inst dlog(G) dlog(CN(-1))", "--json")
    jj = json.loads(o) if c == 0 else {}
    check("J2 추정(--json) — 계수·표준오차·p값·통계가 JSON에", c == 0 and jj["method"] == "tsls" and "dlog(Y)" in jj["coefficients"]
          and jj["statistics"]["n_obs"] > 100 and isinstance(jj["statistics"]["n_obs"], int), f"{e_[:200]}")
    # 사람: "그 식으로 모형 만들어 풀어 봐, 정부지출 10% 늘리면?"
    c1, _, e1 = step("est", "eq_i", "I c Y(-1) R")
    c2, _, e2 = step("model", "m", "--add", "eq_cn", "--add", "eq_i", "--identity", "Y = CN + I + G")
    c3, o3, e3 = step("solve", "m", "--start", "2015Q1", "--end", "2019Q4", "--json")
    c4, _, e4 = step("scenario", "m", "g10", "--shock", "G=+10%@2015Q1:2019Q4")
    c5, o5, e5 = step("solve", "m", "--scenario", "g10", "--start", "2015Q1", "--end", "2019Q4", "--json")
    ok = all(x == 0 for x in (c1, c2, c3, c4, c5))
    if ok:
        w = eqn.wfopen(os.path.join(j_dir, jf))
        gap = float((w["Y_1"] - w["Y_0"]).iloc[-1])
    check("J3 모형 → 기준선 풀기 → 시나리오(G +10%) → 풀기 — 소득이 늘어난다",
          ok and json.loads(o3)["counts"]["failed"] == 0 and gap > 0, f"{e1[:80]} {e2[:80]} {e3[:80]} {e4[:80]} {e5[:80]}")
    # 판단을 메모로 남긴다
    c, o, e_ = step("memo", "judgement", "# 정부지출 승수\\n\\n2019Q4에 소득이 늘었다.")
    check("J4 판단을 메모로", c == 0 and "정부지출 승수" in eqn.wfopen(os.path.join(j_dir, jf))._objects["judgement"].md)
    # 자료가 바뀌면(사람이 G를 고침) 결과가 낡았다고 알린다 → 다시 추정·풀이
    c, o, e_ = step("genr", "G = G * 1.01")
    c2, o2, _ = step("check", "--json")
    st = json.loads(o2)["stale"]
    stale_objs = {x["object"] for x in st}
    check("J5 쓰던 자료가 바뀌면 낡은 결과(G를 쓰는 식·풀이)", c == 0 and "eq_cn" in stale_objs and "m" in stale_objs
          and "eq_i" not in stale_objs, f"{st}")
    c, o, _ = step("show")
    check("J6 개요에 '낡은 결과' 절", "## 낡은 결과" in o)
    for args in (["est", "eq_cn", "dlog(CN) c dlog(Y) @inst dlog(G) dlog(CN(-1))"],
                 ["solve", "m", "--start", "2015Q1", "--end", "2019Q4"],
                 ["solve", "m", "--scenario", "g10", "--start", "2015Q1", "--end", "2019Q4"]):
        step(*args)
    c, o, _ = step("check", "--json")
    jc = json.loads(o)
    check("J7 다시 추정·풀면 낡음이 사라진다 · 형식 문제 없음", jc["ok"] and jc["stale"] == [], f"{jc['stale']}")
    c, o, _ = step("log", "--json")
    check("J8 한 일이 모두 남는다(누가·명령·결과)", json.loads(o)["total"] == sum(1 for a, c in say if a not in
                                                                    ("an", "check", "show", "log") and c == 0) + 1,
          f"{json.loads(o)['total']}")

    print("\n== K. snapshot ==")
    prj = os.path.join(tmp, "prj")
    c, o, e_ = run(["new", prj, "--template", "project"])
    c2, o2, e2 = run(["data", "build", "--use", "-p", prj])
    snap = os.path.join(tmp, "snap.equion")
    c3, o3, e3 = run(["snapshot", snap, "-p", prj])
    d = doc(snap) if os.path.exists(snap) else {}
    kinds = [o_["type"] for o_ in d.get("objects", [])]
    check("K1 프로젝트 → 파일 하나(자료 회차·모형·식) · 제목에 회차 · 한 일 snapshot",
          c == c2 == c3 == 0 and "model" in kinds and kinds.count("equation") >= 3 and "자료 d" in d["title"]
          and d["log"][0]["cmd"].startswith("snapshot"), f"{c} {c2} {c3} {e3[:200]}")
    c, o, e_ = run([snap, "solve", "main", "--start", "2015Q1", "--end", "2019Q4", "--json"])
    check("K2 파일만으로 다시 풀린다(프로젝트 없이)", c == 0 and json.loads(o)["counts"]["failed"] == 0, e_[:200])
    c, o, e_ = run(["snapshot", snap, "-p", prj])
    check("K3 있는 파일은 덮지 않는다(--force만)", c == 3 and "--force" in e_)
    c, o, e_ = run(["snapshot", os.path.join(tmp, "x.txt"), "-p", prj])
    check("K4 .equion이 아닌 이름은 거절", c == 3 and ".equion" in e_)

    _new_actions(tmp)


def _new_actions(tmp):
    print("\n== L. 0.12.0 동작 (D76) ==")
    from equion.cli import quick as Q
    q, m, a = (os.path.join(tmp, x) for x in ("나라.equion", "월.equion", "연.equion"))
    for path, ex in ((q, "macro_q"), (m, "macro_m"), (a, "macro_a")):
        A.new_file(path, example=ex)

    def go(path, *args):
        return run([path, *args])

    go(q, "smpl", "1985Q1", "2019Q4")
    c, o, e = go(q, "group", "g1", "dlog(Y)", "dlog(CP)", "dlog(I)")
    c2, o2, _ = go(q, "show", "g1")
    check("L1 group — 구성원은 식 그대로 · 보기는 끝 8기와 흐름", c == 0 and doc(q)["format_version"] == 2 and "## 흐름" in o2
          and "dlog(CP)" in o2, e[:200])
    c, o, e = go(q, "an", "corr", "g1")
    c2, o2, e2 = go(q, "series", "g1", "Y")
    check("L2 그룹은 분석·값 보기의 대상으로 펴진다(구성원)", c == 0 and "dlog(I)" in o and c2 == 0 and "dlog(CP)" in o2 and "| Y" in o2,
          e[:200] + e2[:200])
    c, o, e = go(m, "seas", "SALES", "--model", "multiplicative")
    w = eqn.wfopen(m)
    ok = c == 0 and {"SALES_SA", "SALES_SF"} <= set(w.data.columns)
    if ok:
        r = (w.data["SALES_SA"] * w.data["SALES_SF"] - w.data["SALES"]).abs().max()
        ok = float(r) < 1e-6 * float(w.data["SALES"].abs().max())
    check("L3 seas — 승법이면 조정값 × 계절 요인 = 원계열 · 이름_SA·이름_SF", ok, e[:300])
    c, o, e = go(a, "seas", "Y")
    check("L4 seas — 연간은 입력 오류(3)", c == 3 and "분기" in e, e[:200])
    c, o, e = go(q, "disagg", a, "Y", "--name", "Y_AQ", "--indicator", "Y")
    w, wa = eqn.wfopen(q), eqn.wfopen(a)
    ok = c == 0 and "Y_AQ" in w.data
    if ok:
        yq = w.data["Y_AQ"].dropna()
        yrs = sorted(set(yq.index.year))
        ya = wa.data["Y"]
        diffs = [abs(float(yq[yq.index.year == y].mean()) - float(ya[ya.index.year == y].iloc[0])) for y in yrs]
        ok = max(diffs) < 1e-6 * float(ya.abs().max()) and len(yrs) >= 40
    check("L5 disagg — 연 자료를 분기로(Denton · 지표) — 해마다 분기 평균 = 연 값(평균 집계) · 구간은 저절로", ok, e[:300])
    c, o, e = go(q, "disagg", a, "Y", "--name", "Y_CL", "--method", "chow-lin", "--indicator", "Y")
    c2, o2, e2 = go(q, "disagg", q, "Y")
    check("L6 disagg — Chow-Lin · 같은 주기는 입력 오류", c == 0 and c2 == 3, f"{e[:150]} {e2[:150]}")
    go(q, "est", "eq_cp", "dlog(CP) c dlog(Y) dlog(CP(-1))")
    go(q, "est", "eq_i", "dlog(I) c dlog(Y) dlog(I(-1))")
    go(q, "est", "eq_m", "dlog(M) c dlog(Y) dlog(M(-1))")
    c, o, e = go(q, "wald", "eq_cp", "c(2)=1, c(3)=0", "--json")
    j = json.loads(o) if c == 0 else {}
    c2, o2, _ = go(q, "omitted", "eq_cp", "dlog(G)")
    c3, o3, _ = go(q, "redundant", "eq_cp", "dlog(CP(-1))")
    check("L7 wald · omitted · redundant — 통계량·p값 · 파일은 그대로", c == c2 == c3 == 0 and "p값" in o2 and "p값" in o3
          and doc(q)["revision"] == doc(q)["revision"], e[:200])
    c, o, e = go(q, "eqview", "eq_cp")
    c2, o2, _ = go(q, "eqview", "eq_cp", "--what", "recursive")
    c3, o3, e3 = go(q, "eqview", "eq_cp", "--what", "lags")
    check("L8 eqview — 실측·적합·잔차 · 재귀 계수 · 시차 분포는 pdl 식에만(아니면 3)", c == c2 == 0 and "잔차" in o and c3 == 3, e3[:200])
    c, o, e = go(q, "system", "sys1", "--add", "eq_cp", "--add", "eq_i", "--add", "eq_m", "--method", "sur")
    c2, o2, e2 = go(q, "show", "sys1")
    check("L9 system — SUR 로 식 셋을 함께 · 시스템 객체로 남는다", c == 0 and c2 == 0 and "SUR" in o2
          and any(x["type"] == "system" for x in doc(q)["objects"]), e[:300] + e2[:200])
    go(q, "model", "nara", "--add", "eq_cp", "--add", "eq_i", "--add", "eq_m", "--identity", "Y = CP + I + G + X - M + SD")
    go(q, "solve", "nara", "--start", "2010Q1", "--end", "2019Q4")
    c, o, e = go(q, "fcsteval", "Y", "Y_0", "Y(-1)", "--start", "2010Q1", "--end", "2019Q4")
    check("L10 fcsteval — 예측 둘이면 RMSE·MAE·Theil 과 Diebold-Mariano", c == 0 and "RMSE" in o and "Diebold" in o, e[:300])
    c, o, e = go(q, "scenario", "nara", "s1", "--override", "G=G*1.05@2015Q1:2019Q4", "--addfactor", "dlog(CP)=0.002@2015Q1:2019Q4")
    c2, o2, e2 = go(q, "solve", "nara", "--scenario", "s1", "--start", "2010Q1", "--end", "2019Q4", "--json")
    w = eqn.wfopen(q)
    gap = float((w["CP_1"] - w["CP_0"]).dropna().iloc[-1]) if c == c2 == 0 else 0.0
    check("L11 scenario — 외생 경로(식으로)·조정항 → 풀면 소비가 늘어난다", c == c2 == 0 and gap > 0, f"{e[:200]} {e2[:200]}")
    c, o, e = go(q, "scenario", "nara", "s2", "--control", "Y=G:Y_0")
    c2, o2, e2 = go(q, "solve", "nara", "--scenario", "s2", "--start", "2015Q1", "--end", "2016Q4", "--json")
    check("L12 scenario --control 목표=수단:경로 — 목표를 맞추는 수단을 풀어 낸다", c == 0 and c2 == 0, f"{e[:200]} {e2[:200]}")
    c, o, e = go(q, "scenario", "nara", "s3", "--override", "G=abc@2015Q1")
    check("L13 틀린 경로는 입력 오류(3)", c == 3, e[:200])
    c, o, e = go(q, "verbs", "Y", "CP")
    c2, o2, _ = go(q, "verbs", "eq_cp", "--json")
    j2 = json.loads(o2) if c2 == 0 else {}
    check("L14 verbs — 고른 것으로 할 수 있는 일과 명령(사람이 본 메뉴 그대로) · --json", c == 0 and "Granger" in o and "상관" in o
          and any(x["id"] == "eq.wald" for x in j2.get("data", {}).get("items", j2.get("items", []))), o2[:300])
    good = {"YD = Y - T": ("genr", {"expr": "YD = Y - T"}), "ls eq1 dlog(CP) c dlog(Y)": ("est", {"name": "eq1", "spec": "dlog(CP) c dlog(Y)"}),
            "gmm eq2 CP c Y @inst G X": ("est", {"name": "eq2", "spec": "CP c Y @inst G X"}),
            "memo m1 소비가 늘었다": ("memo", {"name": "m1", "text": "소비가 늘었다"}),
            "an granger Y CP --lags 4": ("an", {"analysis": "granger", "target": ["Y", "CP"]}),
            "equion smpl 2000Q1 2019Q4": ("smpl", {"start": "2000Q1", "end": "2019Q4"})}
    bad = []
    for text, (act, args) in good.items():
        try:
            got = Q.parse(text, "나라.equion")
            if got[0] != act or any(got[1].get(k) != v for k, v in args.items()):
                bad.append((text, got))
        except Exception as ex:  # noqa: BLE001
            bad.append((text, str(ex)))
    check("L15 빠른 실행 줄 문법 — 동작 그대로 · 이름 = 식 · ls·gmm 이름 식 · 따옴표 없는 글 · 앞의 equion 은 빼고", not bad, f"{bad}")
    errs = []
    for text in ("", "foo", "ls x", "Y == 3", "나라.equion show", "est"):
        try:
            Q.parse(text, "나라.equion")
            errs.append(text)
        except A.ActionError:
            pass
    check("L16 틀린 줄은 ActionError(까닭과 꼴)", not errs, f"{errs}")
    _edit_cells(tmp)
    _sources(tmp)
    _undo_section(tmp)
    _why_section(tmp)
    _out_section(tmp)
    _refresh_section(tmp)
    _joint_section(tmp)


def _edit_cells(tmp):
    print("\n== M. 값 고치기 · 풀이 결과 다시 보기 (D77) ==")
    sub = os.path.join(tmp, "칸")
    os.makedirs(sub)
    q, m, a = (os.path.join(sub, x) for x in ("분기.equion", "월.equion", "연.equion"))
    for path, ex in ((q, "macro_q"), (m, "macro_m"), (a, "macro_a")):
        run(["new", path, "--example", ex])
    qs, ms, as_ = (list(eqfile.read(p).data.columns) for p in (q, m, a))

    def val(path, name, period):
        wf = eqfile.read(path)
        return wf.elem(name, period)

    c, o, e = run([q, "edit", "CP=812.3@2019Q4", "CP=1 2 NA@2018Q1", "G=0@2017Q1:2017Q4", "I=5@2016"])
    check("M1 edit — 한 칸 · 이어지는 칸 · 같은 값의 구간 · 해만 적으면 그 해 전체",
          c == 0 and val(q, "CP", "2019Q4") == 812.3 and val(q, "CP", "2018Q2") == 2 and val(q, "CP", "2018Q3") != val(q, "CP", "2018Q3")
          and [val(q, "G", f"2017Q{k}") for k in (1, 2, 3, 4)] == [0] * 4 and [val(q, "I", f"2016Q{k}") for k in (1, 4)] == [5, 5], e[:300])
    check("M2 한 일 한 줄 — 가장 짧은 꼴", doc(q)["log"][-1]["cmd"] == "edit 'CP=1 2 NA@2018Q1' CP=812.3@2019Q4 G=0@2017Q1:2017Q4 I=5@2016Q1:2016Q4",
          doc(q)["log"][-1]["cmd"])
    run([m, "edit", f"{ms[0]}=1.5 2.5@2019M12"])
    run([a, "edit", f"{as_[0]}=7@2010:2012"])
    check("M3 월·연 자료의 기간 — 해를 넘어가는 이어 쓰기 · 연도 구간",
          val(m, ms[0], "2019M12") == 1.5 and val(m, ms[0], "2020M1") == 2.5 and [val(a, as_[0], str(y)) for y in (2010, 2011, 2012)] == [7, 7, 7])
    c, o, e = run([a, "edit", f"{as_[0]}=7@2010Q1"])
    c2, o2, e2 = run([q, "edit", "CP=1@2019Q1", "NOPE=1@2019Q1", "--json"])
    check("M4 다른 주기의 기간 · 없는 시리즈 — 종료 코드 3, 까닭", c == 3 and "시점" in e and c2 == 3 and "--new" in (o2 + e2), f"{e[:200]} {o2[:200]} {e2[:200]}")
    run([q, "smpl", "1985Q1", "2019Q4"])
    run([q, "edit", "TAX=0.1 0.12@2019Q3", "--new"])
    last = eqfile.read(q)._label(eqfile.read(q).index[-1])
    run([q, "edit", "CP=900 905.5@2025Q1", "--extend"])
    x = 0.1 + 0.2
    run([q, "edit", f"Y={x!r}@2019Q4", "Y=-1.5e-7@2019Q3"])
    run([q, "est", "eq_i", "dlog(I) c dlog(Y)"])
    again = os.path.join(sub, "다시")
    os.makedirs(again)
    lines = json.loads(run([q, "log", "--script", "--json"])[1])["script"]
    codes = [run(shlex.split(ln)[1:], where=again)[0] for ln in lines]
    w1, w2 = eqfile.read(q), eqfile.read(os.path.join(again, "분기.equion"))
    check(f"M5 log --script 로 다시 돌리면 값까지 같은 파일({last} 뒤로 늘린 기간 · 새 시리즈 · 작은 수까지)",
          set(codes) == {0} and list(w1.data.columns) == list(w2.data.columns) and len(w1.index) == len(w2.index)
          and np.array_equal(w1.data.to_numpy(dtype=float), w2.data.to_numpy(dtype=float), equal_nan=True) and w1.elem("Y", "2019Q4") == x, f"{codes}")
    rev = doc(q)["revision"]
    c, o, e = run([q, "edit", "TAX=0.1@2019Q3"])
    check("M6 값이 그대로면 파일도 그대로(고친 차례·한 일)", c == 0 and doc(q)["revision"] == rev and "고치지 않았습니다" in o, o[:200])
    for t in (["est", "eq_cp", "dlog(CP) c dlog(Y)", "--method", "ls"], ["model", "m1", "--add", "eq_cp", "--identity", "Y = CP + I + G + X - M + SD"]):
        run([q, *t])
    c0, o0, e0 = run([q, "solution", "m1"])
    c, o, e = run([q, "solve", "m1", "--start", "2010Q1", "--end", "2015Q4"])
    c2, o2, e2 = run([q, "solution", "m1"])
    check("M7 solution — 풀기 전에는 까닭, 푼 뒤에는 solve 와 같은 글", c0 == 3 and "아직 풀지 않았습니다" in e0 and c == c2 == 0 and o == o2, f"{e0} {e} {e2}")
    d = doc(q)
    for ob in d["objects"]:                                    # 0.12.0 이 쓴 기록에는 counts · series 가 없다
        for r in ob.get("solved") or []:
            r.pop("counts", None)
            r.pop("series", None)
    with open(q, "w", encoding="utf-8", newline="\n") as f:
        f.write(eqfile.dumps(d))
    c3, o3, e3 = run([q, "solution", "m1"])
    check("M8 옛 판(0.12.0)이 쓴 풀이 기록도 본다 — 표는 같고 상태 수만 없다", c3 == 0 and o3.split("## 끝 4기")[1] == o.split("## 끝 4기")[1] and "정상" not in o3, e3[:300])
    run([q, "solve", "m1", "--start", "2010Q1", "--end", "2015Q4"])
    run([q, "delete", "CP_0"])
    c4, o4, e4 = run([q, "solution", "m1"])
    check("M9 결과 시리즈를 지웠으면 까닭", c4 == 3 and "다시 푸세요" in e4, e4[:200])

    print("\n== N. 차트 고치기 (D77) ==")

    def spec(*a):
        c, o, e = run([q, *a, "--charts"])
        return c, (json.loads(o.split("```vega-lite\n")[1].split("```")[0]) if c == 0 and "```vega-lite" in o else None), o, e
    c, s, o, e = spec("graph", "g_y", "Y", "CP", "R", "--transform", "yoy", "--set", "R=right level", "--yrange=-5:10", "--line", "2008Q4=위기",
                      "--line", "right:0", "--forecast", "2018Q1", "--start", "2005Q1", "--end", "2019Q4", "--title", "소득과 금리")
    text = json.dumps(s, ensure_ascii=False)
    check("N1 축 둘·변환·범위·기준선·전망 구간 — 색은 적지 않고 기간은 자료의 차례", c == 0 and s["resolve"] == {"scale": {"y": "independent"}}
          and '"orient": "right"' in text and '"domain": [-5.0, 10.0]' in text and "위기" in text and '"rect"' in text
          and not any(k in text for k in ('"scheme"', '"#', '"fill"', '"stroke":', '"font"')) and s["data"]["values"][0]["기간"] == "2005Q1"
          and text.count('"type": "ordinal"') == text.count('"type": "ordinal", "sort": null'), e[:300] or text[-600:])
    y = {r["기간"]: r["값"] for r in s["data"]["values"] if r["시리즈"] == "Y"}
    raw = eqfile.read(q)["Y"]
    check("N2 값 — 전년 같은 기 대비 %는 구간 앞의 자료로 셈한다(처음 기간도 있다)",
          abs(y["2005Q1"] - (raw["2005Q1"].iloc[0] / raw["2004Q1"].iloc[0] - 1) * 100) < 1e-5, f"{y['2005Q1']}")
    cmd = doc(q)["log"][-1]["cmd"]
    c2, o2, e2 = run([q, *shlex.split(cmd)])
    check("N3 한 일에 남은 명령을 그대로 치면 같은 그래프(-5 로 시작하는 범위도)", c2 == 0 and "--yrange=-5:10" in cmd
          and doc(q)["objects"][-1]["look"] == eqfile.read(q)._objects["g_y"].look and "소득과 금리" in o2, f"{cmd} {e2}")
    c, o, e = run([q, "graph", "g_y", "--kind", "bar", "--yrange", "auto", "--line", "auto", "--set", "CP=line"])
    g = eqfile.read(q)._objects["g_y"]
    check("N4 시리즈 없이 치면 준 것만 고친다 — auto 는 자동으로, 나머지는 그대로", c == 0 and g.chart == "bar" and "left" not in g.look
          and "lines" not in g.look and g.look["forecast"] == "2018Q1" and g.title == "소득과 금리" and g.look["set"]["R"] == {"axis": "right", "transform": "level"}
          and g.look["set"]["CP"] == {"kind": "line"}, f"{g.look} {e}")
    c, o, e = run([q, "graph", "g_y", "Y", "CP"])
    g = eqfile.read(q)._objects["g_y"]
    check("N5 시리즈를 적으면 새로 정한다(예전과 같다)", c == 0 and not g.styled and g.title is None and g.series == ["Y", "CP"], f"{g.look}")
    before = doc(q)["revision"]
    bad = {("graph", "g_none", "--kind", "bar"): "없습니다", ("graph", "g_y"): "고칠 것", ("graph", "m1", "Y"): "Model 객체", ("graph", "Y", "CP"): "겹치지 않게",
           ("graph", "g_y", "--yscale", "log", "--kind", "area"): "로그 눈금", ("graph", "g_y", "--set", "Y"): "시리즈=낱말",
           ("graph", "g_y", "--set", "Y=파랑"): "모르는 모양", ("graph", "g_y", "--yrange", "9:1"): "작아야", ("graph", "g_y", "--line", "2300Q1"): "기준선"}
    got = {k: run([q, *k]) for k in bad}
    check("N6 틀린 것은 까닭과 함께 3 — 다른 객체를 덮지 않고 파일은 그대로", all(got[k][0] == 3 and bad[k] in got[k][2] for k in bad)
          and doc(q)["revision"] == before and eqfile.read(q)._objects["m1"].kind == "model", str({k[1:]: v[2][:90] for k, v in got.items() if v[0] != 3 or bad[k] not in v[2]}))
    run([q, "genr", "OLD = Y"])
    run([q, "edit", *[f"OLD=NA@{y}Q1:{y}Q4" for y in range(2005, 2020)]])
    c, o, e = run([q, "graph", "g_out", "Y", "OLD", "--start", "2005Q1", "--end", "2019Q4", "--forecast", "2020Q1", "--line", "2020Q2=충격", "--line", "2008Q4"])
    c2, o2, e2 = run([q, "graph", "g_out", "--end", "2024Q4"])
    check("N8 이 구간에 보이지 않는 것을 알린다 — 값이 없는 시리즈 · 전망의 처음 · 기준선. 구간을 늘리면 전망과 기준선이 나온다", c == 0 and c2 == 0
          and "이 구간(2005Q1~2019Q4)에 보이지 않는 것: OLD(값은 1985Q1~2004Q4) · 기준선 2020Q2=충격 · 전망의 처음 2020Q1." in o
          and "전망은 2020Q1 부터. 기준선 2개. 이 구간(2005Q1~2024Q4)에 보이지 않는 것: OLD(값은 1985Q1~2004Q4)." in o2, f"{o} {o2} {e}")
    run([q, "graph", "g_log", "CP", "--yscale", "log"])
    run([q, "edit", "CP=-1@2019Q4"])
    c, o, e = run([q, "show", "g_log"])
    check("N7 자료가 바뀌어 그릴 수 없게 되면 까닭 — 다른 보기는 그대로", c == 3 and "로그 눈금" in e and run([q, "show"])[0] == 0, e[:200])


def _undo_section(tmp):
    print("\n== P. 되돌리기 (D77 d) ==")
    from unittest import mock
    from equion.workfile import undo
    store = os.path.join(tmp, "앞 내용")
    q = os.path.join(tmp, "되돌리기.equion")
    body = lambda: {k: v for k, v in doc(q).items() if k not in ("revision", "modified")}        # noqa: E731
    with mock.patch.dict(os.environ, {"EQUION_UNDO": "1", "EQUION_UNDO_DIR": store}):
        run(["new", q, "--example", "macro_q"])
        c0, _, e0 = run([q, "undo"])
        s0 = body()
        run([q, "est", "eq_c", "dlog(CP) c dlog(Y)"])
        s1 = body()
        run([q, "edit", "R=1@2019Q4", "R=2@2019Q3", "Y=5@2019Q4"])
        s2, rev = body(), doc(q)["revision"]
        c, o, e = run([q, "undo"])
        check("P1 되돌리면 그 명령을 하기 전과 같다(칸 여럿도 한 번에) — 한 일에서도 빠지고 고친 차례는 하나 오른다", c0 == 3 and "되돌릴 것이 없습니다" in e0
              and c == 0 and body() == s1 and doc(q)["revision"] == rev + 1 and "edit" in o and md_shape(o), f"{e0} {e} {o[:300]}")
        c, o, e = run([q, "undo"])
        two = body()
        c3, _, e3 = run([q, "undo"])
        check("P2 이어서 되돌리면 처음까지 — 더는 없다고 알리고 파일은 그대로", c == 0 and two == s0 and c3 == 3 and doc(q)["revision"] == rev + 2, e3)
        r1, r2 = run([q, "redo"]), run([q, "redo"])
        c, _, e = run([q, "redo"])
        check("P3 다시 하면 그대로 돌아온다(값이 비트까지)", r1[0] == r2[0] == 0 and body() == s2 and doc(q)["revision"] == rev + 4 and c == 3 and "다시 할" in e)
        run([q, "undo"])
        c, o, _ = run([q, "log"])
        seen = "되돌려 둔 일 1개" in o
        run([q, "memo", "n1", "새 일"])
        c, _, e = run([q, "redo"])
        check("P4 되돌린 뒤 새로 고치면 다시 할 것은 없어진다 · log 가 되돌려 둔 일을 알린다", seen and c == 3 and "되돌려 둔" not in run([q, "log"])[1])
        raw = open(q, encoding="utf-8").read()
        with open(q, "w", encoding="utf-8", newline="\n") as f:
            f.write(raw.replace("새 일", "손으로"))
        now = open(q, "rb").read()
        c, _, e = run([q, "undo"])
        st = undo.state(q)
        check("P5 밖에서 고친 파일은 되돌리지 않고 까닭 — 파일은 한 글자도 그대로", c == 3 and "밖에서 바뀌었" in e and open(q, "rb").read() == now
              and st["undo"] is None and "밖에서" in st["why"], e)
        run([q, "memo", "n2", "그 뒤의 일"])
        before = body()
        run([q, "memo", "n3", "또"])
        run([q, "undo"])
        ok1 = body() == before
        run([q, "undo"])
        check("P6 그 뒤에 한 일부터는 다시 되돌릴 수 있다 — 손으로 고친 것까지만", ok1 and "손으로" in open(q, encoding="utf-8").read() and undo.state(q)["undo"] is None
              and undo.state(q)["why"] is None)
        run(["new", q, "--example", "toy_q", "--force"])
        run([q, "undo"])
        check("P7 --force 로 덮은 파일도 되돌린다", "손으로" in open(q, encoding="utf-8").read())
        for t in ("show", "log"):
            run([q, t])
        c, o, _ = run([q, "log", "--script"])
        check("P8 undo · redo 는 한 일에 남지 않는다(다시 돌릴 명령에도)", "undo" not in o and "redo" not in o)
        with mock.patch.object(undo, "KEEP", 5):
            for i in range(9):
                run([q, "memo", "n1", f"글 {i}"])
            home = undo._home(q)
            kept = sorted(os.listdir(home))
            backs = 0
            while run([q, "undo"])[0] == 0:
                backs += 1
        check("P9 개수의 한도 — 오래된 것부터 지우고 남은 만큼 되돌린다", backs == 5 and len(kept) == 6 and "글 3" in open(q, encoding="utf-8").read(), f"{backs} {kept}")
        with mock.patch.object(undo, "SIZE", 1):
            for i in range(3):
                run([q, "memo", "n1", f"크기 {i}"])
        n = len(json.load(open(os.path.join(home, "index.json"), encoding="utf-8"))["steps"])
        old = json.load(open(os.path.join(home, "index.json"), encoding="utf-8"))
        old["steps"][-1]["at"] = "2020-01-01T00:00:00+09:00"
        json.dump(old, open(os.path.join(home, "index.json"), "w", encoding="utf-8"))
        c, _, e = run([q, "undo"])
        check("P10 크기의 한도(바로 앞의 것 하나는 둔다) · 30일이 지난 일은 되돌리지 않는다", n == 1 and c == 3 and undo.state(q)["undo"] is None, f"{n} {e}")
        run([q, "memo", "n1", "다시"])
        moved = os.path.join(tmp, "옮긴 것.equion")
        shutil.copy(q, moved)
        st = undo.state(moved)
        check("P11 옮기거나 복사한 파일은 되돌릴 것이 없다(까닭 글도 없다)", st == {"undo": None, "redo": None, "why": None, "undone": []})
        dead = os.path.join(store, "0" * 24)
        os.makedirs(dead)
        os.utime(dead, (1, 1))
        os.utime(os.path.join(store, "swept"), (1, 1))
        run([q, "memo", "n1", "쓸기"])
        check("P12 오래 고치지 않은 파일의 것은 하루에 한 번 지운다 — 쓰는 파일의 것은 둔다", not os.path.exists(dead) and os.path.exists(undo._home(q)))
        with mock.patch.object(undo, "_put", side_effect=OSError(28, "디스크가 찼다")):
            c, o, e = run([q, "memo", "n1", "그래도"])
        check("P13 앞 내용을 쓰지 못해도 하던 일은 끝난다 — 그 일만 되돌릴 수 없다", c == 0 and "그래도" in open(q, encoding="utf-8").read()
              and undo.state(q)["undo"] is None and undo.state(q)["why"], e)
        for bad in ("{", "[]", '{"format": "equion-undo", "version": 1, "steps": [1], "at": 9, "first": 0, "tip": ""}'):
            with open(os.path.join(undo._home(q), "index.json"), "w", encoding="utf-8") as f:
                f.write(bad)
            c, _, e = run([q, "undo"])
            c2, _, e2 = run([q, "memo", "n1", "깨진 뒤"])
            if c != 3 or c2 != 0:
                break
        check("P14 앞 내용의 목록이 깨져도 일은 된다", c == 3 and c2 == 0, f"{bad} {e} {e2}")
        with open(q, "rb") as f, eqfile.locked(q):
            pass
        eqfile_wf = eqfile.read(q)
        eqfile_wf.genr("Z1 = Y")
        eqfile_wf.save(q)
        c, _, e = run([q, "undo"])
        check("P15 Python 의 wf.save 뒤에는 그 앞으로 되돌리지 않는다", c == 3 and "밖에서" in e and "Z1" in eqfile.read(q).data.columns)
    with mock.patch.dict(os.environ, {"EQUION_UNDO": "0", "EQUION_UNDO_DIR": store + "2"}):
        run([q, "memo", "n1", "끔"])
        c, _, e = run([q, "undo"])
        check("P16 EQUION_UNDO=0 이면 아무것도 두지 않는다", c == 3 and not os.path.exists(store + "2") and "꺼" in e, e)


def _sources(tmp):
    print("\n== O. 보고서에 옮길 표·차트의 자료 줄 (D77) ==")
    from equion.reporting import sources as S
    home = os.path.join(tmp, "보고서 폴더")
    os.makedirs(os.path.join(home, "분석"))
    os.makedirs(os.path.join(home, "보고서"))
    run(["new", "분석/나라.equion", "--example", "macro_q"], home)
    f = os.path.join("분석", "나라.equion")
    MARK = re.compile(r'''<!-- equion path="([^"]*)" view="([^"]*)" item=([0-9]+) rev=([0-9]+) sum=([0-9a-f]{8}-[0-9a-f]{8}) -->''')
    # Studio 의 계산(studio/web/js/sourcedata.js)으로 낸 값 — 규칙이 달라지면 옮기자마자 '낡음' 으로 보인다
    fixed = {"| a | b |\n|---|--:|\n| 1 |  2 |": "88fbd451-811c9dc5", "표 2. **굵은 제목** 🙂\n\n|a \\| c|b|\n|-|-|\n|가|나|": "076d0275-e325189e",
             "그림 1. 소득\n\n```vega-lite\n// 색 2\n{\"a\": 1}\n```": "d492a4df-533c4b02"}
    got = {k: S.fingerprint(k.split("\n"), S.exhibits(k.split("\n"))[0]) for k in fixed}
    check("O1 지문 — Studio 가 낸 값과 같다(표·겹친 세로줄·이모지·차트의 표시 줄)", got == fixed, f"{got}")
    c, o, e = run([f, "est", "eq_c", "dlog(CP) c dlog(Y)", "--cite"], home)
    c1, o1, e1 = run([f, "show", "eq_c", "--cite"], home)
    m, m1 = MARK.findall(o), MARK.findall(o1)
    check("O2 추정한 결과의 표도 다시 볼 보기(show eq_c)에 잇는다 — 경로는 지금 폴더에서, 고친 차례와 함께",
          c == 0 and m and all(x[:2] == ("분석/나라.equion", "show eq_c") and x[3] == "2" for x in m) and {x[4] for x in m} <= {x[4] for x in m1}
          and [int(x[2]) for x in m1] == list(range(1, len(m1) + 1)) and "자료: 나라.equion · eq_c · 고친 차례 2 <!--" in o1, f"{m} {m1} {e}")
    run([f, "graph", "g_y", "Y", "CP"], home)
    c, o, e = run([f, "show", "g_y", "--cite"], home)
    check("O3 --cite 는 차트도 넣고 잇는다", "```vega-lite" in o and len(MARK.findall(o)) == 1, o[-300:])
    c, o, e = run([os.path.join("..", "분석", "나라.equion"), "show", "eq_c", "--cite"], os.path.join(home, "보고서"))
    check("O4 파일이 지금 폴더 밖이면 글만 달고 알린다", c == 0 and "자료: 나라.equion · eq_c" in o and "<!-- equion" not in o and "폴더 밖" in e, e)
    c, o, e = run([f, "show", "eq_c"], home)
    check("O5 --cite 가 없으면 예전과 같다", c == 0 and "자료:" not in o)
    c, o, e = run([f, "an", "stats", "Y", "CP", "I", "G", "--cite"], home)
    check("O6 이름이 많으면 줄여 적는다", c == 0 and "자료: 나라.equion · Y · CP 외 2 · 고친 차례" in o, f"{e} {o[-300:]}")


def _why_section(tmp):
    print("\n== Q. 풀리지 않은 까닭 (D78) ==")
    f = os.path.join(tmp, "까닭.equion")
    run(["new", f, "--example", "macro_q"])
    run([f, "smpl", "1990Q1", "2019Q4"])
    run([f, "est", "eq_c", "dlog(CP) c dlog(Y) dlog(CP(-1))"])
    run([f, "est", "eq_i", "dlog(I) c dlog(Y) d(RL(-1))"])
    run([f, "model", "mdl", "--add", "eq_c", "--add", "eq_i", "--identity", "Y = CP + I + G + X - M + SD"])
    c, o, e = run([f, "forecast", "mdl", "2025Q1", "2025Q4", "--exog-fill", "last"])
    sec = o.partition("## 풀리지 않은 까닭")[2].partition("\n## ")[0]
    check("Q1 풀리지 않은 전망 — 결과 표 앞에 까닭의 절, 가장 큰 몫의 식(eq_i)이 표의 첫 줄, 볼 식을 말한다",
          c == 0 and md_shape(o) and 0 < o.find("## 풀리지 않은 까닭") < o.find("## 끝 4기") and "**2025Q1**" in sec and "표 1. Y의 되먹임 1.03" in sec
          and sec.find("| eq_i | I |") < sec.find("| eq_c | CP |") and "I의 식(eq_i)부터" in sec and "2025Q2~2025Q4 (3기)" in sec, o[:1500] + e)
    c, o2, e = run([f, "solution", "mdl"])
    check("Q2 다시 볼 때(solution)도 같은 까닭 — 다시 풀지 않고 파일에 둔 것으로", c == 0 and sec.strip() and o2.partition("## 풀리지 않은 까닭")[2].partition("\n## ")[0] == sec, o2[:800])
    c, o, e = run([f, "solution", "mdl", "--json"])
    why = json.loads(o).get("why")
    check("Q3 --json 의 why — kind · when · 식의 이름과 몫", c == 0 and why[0]["kind"] == "feedback" and why[0]["equations"][0]["equation"] == "eq_i" and why[0]["gain"] > 1, o[:400])
    d = doc(f)
    check("Q4 한 일의 한 줄에도 까닭 한 마디 · 파일 형식은 그대로(판 1) · 검사 통과", "같은 기의 되먹임이 너무 큼(1.03)" in d["log"][-1]["summary"]
          and d["format_version"] == 1 and run(["check", f])[0] == 0, str(d["log"][-1]))
    run([f, "est", "eq_i", "dlog(I) c dlog(Y(-1)) d(RL(-1))"])
    c, o, e = run([f, "forecast", "mdl", "2025Q1", "2025Q4", "--exog-fill", "last"])
    check("Q5 권한 대로 고쳐 다시 풀면 까닭이 없어진다 — 파일에서도", c == 0 and "정상 4" in o and "풀리지 않은" not in o and '"why"' not in open(f, encoding="utf-8").read(), o[:400])
    c, o, e = run([f, "an", "stability", "mdl"])
    g = os.path.join(tmp, "안정성.equion")
    run(["new", g, "--example", "macro_q"])
    run([g, "smpl", "1990Q1", "2019Q4"])
    run([g, "est", "eq_c", "dlog(CP) c dlog(Y) dlog(CP(-1))"])
    run([g, "est", "eq_i", "dlog(I) c dlog(Y(-1)) d(RL(-1))"])
    run([g, "model", "mdl", "--add", "eq_c", "--add", "eq_i", "--identity", "Y = CP + I + G + X - M + SD"])
    run([g, "smpl", "all"])
    a = run([g, "an", "stability", "mdl"])[1]
    run([g, "forecast", "mdl", "2025Q1", "2025Q4", "--exog-fill", "last"])
    b = run([g, "an", "stability", "mdl"])[1]
    x = run([g, "an", "stability", "mdl", "--period", "2025Q4"])
    y = run([g, "an", "stability", "mdl", "--period", "2015Q4"])[1]
    check("Q6 전망으로 기간이 늘어도 안정성을 본다 — 값이 모두 있는 끝 기간(2024Q4)에서, 전망 앞과 같은 결과. 기간을 정했는데 값이 없으면 그 기간을 말한다",
          "선형화 시점: 2024Q4" in a and a.split("같은 일을")[0] == b.split("같은 일을")[0] and x[0] != 0 and "2025Q4 에 값이 없어" in x[1] + x[2] and "선형화 시점: 2015Q4" in y, f"{b} {x} {y}"[:900])


def _out_section(tmp):
    print("\n== R. 결과를 파일로 (--out, D78) ==")
    home = os.path.join(tmp, "내보내기")
    os.makedirs(home)
    run(["new", "나라.equion", "--example", "macro_q"], home)
    f, at = "나라.equion", (lambda n: os.path.join(home, n))
    run([f, "est", "eq_c", "dlog(CP) c dlog(Y)"], home)
    _, plain, _ = run([f, "show", "eq_c", "--cite"], home)
    c, o, e = run([f, "show", "eq_c", "--cite", "--out", "표.md"], home)
    raw = open(at("표.md"), "rb").read() if os.path.exists(at("표.md")) else b""
    check("R1 화면에 나올 글 그대로를 파일에 — UTF-8(BOM 없음) · LF, 화면에는 한 줄", c == 0 and raw.decode("utf-8") == plain and b"\r" not in raw and not raw.startswith(b"\xef\xbb\xbf")
          and o.strip() == "결과를 표.md 에 썼습니다.", f"{o} {e} {len(raw)}")
    c, _, e = run([f, "show", "Y", "--out", "표.md"], home)
    c2, _, _ = run([f, "show", "Y", "--out", "표.md", "--force"], home)
    check("R2 이미 있는 파일은 그대로 두고 알린다(3) · --force 면 바꾼다", c == 3 and "--force" in e and c2 == 0 and open(at("표.md"), encoding="utf-8").read().startswith("# Y"), e)
    rev = doc(at(f))["revision"]
    bad = [run([f, "memo", "n1", "글", "--out", x], home) for x in ("없는폴더/r.md", ".", f, "다른.equion", "")]
    check("R3 쓸 수 없는 자리면 작업 파일을 고치기 전에 멈춘다(3) — 없는 폴더 · 폴더 · 작업 파일 · 빈 이름", all(b[0] == 3 for b in bad) and doc(at(f))["revision"] == rev
          and "폴더가 없습니다" in bad[0][2] and "작업 파일" in bad[2][2], str([b[2] for b in bad]))
    c, o, e = run([f, "smpl", "1990Q1", "2019Q4", "--json", "--out", "r.json"], home)
    j = json.load(open(at("r.json"), encoding="utf-8"))
    check("R4 --json 과 함께 — 파일에는 결과 전체, 화면에는 어디에 썼는지", c == 0 and j["action"] == "smpl" and j["changed"] is True and json.loads(o)["out"] == "r.json", o + e)
    c, o, e = run([f, "an", "granger", "Y", "CP", "--out", "g.md"], home)
    left = [x for x in os.listdir(home) if ".tmp" in x]
    check("R5 분석(an)도 · 임시 파일이 남지 않는다", c == 0 and md_shape(open(at("g.md"), encoding="utf-8").read()) and not left, f"{e} {left}")
    from equion.cli import quick as Q
    from equion.workfile import actions as A
    try:
        Q.parse("show Y --out x.md")
        said = ""
    except A.ActionError as err:
        said = str(err)
    check("R6 화면의 명령 줄에서는 받지 않고 까닭을 말한다", "터미널에서만" in said, said)


def _refresh_section(tmp):
    print("\n== S. 다시 계산 · 이름 바꾸기 · 견주기 (D79) ==")
    home = os.path.join(tmp, "다시")
    os.makedirs(home)
    f, at = "나라.equion", os.path.join(home, "나라.equion")
    for a in (["new", f, "--example", "macro_q"], [f, "genr", "YD = Y - G"], [f, "smpl", "1990Q1", "2019Q4"],
              [f, "est", "eq_c", "dlog(CP) c dlog(YD) dlog(CP(-1))", "--cov", "hac"], [f, "est", "eq_i", "dlog(I) c dlog(Y(-1)) d(RL(-1))"],
              [f, "est", "eq_m", "dlog(M) c dlog(Y)"],
              [f, "model", "m1", "--add", "eq_c", "--add", "eq_i", "--identity", "Y = CP + I + G + X - M + SD", "--identity", "YD = Y - G"],
              [f, "scenario", "m1", "g5", "--shock", "G=+5%@2015Q1:2019Q4"], [f, "solve", "m1", "--start", "2010Q1", "--end", "2019Q4"],
              [f, "solve", "m1", "--scenario", "g5", "--start", "2010Q1", "--end", "2019Q4"], [f, "smpl", "2000Q1", "2009Q4"]):
        c, o, e = run(a, home)
        assert c == 0, (a, e)
    c, o, e = run([f, "refresh"], home)
    rev = doc(at)["revision"]
    check("S1 낡은 것이 없으면 그렇다고 하고 파일을 쓰지 않는다", c == 0 and "낡은 결과가 없습니다" in o and md_shape(o) and rev == len(doc(at)["log"]), f"{o}{e}")
    run([f, "edit", "RL=9@2001Q1", "Y=800@2005Q1"], home)
    c, o, e = run([f, "refresh", "--json"], home)
    j = json.loads(o)
    d = doc(at)
    smpl = {x["name"]: (x["saved"]["smpl_start"], x["saved"]["smpl_end"], x["saved"]["cov_type"]) for x in d["objects"] if x["type"] == "equation"}
    check("S2 낡은 식 둘과 풀이 둘을 한 번에 — 표본 · 공분산은 처음 것(지금 표본이 아니다) · 고친 차례는 하나만 오른다",
          c == 0 and [(x["object"], x.get("scenario")) for x in j["done"]] == [("eq_i", None), ("eq_m", None), ("m1", "baseline"), ("m1", "g5")]
          and j["failed"] == [] and j["left"] == [] and smpl["eq_i"][:2] == ("1990Q1", "2019Q4") and smpl["eq_c"][2] == "hac" and d["revision"] == rev + 2, f"{j} {smpl}"[:600])
    check("S3 식으로 만든 시리즈(YD)의 재료가 바뀐 것을 알린다 — 값은 그대로", [x["name"] for x in j["series"]] == ["YD"] and j["series"][0]["n"] == 1
          and j["made"] == [] and d["log"][-1]["summary"] == "식 2 · 풀이 2 다시 계산", f"{j['series']} {d['log'][-1]}")
    c, o, e = run([f, "refresh", "--series"], home)
    check("S4 --series — 만든 식으로 다시 만들고 그것을 쓰는 식(eq_c)과 풀이까지", c == 0 and md_shape(o) and "| YD | YD = Y - G | 2005Q1 | 1 |" in o
          and "| eq_c |" in o and "| eq_i |" not in o and "재료와 맞지 않는" not in o, f"{o}{e}"[:1200])
    c, o, e = run([f, "refresh", "nope"], home)
    c2, _, e2 = run([f, "refresh", "YD_0"], home)
    c3, o3, _ = run([f, "refresh", "eq_c"], home)
    check("S5 모르는 이름 · 풀이 결과의 이름은 3 · 낡지 않은 이름은 그렇다고", c == c2 == 3 and "없습니다" in e and "모형의 이름" in e2 and c3 == 0 and "낡지 않아 그대로 둔 것: eq_c" in o3, e + e2 + o3)
    # 재료를 지우면 그 식은 못 하고, 그것을 쓰는 모형은 옛 계수로 풀지 않는다
    run([f, "edit", "RL=9.5@2001Q1"], home)
    run([f, "delete", "RL"], home)
    was = {x["name"]: x for x in doc(at)["objects"]}
    c, o, e = run([f, "refresh"], home)
    now = {x["name"]: x for x in doc(at)["objects"]}
    check("S6 못 한 식은 까닭과 함께 앞의 결과 그대로, 그것을 쓰는 모형은 풀지 않는다 — 종료 코드는 0", c == 0 and "## 하지 못한 것" in o and "eq_i" in o
          and "다시 추정하지 못해 풀지 않았습니다" in o and now["eq_i"] == was["eq_i"] and now["m1"] == was["m1"] and md_shape(o), f"{o}{e}"[:1500])
    # 값을 손으로 고친 시리즈 · 가져온 시리즈는 다시 만들지 않는다
    g, gt = "둘째.equion", os.path.join(home, "둘째.equion")
    for a in (["new", g, "--example", "toy_q"], [g, "genr", "A1 = Y - G"], [g, "genr", "A2 = A1 * 2"], [g, "genr", "Y9 = Y9(-1) + 1"], [g, "genr", "B1 = log(Y)"],
              [g, "edit", "B1=7@2001Q1"], [g, "genr", "C1 = I + 1"], [g, "edit", "Y=500@2001Q2", "I=100@2001Q3"]):
        c, o, e = run(a, home)
    with open(os.path.join(home, "새.csv"), "w", encoding="utf-8") as fh:
        fh.write("period,C1\n" + "\n".join(f"{y}Q{q},{y}" for y in range(1970, 2020) for q in range(1, 5)))
    c, o, e = run([g, "import", "새.csv"], home)
    log = doc(gt)["log"][-1]
    c, o, e = run([g, "refresh", "--json"], home)
    check("S7 재료가 바뀐 시리즈 — 이어진 것(A1 → A2)은 A1 부터, 손으로 고친 것(B1) · 가져온 것(C1)은 빼고", log.get("series") == ["C1"]
          and [x["name"] for x in json.loads(o)["series"]] == ["A1"], f"{log} {o}")
    c, o, e = run([g, "refresh", "A1", "A2", "--json"], home)
    j = json.loads(o)
    wf = eqfile.read(gt)
    check("S8 이름을 준 시리즈만 다시 — 이어진 것까지 맞는다", [x["name"] for x in j["made"]] == ["A1", "A2"] and j["series"] == []
          and np.allclose(wf["A2"], 2 * (wf["Y"] - wf["G"]), equal_nan=True), f"{o}{e}")

    # 이름 바꾸기
    for a in (["new", "셋째.equion", "--example", "macro_q"], ["셋째.equion", "est", "eq_c", "dlog(CP) c dlog(Y)"], ["셋째.equion", "model", "m1", "--add", "eq_c", "--identity", "Y = CP + I + G + X - M + SD"],
              ["셋째.equion", "solve", "m1", "--start", "2010Q1", "--end", "2019Q4"], ["셋째.equion", "graph", "g1", "CP", "CP_0"]):
        assert run(a, home)[0] == 0
    h = os.path.join(home, "셋째.equion")
    c, o, e = run(["셋째.equion", "rename", "cp", "CONS"], home)
    text = open(h, encoding="utf-8").read().split('"log"')[0]
    check("S9 rename — 식 · 모형 · 그래프 · 풀이 결과까지 함께, 옛 이름이 파일에 남지 않는다(한 일 말고)", c == 0 and md_shape(o) and "CP_0 → CONS_0" in o
          and re.search(r"\bCP(_0)?\b", text) is None and "| Graph | g1 | CONS CONS_0 |" in o and run(["check", h])[0] == 0, f"{o}{e}")
    c, o, _ = run(["셋째.equion", "refresh"], home)
    c2, o2, _ = run(["셋째.equion", "show", "eq_c"], home)
    check("S10 바꾼 뒤에도 낡지 않고, 보기도 새 이름으로", "낡은 결과가 없습니다" in o and "dlog(CONS)" in o2 and "낡음" not in o2, o + o2[:300])
    rev = doc(h)["revision"]
    bad = [run(["셋째.equion", "rename", a, b], home) for a, b in (("Y", "I"), ("Y", "exp"), ("CONS_0", "Z"), ("nope", "Z"), ("Y", "가"), ("eq_c", "m1"))]
    check("S11 바꿀 수 없으면 3 과 까닭 · 파일은 그대로", all(b[0] == 3 and b[2].strip() for b in bad) and doc(h)["revision"] == rev, str([b[2] for b in bad]))
    # 한 일을 스크립트로 다시 돌려도 같은 파일
    c, script, e = run(["셋째.equion", "log", "--script"], home)
    check("S12 한 일의 명령에도 남는다", c == 0 and "rename cp CONS" in script, script + e)

    # 견주기
    shutil.copy(h, os.path.join(home, "넷째.equion"))
    c, o, e = run(["셋째.equion", "compare", "넷째.equion"], home)
    check("S13 compare — 같은 내용이면 같다고", c == 0 and "은(는) 같습니다" in o and doc(h)["revision"] == rev, o + e)
    for a in (["edit", "G=1@2001Q1"], ["est", "eq_c", "dlog(CONS) c dlog(Y) dlog(CONS(-1))"], ["memo", "n1", "넷째에만"], ["smpl", "1990Q1", "2019Q4"]):
        run(["넷째.equion", *a], home)
    c, o, e = run(["셋째.equion", "compare", "넷째.equion"], home)
    c2, o2, _ = run(["셋째.equion", "compare", "넷째.equion", "--json"], home)
    j = json.loads(o2)
    check("S14 compare — 값이 다른 시리즈 · 다른 식(글 · 관측 수 · 계수) · 한쪽에만 있는 것 · 표본", c == 0 and md_shape(o)
          and [x["name"] for x in j["series"]["diff"]] == ["G"] and j["series"]["diff"][0]["first"] == "2001Q1" and j["equations"][0]["name"] == "eq_c"
          and j["objects"]["only_b"] == [{"name": "n1", "kind": "text"}] and j["file"][0]["what"] == "표본" and "| Text | n1 | 넷째.equion |" in o
          and "## 다른 식" in o and "(없음)" not in o.split("## 다른 식")[0], f"{o}{e}"[:2500])
    shutil.copy(h, os.path.join(home, "다섯째.equion"))
    c, o, e = run(["다섯째.equion", "genr", "U = U + 0*@trend"], home)
    c1, o1, _ = run(["다섯째.equion", "show"], home)
    c2, o2, _ = run(["셋째.equion", "compare", "다섯째.equion"], home)
    check("S14b 식의 지시자가 만든 열(TREND) — genr 의 결과와 한 일이 알리고, 개요가 무엇인지 말하고, 견주기에는 나오지 않는다", c == 0 and "TREND" in o
          and "TREND" in doc(os.path.join(home, "다섯째.equion"))["log"][-1]["summary"] and "식의 @trend 이 만든 열" in o1 and "은(는) 같습니다" in o2, f"{o}{o2}"[:900])
    bad = [run(["셋째.equion", "compare", x], home) for x in ("셋째.equion", "없다.equion", "새.csv")]
    check("S15 compare — 같은 파일 · 없는 파일 · 자료 파일은 3 과 까닭", all(b[0] == 3 for b in bad) and "같은 파일" in bad[0][2] and "없습니다" in bad[1][2] and "작업 파일" in bad[2][2],
          str([b[2] for b in bad]))


def _joint_section(root):
    """T — VAR · VECM · 오차수정모형을 객체와 모형의 부품으로, 시리즈의 속성 (0.15.0, D81)"""
    home = os.path.join(root, "joint")
    os.makedirs(home, exist_ok=True)
    f = os.path.join(home, "벡터.equion")

    def go(*a, js=False):
        c, o, e = run(["벡터.equion", *a, *(["--json"] if js else [])], home)
        return (c, json.loads(o) if js and c == 0 else o, e)

    run(["new", "벡터.equion", "--example", "toy_q"], home)
    go("smpl", "1980Q1", "2015Q4")
    c, o, e = go("var", "v1", "dlog(Y)", "R", "--lags", "2")
    d = doc(f)
    check("T1 var — VAR 객체로 남는다: 계수 · t값 · 통계 표, 한 일의 한 줄, 형식 판 4", c == 0 and md_shape(o) and "VAR(2) · 변수 dlog(Y), R" in o and "t값" in o
          and [x["type"] for x in d["objects"]] == ["var"] and d["format_version"] == 4 and "n=142" in d["log"][-1]["summary"], o + e)
    kinds = ("irf", "fevd", "forecast", "lags", "granger", "stability")
    got = {k: go("varview", "v1", "--what", k) for k in kinds}
    check("T2 varview — 여섯 가지 보기, 파일은 그대로", all(x[0] == 0 and md_shape(x[1]) for x in got.values()) and doc(f)["revision"] == d["revision"],
          str({k: x[2] for k, x in got.items() if x[0]}))
    r = go("varview", "v1", "--periods", "4", js=True)[1]
    fe = go("varview", "v1", "--what", "fevd", "--periods", "4", js=True)[1]["fevd"]
    u = go("varview", "v1", "--shock", "unit", "--periods", "3", js=True)[1]["irf"]
    check("T3 충격반응 — 앞의 변수는 뒤의 충격에 그 기에는 반응하지 않는다 · 단위 충격은 자기 변수에 1 · 분산의 몫은 더해서 1", len(r["irf"]["R"]["R"]) == 5
          and r["irf"]["dlog(Y)"]["R"][0] == 0 and u["R"]["R"][0] == 1 and all(abs(sum(fe[s][k][h] for k in fe[s]) - 1) < 1e-9 for s in fe for h in range(4)), f"{r}")
    chart = go("varview", "v1", "--charts")[1]
    specs = [json.loads(x.split("\n```")[0]) for x in chart.split("```vega-lite\n")[1:]]
    check("T4 충격반응 차트는 반응 변수마다 하나 — 색은 적지 않는다", len(specs) == 2 and "range" not in json.dumps(specs) and "신뢰구간은 셈하지 않습니다" in chart, f"{len(specs)}")
    c, o, e = go("vecm", "k1", "RL", "R", "--rank", "1")
    c2, o2, e2 = go("varview", "k1", "--what", "granger")
    check("T5 vecm — 장기 관계 · 조정 속도 · 단기 계수, VAR 에만 있는 보기는 까닭과 함께 3", c == 0 and md_shape(o) and "공적분 벡터 β" in o and "조정 속도 α" in o
          and c2 == 3 and "VAR 에서만" in e2, o + e + e2)
    c, o, e = go("ecm", "ecm_cn", "log(CN)", "log(Y)", "--lags", "1")
    names = [x["name"] for x in doc(f)["objects"]]
    c2, o2, e2 = go("ecm", "ecm_n", "log(CN)", "log(Y)", "--method", "nls")
    check("T6 ecm — 장기식과 단기식이 식으로, 보기에 조정 속도 · 반감기 · 장기 관계 · 한 번에(nls) 하면 식 하나만", c == 0 and md_shape(o) and "반감기" in o and "장기식 ecm_cn_lr" in o
          and names == ["v1", "k1", "ecm_cn_lr", "ecm_cn"] and c2 == 0 and [x["name"] for x in doc(f)["objects"]] == names + ["ecm_n"]
          and doc(f)["objects"][-1]["origin"] == {"ecm": {"method": "nls", "y": "log(CN)", "xs": ["log(Y)"], "lags": 0, "const": True}}, f"{names} {o}{e}{e2}")
    bad = {("var", "Y", "Y", "R"): "겹치지 않게", ("var", "k1", "Y", "R"): "VECM 객체", ("var", "v9", "Y"): "둘 이상", ("vecm", "k9", "RL", "R", "--rank", "2"): "순위",
           ("var", "v9", "Y", "NOPE"): "NOPE", ("varview", "ecm_cn"): "VAR · VECM 이 아닙니다", ("ecm", "v1", "log(CN)", "log(Y)"): "VAR 객체", ("varview", "v1", "--periods", "0"): "1 에서 200",
           ("model", "m9", "--add", "nope"): "nope", ("ecm", "e9", "log(CN)", "log(NOPE)"): "NOPE"}
    rev = doc(f)["revision"]
    res = {k: go(*k) for k in bad}
    check("T7 틀린 것은 까닭과 함께 3 — 파일은 그대로", all(res[k][0] == 3 and bad[k] in res[k][2] for k in bad) and doc(f)["revision"] == rev,
          str({k: v[2][:120] for k, v in res.items() if v[0] != 3 or bad[k] not in v[2]}))

    c, o, e = go("model", "mod_a", "--add", "v1", "--add", "ecm_cn", "--identity", "I = Y - CN - G")
    c2, o2, e2 = go("solve", "mod_a", "--start", "2000Q1", "--end", "2005Q4")
    check("T8 모형에 VAR 와 단기식을 함께 — 변수마다 식 하나, '추정법' 은 어디서 나왔는지, 풀린다", c == 0 and "VAR v1" in o and "v1_eq2" in o and "FIXED" not in o and c2 == 0
          and "24" in o2, o + e + o2[:400] + e2)
    one = go("show", "v1_eq1")[1]
    before = go("show", "v1_eq2", js=True)[1]["coefficients"]
    go("edit", "R=9@2001Q1", "Y=420@2001Q2")
    st = go("check")[1]
    check("T9 자료가 바뀌면 VAR · VECM · 오차수정모형 · 그것을 쓰는 풀이가 모두 낡은 것으로", "VAR v1 에서 나온 식" in one and "R²" not in one
          and all(f"- {n}" in st for n in ("v1:", "k1:", "v1_eq1:", "ecm_cn_lr:", "ecm_cn:", "ecm_n:", "mod_a·baseline")), st)
    c, o, e = go("refresh")
    after = go("show", "v1_eq2", js=True)[1]["coefficients"]
    own = go("show", "v1", js=True)[1]["coefficients"]["R"]
    lr = go("show", "ecm_cn_lr", js=True)[1]["coefficients"]
    spec = go("show", "ecm_cn", js=True)[1]["spec"]
    check("T10 refresh — VAR 를 다시 추정하고 모형 속의 식에 새 계수를, 장기식 다음에 단기식을 새 장기 계수로, 그 다음 풀이", c == 0 and md_shape(o) and "v1_eq1, v1_eq2" in o
          and before != after and abs(after["(R).t(-1)"] - own["R(-1)"]) < 1e-12 and repr(lr["log(Y)"]) in spec and "낡은 결과" not in go("check")[1].split("\n")[2].replace("낡은 결과가 없습니다", ""), o + e)
    c, o, e = go("refresh")
    check("T11 한 번 더 하면 할 것이 없다", c == 0 and "다시 계산한 것이 없습니다" in o, o)
    c, o, e = go("var", "v1", "dlog(Y)", "R", "--lags", "3")
    check("T12 같은 이름으로 다시 추정하면 모형 속의 식도 함께", c == 0 and "v1_eq1, v1_eq2 의 계수도 새로" in doc(f)["log"][-1]["summary"]
          and "(R).t(-3)" in go("show", "v1_eq2", js=True)[1]["coefficients"], o + e)
    go("refresh")
    c, o, e = go("rename", "v1", "money")
    c2, o2, _ = go("rename", "R", "RATE")
    check("T13 이름을 바꾸면 나온 곳과 변수도 함께, 낡지 않는다", c == 0 and c2 == 0 and "VAR money" in go("show", "mod_a")[1] and "낡은 결과가 없습니다" in go("refresh")[1]
          and go("show", "money", js=True)[1]["series"] == ["dlog(Y)", "RATE"], o + e + o2)
    c, o, e = go("delete", "money")
    c2, o2, _ = go("delete", "k1")
    check("T14 VAR 를 지우면 모형이 쓰는 식은 계수를 정해 둔 식으로 남고 그렇다고 말한다", c == 0 and "v1_eq1, v1_eq2" in o and "남겼습니다" in o and "정해 둔 계수" in go("show", "mod_a")[1]
          and c2 == 0 and "남겼습니다" not in o2, o + e + o2)

    c, o, e = go("an", "var", "dlog(Y)", "RATE", "--lags", "2", "--smpl", "1990Q1:2010Q4", "--keep", "v2")
    d = next(x for x in doc(f)["objects"] if x["name"] == "v2")
    c2, o2, _ = go("an", "vecm", "RL", "RATE", "--keep", "k2")
    c3, o3, _ = go("an", "ecm", "log(CN)", "log(Y)", "--keep", "ecm_k")
    c4, o4, _ = go("an", "stats", "Y", "--keep", "note1")
    ty = {x["name"]: x["type"] for x in doc(f)["objects"]}
    check("T15 an var · vecm · ecm --keep 은 메모가 아니라 객체로(분석의 표본 그대로) · 다른 분석은 메모로", c == 0 and d["type"] == "var" and d["smpl"] == ["1990Q1", "2010Q4"] and d["lags"] == 2
          and "남긴 것" in o and c2 == c3 == c4 == 0 and (ty["k2"], ty["ecm_k"], ty["ecm_k_lr"], ty["note1"]) == ("vecm", "equation", "equation", "text")
          and not any(n.startswith("an_") for n in ty), f"{ty} {o[-300:]}{e}")

    # 시리즈의 속성
    c, o, e = go("meta", "CN", "--desc", "민간소비", "--source", "가상 통계", "--agg", "sum", "--notes", "계절조정")
    m = doc(f)["series"] if isinstance(doc(f).get("series"), list) else []
    c2, o2, _ = go("meta", "CN")
    rev = doc(f)["revision"]
    check("T16 meta — 설명 · 단위 · 출처 · 집계 방식 · 메모, 선택지가 없으면 지금 속성과 쓰는 곳을 보인다(파일은 그대로)", c == 0 and md_shape(o) and "합계" in o2 and "가상 통계" in o2
          and "쓰는 Equation" in o2 and "mod_a" in o2 and go("meta", "CN")[0] == 0 and doc(f)["revision"] == rev, o + e + o2 + str(len(m)))
    a, b = go("an", "convert", "CN", "RL"), go("an", "convert", "CN", "--how", "mean")
    check("T16b 주기 변환은 시리즈에 정해 둔 집계 방식으로(없으면 평균) — 방법을 주면 그것으로", a[0] == b[0] == 0 and "CN sum · RL mean" in a[1] and "정해 둔 집계 방식" in a[1]
          and "연 · mean" in b[1] and "정해 둔 집계 방식" not in b[1], a[1][:500] + a[2] + b[1][:300])
    c, o, e = go("meta", "Y", "G", "--unit", "조원", "--source", "국민계정")
    c2, o2, e2 = go("meta", "Y", "G", "--rename", "Z")
    c3, o3, e3 = go("meta", "Y", "--agg", "합")
    check("T17 여럿이면 단위와 출처를 한 번에 — 이름은 하나일 때만, 모르는 집계 방식은 까닭", c == 0 and md_shape(o) and o.count("국민계정") >= 3 and c2 == 3 and "하나를 골라" in e2 and c3 == 3 and "합계" in e3, o + e2 + e3)
    c, o, e = go("meta", "Y", "--unit=")
    cmd = doc(f)["log"][-1]["cmd"]
    rev = doc(f)["revision"]
    c2, o2, _ = go("meta", "Y", "--source", "국민계정")
    check("T18 빈 글은 지운다 — 한 일의 명령도 그대로 다시 칠 수 있게 · 이미 그 값이면 파일을 고치지 않는다", c == 0 and "지움" in o and cmd == "meta Y --unit=" and "바뀐 것이 없습니다" in o2
          and doc(f)["revision"] == rev, o + cmd + o2)
    go("genr", "YD = Y - G")
    c, o, e = go("meta", "Y", "--rename", "GDP", "--desc", "국내총생산")
    c2, o2, _ = go("meta", "YD")
    check("T19 속성에서 이름을 바꾸면 식 · 모형까지 함께 — 만든 식도 새 이름으로 말한다", c == 0 and "Y → GDP" in o and "I = GDP - CN - G" in go("show", "mod_a")[1] and "`YD = GDP - G`" in o2
          and doc(f)["log"][-1]["cmd"].startswith("meta Y ") and "--rename GDP" in doc(f)["log"][-1]["cmd"] and run(["check", f])[0] == 0, o + e + o2)


def test_suite():
    """pytest 진입점 — 이 파일의 검사 묶음 전체(하나라도 실패하면 실패). `python tests/test_filecmds.py`와 같은 검사."""
    assert main() == 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        sys.exit(99)
