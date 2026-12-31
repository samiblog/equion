#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_serve.py — 작업 프로세스 규약 판 1~3(D70 F3 · D74 · D77): `equion serve --stdio 폴더` — Lectern 없이 규약만 시험한다.

실행: uv run python tests/test_serve.py   (종료코드 = 실패 수)

  A. 뜨기: 첫 줄 ready(규약 판·equion 판) · hello(맞는 판·모르는 판) · 없는 폴더(ready false, 3) · bye·입력 닫힘(0)
  B. 목록: 폴더 안의 .equion을 하위까지 · 숨김·자물쇠·work 폴더는 빼고 · 머리의 고친 차례·제목 · 하위 폴더만
  C. 개요·보기: 객체·낡음·시나리오 · 보기 md는 Lectern 문서 모양(제목 하나·표 캡션) · 차트는 넣거나 빼고
  D. 폼: catalog — 동작마다 이름·묶음·인자·선택지, 분석 목록은 등록부 그대로, 고치는 동작 표시 · 설명서 docs(hello 의 ops)
  E. 고치기: run(추정·모형·시나리오·풀기·메모) → 고친 차례 +1·새 개요·한 일(누가 lectern)·다시 칠 명령 · new(예제·자료 파일·있는 파일 거절)
  F. 거절: 폴더 밖·숨김·드라이브·네트워크 경로 · 모르는 요청·동작·인자 · JSON이 아닌 줄 — 프로세스는 살아 있다
  G. 함께 쓰기: 터미널(Claude)이 고치면 다음 개요에 보인다 · 본 판이 낡으면 conflict(아무것도 안 바꿈) · 동시에 고쳐도 둘 다
  H. 견고함: 표준 출력은 JSON 줄만(엔진이 찍는 글은 said) · 예상 못 한 오류도 프로세스는 산다 · NaN은 null · 한글 경로
  I. 장면: 사람이 Lectern 탭에서, Claude가 터미널에서 같은 파일로 하루 — 만들기 → 추정 → 모형 → 풀기 → 시나리오 → 메모
  V. 판 2(D74): 화면 낱말 알리기 · 시작 화면 · 새 파일 폼(예제·자료 파일·빈 파일 — 이름 저절로·미리보기·오류) · 만들기 · 파일 동작의 폼 ·
     폼의 값으로 실행 · 낱말 밖을 쓰지 않는다(옛 화면에는 대체 낱말) · 판 1 화면과 함께
  W. 객체 중심(D76): 객체 목록(묶음·접기·시나리오) · 할 수 있는 일(종류·수·섞임·명령 줄이 다시 읽힌다·모든 할 일이 돈다) ·
     객체 화면(머리·보기·할 일·첫 보기) · 빠른 실행 줄(줄이기·dry·도움말·틀린 줄·한 일에 명령) · 옛 화면 그대로 · 그룹과 형식 판
  X. 명령 줄의 제안(D76): 동작·이름·식 안의 이름·함수·선택지·고를 값·기간·파일 · 흐린 글자(앞서 친 줄 → 첫 제안)와 받으면 바꿀 곳 ·
     지금 칠 것의 설명 · 빈 줄은 기록 · 동작 하나의 설명서(? est) · 한 일로 된 기록(history) · 거절 · 파일 그대로
  Y. 값 격자와 지문(D77): 값 읽기(반올림 없음·결측·구간·그룹·식·고칠 수 없는 까닭) · 칸 여럿 고치기(한 일 한 줄·conflict·틀린 칸의 자리) ·
     지문(같으면 보기도 같다 — 모든 보기로 확인, 되돌리면 지문도 되돌아온다) · 보기만 하는 줄 · 풀이 결과 다시 보기 · 낱말 grid
  Z. 차트 고치기(D77): 시리즈마다의 칸 · 미리보기 · 폼을 연 뒤 바뀌었는지 · 옛 화면의 대체 폼
  P. 진행과 멈춤(D77 — 규약 판 3): 진행 줄 · cancel(하던 일·기다리는 일·끝난 일) · 판 2 화면 · 입력이 닫힐 때 · 멈추면 파일 그대로 ·
     듣는 쪽이 있어도 같은 값
  N. 되돌리기(D77): 요청 undo·redo · objects 의 undo·redo·undo_why · history 의 undone · conflict 와 input
"""

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("EQUION_UNDO", "0")                  # 사용자 폴더에 되돌리기용 내용을 남기지 않게
os.chdir(ROOT)

import equion as eqn  # noqa: E402
from equion.cli import main as cli  # noqa: E402
from equion.cli.serve import PROTOCOL, Server, plain  # noqa: E402
from equion.workfile import actions as A  # noqa: E402
from equion.workfile import eqfile  # noqa: E402

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f"  — {detail}" if detail and not cond else ""))


class Worker:
    """Lectern이 하듯 — 전체 경로의 Python으로 띄우고(-I) JSON 한 줄씩."""

    def __init__(self, root, extra=()):
        env = {k: v for k, v in os.environ.items() if k not in ("EQUION_WHO", "CLAUDECODE")}
        self.p = subprocess.Popen([sys.executable, "-I", "-X", "utf8", "-m", "equion", "serve", "--stdio", root, *extra],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  cwd=root if os.path.isdir(root) else None, env=env)
        self.seq = 0
        self.lines = []                     # 표준 출력에 온 줄 모두(JSON이 아닌 것이 섞이는지)
        self.ready = self.read(60)

    def read(self, timeout=120):
        box = []
        t = threading.Thread(target=lambda: box.append(self.p.stdout.readline()), daemon=True)
        t.start()
        t.join(timeout)
        if t.is_alive():
            self.p.kill()
            raise TimeoutError("작업 프로세스가 답하지 않음")
        line = box[0].decode("utf-8") if box and box[0] else ""
        if not line:
            return None
        self.lines.append(line)
        return json.loads(line)

    def send_raw(self, text):
        self.p.stdin.write((text + "\n").encode("utf-8"))
        self.p.stdin.flush()
        return self.read()

    def call(self, op, **args):
        self.seq += 1
        return self.send_raw(json.dumps({"id": self.seq, "op": op, "args": args}, ensure_ascii=False))

    def ok(self, op, **args):
        r = self.call(op, **args)
        if not r or not r.get("ok"):
            raise AssertionError(f"{op} 실패: {r and r.get('error')} {r and r.get('detail', '')[-300:]}")
        return r["result"]

    def close(self):
        with contextlib.suppress(Exception):
            self.p.stdin.close()
        try:
            return self.p.wait(30)
        except subprocess.TimeoutExpired:
            self.p.kill()
            return None


def term(args, where):
    """터미널의 Claude가 치는 명령 — 같은 프로세스에서 명령줄 그대로(누가 claude)."""
    out, err = io.StringIO(), io.StringIO()
    old, old_who = os.getcwd(), os.environ.get("EQUION_WHO")
    os.chdir(where)
    os.environ["EQUION_WHO"] = "claude"
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli(list(args))
    finally:
        os.chdir(old)
        if old_who is None:
            os.environ.pop("EQUION_WHO", None)
        else:
            os.environ["EQUION_WHO"] = old_who
    return code, out.getvalue(), err.getvalue()


def doc(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def md_shape(md):
    """Lectern 문서 모양 — 첫 줄 '# 제목' 하나 · 제목 단계를 건너뛰지 않음 · 표 캡션은 표 바로 위."""
    lines = md.splitlines()
    if not lines or not lines[0].startswith("# "):
        return "첫 줄이 '# 제목'이 아님"
    fence, prev_level = False, 1
    for i, ln in enumerate(lines):
        if ln.startswith("```"):
            fence = not fence
        if fence:
            continue
        if ln.startswith("# ") and i > 0:
            return f"'# 제목'이 둘: {ln}"
        if ln.startswith("#"):
            lvl = len(ln) - len(ln.lstrip("#"))
            if lvl > prev_level + 1:
                return f"제목 단계를 건너뜀: {ln}"
            prev_level = lvl
        if ln.startswith("|") and (i == 0 or not lines[i - 1].startswith("|")):
            j = i - 1
            while j >= 0 and not lines[j].strip():
                j -= 1
            if j < 0 or not lines[j].startswith("표 "):
                return f"표 위에 캡션이 없음: {ln[:40]}"
    return None


def main() -> int:
    tmp = tempfile.mkdtemp(prefix="eqserve_")
    try:
        return _main(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _main(tmp) -> int:
    root = os.path.join(tmp, "분석 폴더")             # 한글·빈칸 경로
    os.makedirs(os.path.join(root, "분기"))
    os.makedirs(os.path.join(root, ".숨김"))
    os.makedirs(os.path.join(root, "work"))
    os.makedirs(os.path.join(root, "자료"))

    print("== A. 뜨기 ==")
    w = Worker(root)
    r = w.ready
    check("A1 첫 줄 ready — 규약 판·equion 판·폴더", r and r["ready"] and r["protocol"] == PROTOCOL == 3
          and r["equion"] == eqn.__version__ and os.path.samefile(r["root"], root), f"{r}")
    h = w.ok("hello", protocol=1, client="lectern", client_version="0.131.0")
    check("A2 hello — 맞는 판이면 compatible · 확장자 .equion", h["compatible"] and h["message"] is None
          and h["extension"] == ".equion" and h["supported"] == [1, 2, 3] and h["protocol"] == 1 and "ui" not in h)
    h2 = w.ok("hello", protocol=4, client="Lectern")
    check("A3 모르는 새 판 — compatible false · equion을 올리라고", not h2["compatible"] and "equion을 새 판으로" in h2["message"],
          h2["message"])
    h0 = w.ok("hello", protocol=0, client="Lectern")
    check("A4 옛 판 — Lectern을 올리라고", not h0["compatible"] and "Lectern을(를) 새 판으로" in h0["message"], h0["message"])
    bye = w.call("bye")
    code = w.close()
    check("A5 bye — 답하고 끝(종료 코드 0)", bye and bye["ok"] and code == 0, f"{bye} {code}")
    w2 = Worker(os.path.join(tmp, "없는 폴더"))
    code = w2.close()
    check("A6 없는 폴더 — ready false·까닭·종료 코드 3", w2.ready and w2.ready["ready"] is False and "폴더가 없습니다" in w2.ready["error"]
          and code == 3, f"{w2.ready} {code}")
    c, o, e = term(["serve", root], tmp)
    check("A7 --stdio 없이 — 사용법 오류(3)", c == 3 and "--stdio" in e, e)

    w = Worker(root)
    print("\n== B. 목록 ==")
    for rel in ("분기/나라.equion", "연.equion"):
        c, o, e = term(["new", os.path.join(root, rel), "--example", "macro_q" if "분기" in rel else "macro_a"], tmp)
        assert c == 0, e
    shutil.copy(os.path.join(root, "연.equion"), os.path.join(root, ".숨김", "숨은.equion"))
    shutil.copy(os.path.join(root, "연.equion"), os.path.join(root, "work", "기록.equion"))
    with open(os.path.join(root, "자료", "메모.txt"), "w", encoding="utf-8") as f:
        f.write("x")
    lst = w.ok("list")
    paths = [f["path"] for f in lst["files"]]
    check("B1 폴더 안의 .equion을 하위까지 — 숨김·work 폴더는 빼고", paths == ["분기/나라.equion", "연.equion"], f"{paths}")
    f0 = lst["files"][0]
    check("B2 머리만 읽어 고친 차례·제목·크기·고친 때", f0["revision"] == 1 and f0["title"] and f0["size"] > 1000 and "T" in f0["modified"],
          f"{f0}")
    sub = w.ok("list", folder="분기")
    check("B3 하위 폴더만", [f["path"] for f in sub["files"]] == ["분기/나라.equion"])
    r = w.call("list", folder="..")
    check("B4 폴더 밖 목록은 denied", r["ok"] is False and r["kind"] == "denied", f"{r}")

    print("\n== C. 개요·보기 ==")
    P = "분기/나라.equion"
    o = w.ok("outline", path=P)
    check("C1 개요 — 주기·기간·시리즈·객체 없음·고친 차례·경로", o["freq"] == "Q" and o["range"] == ["1980Q1", "2024Q4"]
          and len(o["series"]) == 15 and o["objects"] == [] and o["revision"] == 1 and o["path"] == P, f"{o['range']}")
    v = w.ok("view", path=P)
    check("C2 개요 보기 — Lectern 문서 모양", md_shape(v["md"]) is None and "나라.equion" in v["md"], md_shape(v["md"]))
    v = w.ok("view", path=P, name="Y")
    check("C3 시리즈 보기 — 차트(vega-lite)가 들어 있다 · 색을 적지 않는다", "```vega-lite" in v["md"] and '"#' not in v["md"]
          and '"scheme"' not in v["md"], v["md"][:200])
    v2 = w.ok("view", path=P, name="Y", charts=False)
    check("C4 charts false면 차트 블록을 뺀다", "```vega-lite" not in v2["md"])
    r = w.call("view", path=P, name="없는것")
    check("C5 없는 이름 — input 오류(무엇이 없는지)", r["ok"] is False and r["kind"] == "input" and "없는것" in r["error"], f"{r}")

    print("\n== D. 폼(catalog) ==")
    cat = w.ok("catalog")
    names = [a["name"] for a in cat["actions"]]
    check("D1 동작 목록은 등록 그대로(순서까지)", names == list(A.ACTIONS), f"{names}")
    check("D1b 메뉴의 묶음 차례 — 동작을 등록한 차례와 상관없이", cat["groups"] == ["보기", "자료", "추정", "모형", "메모", "파일", "분석"], f"{cat['groups']}")
    kinds = {g["kind"] for a in cat["actions"] for g in a["args"]}
    types = {o_["type"] for a in cat["actions"] for o_ in a["options"]}
    check("D2 인자 종류·선택지 형이 정해진 것만(화면이 칸을 고른다)",
          kinds <= {"str", "series", "object", "equation", "model", "period", "expr", "path", "workfile", "text", "name", "analysis",
                    "target", "pct", "cells"} and types <= {"str", "int", "float", "bool", "choice", "list", "dict"}, f"{kinds} {types}")
    an = next(a for a in cat["actions"] if a["name"] == "an")
    check("D3 분석 목록은 파일에서 도는 등록부 분석 그대로 · 분석마다 선택지", [x["name"] for x in an["analyses"]] == A.file_analyses()
          and all("options" in x and "targets" in x for x in an["analyses"]))
    ch = {a["name"]: a["changes"] for a in cat["actions"]}
    check("D4 고치는 동작 표시 — show·check는 아니고 est·solve는 고친다 · an은 --keep일 때만",
          not ch["show"] and not ch["check"] and ch["est"] and ch["solve"] and an["changes_if"] == "keep")
    check("D5 묶음 목록 · 규약 판", cat["groups"][0] == "보기" and cat["protocol"] == 1, f"{cat['groups']}")
    hi = w.ok("hello")
    dd = w.ok("docs")
    check("D6 설명서(0.10.1, D73 · 0.11.1 묶음 D75) — hello 의 ops 에 docs · Lectern 에서 열 쪽 · 따라하기 다섯 · 사용설명서 · 묶음 표시 · "
          "문서 사이 링크는 묶음 안의 이름",
          "docs" in hi["ops"] and [d["file"] for d in dd["docs"]][:2] == ["lectern-01-screen.md", "lectern-02-new-file.md"]
          and len(dd["docs"]) == 16 and [d["group"] for d in dd["docs"]].count("chapter") == 10 and dd["docs"][-1]["file"] == "manual.md"
          and "](follow-01-quarterly.md)" in dd["docs"][-1]["text"] and "../" not in "".join(d["text"] for d in dd["docs"]), f"{hi.get('ops')}")
    r = w.call("docs", name="manual")
    check("D7 docs 는 인자를 받지 않는다(input) — 프로세스는 산다", not r["ok"] and r["kind"] == "input" and w.ok("hello")["compatible"])

    print("\n== E. 고치기 ==")
    r = w.ok("run", path=P, action="est", args={"name": "eq_cp", "spec": "dlog(CP) c dlog(Y) dlog(CP(-1))"})
    check("E1 추정 — 고침·고친 차례 2·요약·결과 md 모양", r["changed"] and r["revision"] == 2 and "R²" in r["summary"]
          and md_shape(r["md"]) is None, f"{r['revision']} {md_shape(r['md'])}")
    check("E2 응답에 새 개요(객체 eq_cp)", [x["name"] for x in r["outline"]["objects"]] == ["eq_cp"]
          and r["outline"]["revision"] == 2)
    log = doc(os.path.join(root, P))["log"]
    check("E3 한 일 — 누가 lectern · 다시 칠 수 있는 명령", log[-1]["who"] == "lectern"
          and log[-1]["cmd"] == r["command"] and r["command"].startswith("est eq_cp "), f"{log[-1]}")
    c, o_, e = term([os.path.join(root, P), *__import__("shlex").split(r["command"].replace("eq_cp", "eq_cp2", 1)), "--json"], tmp)
    b1 = doc(os.path.join(root, P))
    coefs = {x["name"]: x["saved"]["regression_results"]["coefficients"] for x in b1["objects"] if x["type"] == "equation"}
    check("E4 그 명령을 터미널에 치면 같은 계수", c == 0 and coefs["eq_cp"] == coefs["eq_cp2"], e[:200])
    r = w.ok("run", path=P, action="est", args={"name": "eq_i", "spec": "dlog(I) c dlog(Y)"})
    r = w.ok("run", path=P, action="model", args={"name": "nara"},
             opts={"add": ["eq_cp", "eq_i"], "identity": ["Y = CP + I + G + X - M + SD"]})
    check("E5 모형 — 식 둘·항등식 하나", r["changed"] and "nara" in [x["name"] for x in r["outline"]["objects"]], r.get("md", "")[:300])
    r = w.ok("run", path=P, action="solve", args={"model": "nara"}, opts={"start": "2015Q1", "end": "2019Q4"})
    check("E6 풀기 — 모형 객체에 푼 시나리오(baseline·푼 것·낡지 않음)",
          any(s["solved"] and not s["stale"] for x in r["outline"]["objects"] if x["name"] == "nara" for s in x["scenarios"]),
          json.dumps(r["outline"]["objects"], ensure_ascii=False)[:300])
    r = w.ok("run", path=P, action="memo", args={"name": "note_cp", "text": "## 소비\n\n소득 탄력성이 1보다 작다."})
    check("E7 메모", r["changed"] and any(x["kind"] == "text" for x in r["outline"]["objects"]))
    before = doc(os.path.join(root, P))["revision"]
    r = w.ok("run", path=P, action="show", args={"target": "eq_cp"})
    check("E8 보기 동작은 고치지 않는다(차례 그대로 · 개요 없음)", not r["changed"] and "outline" not in r
          and doc(os.path.join(root, P))["revision"] == before, f"{before} {r['changed']}")
    n = w.ok("new", path="분기/새것.equion", example="macro_m", title="월 연습")
    check("E9 new(예제) — 파일·개요·제목 · 한 일 누가 lectern", os.path.exists(os.path.join(root, "분기", "새것.equion"))
          and n["outline"]["freq"] == "M" and n["outline"]["title"] == "월 연습"
          and doc(os.path.join(root, "분기", "새것.equion"))["log"][0]["who"] == "lectern", f"{n['outline']['title']}")
    r = w.call("new", path="분기/새것.equion", example="macro_m")
    check("E10 있는 파일 — 덮지 않는다", r["ok"] is False and "덮어쓰지 않습니다" in r["error"], f"{r}")
    r = w.call("new", path="없는폴더/x.equion", example="macro_m")
    check("E11 없는 폴더에는 만들지 않는다", r["ok"] is False and "폴더가 없습니다" in r["error"], f"{r}")
    shutil.copy(eqn.datasets.path("toy_q"), os.path.join(root, "자료", "toy.csv"))
    n = w.ok("new", path="toy.equion", data="자료/toy.csv")
    check("E12 new(폴더 안의 자료 파일) — 한 일에는 상대 경로", n["outline"]["freq"] == "Q"
          and "자료/toy.csv" in doc(os.path.join(root, "toy.equion"))["log"][0]["cmd"], doc(os.path.join(root, "toy.equion"))["log"][0]["cmd"])
    r = w.ok("run", path="toy.equion", action="import", args={"file": "자료/toy.csv"})
    check("E13 import — 경로 인자는 폴더 기준 상대 경로 · 한 일에도 그대로", r["changed"] and __import__("shlex").split(r["command"]) == ["import", "자료/toy.csv"],
          r["command"])

    print("\n== F. 거절 ==")
    bad = ["../x.equion", "..\\x.equion", "분기/../../x.equion", "C:/x.equion", "c:x.equion", "/etc/x.equion",
           "\\\\서버\\공유\\x.equion", "//서버/공유/x.equion", ".숨김/숨은.equion", "분기/.x.equion", "자료/메모.txt", ""]
    res = [w.call("view", path=b) for b in bad]
    check("F1 폴더 밖·숨김·드라이브·네트워크·다른 확장자·빈 경로 — 모두 denied", all(x["ok"] is False and x["kind"] == "denied" for x in res),
          f"{[(b, x.get('kind')) for b, x in zip(bad, res) if x.get('kind') != 'denied']}")
    r = w.call("run", path=P, action="import", args={"file": "../../secret.csv"})
    check("F2 동작의 경로 인자도 폴더 안만", r["ok"] is False and r["kind"] == "denied", f"{r}")
    r = w.call("new", path="x2.equion", data="C:/Windows/win.ini")
    check("F3 new의 자료 파일도 폴더 안만", r["ok"] is False and r["kind"] == "denied", f"{r}")
    r = w.call("exec", code="import os")
    check("F4 모르는 요청 — denied(할 수 있는 것 목록)", r["ok"] is False and r["kind"] == "denied" and "catalog" in r["error"], f"{r}")
    r = w.call("run", path=P, action="py", args={})
    check("F5 등록에 없는 동작 — denied", r["ok"] is False and r["kind"] == "denied", f"{r}")
    r = w.call("run", path=P, action="est", args={"name": "q", "spec": "Y c", "rm": "-rf"})
    check("F6 동작의 모르는 인자 — input(받는 인자 목록)", r["ok"] is False and r["kind"] == "input" and "rm" in r["error"], f"{r}")
    r = w.call("run", path=P, action="est", args={"name": "q", "spec": "Y c"}, opts={"shell": True})
    check("F7 동작의 모르는 선택지 — input", r["ok"] is False and r["kind"] == "input" and "shell" in r["error"], f"{r}")
    r = w.call("view", path=P, evil=1)
    check("F8 요청의 모르는 args · 빠진 args — input", r["ok"] is False and "evil" in r["error"]
          and w.call("outline")["error"].endswith("빠진 args path"), f"{r}")
    r = w.send_raw("이건 JSON이 아님")
    r2 = w.send_raw("[1, 2]")
    r3 = w.send_raw(json.dumps({"id": 9, "op": "outline", "args": [P]}))
    check("F9 JSON이 아닌 줄·객체가 아닌 요청·args가 객체가 아님 — input, 프로세스는 살아 있다",
          r["kind"] == r2["kind"] == r3["kind"] == "input" and w.ok("hello")["compatible"], f"{r} {r2} {r3}")
    r = w.call("run", path=P, action="est", args={"name": "q", "spec": "dlog(CP) c sh(1)"})
    check("F10 허용 목록 밖의 함수 — input(파서가 거절)", r["ok"] is False and r["kind"] == "input", f"{r}")
    check("F11 그동안 파일은 그대로(거절한 요청은 아무것도 안 바꿈)", doc(os.path.join(root, P))["revision"] == 7,
          f"{doc(os.path.join(root, P))['revision']}")

    print("\n== G. 함께 쓰기 ==")
    rev = w.ok("outline", path=P)["revision"]
    c, o_, e = term([os.path.join(root, P), "est", "eq_m", "dlog(M) c dlog(Y)"], tmp)
    o2 = w.ok("outline", path=P)
    check("G1 터미널의 Claude가 고치면 다음 개요에 보인다(차례 +1·객체·한 일 누가 claude)", c == 0 and o2["revision"] == rev + 1
          and "eq_m" in [x["name"] for x in o2["objects"]] and o2["log"][-1]["who"] == "claude", f"{c} {e[:200]}")
    r = w.call("run", path=P, action="est", args={"name": "eq_x", "spec": "dlog(X) c dlog(Y)"}, revision=rev)
    check("G2 폼을 채운 때 본 판이 낡았으면 conflict — 아무것도 안 바꿈",
          r["ok"] is False and r["kind"] == "conflict" and "그사이 바뀌었습니다" in r["error"]
          and doc(os.path.join(root, P))["revision"] == rev + 1, f"{r}")
    r = w.ok("run", path=P, action="est", args={"name": "eq_x", "spec": "dlog(X) c dlog(Y)"}, revision=rev + 1)
    check("G3 맞는 판이면 고친다", r["changed"] and r["revision"] == rev + 2)
    c, o_, e = term([os.path.join(root, P), "est", "eq_cp", "dlog(CP) c dlog(Y)"], tmp)
    o3 = w.ok("outline", path=P)
    check("G4 터미널이 식을 다시 추정 — 그 식에 기댄 풀이가 낡음으로 보인다", any(x["name"] == "nara" and x["stale"] for x in o3["objects"])
          and o3["stale"], json.dumps(o3["stale"], ensure_ascii=False)[:300])
    th = threading.Thread(target=lambda: term([os.path.join(root, P), "memo", "m_term", "터미널에서"], tmp))
    th.start()
    r = w.ok("run", path=P, action="memo", args={"name": "m_tab", "text": "탭에서"})
    th.join()
    names = [x["name"] for x in doc(os.path.join(root, P))["objects"]]
    check("G5 탭과 터미널이 한꺼번에 고쳐도 둘 다 남는다(자물쇠가 차례로)", "m_term" in names and "m_tab" in names, f"{names}")
    os.chmod(os.path.join(root, "연.equion"), 0o444)
    try:
        r = w.call("run", path="연.equion", action="title", args={"text": "새 제목"})
        check("G6 읽기 전용 파일 — input(속성을 끄라고) · 바꾸지 않음", r["ok"] is False and "읽기 전용" in r["error"], f"{r}")
    finally:
        os.chmod(os.path.join(root, "연.equion"), 0o644)

    print("\n== H. 견고함 ==")
    nonjson = [ln for ln in w.lines if not ln.strip().startswith("{")]
    check("H1 표준 출력은 JSON 줄만(엔진이 찍는 글이 섞이지 않는다)", not nonjson, f"{nonjson[:3]}")
    with open(os.path.join(root, "깨진.equion"), "w", encoding="utf-8") as f:
        f.write('{"format": "equion", "format_version": 1, "revision": 3, ')
    r = w.call("outline", path="깨진.equion")
    check("H2 깨진 파일 — input(되돌리는 길) · 목록에는 보인다", r["ok"] is False and r["kind"] == "input" and "git" in r["error"]
          and "깨진.equion" in [f["path"] for f in w.ok("list")["files"]], f"{r}")
    s = Server(root)
    s.ops["boom"] = lambda: 1 / 0
    r = s.handle({"id": 1, "op": "boom", "args": {}})
    check("H3 예상 못 한 오류 — internal·자세한 내용 · 다음 요청은 된다", r["kind"] == "internal" and "ZeroDivisionError" in r["error"]
          and "Traceback" in r["detail"] and s.handle({"id": 2, "op": "hello", "args": {}})["ok"])
    check("H4 NaN·inf·numpy 값은 JSON으로(null)", json.dumps(plain({"a": float("nan"), "b": __import__("numpy").float64(1.5),
                                                                "c": (1, float("inf"))})) == '{"a": null, "b": 1.5, "c": [1, null]}')
    r = w.ok("run", path=P, action="an", args={"analysis": "unitroot", "target": ["Y"]})
    check("H5 분석(단위근) — 고치지 않음 · md 모양", not r["changed"] and md_shape(r["md"]) is None, md_shape(r["md"]))
    r = w.call("run", path=P, action="an", args={"analysis": "eval_python", "target": ["Y"]})
    check("H6 등록부에 없는 분석 — input", r["ok"] is False and r["kind"] == "input", f"{r}")
    t0 = time.perf_counter()
    for _ in range(20):
        w.ok("outline", path=P)
    per = (time.perf_counter() - t0) / 20
    check("H7 개요는 빠르다(한 번 0.5초 안 — 파일을 바꿀 때마다 다시 그린다)", per < 0.5, f"{per:.3f}s")
    code = w.close()
    check("H8 입력이 닫히면 끝(종료 코드 0)", code == 0, f"{code}")

    print("\n== I. 장면: 같은 파일로 하루 ==")
    day = os.path.join(tmp, "하루")
    os.makedirs(day)
    w = Worker(day)
    say = []

    def tab(op, **args):
        r = w.ok(op, **args)
        say.append(("tab", op, args.get("action")))
        return r

    def claude(*args):
        c, o_, e = term([os.path.join(day, "경제.equion"), *args], tmp)
        say.append(("claude", args[0], c))
        assert c == 0, e
        return o_

    tab("new", path="경제.equion", example="macro_q", title="가상 나라 분기 모형")
    tab("run", path="경제.equion", action="an", args={"analysis": "summary", "target": ["Y", "CP", "I"]})
    tab("run", path="경제.equion", action="est", args={"name": "eq_cp", "spec": "dlog(CP) c dlog(Y) dlog(CP(-1))"})
    claude("est", "eq_i", "dlog(I) c dlog(Y) dlog(I(-1))")
    claude("est", "eq_m", "dlog(M) c dlog(Y)")
    o = tab("outline", path="경제.equion")
    check("I1 사람이 만들고 추정한 파일에 Claude가 식 둘을 더함 — 탭의 개요에 셋", [x["name"] for x in o["objects"]] == ["eq_cp", "eq_i", "eq_m"])
    claude("model", "nara", "--add", "eq_cp", "--add", "eq_i", "--add", "eq_m", "--identity", "Y = CP + I + G + X - M + SD")
    r = tab("run", path="경제.equion", action="solve", args={"model": "nara"}, opts={"start": "2010Q1", "end": "2019Q4"},
            revision=tab("outline", path="경제.equion")["revision"])
    check("I2 Claude가 만든 모형을 사람이 탭에서 푼다 — 실패한 기간 없음", r["changed"] and r["data"]["counts"]["failed"] == 0,
          json.dumps(r["data"], ensure_ascii=False)[:300])
    claude("scenario", "nara", "g5", "--shock", "G=+5%@2015Q1:2019Q4")
    r = tab("run", path="경제.equion", action="solve", args={"model": "nara"},
            opts={"scenario": "g5", "start": "2010Q1", "end": "2019Q4"})
    sc = next(x for x in r["outline"]["objects"] if x["name"] == "nara")["scenarios"]
    check("I3 Claude가 만든 시나리오를 탭에서 풂 — 시나리오 둘 다 풀림·낡지 않음", len(sc) >= 2 and all(s["solved"] and not s["stale"] for s in sc),
          f"{sc}")
    tab("run", path="경제.equion", action="memo", args={"name": "judgement", "text": "## 정부지출\n\n승수는 1보다 크다."})
    claude("check")
    d = doc(os.path.join(day, "경제.equion"))
    who = [x["who"] for x in d["log"]]
    check("I4 한 일에 사람(lectern)과 Claude가 섞여 차례대로 · 파일 하나에 모두", who.count("lectern") >= 4 and who.count("claude") >= 4
          and d["revision"] == len([x for x in d["log"]]), f"{who} rev={d['revision']}")
    c, o_, e = term([os.path.join(day, "경제.equion"), "log", "--script"], tmp)
    check("I5 log --script — 탭에서 한 일도 다시 칠 명령으로", c == 0 and "solve nara" in o_ and "est eq_cp" in o_, o_[:300])
    chk = w.ok("check", path="경제.equion")
    check("I6 형식 검사 — 문제 없음 · 낡은 결과 없음", chk["ok"] and chk["stale"] == [], f"{chk['problems']} {chk['stale']}")
    w.close()

    print("[V] 판 2 — 화면 자료 (D74)")
    from equion.cli import ui as U
    v2 = os.path.join(tmp, "판2 폴더")
    os.makedirs(os.path.join(v2, "자료"))
    os.makedirs(os.path.join(v2, "분석"))
    with open(os.path.join(v2, "자료", "분기 자료.csv"), "w", encoding="utf-8") as f:
        f.write("date,Y,CN\n2000Q1,1,2\n2000Q2,2,3\n2000Q3,3,4\n2000Q4,4,5\n")
    with open(os.path.join(v2, "자료", "통계표.csv"), "w", encoding="utf-8") as f:
        f.write("국민계정 통계표\n단위: 십억원\n,Y,CN\n2000Q1,1,2\n")
    full = {k: list(v) for k, v in U.VOCAB.items()}
    w = Worker(v2)
    h = w.ok("hello", protocol=2, client="Lectern", client_version="0.134.0", ui=full)
    check("V1 hello 판 2 — 맞음 · 쓸 낱말은 화면이 알린 것 · Claude 에게 줄 요청 글", h["compatible"] and h["protocol"] == 2
          and set(h["ui"]["fields"]) == set(U.VOCAB["fields"]) and set(h["prompts"]) == {"start", "file", "object", "objects"}
          and "screen" in h["ops"] and "form" in h["ops"], f"{h}")
    sc = w.ok("screen")
    kinds = [b["type"] for b in sc["blocks"]]
    check("V2 시작 화면(파일 없음) — '예제로 바로 시작' · 새 파일 폼 · 파일 목록(비었다고)", kinds == ["buttons", "form", "list"]
          and sc["blocks"][0]["items"][0]["do"] == {"run": "new", "values": {"source": "example", "example": "macro_q"}}
          and sc["blocks"][2]["items"] == [] and sc["blocks"][2]["empty"], f"{sc}")

    def form(values=None, changed=None, context=None, path=None, action="new"):
        args = {"action": action, "values": values or {}, "changed": changed, "context": context or {}}
        if path:
            args["path"] = path
        return w.ok("form", **args)

    f = form()
    check("V3 새 파일 폼 — 처음엔 '무엇으로 시작할까요' 하나(카드) · 만들 수 없음과 까닭", [x["name"] for x in f["fields"]] == ["source"]
          and f["fields"][0]["kind"] == "cards" and len(f["fields"][0]["choices"]) == 3 and not f["ready"] and "고르세요" in f["why"], f"{f}")
    f = form({"source": "example"}, "source")
    names = [x["name"] for x in f["fields"]]
    check("V4 예제 — 예제 카드 · 미리보기(기간·시리즈) · 이름은 따라하기와 같이(나라) · 둘 곳 맨 위 · 단추 '나라.equion 만들기'",
          names == ["source", "example", "name", "folder", "title"] and f["values"]["name"] == "나라" and f["values"]["folder"] == ""
          and f["ready"] and f["submit"] == "나라.equion 만들기" and "시리즈 15개" in f["preview"]["md"]
          and f["preview"]["before"] == "name" and next(x for x in f["fields"] if x["name"] == "name")["suffix"] == ".equion"
          and next(x for x in f["fields"] if x["name"] == "title").get("more") is True, f"{names} {f['values']}")
    vals = dict(f["values"], example="macro_m")
    f = form(vals, "example")
    check("V5 예제를 바꾸면 저절로 정한 이름도 바뀐다(월)", f["values"]["name"] == "월" and f["submit"] == "월.equion 만들기", f"{f['values']}")
    vals = dict(f["values"], name="내 연습", example="macro_a")
    f = form(vals, "example")
    check("V6 사람이 고쳐 적은 이름은 그대로", f["values"]["name"] == "내 연습" and f["ready"], f"{f['values']}")
    fs = form(dict(f["values"], source="empty"), "source")
    check("V6b 무엇으로 시작할지를 바꾸면 이름은 다시 저절로(모형)", fs["values"]["name"] == "모형", f"{fs['values']}")
    fd = form(dict(fs["values"], name="고친 이름", source="data"), "source")
    fd = form(dict(fd["values"], data="자료/분기 자료.csv"), "data")
    check("V6c 자료 파일로 바꾸고 고르면 — 전에 적은 이름 대신 그 파일 이름", fd["values"]["name"] == "분기 자료", f"{fd['values']}")
    f = form(dict(f["values"], name="a/b"), "name")
    check("V7 쓸 수 없는 이름 — 그 칸에 까닭 · 만들 수 없음", not f["ready"] and "쓸 수 없습니다" in next(x for x in f["fields"] if x["name"] == "name")["error"])
    f = form({"source": "example", "folder": "없는 폴더"}, "folder")
    check("V8 없는 폴더 — 둘 곳 칸에 까닭", not f["ready"] and "폴더가 없습니다" in f["errors"]["folder"], f"{f['errors']}")
    f = form({"source": "example"}, "source", {"folder": "분석"})
    f2 = form({"source": "example"}, "source", {"folder": "../밖"})
    check("V9 보던 폴더가 처음 값 — 폴더 밖이면 맨 위", f["values"]["folder"] == "분석" and f2["values"]["folder"] == "", f"{f2['values']}")
    f = form({"source": "data"}, "source")
    fd = next(x for x in f["fields"] if x["name"] == "data")
    check("V10 자료 파일 — 프로젝트 파일 고르기(엑셀·CSV) · 없을 때의 안내 · 아직 만들 수 없음", fd["kind"] == "project-file"
          and fd["accept"] == [".csv", ".xlsx"] and "탐색기" in fd["empty"] and not f["ready"], f"{fd}")
    f = form({"source": "data", "data": "자료/분기 자료.csv"}, "data")
    check("V11 읽히는 표 — 미리보기(주기·기간·시리즈) · 이름은 그 파일 이름", f["ready"] and f["values"]["name"] == "분기 자료"
          and "분기 2000Q1~2000Q4" in f["preview"]["md"] and "시리즈 2개" in f["preview"]["md"], f"{f['preview']} {f['errors']}")
    f = form({"source": "data", "data": "자료/통계표.csv"}, "data")
    ask = (f["preview"] or {}).get("actions", [{}])[0].get("do", {}).get("ask", "")
    check("V12 읽지 못한 표 — 미리보기에 까닭 · 'Claude 에게 맡기기'(그 파일의 요청 글) · 만들 수 없음", not f["ready"] and f["preview"]["bad"]
          and "@자료/통계표.csv" in ask and "equion guide" in ask, f"{f}")
    f = form({"source": "data", "data": "../밖.csv"}, "data")
    check("V13 폴더 밖 자료 파일 — 그 칸에 까닭", not f["ready"] and "폴더 밖" in f["errors"]["data"], f"{f['errors']}")
    f = form({"source": "empty"}, "source")
    check("V14 빈 파일 — 주기 단추 · 그 주기의 처음 값(2000Q1~2030Q4) · 미리보기 124기 · 이름 모형",
          next(x for x in f["fields"] if x["name"] == "freq")["kind"] == "buttons" and f["values"]["start"] == "2000Q1"
          and f["values"]["end"] == "2030Q4" and "124기" in f["preview"]["md"] and f["values"]["name"] == "모형", f"{f['values']}")
    f = form(dict(f["values"], freq="M"), "freq")
    check("V15 주기를 바꾸면 기간도 그 주기 꼴로(2000M1~2030M12)", f["values"]["start"] == "2000M1" and f["values"]["end"] == "2030M12"
          and next(x for x in f["fields"] if x["name"] == "start")["kind"] == "period", f"{f['values']}")
    f = form(dict(f["values"], start="2000Q1"), "start")
    check("V16 주기와 맞지 않는 기간 — 그 칸에 까닭", not f["ready"] and "월" in f["errors"]["start"], f"{f['errors']}")
    r = w.ok("run", action="new", values={"source": "example", "example": "macro_q"})
    check("V17 '예제로 바로 시작' — 이름 없이 만들기 → 나라.equion · 열 파일 · 개요 · 따라하기 1 알림 · 같은 명령",
          r["open"] == "나라.equion" and os.path.exists(os.path.join(v2, "나라.equion")) and r["outline"]["freq"] == "Q"
          and r["notice"]["do"] == {"docs": "follow-01-quarterly.md"} and r["command"].startswith("new ")
          and doc(os.path.join(v2, "나라.equion"))["title"] == "가상 나라 분기 모형", f"{r.get('notice')} {r.get('command')}")
    f = form({"source": "example"}, "source")
    check("V18 같은 이름이 있으면 저절로 정한 이름은 -2", f["values"]["name"] == "나라-2" and f["ready"], f"{f['values']}")
    r = w.call("run", action="new", values={"source": "example", "example": "macro_q", "name": "나라"})
    check("V19 같은 이름을 적어 만들면 input — 덮지 않는다", r["ok"] is False and r["kind"] == "input" and "이미 있습니다" in r["error"], f"{r}")
    r = w.ok("run", action="new", values={"source": "data", "data": "자료/분기 자료.csv", "folder": "분석", "title": "내 자료"})
    d = doc(os.path.join(v2, "분석", "분기 자료.equion"))
    check("V20 자료 파일로 — 고른 폴더에 · 제목 · 한 일에는 폴더 안 상대 경로", r["open"] == "분석/분기 자료.equion" and d["title"] == "내 자료"
          and "자료/분기 자료.csv" in d["log"][-1]["cmd"], f"{r.get('open')} {d['log'][-1]}")
    r = w.call("run", action="new", values={"source": "data", "data": "자료/통계표.csv"})
    r2 = w.call("run", action="rm", values={})
    check("V21 읽지 못하는 표로 만들기 — input · 파일 없이 하는 동작이 아닌 것 — denied", r["ok"] is False and r["kind"] == "input"
          and r2["ok"] is False and r2["kind"] == "denied", f"{r} {r2}")
    sc = w.ok("screen")
    check("V22 파일이 생긴 뒤 시작 화면 — '바로 시작' 없이 · 목록의 행을 누르면 그 파일을 연다",
          [b["type"] for b in sc["blocks"]] == ["form", "list"]
          and {x["label"] for x in sc["blocks"][1]["items"]} == {"나라.equion", "분석/분기 자료.equion"}
          and sc["blocks"][1]["items"][0]["do"] == {"open": sc["blocks"][1]["items"][0]["label"]}, f"{sc['blocks'][-1]}")
    f = form(path="나라.equion", action="est")
    kinds = {x["name"]: x["kind"] for x in f["fields"]}
    check("V23 파일 동작의 폼(est) — 등록 그대로의 칸 · 고치는 동작의 단추 글 · 그 파일의 고친 차례",
          kinds == {"a:name": "text", "a:spec": "text", "o:method": "select", "o:cov": "select", "o:lags": "number", "o:weights": "text"}
          and f["submit"] == "실행 — 파일을 고칩니다" and f["revision"] == 1 and f["scope"] == "file", f"{kinds}")
    r = w.ok("run", path="나라.equion", action="est", values={"a:name": "eq_cp", "a:spec": "dlog(CP) c dlog(Y) dlog(CP(-1))"},
             revision=f["revision"])
    check("V24 폼의 값 그대로 실행 — args 로 한 것과 같은 명령 · 새 개요(아이콘 · 머리 한 줄)",
          r["changed"] and r["command"] == "est eq_cp 'dlog(CP) c dlog(Y) dlog(CP(-1))'"
          and r["outline"]["objects"][0]["icon"] == "equation" and r["outline"]["head"].startswith("나라.equion · 분기"), f"{r.get('command')}")
    r = w.call("run", path="나라.equion", action="est", values={"a:name": "eq_x"})
    check("V25 꼭 적을 칸이 비면 input — 어느 칸인지", r["ok"] is False and r["kind"] == "input" and "꼭 적을 칸" in r["error"], f"{r}")
    from equion import registry as REG
    pick = next(n for n in A.file_analyses() if REG.get(n).options)
    f = form(path="나라.equion", action="an", values={"a:analysis": pick, "a:target": "Y"}, changed="a:analysis")
    xs = [x["name"] for x in f["fields"] if x["name"].startswith("x:")]
    check("V26 분석 폼 — 분석을 고르면 그 분석의 선택지가 붙는다 · 도움말도 그 분석",
          xs == [f"x:{o.name}" for o in REG.get(pick).options] and f["help"].startswith(REG.get(pick).label), f"{pick} {xs} {f['help']}")
    f0 = form(path="나라.equion", action="an", values={"a:analysis": "stats", "a:target": "Y"})
    f1 = form(path="나라.equion", action="an", values={"a:analysis": "stats", "a:target": "Y", "o:keep": "메모1"}, changed="o:keep")
    check("V27 --keep 을 적으면 단추가 '파일을 고칩니다'로", not f0["changes"] and f1["changes"] and f1["submit"] == "실행 — 파일을 고칩니다")
    f = form(path="나라.equion", action="show", context={"name": "eq_cp"})
    f2 = form(path="나라.equion", action="solve", context={"name": "eq_cp"})
    check("V28 보던 이름을 첫 칸에 — 모형 칸은 모형일 때만", f["values"].get("a:target") == "eq_cp" and "a:model" not in f2["values"], f"{f['values']} {f2['values']}")
    r = w.call("form", action="est", path="나라.equion", values="글")
    r2 = w.call("form", action="new", path=None, values={}, changed=None, context={"folder": "C:/Windows"})
    check("V29 폼의 값이 객체가 아님 — input · 폴더 밖 문맥은 버린다", r["ok"] is False and r["kind"] == "input"
          and r2["ok"] and r2["result"]["values"].get("folder") in (None, ""), f"{r} {r2.get('result', {}).get('values')}")

    def walk_kinds(ui_):
        """모든 화면·폼(새 파일의 갈래마다, 파일 동작마다)에서 쓴 낱말"""
        sv = Server(v2)
        sv.handle({"id": 1, "op": "hello", "args": {"protocol": 2, "ui": ui_}})
        used = {"blocks": set(), "fields": set(), "commands": set()}

        def cmd(d):
            if isinstance(d, dict):
                used["commands"].update(k for k in d if k != "values")

        def res(x):
            assert x["ok"], x
            return x["result"]
        for b in res(sv.handle({"id": 2, "op": "screen", "args": {}}))["blocks"]:
            used["blocks"].add(b["type"])
            for it in b.get("items", []):
                cmd(it.get("do"))
        states = [{}, {"source": "example"}, {"source": "data"}, {"source": "data", "data": "자료/분기 자료.csv"},
                  {"source": "data", "data": "자료/통계표.csv"}, {"source": "empty"}]
        forms = [res(sv.handle({"id": 3, "op": "form", "args": {"action": "new", "values": st}})) for st in states]
        for a in A.ACTIONS:
            forms.append(res(sv.handle({"id": 4, "op": "form", "args": {"action": a, "path": "나라.equion"}})))
        forms.append(res(sv.handle({"id": 5, "op": "form", "args": {"action": "an", "path": "나라.equion", "values": {"a:analysis": "var"}}})))
        for fm in forms:
            used["fields"].update(x["kind"] for x in fm["fields"])
            for a_ in ((fm.get("preview") or {}).get("actions") or []):
                cmd(a_.get("do"))
        o = res(sv.handle({"id": 6, "op": "outline", "args": {"path": "나라.equion"}}))
        used["icons"] = {x["icon"] for x in o["objects"]}
        return used

    used = walk_kinds(full)
    bad = {k: sorted(v - set(U.VOCAB[k])) for k, v in used.items() if v - set(U.VOCAB[k])}
    check("V30 모든 화면·폼(새 파일 갈래마다 · 파일 동작마다)이 낱말 안의 것만 쓴다", not bad, f"{bad}")
    used = walk_kinds({})
    bad = {k: sorted(v - set(U.BASE[k])) for k, v in used.items() if k != "commands" and v - set(U.BASE[k])}
    check("V31 낱말을 알리지 않은 화면에는 기본 낱말만(카드 → 고르기, 프로젝트 파일 → 글 칸 …)", not bad, f"{bad}")
    w.close()

    w = Worker(v2)                                         # 판 1 화면(Lectern 0.131~0.133)은 그대로
    h = w.ok("hello", protocol=1, client="Lectern", client_version="0.133.0")
    o = w.ok("outline", path="나라.equion")
    r = w.ok("run", path="나라.equion", action="memo", args={"name": "memo_v1", "text": "옛 화면에서"})
    n = w.ok("new", path="옛것.equion", example="toy_q")
    check("V32 판 1 화면 — hello 에 낱말·요청 글 없음 · 개요에 아이콘·머리 없음 · run(args)·new 그대로", h["protocol"] == 1 and "ui" not in h
          and "head" not in o and "icon" not in (o["objects"] or [{}])[0] and r["changed"] and n["path"] == "옛것.equion", f"{h.get('protocol')}")
    w.close()

    _objects_section(tmp)
    _complete_section(tmp)
    _values_section(tmp)
    _chart_section(tmp)
    _progress_section(tmp)
    _why_section(tmp)
    _refresh_section(tmp)
    _facts_section(tmp)
    _joint_section(tmp)
    _undo_section(tmp)

    print("[J] Lectern에 등록 — equion lectern install · status · uninstall (F5)")
    from equion.cli import lectern as L
    cfg = os.path.join(tmp, "lectern-config")
    old_cfg = os.environ.get("LECTERN_CONFIG_DIR")
    os.environ["LECTERN_CONFIG_DIR"] = cfg
    try:
        c, o_, e = term(["lectern", "status", "--json"], tmp)
        st = json.loads(o_)
        check("J1 처음에는 등록 없음", c == 0 and st["registered"] is False and st["protocol"] == PROTOCOL, o_)
        here = os.path.join(os.path.dirname(sys.executable), "equion.exe" if os.name == "nt" else "equion")
        exe = here if os.path.isfile(here) else shutil.which("equion")      # 이 소스의 것 먼저 — PATH 에는 설치한 옛 판이 있을 수 있다
        c, o_, e = term(["lectern", "install", "--exe", exe, "--json"], tmp)
        r = json.loads(o_) if c == 0 else {}
        reg = json.load(open(os.path.join(cfg, "addons", "equion.json"), encoding="utf-8")) if c == 0 else {}
        check("J2 install — 등록 파일(이름·전체 경로·판·규약 판·탭)", c == 0 and reg.get("name") == "equion" and os.path.isabs(reg.get("exe", ""))
              and os.path.isfile(reg["exe"]) and reg.get("protocol") == PROTOCOL and reg.get("version") == eqn.__version__
              and reg.get("tab") == "Equion" and r.get("file", "").endswith("equion.json"), f"{c} {e} {reg}")
        check("J3 Lectern이 받는 꼴 — Windows는 .exe, 네트워크 경로 아님", (os.name != "nt" or reg["exe"].lower().endswith(".exe"))
              and not reg["exe"].startswith("\\\\"), reg.get("exe"))
        from equion import help as _guide
        sk = reg.get("skill") or ""
        check("J3b 스킬 폴더(D75) — 등록한 equion 의 SKILL.md 가 든 곳 · 그 글이 equion 의 스킬과 같다 (Lectern 의 AI 도구가 맞춘다)",
              os.path.isabs(sk) and os.path.isfile(os.path.join(sk, "SKILL.md"))
              and open(os.path.join(sk, "SKILL.md"), encoding="utf-8").read() == _guide.skill_text(), sk)
        p = subprocess.run([reg["exe"], "serve", "--stdio", tmp], input=json.dumps({"id": 1, "op": "bye"}) + "\n",
                           capture_output=True, text=True, encoding="utf-8", timeout=120,
                           env={k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "VIRTUAL_ENV")})
        first = json.loads(p.stdout.splitlines()[0]) if p.stdout else {}
        check("J4 등록한 실행 파일로 작업 프로세스가 뜬다(Lectern이 띄우는 그대로)", first.get("ready") is True and first.get("protocol") == PROTOCOL,
              p.stdout[:200] + p.stderr[-200:])
        c, o_, e = term(["lectern", "status"], tmp)
        check("J5 status — 등록되어 있고 맞음(md)", c == 0 and "이 equion 과 맞습니다" in o_ and md_shape(o_) is None, md_shape(o_) or o_[:300])
        reg2 = dict(reg, version="0.0.1", protocol=99)
        with open(os.path.join(cfg, "addons", "equion.json"), "w", encoding="utf-8") as f:
            json.dump(reg2, f)
        st = L.status()
        check("J6 다른 판·규약 판으로 등록돼 있으면 고칠 것으로", st["ok"] is False and len(st["problems"]) == 2, f"{st.get('problems')}")
        c, o_, e = term(["lectern", "install", "--exe", sys.executable if os.name == "nt" else "/bin/sh"], tmp)
        check("J7 equion이 아닌 실행 파일은 등록하지 않는다(종료 코드 3) — 있던 등록 그대로",
              c == 3 and "equion 이 아닙니다" in e and json.load(open(os.path.join(cfg, "addons", "equion.json"), encoding="utf-8")) == reg2, e)
        c, o_, e = term(["lectern", "install", "--exe", os.path.join(tmp, "없는.exe")], tmp)
        c2, o2, e2 = term(["lectern", "install", "--exe", exe, "--tab", "x" * 21], tmp)
        check("J8 없는 파일 · 긴 탭 이름 — 입력 오류(3)", c == 3 and "없습니다" in e and c2 == 3 and "탭 이름" in e2, f"{e} | {e2}")
        c, o_, e = term(["lectern", "uninstall"], tmp)
        c2, o2, e2 = term(["lectern", "uninstall"], tmp)
        check("J9 uninstall — 지우고, 두 번째는 '없습니다'(오류 아님)", c == 0 and c2 == 0 and not os.path.exists(os.path.join(cfg, "addons", "equion.json"))
              and "지웠습니다" in o_ and "없습니다" in o2, o_ + o2)
        c, o_, e = term(["lectern"], tmp)
        check("J10 할 일 없이 부르면 사용법 오류(3)", c == 3, e[-200:])

        # equion.exe 가 없는 런타임(설치 파일) — python.exe -I -m equion 으로 돌 때
        real_find, real_argv0 = L.find_exe, sys.argv[0]
        try:
            def no_exe(explicit=None):
                raise FileNotFoundError("없음")
            L.find_exe = no_exe
            sys.argv[0] = os.path.join(os.path.dirname(eqn.__file__), "__main__.py")
            target = L.find_target()
            r = L.install()
            reg = json.load(open(os.path.join(cfg, "addons", "equion.json"), encoding="utf-8"))
            check("J11 equion.exe 가 없으면 python.exe 와 정해진 인자 -I -m equion 을 등록(판은 그것으로 물어서)",
                  os.path.basename(target[0]).lower() in ("python.exe", "python") and target[1] == ["-I", "-m", "equion"]
                  and reg.get("args") == ["-I", "-m", "equion"] and reg.get("version") == eqn.__version__ and r["exe"] == reg["exe"], f"{target} {reg}")
            p = subprocess.run([reg["exe"], *reg["args"], "serve", "--stdio", tmp], input=json.dumps({"id": 1, "op": "bye"}) + "\n",
                               capture_output=True, text=True, encoding="utf-8", timeout=120,
                               env={k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "VIRTUAL_ENV")})
            first = json.loads(p.stdout.splitlines()[0]) if p.stdout else {}
            st = L.status()
            check("J12 그 등록으로 작업 프로세스가 뜨고 status 도 맞음", first.get("ready") is True and st.get("ok") is True, f"{p.stdout[:200]} {st}")
            sys.argv[0] = os.path.join(tmp, "other.py")
            try:
                L.find_target()
                ok = False
            except FileNotFoundError:
                ok = True
            check("J13 -m equion 이 아니면 python 을 등록하지 않는다(찾지 못함 — --exe 로)", ok)
            with open(os.path.join(cfg, "addons", "equion.json"), "w", encoding="utf-8") as f:
                json.dump(dict(reg, args=["-c", "print(1)"]), f)
            st = L.status()
            check("J14 status — 정해진 꼴이 아닌 인자는 고칠 것", st.get("ok") is False and any("인자" in x for x in st.get("problems", [])), st)
        finally:
            L.find_exe, sys.argv[0] = real_find, real_argv0
        f_reg = os.path.join(cfg, "addons", "equion.json")
        if os.path.exists(f_reg):
            os.remove(f_reg)
        here = os.path.dirname(exe)
        c0, o0, _ = term(["lectern", "install", "--if-under", here, "--json"], tmp)
        none = not os.path.exists(f_reg)
        term(["lectern", "install", "--exe", exe, "--tab", "분석"], tmp)
        old_reg = dict(json.load(open(f_reg, encoding="utf-8")), version="0.12.0", protocol=2)
        json.dump(old_reg, open(f_reg, "w", encoding="utf-8"))
        term(["lectern", "install", "--if-under", tmp], tmp)
        other = json.load(open(f_reg, encoding="utf-8"))
        c1, o1, e1 = term(["lectern", "install", "--if-under", here], tmp)
        new = json.load(open(f_reg, encoding="utf-8"))
        check("J16 install --if-under — 등록이 없으면 새로 만들지 않고, 다른 폴더의 것은 두고, 그 폴더의 것이면 판과 규약만 맞춘다(탭 이름은 그대로, D78)",
              c0 == 0 and json.loads(o0)["refreshed"] is False and none and other["version"] == "0.12.0" and c1 == 0 and new["version"] == eqn.__version__
              and new["protocol"] == PROTOCOL and new["tab"] == "분석" and md_shape(o1) is None, f"{o0} {other} {new} {e1} {md_shape(o1)}")
        c, o_, e = term(["lectern", "install", "--exe", exe, "--json"], tmp)
        c1, o1, _ = term(["lectern", "uninstall", "--if-under", tmp], tmp)
        kept = os.path.exists(os.path.join(cfg, "addons", "equion.json"))
        c2, o2, _ = term(["lectern", "uninstall", "--if-under", os.path.dirname(exe)], tmp)
        check("J15 uninstall --if-under — 다른 폴더의 equion 등록은 두고, 그 폴더의 것만 지운다(설치 파일의 제거)",
              c == 0 and c1 == 0 and kept and "다른 equion" in o1 and c2 == 0 and not os.path.exists(os.path.join(cfg, "addons", "equion.json")),
              f"{o1[:120]} {o2[:120]}")
    finally:
        if old_cfg is None:
            os.environ.pop("LECTERN_CONFIG_DIR", None)
        else:
            os.environ["LECTERN_CONFIG_DIR"] = old_cfg

    print(f"\n{len(PASS)}/{len(PASS) + len(FAIL)} 통과")
    if FAIL:
        print("실패:", FAIL)
    return len(FAIL)


def _objects_section(tmp):
    print("[W] 객체 중심 — 객체 목록 · 할 수 있는 일 · 객체 화면 · 빠른 실행 줄 (D76)")
    from equion.cli import objects as O
    from equion.cli import quick as Q
    from equion.cli import ui as U
    root = os.path.join(tmp, "객체 폴더")
    os.makedirs(root)
    full = {k: list(v) for k, v in U.VOCAB.items()}
    w = Worker(root)
    h = w.ok("hello", protocol=2, client="Lectern", client_version="0.137.0", ui=full)
    check("W1 hello — 새 요청(objects·verbs·line)과 낱말(objects·multi·verbs·object-screen·quickline) · 빠른 실행 줄의 안내 글",
          {"objects", "verbs", "line"} <= set(h["ops"]) and {"objects", "multi", "verbs", "object-screen", "quickline"} <= set(h["ui"]["features"])
          and "object" in h["ui"]["commands"] and h.get("quick", {}).get("placeholder") and "objects" in h["prompts"], f"{h.get('quick')} {h['ops']}")
    w.ok("run", action="new", values={"source": "example", "example": "macro_q"})
    w.ok("run", action="new", values={"source": "example", "example": "macro_a"})
    F = "나라.equion"

    # 빠른 실행 줄
    def line(text, **kw):
        return w.call("line", path=F, text=text, **kw)

    r1 = line("smpl 1985Q1 2019Q4")
    r2 = line("YD = Y - G")
    r3 = line("ls eq_cp dlog(CP) c dlog(Y) dlog(CP(-1))")
    r4 = line("est eq_i dlog(I) c dlog(Y) dlog(I(-1)) d(R(-1))")
    r5 = line("tsls eq_cp2 dlog(CP) c dlog(Y) dlog(CP(-1)) @inst dlog(G) dlog(X) dlog(CP(-1)) dlog(Y(-1))")
    check("W2 빠른 실행 줄 — 동작 그대로 · '이름 = 식'은 genr · 'ls 이름 식'은 est --method ls · 따옴표 없이 친 식은 한 덩어리",
          all(r and r["ok"] and r["result"]["changed"] for r in (r1, r2, r3, r4, r5))
          and r2["result"]["command"] == "genr 'YD = Y - G'" and r3["result"]["command"] == "est eq_cp 'dlog(CP) c dlog(Y) dlog(CP(-1))' --method ls"
          and r4["result"]["command"] == "est eq_i 'dlog(I) c dlog(Y) dlog(I(-1)) d(R(-1))'" and r5["result"]["command"].endswith("--method tsls"),
          f"{[(r or {}).get('error') or (r or {}).get('result', {}).get('command') for r in (r1, r2, r3, r4, r5)]}")
    log = eqfile.read(os.path.join(root, F))._log
    check("W3 친 줄은 한 일에 그 명령으로(누가 lectern) — log --script 로 다시 돌릴 수 있는 꼴",
          [x["cmd"] for x in log[-5:]] == [r["result"]["command"] for r in (r1, r2, r3, r4, r5)] and log[-1]["who"] == "lectern",
          f"{[x['cmd'] for x in log[-5:]]}")
    d = line("ls eq9 CP c Y", dry=True)
    rev = eqfile.read(os.path.join(root, F))._source["revision"]
    check("W4 dry — 돌리지 않고 읽은 명령만(칠 때 미리보기) · 파일 그대로",
          d["ok"] and d["result"]["command"] == "est eq9 'CP c Y' --method ls" and d["result"]["changes"] is True
          and "eq9" not in eqfile.read(os.path.join(root, F))._objects and rev == eqfile.read(os.path.join(root, F))._source["revision"], f"{d}")
    hp = line("?")
    check("W5 ? — 칠 수 있는 꼴(문서 모양)", hp["ok"] and hp["result"]["help"] and md_shape(hp["result"]["md"]) is None, md_shape(hp["result"]["md"]) or "")
    bad = [line("foo bar"), line("ls eq_bad"), line("est"), line("나라.equion show"), line("an nosuch Y"), line("smpl 1985Q1 2019Q4 extra"),
           line("equion show Y")]
    check("W6 틀린 줄 — 입력 오류로 까닭과 꼴(프로세스는 산다) · 앞의 equion 은 빼고 읽는다",
          all(not r["ok"] and r["kind"] == "input" and r["error"] for r in bad[:6]) and "모르는 명령" in bad[0]["error"]
          and "파일 이름은 빼고" in bad[3]["error"] and bad[6]["ok"], f"{[(r.get('kind'), (r.get('error') or '')[:60]) for r in bad]}")
    for t in ("group g1 dlog(Y) dlog(CP) dlog(I)", "est eq_m dlog(M) c dlog(Y) dlog(M(-1))",
              'model nara --add eq_cp2 --add eq_i --add eq_m --identity "Y = CP + I + G + X - M + SD"', "solve nara --start 2010Q1 --end 2019Q4",
              "scenario nara s1 --shock G=+5%@2015Q1:2019Q4", "memo m1 소비가 늘었다", "ls eq_pdl dlog(I) c pdl(dlog(Y), 4, 2)"):
        r = line(t)
        if not (r and r["ok"]):
            check(f"W7 준비: {t}", False, (r or {}).get("error", ""))
    g = eqfile.read(os.path.join(root, F))._objects.get("g1")
    check("W7 그룹 — 빠른 실행 줄로 만들고 구성원은 식 그대로", g is not None and g.kind == "group" and g.members == ["dlog(Y)", "dlog(CP)", "dlog(I)"],
          f"{g}")

    # 객체 목록
    o = w.ok("objects", path=F)
    secs = {x["kind"]: x for x in o["sections"]}
    check("W8 객체 목록 — 묶음 차례(시리즈 → 풀이 결과 → 그룹 → 식 → 모형 → 시나리오 → 메모) · 풀이 결과는 접어 둠 · 시나리오는 '모형:이름'",
          [x["kind"] for x in o["sections"]] == ["series", "result", "group", "equation", "model", "scenario", "text"]
          and secs["result"]["folded"] and not secs["series"]["folded"] and secs["scenario"]["items"][0]["name"] == "nara:s1"
          and secs["series"]["count"] == len(secs["series"]["items"]) and o["head"] and o["revision"], f"{[(x['kind'], x['count']) for x in o['sections']]}")
    check("W9 객체 목록의 줄 — 이름·종류·아이콘(낱말 안)·한 줄 설명 · 시리즈 설명에 단위·기간",
          all(set(it) >= {"name", "kind", "icon", "info"} and it["icon"] in U.VOCAB["icons"] for x in o["sections"] for it in x["items"])
          and any("단위" in it["info"] for it in secs["series"]["items"]), "")

    # 할 수 있는 일
    def verbs(*names):
        return w.ok("verbs", path=F, names=list(names))

    cases = {(): ["file.show"], ("Y",): ["series.show", "series.unitroot", "series.seas", "series.est"],
             ("Y", "CP", "I"): ["many.values", "many.corr", "many.granger", "many.var", "many.group"],
             ("g1",): ["group.show", "many.corr", "many.granger", "group.edit"], ("eq_cp",): ["eq.show", "eq.wald", "eq.omitted", "eq.resid"],
             ("eq_cp", "eq_i"): ["eqs.system", "eqs.model"], ("nara",): ["model.show", "model.solve", "model.stability"],
             ("nara:s1",): ["scen.solve", "scen.edit"], ("m1",): ["obj.show", "text.edit"], ("Y", "CP"): ["many.xcorr", "many.ecm"]}
    miss = {}
    for names, want in cases.items():
        ids = [x["id"] for x in verbs(*names)["items"]]
        lost = [x for x in want if x not in ids]
        if lost:
            miss[names] = lost
    check("W10 고른 것에 맞는 할 일 — 파일 · 시리즈 · 여럿 · 그룹 · 식 · 식 여럿 · 모형 · 시나리오 · 메모 · 둘", not miss, f"{miss}")
    v3 = [x["id"] for x in verbs("Y", "CP", "I")["items"]]
    vp = [x["id"] for x in verbs("eq_pdl")["items"]]
    vc = [x["id"] for x in verbs("eq_cp")["items"]]
    check("W11 맞지 않는 것은 빼고 — 셋이면 교차상관(둘) 없음 · pdl 이 있는 식에만 시차 분포 · 그룹 하나에는 '그룹으로 저장' 없음",
          "many.xcorr" not in v3 and "eq.lags" in vp and "eq.lags" not in vc and "many.group" not in [x["id"] for x in verbs("g1")["items"]], "")
    mix = verbs("Y", "eq_cp")
    sg = verbs("Y", "g1")
    check("W12 섞어 고르면 할 일 없이 까닭 · 시리즈와 그룹은 함께(구성원으로 센다)",
          not mix["items"] and "섞여" in (mix["message"] or "") and "many.corr" in [x["id"] for x in sg["items"]], f"{mix['message']}")
    r = w.call("verbs", path=F, names=["없는것"])
    check("W13 없는 이름 — 입력 오류", not r["ok"] and r["kind"] == "input" and "없는것" in r["error"], f"{r}")
    allv = []
    for names in cases:
        allv += [(names, x) for x in verbs(*names)["items"]]
    bad_cmd = []
    for names, x in allv:
        if x["command"]:
            try:
                Q.parse(x["command"].split(" ", 2)[2], F)
            except Exception as e:  # noqa: BLE001
                bad_cmd.append((names, x["id"], str(e)[:80]))
    check("W14 할 일의 명령 줄은 빠른 실행 줄·터미널에서 그대로 읽힌다(같은 표에서 세 길)", not bad_cmd and sum(1 for _, x in allv if x["command"]) > 30,
          f"{bad_cmd[:4]}")
    shape = all(set(x) >= {"id", "label", "group", "tip", "do", "changes", "form"} and x["group"] in ("보기", "할 일")
                and (("form" in x["do"]) == x["form"]) for _, x in allv)
    check("W15 할 일의 꼴 — 이름표·갈래(보기·할 일)·도움말·누르면 할 명령(do: form 이나 run)·파일을 고치나", shape, "")
    rev0 = eqfile.read(os.path.join(root, F))._source["revision"]
    ran, failed = 0, []
    for names, x in allv:
        if "grid" in x["do"]:                              # 값 격자(D77) — 화면이 요청 values 로 연다
            r = w.call("values", path=F, names=x["do"]["grid"], start=-4)
        elif x["form"]:
            r = w.call("form", action=x["action"], path=F, values=x["do"]["values"])
        else:
            r = w.call("run", action=x["action"], path=F, values=x["do"]["values"])
            ran += 1
        if not (r and r["ok"]):
            failed.append((names, x["id"], (r or {}).get("error", "")[:80]))
    rev1 = eqfile.read(os.path.join(root, F))._source["revision"]
    check("W16 모든 할 일이 돈다 — 바로 하는 것은 run 으로(파일을 고치지 않는 보기), 폼은 처음 값으로 form 이 열린다",
          not failed and ran > 15 and rev0 == rev1, f"{failed[:5]} {rev0}->{rev1}")

    # 객체 화면
    def screen(*names):
        return w.ok("screen", name="object", context={"path": F, "names": list(names)})

    sy = screen("Y")
    types = [b["type"] for b in sy["blocks"]]
    view = sy["blocks"][-1]
    check("W17 객체 화면 — 머리(md) · 보기 단추 · 할 일 단추 · 첫 보기(id view — 시리즈 개요)",
          types == ["md", "buttons", "buttons", "md"] and view.get("id") == "view" and view["md"].startswith("# Y")
          and sy["blocks"][1]["title"] == "보기" and sy["blocks"][2]["title"] == "할 일" and sy["names"] == ["Y"] and sy["kinds"] == ["series"],
          f"{types} {view.get('md', '')[:40]}")
    b = sy["blocks"][1]["items"]
    check("W18 보기 단추 — 첫 보기는 primary · 바로 하는 보기는 into view(결과를 아래 자리에) · 폼이 필요한 것은 into 없이",
          b[0].get("primary") and all(x.get("into") == "view" for x in b if "run" in x["do"]) and all("into" not in x for x in b if "form" in x["do"]), "")
    se = screen("eq_cp")
    sm = screen("Y", "CP", "I")
    sn = screen()
    sx = screen("Y", "eq_cp")
    check("W19 식 · 여럿 · 파일 전체 · 섞임 — 첫 보기는 결과표 · 값과 흐름 · 개요 · 까닭",
          "계수 추정값" in se["blocks"][-1]["md"] and "흐름" in sm["blocks"][-1]["md"] and sn["blocks"][-1]["md"].startswith("# 나라.equion")
          and any("섞여" in x.get("md", "") for x in sx["blocks"]), "")
    old = Server(root)
    old.handle({"id": 1, "op": "hello", "args": {"protocol": 2, "ui": {"blocks": ["md", "form"]}}})
    so = old.handle({"id": 2, "op": "screen", "args": {"name": "object", "context": {"path": F, "names": ["Y"]}}})
    check("W20 단추를 모르는 화면 — 보기·할 일은 글(md)로(대체 낱말)", so["ok"] and all(x["type"] in ("md", "form") for x in so["result"]["blocks"]), "")
    r = w.call("screen", name="object", context={"path": "../밖.equion", "names": ["Y"]})
    r2 = w.call("screen", name="object", context={"names": ["Y"]})
    check("W21 객체 화면도 폴더 밖은 거절 · path 가 없으면 입력 오류", not r["ok"] and r["kind"] == "denied" and not r2["ok"] and r2["kind"] == "input", "")

    # 판 1 · 옛 화면
    o1 = Server(root)
    a = o1.handle({"id": 1, "op": "hello", "args": {"protocol": 1}})
    ol = o1.handle({"id": 2, "op": "outline", "args": {"path": F}})
    kinds = {x["kind"] for x in ol["result"]["objects"]}
    check("W22 옛 화면(판 1) — 개요에 그룹 객체가 이름표 'Group'으로(아이콘 없이) · 새 요청은 쓰지 않아도 된다",
          a["ok"] and ol["ok"] and "group" in kinds and any(x["label"] == "Group" for x in ol["result"]["objects"])
          and "icon" not in ol["result"]["objects"][0], f"{kinds}")
    doc = json.load(open(os.path.join(root, F), encoding="utf-8"))
    doc_a = json.load(open(os.path.join(root, "연.equion"), encoding="utf-8"))
    check("W23 형식 판 — 그룹이 든 파일은 2 · 없는 파일은 1(옛 equion 도 연다)", doc["format_version"] == 2 and doc_a["format_version"] == 1, "")
    w.close()
    _ = O


def _complete_section(tmp):
    print("[X] 명령 줄의 제안 · 설명 · 기록 (D76)")
    from equion.cli import ui as U
    root = os.path.join(tmp, "제안 폴더")
    os.makedirs(os.path.join(root, "자료"))
    with open(os.path.join(root, "자료", "연간.csv"), "w", encoding="utf-8") as f:
        f.write("date,Y\n2000,1\n")
    os.makedirs(os.path.join(root, ".숨김"))
    with open(os.path.join(root, ".숨김", "x.csv"), "w", encoding="utf-8") as f:
        f.write("date,Y\n2000,1\n")
    w = Worker(root)
    h = w.ok("hello", protocol=2, client="Lectern", client_version="0.137.0", ui={k: list(v) for k, v in U.VOCAB.items()})
    check("X1 hello — 요청 complete · history, 명령 줄 안내에 제안 · 기록", {"complete", "history"} <= set(h["ops"])
          and h["quick"].get("complete") is True and h["quick"].get("history") is True, f"{h.get('quick')}")
    w.ok("run", action="new", values={"source": "example", "example": "macro_q"})
    F = "나라.equion"
    for t in ("est eq_cp dlog(CP) c dlog(Y)", "est eq_i dlog(I) c dlog(Y)", "group g1 Y CP",
              'model nara --add eq_cp --add eq_i --identity "Y = CP + I + G + X - M + SD"', "scenario nara s1 --shock G=+5%@2015Q1:2019Q4"):
        w.ok("line", path=F, text=t)
    rev = eqfile.read(os.path.join(root, F))._source["revision"]

    def co(text, **kw):
        return w.ok("complete", path=F, text=text, **kw)

    def ins(r):
        return [x["insert"] for x in r["items"]]

    a, b = co("e"), co("gro", history=[])
    check("X2 첫 낱말 — 동작(이름표와 함께) · 흐린 글자는 앞서 친 줄의 나머지(없으면 첫 제안의 나머지)",
          ins(a) == ["est", "edit", "eqview", "ecm"] and a["items"][0]["detail"] == "식 추정" and a["ghost"] == "st"
          and b["ghost"] == "up g1 Y CP" and b.get("ghost_from") == "history" and b["accept"] == {"from": 0, "to": 3, "text": "group g1 Y CP"},
          f"{ins(a)} {a['ghost']!r} {b['ghost']!r}")
    c = co("est eq_c", history=["est eq_cp dlog(CP) c dlog(Y) dlog(CP(-1))"])
    check("X3 화면이 기억한 줄이 파일의 한 일보다 먼저", c["ghost"] == "p dlog(CP) c dlog(Y) dlog(CP(-1))", f"{c['ghost']!r}")
    d = co("ls CP c dlog(C")
    check("X4 식 안 — 치는 이름만 바꾼다(시리즈 · 함수) · 받으면 그 낱말 자리만",
          ins(d) == ["CP", "CPI"] and d["accept"] == {"from": 13, "to": 14, "text": "CP"} and d["ghost"] == "P"
          and "dlog(" in ins(co("YD = dl")) and "@pc(" in ins(co("YD = @p")), f"{ins(d)} {d['accept']}")
    e = {t: ins(co(t)) for t in ("wald ", "solve ", "solve nara --scenario ", "an stability ", "show eq", "verbs n", "series g")}
    check("X5 자리마다 맞는 것만 — wald 는 식 · solve 는 모형 · --scenario 는 그 모형의 시나리오 · 안정성은 모형 · show 는 모두 · 시나리오는 모형:이름 · 그룹",
          e["wald "] == ["eq_cp", "eq_i"] and e["solve "] == ["nara"] and e["solve nara --scenario "] == ["s1"] and e["an stability "] == ["nara"]
          and e["show eq"] == ["eq_cp", "eq_i"] and "nara:s1" in e["verbs n"] and e["series g"] == ["g1"], f"{e}")
    f1, f2, f3 = co("est x CP c Y --me"), co("an unitroot Y --trend "), co("an gr")
    check("X6 선택지 이름 · 고를 값 · 분석 이름 — 지금 칠 것의 설명(now)",
          ins(f1) == ["--method"] and f1["hint"]["now"]["name"] == "--method" and ins(f2) == ["n", "c", "ct"]
          and "결정항" in f2["hint"]["now"]["help"] and f2["hint"]["usage"].startswith("an unitroot 대상…") and ins(f3) == ["granger"],
          f"{ins(f1)} {ins(f2)} {f2['hint']}")
    g = co("smpl 2015")
    check("X7 기간 — 해를 치면 그 해의 분기 · 자료와 표본의 처음 · 끝, smpl 은 all 도", ins(g) == ["2015Q1", "2015Q2", "2015Q3", "2015Q4"]
          and g["ghost"] == "Q1" and ins(co("smpl "))[:3] == ["all", "1980Q1", "2024Q4"], f"{ins(g)}")
    hh = co("est eq1 ")["hint"]
    cur = [x["text"] for x in hh["parts"] if x.get("current")]
    hl = co("ls ")["hint"]
    check("X8 지금 칠 것의 설명 — 꼴의 칸(지금 칠 칸 표시) · 이름표 · 도움말 · 예 · 고치는가 · ls 의 꼴에는 --method 없음",
          hh["usage"].startswith("est 이름 식 [--method") and cur == ["식"] and hh["label"] == "식 추정" and hh["changes"] is True and hh["example"]
          and "--method" not in hl["usage"] and hl["label"].startswith("식 추정"), f"{hh} {hl['usage']}")
    fi = ins(co("import "))
    check("X9 경로 칸 — 폴더 안의 자료 파일(상대 경로) · 숨김 폴더는 빼고", "자료/연간.csv" in fi and F in fi and not any("숨김" in x for x in fi), f"{fi}")
    em = co("", history=["show Y", "an corr Y CP"])
    check("X10 빈 줄 — 기록(이 화면에서 친 줄 먼저, 그다음 파일의 한 일)", em["state"] == "history" and ins(em)[:2] == ["show Y", "an corr Y CP"]
          and em["items"][0]["detail"] == "이 화면에서" and em["items"][2]["detail"] == "한 일"
          and ins(em)[2].startswith("scenario nara s1"), f"{ins(em)}")
    t1 = w.ok("line", path=F, text="? est")
    t2 = w.ok("line", path=F, text="granger ?")
    t3 = w.ok("line", path=F, text="? 없는것")
    t4 = w.call("line", path=F, text="? 없는것", dry=True)
    t5 = w.ok("line", path=F, text="help ls")
    check("X11 동작 하나의 설명서 — ? est · granger ? · help ls (문서 모양 · 자리와 선택지 표) · 모르는 이름은 까닭과 꼴(미리보기는 입력 오류)",
          t1["help"] and t1["md"].startswith("# est — 식 추정") and "표 2. 선택지" in t1["md"] and md_shape(t1["md"]) is None
          and t2["md"].startswith("# an granger") and "--lags" in t2["md"] and "동작도 분석도 아닙니다" in t3["md"]
          and not t4["ok"] and t4["kind"] == "input" and t5["md"].startswith("# ls —"), f"{md_shape(t1['md'])} {t3['md'][:80]}")
    hi = w.ok("history", path=F, limit=3)
    check("X12 history — 이 파일의 한 일(새것 먼저 · 명령 · 누가 · 언제 · 결과) · limit", len(hi["items"]) == 3
          and hi["items"][0]["cmd"].startswith("scenario nara s1") and hi["items"][0]["who"] == "lectern" and hi["items"][0]["at"]
          and hi["items"][0]["summary"], f"{hi}")
    bad = [w.call("complete", path=F, text="x", history="nope"), w.call("complete", path=F, text=3), w.call("complete", path="../밖.equion", text="x"),
           w.call("history", path="없음.equion")]
    check("X13 거절 — 기록이 글 목록이 아님 · text 가 글이 아님(입력 오류) · 폴더 밖(denied) · 없는 파일",
          [r["kind"] for r in bad] == ["input", "input", "denied", "input"], f"{[(r.get('kind'), r.get('error')) for r in bad]}")
    t0 = time.time()
    for i in range(20):
        co("an granger Y C")
    took = (time.time() - t0) / 20
    check("X14 제안은 파일을 바꾸지 않고 빠르다(같은 파일은 다시 읽지 않는다 — 한 번에 0.2초 안)",
          eqfile.read(os.path.join(root, F))._source["revision"] == rev + 0 and took < 0.2, f"{took:.3f}초")
    w.ok("line", path=F, text="YD = Y - G")
    check("X15 파일이 바뀌면 새 이름도 제안한다(기억한 것을 버리고 다시 읽음)", "YD" in ins(co("show Y")), f"{ins(co('show Y'))}")
    w.close()


def _chart_section(tmp):
    print("[Z] 차트 고치기 — 폼과 미리보기 · 없는 이름의 까닭 (D77)")
    from equion.cli import ui as U
    root = os.path.join(tmp, "차트 폴더")
    os.makedirs(root)
    full = {k: list(v) for k, v in U.VOCAB.items()}
    w = Worker(root)
    w.ok("hello", protocol=2, client="Lectern Studio", client_version="0.140.0", ui=full)
    w.ok("run", action="new", values={"source": "example", "example": "macro_q"})
    F = "나라.equion"
    path = os.path.join(root, F)

    def form(values=None, changed=None, **kw):
        return w.ok("form", path=F, action="graph", values=values, changed=changed, **kw)

    def save(values, **kw):
        return w.call("run", path=F, action="graph", values=values, **kw)

    def field(f, name):
        return next((x for x in f["fields"] if x["name"] == name), None)

    item = next(x for x in w.ok("verbs", path=F, names=["Y", "CP", "R"])["items"] if x["id"] == "many.graph")
    f = form(item["do"]["values"])
    rows = [x for x in f["fields"] if x["name"].startswith("s:")]
    check("Z1 새 그래프 — 시리즈마다 한 줄에 세 칸 · 빈 칸은 자동이고 그 값이 보인다 · 미리보기는 맨 위의 차트",
          f["ready"] and [x["section"] for x in rows] == ["Y"] * 3 + ["CP"] * 3 + ["R"] * 3 and all(x["row"] and x["live"] and x["label"] for x in rows)
          and field(f, "o:kind")["choices"][0] == {"value": "", "label": "자동 — 선"} and field(f, "o:start")["placeholder"] == "자동 — 표본의 처음 1980Q1"
          and f["preview"]["kind"] == "chart" and f["preview"]["before"] == f["fields"][0]["name"] and "```vega-lite" in f["preview"]["md"], f"{f['preview']}"[:300])
    v = {**f["values"], "a:name": "g_y", "o:transform": "yoy", "s:R:axis": "right", "s:R:transform": "level", "o:line": "2008Q4=위기\n0"}
    before = eqfile.current_revision(path)
    f = form(v, "s:R:axis")
    again = form(v, "s:R:axis")
    check("Z2 다시 물으면 그 값의 차트 — 같은 값이면 글자까지 같고, 오른쪽 축의 칸이 생기고, 파일은 그대로", f["preview"]["md"] == again["preview"]["md"]
          and field(f, "o:y2range")["placeholder"].startswith("자동 — ") and field(f, "s:R:axis")["value"] == "right"
          and eqfile.current_revision(path) == before and f["submit"] == "저장 — 그래프 g_y", f["submit"])
    r = save(f["values"], revision=before)["result"]
    check("Z3 저장 — 명령 한 줄 · 정한 것만 data.look 에 · 미리보기와 저장한 뒤의 차트가 같다", r["changed"] and r["view"] == "show g_y"
          and r["command"] == "graph g_y Y CP R --transform yoy --set 'R=right level' --line '2008Q4=위기' --line 0"
          and set(r["data"]["look"]) == {"transform", "set", "lines"} and r["md"].split("## 그래프\n\n")[1].strip() == f["preview"]["md"].strip(), r["command"])
    o = form(context={"name": "g_y"})
    check("Z4 있는 그래프를 열면 정한 값이 칸에 · 나머지는 빈 칸(자동)", o["title"] == "차트 고치기" and field(o, "s:R:axis")["value"] == "right"
          and field(o, "o:line")["value"] == "2008Q4=위기\n0" and not field(o, "o:kind").get("value") and o["preview"]["md"] == f["preview"]["md"]
          and w.ok("form", path=F, action="graph", values={"a:name": "g_y"})["values"] == o["values"], f"{o['values']}")
    w.ok("line", path=F, text="graph g_y --title 터미널에서")
    late = save(o["values"], revision=eqfile.current_revision(path))
    n = form(o["values"], "o:title")
    act = n["preview"]["actions"][0]
    fresh = form(act["do"]["values"])
    check("Z5 폼을 연 뒤 그 그래프가 바뀌면 — 모르고 저장하면 conflict, 다시 물으면 무엇이 바꿨는지와 '지금 모양으로', 알고 나면 저장된다",
          not late["ok"] and late["kind"] == "conflict" and n["ready"] and "graph g_y --title" in n["preview"]["md"] and "```vega-lite" in n["preview"]["md"]
          and field(fresh, "o:title")["value"] == "터미널에서" and "actions" not in form(n["values"], "o:title")["preview"]
          and save(n["values"])["ok"], f"{late} {n['preview']['md'][:200]}")
    w.ok("line", path=F, text="memo note1 상관없는 일")
    w.ok("line", path=F, text="edit R=1@2024Q4")
    n2 = form(form(context={"name": "g_y"})["values"], "o:title")
    check("Z6 다른 일(메모·값 고치기)은 바뀐 것으로 보지 않는다", "actions" not in n2["preview"])
    w.ok("line", path=F, text="graph g_z I G")
    base = form(context={"name": "g_y"})["values"]
    a, b = form({**base, "a:name": "g_new"}, "a:name"), form({**base, "a:name": "g_z"}, "a:name")
    c, d = form({**base, "a:name": "cp"}, "a:name"), form({**base, "a:name": "note1"}, "a:name")
    check("Z7 이름을 바꾸면 — 새 그래프로 · 있는 다른 그래프를 바꿈 · 시리즈나 다른 객체의 이름은 그 칸의 오류(차트는 그대로 보인다)",
          "g_y 는 그대로" in field(a, "a:name")["help"] and a["submit"] == "저장 — 새 그래프 g_new" and "g_z" in field(b, "a:name")["help"]
          and "바꿉니다" in b["submit"] and not c["ready"] and "시리즈 CP" in c["errors"]["a:name"] and "Text" in d["errors"]["a:name"]
          and "```vega-lite" in c["preview"]["md"], f"{a['submit']} {b['submit']} {c['errors']} {d['errors']}")
    sly = save({**base, "a:name": "g_z"})
    check("Z8 다시 묻기 전에 다른 그래프의 이름으로 저장 — 모르고 덮지 않게 conflict · 새 이름은 된다", not sly["ok"] and sly["kind"] == "conflict"
          and save({**base, "a:name": "g_new"})["ok"] and eqfile.read(path)._objects["g_z"].series == ["I", "G"], f"{sly}")
    errs = {k: form({**base, k: x}, k) for k, x in (("o:yrange", "9:1"), ("o:line", "2008Q9"), ("o:start", "2030Q1"), ("a:series", "Y NOPE"), ("o:forecast", "내년"))}
    e2 = form({**base, "s:R:axis": "", "o:y2title": "남은 것", "o:yscale": "log"}, "o:yscale")
    check("Z9 틀린 칸은 그 칸에 까닭 — 미리보기는 까닭 글만(bad), 저장할 수 없다", all(k in f["errors"] and not f["ready"] and f["preview"]["bad"]
          and "```" not in f["preview"]["md"] and field(f, k)["error"] for k, f in errs.items()) and "o:yscale" in e2["errors"],
          str({k: f["errors"] for k, f in errs.items()}))
    gone = form({**base, "a:series": "Y CP"}, "a:series")
    r = save({**base, "a:series": "Y CP"})
    check("Z10 시리즈를 빼면 그 시리즈에 정한 것도 빠진다(남은 칸의 값이 와도)", not any(k.startswith("s:R") for k in gone["values"])
          and r["ok"] and "R" not in r["result"]["command"], f"{r}")
    plain = [form({"a:name": "g_plain", "a:series": "Y CP R", **x})["preview"]["md"] for x in ({}, {"o:title": "제목"}, {"o:transform": "yoy"})]
    specs = [json.loads(m.split("```vega-lite\n")[1].split("```")[0]) for m in plain]
    text = [json.dumps(s, ensure_ascii=False) for s in specs]
    pf = form({"a:name": "g_plain", "a:series": "Y CP R"})
    check("Z10b 정한 것이 하나도 없어도 자동의 말대로 그린다 — 범례는 아래 · 적은 차례, 값을 바꿔도 범례는 그대로",
          field(pf, "o:legend")["choices"][0]["label"] == "자동 — 아래" and all('"orient": "bottom"' in t and '"domain": ["Y", "CP", "R"]' in t for t in text), text[0][-500:])
    fresh = form({k: x for k, x in base.items() if k != "h:base"}, "o:title")
    check("Z10c h:base 를 빼고 다시 물으면 지금 지문을 채우고 알리지 않는다(저장한 뒤의 화면)", fresh["values"]["h:base"] == form(context={"name": "g_y"})["values"]["h:base"]
          and "actions" not in fresh["preview"])
    empty = form()
    check("Z11 메뉴에서 바로 열면 이름은 저절로 · 시리즈를 적기 전에는 붉은 글 없이 기다린다", empty["values"]["a:name"] == "gr1" and not empty["errors"]
          and not empty["ready"] and "시리즈" in empty["why"], f"{empty['why']}")
    for t in ("graph g_log Y --yscale log --kind point --legend none", "graph g_ix Y CP --transform index --base 2015Q1 --kind stacked --set CP=line"):
        w.ok("line", path=F, text=t)
    same = {n: (form(context={"name": n})["values"], eqfile.read(path)._objects[n].look) for n in ("g_log", "g_ix")}
    for n, (vals, _) in same.items():
        save(vals)
    now = eqfile.read(path)._objects
    check("Z12 열어서 그대로 저장하면 모양이 같다", all(now[n].look == lk for n, (_, lk) in same.items()) and now["g_log"].chart == "point" and now["g_ix"].chart == "stacked")
    old = Worker(root)
    old.ok("hello", protocol=2, client="Lectern", client_version="0.139.0", ui={**full, "features": [x for x in full["features"] if x not in ("preview-chart", "row-fields")]})
    of = old.ok("form", path=F, action="graph", values={"a:name": "g_y", "a:series": "Y CP R"})
    check("Z13 차트를 그리지 못하는 화면에는 한 문장 · 한 줄 칸 표시도 없다", "```" not in of["preview"]["md"] and of["preview"]["md"].startswith("선 차트 — Y · CP · R")
          and not any("row" in x for x in of["fields"]), of["preview"]["md"])
    old.close()
    u = w.ok("values", path=F, names=["더미", "D1", "dlog(ZZ)", "c", "g_z"], count=1)
    by = {x["name"]: x for x in u["unknown"]}
    check("Z14 없는 이름만 물어도 정상 답 — 새 시리즈로 만들 수 있나와 까닭", u["columns"] == [] and u["total"] == 180 and u["missing"] == list(by) and by["D1"] == {"name": "D1", "new": True}
          and all(not by[k]["new"] and by[k]["why"] for k in ("더미", "dlog(ZZ)", "c", "g_z")) and "영문자" in by["더미"]["why"], f"{u['unknown']}")
    w.ok("run", action="new", values={"source": "empty", "freq": "Q", "start": "2000Q1", "end": "2004Q4", "name": "빈"})
    fv = [x for x in w.ok("verbs", path="빈.equion", names=[])["items"] if x["id"] == "file.edit"]
    sc = json.dumps(w.ok("screen", name="object", context={"path": "빈.equion"}), ensure_ascii=False)
    r = w.ok("run", path="빈.equion", action="edit", args={"cells": [{"name": "D1", "period": "2000Q1", "value": 1}]}, opts={"new": True})
    check("Z15 빈 파일의 할 일에도 '값 고치기'(시리즈 모두의 격자) — 첫 시리즈를 거기서", fv and fv[0]["do"] == {"grid": []} and '{"grid": []}' in sc and r["data"]["created"] == ["D1"], f"{fv}")
    w.close()


def _undo_section(tmp):
    print("[N] 되돌리기 — 요청 undo · redo (D77 d)")
    from unittest import mock
    root = os.path.join(tmp, "되돌리기")
    os.makedirs(root)
    F = "나라.equion"
    path = os.path.join(root, F)
    with mock.patch.dict(os.environ, {"EQUION_UNDO": "1", "EQUION_UNDO_DIR": os.path.join(tmp, "되돌리기 자리")}):
        w = Worker(root)
        h = w.ok("hello", protocol=2, client="Lectern Studio", ui={})
        w.ok("run", action="new", values={"source": "example", "example": "macro_q"})
        o0 = w.ok("objects", path=F)
        none = w.call("undo", path=F)
        w.ok("line", path=F, text="est eq_c dlog(CP) c dlog(Y)")
        subprocess.run([sys.executable, "-X", "utf8", "-m", "equion", F, "memo", "n1", "터미널의 글"], cwd=root, capture_output=True,
                       env={**os.environ, "EQUION_WHO": "claude", "PYTHONPATH": ROOT})
        o1, h1 = w.ok("objects", path=F), w.ok("history", path=F)["items"]
        check("N1 objects 에 되돌릴 일(명령 · 누가 · 언제 · 결과) — history 의 줄과 같은 글자 · 새 파일에는 없다", "undo" in h["ops"] and "redo" in h["ops"]
              and [o0[k] for k in ("undo", "redo", "undo_why")] == [None] * 3 and none["kind"] == "input" and o1["undo"] == h1[0]
              and o1["undo"]["who"] == "claude" and o1["undo"]["cmd"].startswith("memo n1") and not any("undone" in x for x in h1), f"{o1['undo']} {h1[:1]}")
        r = w.ok("undo", path=F, revision=o1["revision"])
        o2, h2 = w.ok("objects", path=F), w.ok("history", path=F)["items"]
        check("N2 undo 의 답은 run 과 같은 꼴에 undone — 다시 읽으면 redo 와 undone 줄이 있다", r["changed"] and r["revision"] == o1["revision"] + 1 == o2["revision"]
              and r["command"] == "undo" and r["undone"] == o1["undo"] == o2["redo"] and r["outline"]["revision"] == r["revision"] and "stale" in r["data"]
              and h2[0] == {**h1[0], "undone": True} and h2[1:] == h1[1:] and o2["undo"]["cmd"].startswith("est eq_c"), f"{r['command']} {h2[:2]}")
        late = w.call("undo", path=F, revision=o1["revision"])
        ro = w.call("line", path=F, text="undo", readonly=True)
        r = w.ok("redo", path=F, revision=o2["revision"])
        check("N3 본 판이 다르면 conflict · readonly 줄의 undo 는 denied · redo 로 돌아온다", late["kind"] == "conflict" and ro["kind"] == "denied"
              and r["redone"] == o1["undo"] and w.ok("history", path=F)["items"] == h1)
        raw = open(path, encoding="utf-8").read()
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(raw.replace("터미널의 글", "손으로 고친 글"))
        o3 = w.ok("objects", path=F)
        bad = w.call("undo", path=F)
        check("N4 밖에서 고치면 undo 는 null 이고 까닭 — 요청하면 conflict, 파일은 그대로", o3["undo"] is None and "밖에서" in o3["undo_why"] and bad["kind"] == "conflict"
              and "손으로 고친 글" in open(path, encoding="utf-8").read(), f"{o3['undo_why']} {bad}")
        r = w.ok("line", path=F, text="genr YD = Y - G")
        u = w.ok("line", path=F, text="undo")
        check("N5 명령 줄에 친 undo — 만든 시리즈가 사라진다", r["changed"] and u["changed"] and u["data"]["undone"]["who"] == "lectern"
              and "YD" not in eqfile.read(path).data.columns and w.ok("line", path=F, text="undo", dry=True)["changes"], f"{u['command']}")
        w.close()


def _progress_section(tmp):
    print("[P] 진행과 멈춤 — 규약 판 3 (D77 c)")
    from equion import progress
    from equion.cli import ui as U
    root = os.path.join(tmp, "진행")
    os.makedirs(root)
    full = {k: list(v) for k, v in U.VOCAB.items()}
    w = Worker(root)
    h = w.ok("hello", protocol=3, client="Lectern Studio", client_version="0.140.0", ui=full)
    check("P1 hello 판 3 — 화면 자료는 판 2 와 같고 ops 에 cancel", h["compatible"] and h["protocol"] == 3 and "ui" in h and "cancel" in h["ops"], f"{h}"[:200])
    w.ok("run", action="new", values={"source": "example", "example": "macro_q"})
    F = "나라.equion"
    path = os.path.join(root, F)
    for t in ("est eq_c dlog(CP) c dlog(Y)", "est eq_i dlog(I) c dlog(Y)", 'model m1 --add eq_c --add eq_i --identity "Y = CP + I + G + X - M + SD"'):
        w.ok("line", path=F, text=t)
    LONG = {"path": F, "text": "an stochastic m1 --var Y --reps 100000"}

    def put(op, **args):
        w.seq += 1
        w.p.stdin.write((json.dumps({"id": w.seq, "op": op, "args": args}, ensure_ascii=False) + "\n").encode("utf-8"))
        w.p.stdin.flush()
        return w.seq

    def until(*ids):
        """그 id 들의 답이 모두 올 때까지 — (답들, 진행 줄들)"""
        got, steps = {}, []
        while set(ids) - set(got):
            r = w.read()
            if "progress" in r:
                steps.append(r)
            else:
                got[r["id"]] = r
        return got, steps

    n = put("line", path=F, text="an stochastic m1 --var Y --reps 400")
    got, steps = until(n)
    ps = [s["progress"] for s in steps]
    check("P2 오래 걸리는 요청은 답에 앞서 진행 줄 — 같은 id · 바깥 되풀이만 · 끝낸 수가 늘고 전체를 안다", got[n]["ok"] and ps and all(s["id"] == n for s in steps)
          and all(set(p) == {"text", "done", "total"} and p["text"].startswith("확률적 모의 — ") and p["total"] == 400 for p in ps)
          and [p["done"] for p in ps] == sorted({p["done"] for p in ps}), f"{ps[:3]} {got[n].get('error')}")
    before = eqfile.current_revision(path)
    a = put("line", **LONG)
    while "progress" not in w.read():
        pass
    b, c = put("line", path=F, text="memo n1 기다리는 일"), put("verbs", path=F, names=["Y"])
    began = time.perf_counter()
    x, y = put("cancel", id=b), put("cancel", id=a)
    got, _ = until(a, b, c, x, y)
    check("P3 멈춤 — 하던 일과 기다리는 일은 kind cancelled 로 답하고, 그 뒤의 일은 보통으로 한다 · 파일은 그대로",
          got[x]["result"] == {"id": b, "state": "stopping"} and got[y]["result"] == {"id": a, "state": "stopping"}
          and [got[k]["ok"] for k in (a, b, c)] == [False, False, True] and got[a]["kind"] == got[b]["kind"] == "cancelled"
          and "그대로" in got[a]["error"] and eqfile.current_revision(path) == before and time.perf_counter() - began < 10, f"{got}"[:400])
    z = [w.call("cancel", id=k) for k in (a, 99999, None)]
    odd = w.call("cancel")
    check("P4 끝난 일 · 없는 일의 멈춤은 none · id 가 없으면 input", all(r["ok"] and r["result"]["state"] == "none" for r in z) and odd["kind"] == "input", f"{z} {odd}")
    ok = w.call("line", path=F, text="solve m1 --start 2005Q1 --end 2019Q4")
    check("P5 멈춘 뒤에도 같은 프로세스에서 고칠 수 있다(자물쇠가 풀렸다)", ok["ok"] and ok["result"]["changed"], f"{ok}"[:200])
    w.close()

    w = Worker(root)
    w.ok("hello", protocol=2, client="Lectern Studio", client_version="0.139.0", ui=full)
    n = put("line", path=F, text="an stochastic m1 --var Y --reps 400")
    got, steps = until(n)
    a = put("line", **LONG)
    time.sleep(1.0)
    x = put("cancel", id=a)
    g2, s2 = until(a, x)
    check("P6 판 2 화면에는 진행 줄이 가지 않는다(멈춤은 된다)", got[n]["ok"] and not steps and not s2 and g2[a]["kind"] == "cancelled")
    a, b = put("verbs", path=F, names=["Y"]), put("verbs", path=F, names=["CP"])
    w.p.stdin.close()
    got, _ = until(a, b)
    check("P7 표준 입력을 닫아도 받아 둔 일은 답하고 끝난다", got[a]["ok"] and got[b]["ok"] and w.p.wait(20) == 0)

    sv = Server(root)
    seen = [0]

    def late():
        seen[0] += 1
        return seen[0] > 20
    before = eqfile.current_revision(path)
    r = sv.handle({"id": 1, "op": "run", "args": {"path": F, "action": "solve", "args": {"model": "m1"}, "opts": {"start": "2000Q1", "end": "2019Q4"}}}, stopped=late)
    left = [f for f in os.listdir(root) if f not in (F, f".{F}.lock")]      # 임시 파일이 남지 않았나(자물쇠 파일은 늘 있다)
    again = sv.handle({"id": 2, "op": "run", "args": {"path": F, "action": "memo", "args": {"name": "n2", "text": "뒤"}}})
    check("P8 푸는 도중에 멈추면 아무것도 쓰지 않고 자물쇠를 놓는다", r.get("kind") == "cancelled" and seen[0] == 21 and not left and again["ok"]
          and again["result"]["revision"] == before + 1, f"{r} {left} {again.get('error')}")
    seen[0] = 0
    before = eqfile.current_revision(path)
    with open(path, "rb") as f:
        raw = f.read()
    r = sv.handle({"id": 3, "op": "line", "args": {"path": F, "text": "an stochastic m1 --var Y --reps 200 --keep 모의"}}, stopped=late)
    left = [f for f in os.listdir(root) if f not in (F, f".{F}.lock")]
    with open(path, "rb") as f:
        same = f.read() == raw
    o = sv.handle({"id": 4, "op": "objects", "args": {"path": F}})
    check("P8b --keep 으로 메모를 남기려던 분석을 멈추면 메모도 한 일도 되돌릴 일도 생기지 않는다", r.get("kind") == "cancelled" and same and not left
          and o["ok"] and o["result"]["revision"] == before and "모의" not in json.dumps(o["result"], ensure_ascii=False), f"{r} {left}")
    import equion as eqn
    m = eqfile.read(path)._objects["m1"]
    told = []
    with progress.listen(told.append):
        progress._NOW.get().next = 0
        s1 = m.solve("2000Q1", "2019Q4").values
    s0 = eqfile.read(path)._objects["m1"].solve("2000Q1", "2019Q4").values
    check("P9 듣는 쪽이 있든 없든 계산은 비트까지 같다 · 기간을 알린다", s1.equals(s0) and told and told[0] == {"text": "모형 풀이 — 2000Q1", "done": 0, "total": 80}, f"{told[:2]}")


def _why_section(tmp):
    print("[Q] 풀리지 않은 까닭 — 화면에도 (D78)")
    from equion.cli import ui as U
    root = os.path.join(tmp, "까닭 폴더")
    os.makedirs(root)
    w = Worker(root)
    w.ok("hello", protocol=3, client="Lectern Studio", client_version="0.140.0", ui={k: list(v) for k, v in U.VOCAB.items()})
    w.ok("run", action="new", values={"source": "example", "example": "macro_q"})
    F = "나라.equion"
    for t in ("smpl 1990Q1 2019Q4", "est eq_c dlog(CP) c dlog(Y) dlog(CP(-1))", "est eq_i dlog(I) c dlog(Y) d(RL(-1))",
              'model macro --add eq_c --add eq_i --identity "Y = CP + I + G + X - M + SD"'):
        w.ok("line", path=F, text=t)
    r = w.ok("run", path=F, action="forecast", args={"model": "macro", "start": "2025Q1", "end": "2025Q4"}, opts={"exog_fill": "last"})
    again = w.ok("line", path=F, text=r["view"])
    check("Q1 풀리지 않은 전망도 답은 성공(ok) — 까닭의 절이 글에, 다시 볼 보기(solution)의 글과 글자까지 같다", "## 풀리지 않은 까닭" in r["md"]
          and "I의 식(eq_i)부터" in r["md"] and md_shape(r["md"]) is None and again["md"] == r["md"] and r["data"]["why"] == again["data"]["why"], r["md"][:700])
    said = w.call("line", path=F, text="show Y --out x.md")
    check("Q2 명령 줄은 --out 을 받지 않는다 — 폴더에 아무것도 쓰지 않는다", not said["ok"] and "문서로 보내기" in str(said)
          and sorted(x for x in os.listdir(root) if not x.startswith(".")) == [F], f"{said} {os.listdir(root)}"[:400])
    f = w.ok("form", path=F, action="forecast")
    check("Q3 폼에는 파일로 받기 칸이 없다", '"out"' not in json.dumps(f, ensure_ascii=False) and "--out" not in json.dumps(f, ensure_ascii=False))
    w.close()


def _values_section(tmp):
    print("[Y] 값 격자 · 지문 · 보기만 하는 줄 · 풀이 결과 다시 보기 (D77)")
    from equion.cli import objects as O
    from equion.cli import ui as U
    from equion.workfile import cells as C
    root = os.path.join(tmp, "격자 폴더")
    os.makedirs(root)
    full = {k: list(v) for k, v in U.VOCAB.items()}
    w = Worker(root)
    h = w.ok("hello", protocol=2, client="Lectern Studio", client_version="0.140.0", ui=full)
    check("Y1 hello — 요청 values 와 명령 낱말 grid", "values" in h["ops"] and "grid" in h["ui"]["commands"], f"{h['ops']}")
    w.ok("run", action="new", values={"source": "example", "example": "macro_q"})
    F = "나라.equion"
    path = os.path.join(root, F)

    def line(text, **kw):
        return w.call("line", path=F, text=text, **kw)

    def rev():
        return eqfile.current_revision(path)

    views = {}
    for t in ("smpl 1985Q1 2019Q4", "YD = Y - G", "ls eq_cp dlog(CP) c dlog(Y) dlog(CP(-1))", "ls eq_m dlog(M) c dlog(Y)",
              'model nara --add eq_cp --add eq_m --identity "Y = CP + I + G + X - M + SD"', "solve nara --start 2010Q1 --end 2019Q4",
              "scenario nara s1 --shock G=+5%@2015Q1:2019Q4", "solve nara --scenario s1 --start 2010Q1 --end 2019Q4",
              "group g1 Y CP dlog(Y)", "graph gr1 Y CP", "graph gr2 X M --kind area --set M=right --line 2016=여기", "memo note1 Y 는 생산이다", "an var dlog(Y) dlog(CP) --keep v1"):
        r = line(t)
        if not r["ok"]:
            check(f"Y 준비: {t}", False, r["error"])
        else:
            views[t] = r["result"]

    # 읽기
    v = w.ok("values", path=F, names=["CP", "R"], start=-4, count=4)
    wf = eqfile.read(path)
    check("Y2 값 읽기 — 음수 start 는 끝에서, 반올림하지 않은 수 그대로 · 기간 이름 · 표본의 줄 번호",
          v["columns"][0]["values"] == [float(x) for x in wf.data["CP"].to_numpy()[-4:]] and v["periods"] == ["2024Q1", "2024Q2", "2024Q3", "2024Q4"]
          and v["start"] == v["total"] - 4 and v["sample"] == [20, 159] and v["revision"] == rev() and v["freq"] == "Q", f"{v}"[:300])
    v = w.ok("values", path=F, names=["g1", "YD", "CP_0", "없는것", "cp"], start=0, count=2)
    col = {c["name"]: c for c in v["columns"]}
    check("Y3 열 — 그룹은 구성원으로 · 같은 것은 한 번 · 식과 풀이 결과는 고칠 수 없고 까닭 한 줄 · 식으로 만든 시리즈는 고칠 수 있고 그 식을 알림 · 없는 이름은 missing",
          list(col) == ["Y", "CP", "dlog(Y)", "YD", "CP_0"] and [c["editable"] for c in v["columns"]] == [True, True, False, True, False]
          and "식" in col["dlog(Y)"]["why"] and "풀이 결과" in col["CP_0"]["why"] and col["YD"]["made"] == "YD = Y - G" and col["YD"]["note"]
          and "why" not in col["YD"] and col["CP_0"]["values"] == [None, None] and v["missing"] == ["없는것"], f"{v}"[:400])
    allv = w.ok("values", path=F)
    check("Y4 이름을 주지 않으면 파일의 시리즈 모두(풀이 결과는 빼고) · 끝까지 읽으면 다음 기간들(ahead)",
          not any(c["kind"] == "result" for c in allv["columns"]) and allv["count"] == allv["total"] and allv["ahead"][0] == "2025Q1" and len(allv["ahead"]) == 40)
    odd = [w.ok("values", path=F, names=["Y"], start=9999), w.ok("values", path=F, names=["Y"], start=-9999, count=1), w.ok("values", path=F, names=["Y"], count=0)]
    bad = [w.call("values", path=F, names="Y"), w.call("values", path=F, names=[], count="많이"), w.call("values", path=F, names=["Y"], start="가"),
           w.call("values", path="../x.equion"), w.call("values", path=F, names=["Y"], count=-1)]
    check("Y5 구간 밖은 빈 표 · 틀린 것은 input, 폴더 밖은 denied",
          [o["count"] for o in odd] == [0, 1, 0] and odd[1]["start"] == 0 and [b["kind"] for b in bad] == ["input", "input", "input", "denied", "input"], f"{bad}"[:300])

    # 고치기
    r0, n0 = rev(), len(eqfile.read(path)._log)
    cells = [{"name": "CP", "period": "2019Q3", "value": 750.25}, {"name": "cp", "period": "2019Q4", "value": "1,234.5"},
             {"name": "G", "period": "2019Q4", "value": None}, {"name": "R", "period": "2018Q1", "value": ""}]
    e = w.ok("run", action="edit", path=F, args={"cells": cells}, revision=r0)
    wf = eqfile.read(path)
    lab = {wf._label(t): i for i, t in enumerate(wf.index)}
    check("Y6 칸 여럿을 한 번에 — 고친 차례 하나 · 한 일 한 줄(다시 칠 수 있는 꼴) · 천 단위 쉼표 · null 과 빈 글은 결측",
          e["changed"] and rev() == r0 + 1 and len(wf._log) == n0 + 1 and wf._log[-1]["cmd"] == e["command"] == "edit 'CP=750.25 1234.5@2019Q3' G=NA@2019Q4 R=NA@2018Q1"
          and wf.data["CP"].iloc[lab["2019Q3"]] == 750.25 and wf.data["CP"].iloc[lab["2019Q4"]] == 1234.5 and wf.data["G"].isna().iloc[lab["2019Q4"]]
          and wf._log[-1]["who"] == "lectern", f"{e['command']} {wf._log[-1]}")
    check("Y7 고친 칸의 앞 값과 새 값 · 이제 낡은 결과 · 새 개요", len(e["data"]["changes"]) == 4 and e["data"]["changes"][0]["new"] == 750.25
          and {x["object"] for x in e["data"]["stale"]} == {"eq_cp", "nara", "v1"} and e["outline"]["stale"], f"{e['data']['stale']}")
    same = w.ok("run", action="edit", path=F, args={"cells": cells}, revision=rev())
    check("Y8 이미 그 값이면 파일을 고치지 않는다", not same["changed"] and rev() == r0 + 1 and same["revision"] == r0 + 1)
    c1 = w.call("run", action="edit", path=F, args={"cells": [{"name": "CP", "period": "2019Q3", "value": 1}]}, revision=r0)
    check("Y9 본 판이 낡으면 conflict — 아무것도 바꾸지 않는다", c1["kind"] == "conflict" and rev() == r0 + 1, f"{c1}")
    tries = [({"name": "CP_0", "period": "2019Q3", "value": 1}, "풀이 결과"), ({"name": "CP", "period": "2019", "value": 1}, "분기까지"),
             ({"name": "CP", "period": "2019M3", "value": 1}, "시점"), ({"name": "CP", "period": "1950Q1", "value": 1}, "앞입니다"),
             ({"name": "CP", "period": "2025Q1", "value": 1}, "--extend"), ({"name": "NEW1", "period": "2019Q1", "value": 1}, "--new"),
             ({"name": "g1", "period": "2019Q1", "value": 1}, "객체"), ({"name": "CP", "period": "2019Q1", "value": "3.1%"}, "수가 아닙니다"),
             ({"name": "CP", "period": "2019Q1", "value": "1e999"}, "너무 큰"), ({"name": "CP", "period": "2019Q1", "value": 10 ** 400}, "너무 큰"),
             ({"name": "CP", "period": "2019Q1", "value": True}, "수가 아닙니다"), ({"name": "CP", "period": "2019Q1"}, "{name, period, value}"),
             ({"name": "CP", "period": "2019Q1", "value": [1]}, "수가 아닙니다"), (3, "꼴이 아닙니다"), ("CP=1 2 3@2019Q1:2019Q2", "값은 3개")]
    miss = []
    for cell, want in tries:
        r = w.call("run", action="edit", path=F, args={"cells": [{"name": "Y", "period": "2019Q1", "value": 5}, cell]})
        if r["ok"] or r["kind"] != "input" or want not in r["error"] or r.get("cells", [{}])[0].get("index") != 1:
            miss.append((cell, r.get("kind"), r.get("error"), r.get("cells")))
    check("Y10 하나라도 틀리면 아무것도 고치지 않고, 틀린 칸의 자리(cells[].index)와 까닭", not miss and rev() == r0 + 1, f"{miss}"[:600])
    r = w.call("run", action="edit", path=F, args={"cells": [{"name": "Y", "period": "2019Q1", "value": 5}, {"name": "y", "period": "2019Q1", "value": 6}]})
    r2 = w.call("run", action="edit", path=F, args={"cells": [{"name": "Y", "period": "2019Q1", "value": 5}] * 1001})
    check("Y11 같은 칸이 두 번 · 1,000칸 넘게 — 거절", r["kind"] == "input" and "두 번" in r["error"] and r2["kind"] == "input" and "1000칸" in r2["error"], f"{r} {r2}"[:300])

    # 지문 — 되돌리면 되돌아온다
    def prints():
        o = w.ok("objects", path=F)
        return {i["name"]: i["digest"] for x in o["sections"] for i in x["items"]}

    d0 = prints()
    vd0 = {c["name"]: c["values_digest"] for c in w.ok("values", path=F)["columns"]}
    line("memo note1 다른 글")
    d1 = prints()
    check("Y12 지문 — 메모를 고치면 메모만 달라진다(고친 차례는 올라도)", {k for k in d0 if d0[k] != d1[k]} == {"note1"}, f"{[k for k in d0 if d0[k] != d1[k]]}")
    was = eqfile.read(path).data["X"].iloc[lab["2018Q2"]]
    w.ok("run", action="edit", path=F, args={"cells": [{"name": "X", "period": "2018Q2", "value": 1.0}]})
    d2 = prints()
    ch = {k for k in d1 if d1[k] != d2[k]}
    w.ok("run", action="edit", path=F, args={"cells": [{"name": "X", "period": "2018Q2", "value": float(was)}]})
    d3 = prints()
    check("Y13 값 하나를 고치면 그 시리즈와 그것을 쓰는 객체만 달라지고, 되돌리면 지문도 처음과 같다(고친 차례는 커진다)",
          {"X", "gr2", "nara", "nara:s1"} == ch and d3 == d1 and vd0 == {c["name"]: c["values_digest"] for c in w.ok("values", path=F)["columns"]}, f"{ch}")
    line("smpl 1990Q1 2019Q4")
    vd = {c["name"]: c["values_digest"] for c in w.ok("values", path=F)["columns"]}
    d4 = prints()
    check("Y14 표본을 바꾸면 객체의 지문은 달라지고(보기의 구간이 바뀐다) 값의 지문은 그대로", vd == vd0 and d4["X"] != d3["X"])
    line("smpl 1985Q1 2019Q4")

    # 지문이 같으면 보기도 같다 — 고침 여럿에 대해 모든 객체의 모든 보기로 확인
    def shown():
        wf_ = eqfile.read(path)
        out = {}
        for n in prints():
            for x in O.verbs_for(wf_, F, [n], U.UI(full))["items"]:
                if x["group"] != "보기" or "run" not in x["do"]:
                    continue
                args, opts = U.request(x["action"], x["do"]["values"])
                try:
                    md = A.view_action(wf_, path, x["action"], args, opts).md
                except Exception as ex:  # noqa: BLE001
                    md = f"오류 {ex}"
                out.setdefault(n, {})[x["id"]] = md
        return out

    a_p, a_s, broken, moved = prints(), shown(), [], 0
    for t in ("edit I=300@2016Q1", "meta G --unit 조원", "ls eq_cp dlog(CP) c dlog(Y)", "scenario nara s1 --shock X=+1@2016Q1", "graph gr1 Y I",
              "solve nara --start 2012Q1 --end 2019Q4", "group g1 Y I", "edit YD=1@2024Q4", "model nara --drop eq_m", "memo note1 또", "delete v1"):
        r = line(t)
        b_p, b_s = prints(), shown()
        for n in a_p:
            if n in b_p and a_p[n] == b_p[n] and a_s.get(n) != b_s.get(n):
                broken.append((t, n, [k for k in a_s[n] if a_s[n][k] != b_s.get(n, {}).get(k)]))
        moved += sum(1 for n in a_p if n in b_p and a_p[n] != b_p[n])
        if not r["ok"]:
            broken.append((t, r["error"]))
        a_p, a_s = b_p, b_s
    check("Y15 지문이 같으면 그 객체의 모든 보기가 글자까지 같다 — 고침 열한 가지 뒤마다 확인", not broken and moved > 10, f"{broken}"[:600])

    # 기간 늘리기 · 새 시리즈
    e = w.ok("run", action="edit", path=F, args={"cells": [{"name": "CP", "period": "2025Q1", "value": 870}, {"name": "CP", "period": "2025Q2", "value": 875}]},
             opts={"extend": True})
    v = w.ok("values", path=F, names=["CP", "Y"], start=-2)
    check("Y16 끝 다음 기간에 적기(extend) — 기간이 늘고 다른 시리즈의 새 기간은 결측 · 표본은 그대로 · 명령에 --extend",
          e["data"]["extended"] == ["2025Q1", "2025Q2"] and v["periods"] == ["2025Q1", "2025Q2"] and v["columns"][0]["values"] == [870.0, 875.0]
          and v["columns"][1]["values"] == [None, None] and e["command"].endswith("--extend") and "표본은 그대로" in e["md"], f"{e['md'][:300]}")
    e = w.ok("run", action="edit", path=F, args={"cells": [{"name": "TAX", "period": "2019Q1", "value": 0.1}, {"name": "tax", "period": "2019Q2", "value": 0.1}]},
             opts={"new": True})
    check("Y17 없는 시리즈는 --new 로 — 나머지는 결측 · 같은 값이 이어지면 구간으로 줄여 남긴다",
          e["data"]["created"] == ["TAX"] and e["command"] == "edit TAX=0.1@2019Q1:2019Q2 --new" and int(eqfile.read(path).data["TAX"].notna().sum()) == 2, e["command"])

    # 보기만 하는 줄
    r0 = rev()
    rs = [line(t, readonly=True) for t in ("delete CP", "YD2 = Y", "an var dlog(Y) dlog(CP) --keep v2", "edit CP=1@2019Q1")]
    ok = [line(t, readonly=True) for t in ("show eq_cp", "an corr Y CP", "solution nara", "?")]
    check("Y18 readonly — 파일을 고치는 줄(선택지로 고치게 되는 것도)은 denied 로 하지 않고, 보는 줄은 그대로 한다",
          all(r["kind"] == "denied" and "하지 않았습니다" in r["error"] for r in rs) and all(r["ok"] for r in ok) and rev() == r0, f"{rs}"[:300])

    # 풀이 결과 다시 보기
    r = line("solve nara --scenario s1 --start 2012Q1 --end 2019Q4")
    if not r["ok"]:
        check("Y19 준비: 시나리오 풀기", False, r["error"])
    a = line("solve nara --start 2012Q1 --end 2019Q4")["result"]
    b = line(a["view"], readonly=True)["result"]
    s = line("solve nara --scenario s1 --start 2012Q1 --end 2019Q4")["result"]
    s2 = line(s["view"], readonly=True)["result"]
    f = line("forecast nara 2025Q1 2025Q4 --exog-fill last")["result"]
    f2 = line(f["view"], readonly=True)["result"]
    check("Y19 solve·forecast 의 결과와 그 view(solution)의 글이 글자까지 같다 — 시나리오도",
          a["view"] == "solution nara" and s["view"] == "solution nara --scenario s1" and a["md"] == b["md"] and s["md"] == s2["md"] and f["md"] == f2["md"],
          f"{a['view']} {s['view']}\n{f['md'][:400]}\n{f2['md'][:400]}")
    e = line("ls eq_i dlog(I) c dlog(Y)")["result"]
    check("Y20 추정도 view 를 준다 — 같은 표(show)", e["view"] == "show eq_i" and line(e["view"], readonly=True)["result"]["md"].split("## ")[1:] == e["md"].split("## ")[1:])
    line("edit G=1@2018Q1")
    old = line("solution nara --scenario s1")["result"]
    none = line("solution nara --scenario nope")
    check("Y21 푼 뒤 자료가 바뀌면 낡음을 말하고 표는 푼 때 그대로 · 풀지 않은 시나리오는 까닭과 할 명령",
          "**낡음**" in old["md"] and old["data"]["stale"] and none["kind"] == "input" and "solve nara --scenario nope" in none["error"], f"{none}")

    # 할 일 표 · 낱말
    def verb(name, label, ui_=full):
        return next((x for x in O.verbs_for(eqfile.read(path), F, [name], U.UI(ui_))["items"] if x["label"] == label), None)

    plain_ui = {k: [x for x in v_ if x != "grid"] for k, v_ in full.items()}
    v1, v2 = verb("CP", "값 고치기"), verb("CP", "값 고치기", plain_ui)
    check("Y22 할 일 '값 고치기' — 격자를 아는 화면에는 grid, 모르는 화면(0.139 까지)에는 폼 · 풀이 결과에는 없다",
          v1["do"] == {"grid": ["CP"]} and not v1["form"] and list(v2["do"]) == ["form", "values"] and v2["form"] and "@" in v2["do"]["values"]["a:cells"]
          and verb("CP_0", "값 고치기") is None and verb("g1", "값 고치기")["do"] == {"grid": ["Y", "I"]}, f"{v1} {v2}"[:400])
    form = w.ok("form", action="edit", path=F, values=v2["do"]["values"])
    r = w.ok("run", action="edit", path=F, values={"a:cells": '"CP=1 2@2018Q1" G=3@2018Q1'})
    check("Y23 폼으로도 — 칸의 글이 그대로 명령", form["fields"][0]["value"] == v2["do"]["values"]["a:cells"] and r["data"]["cells"] == 3, f"{r['command']}")
    big = [{"name": n, "period": f"{1985 + k // 4}Q{k % 4 + 1}", "value": 1000.123456789012 + k * 1.000000001} for n in ("Y", "CP", "I", "G", "X") for k in range(140)]
    t0 = time.time()
    r = w.ok("run", action="edit", path=F, args={"cells": big})
    check("Y24 700칸 붙여 넣기 — 명령은 Windows 명령줄의 한도(32,767자) 안 · 2초 안", len(r["command"]) < 32000 and time.time() - t0 < 2.0, f"{len(r['command'])} {time.time() - t0:.2f}")
    c = line("CP = 3@2019Q1")
    check("Y25 식 자리에 '값@기간' 을 치면 edit 를 알려 준다", c["kind"] == "input" and "edit CP=3@2019Q1" in c["error"], f"{c}")
    check("Y26 제안 — edit 뒤의 이름은 '이름=' 까지, 풀이 결과는 빼고",
          "CP=" in [x["insert"] for x in w.ok("complete", path=F, text="edit C")["items"]]
          and not any(x["insert"].startswith("CP_0") for x in w.ok("complete", path=F, text="edit CP")["items"]))
    assert C.MAX_EDIT == 1000
    w.close()


def _refresh_section(tmp):
    print("[R] 다시 계산 · 견주기 · 이름 바꾸기 — 화면에서 (D79)")
    from unittest import mock

    from equion.cli import ui as U
    root = os.path.join(tmp, "다시")
    os.makedirs(os.path.join(root, "옛것"))
    full = {k: list(v) for k, v in U.VOCAB.items()}
    with mock.patch.dict(os.environ, {"EQUION_UNDO": "1", "EQUION_UNDO_DIR": os.path.join(tmp, "다시 — 되돌리기 자리")}):
        w = Worker(root)
        w.ok("hello", protocol=3, client="Lectern Studio", client_version="0.141.0", ui=full)
        w.ok("run", action="new", values={"source": "example", "example": "macro_q"})
        F = "나라.equion"
        path = os.path.join(root, F)

        def line(t):
            r = w.ok("line", path=F, text=t)
            return r

        def verbs(*names):
            return {x["id"]: x for x in w.ok("verbs", path=F, names=list(names))["items"]}

        for t in ("est eq_c dlog(CP) c dlog(Y) --cov hac --lags 3", "est eq_i dlog(I) c dlog(Y(-1)) d(RL(-1))", "est eq_v CP c Y CP(-1) @inst G X CP(-1) --method gmm",
                  "est eq_w I c Y RL --weights 1/Y", 'model nara --add eq_c --add eq_i --identity "Y = CP + I + G + X - M + SD"',
                  "scenario nara g5 --shock G=+5%@2015Q1:2019Q4", "solve nara --start 2005Q1 --end 2019Q4", "solve nara --scenario g5 --start 2005Q1 --end 2019Q4"):
            line(t)
        o = w.ok("objects", path=F)
        check("R1 objects — 머리의 조각(parts)을 이으면 head · 누를 수 있는 것은 표본뿐 · 낡은 것이 없으면 stale 은 빈 목록이고 '모두 다시 계산'도 없다",
              " · ".join(x["text"] for x in o["parts"]) == o["head"] and [x["do"] for x in o["parts"] if "do" in x] == [{"form": "smpl", "values": {}}]
              and o["stale"] == [] and "file.refresh" not in verbs() and "eq.refresh" not in verbs("eq_i"), f"{o['parts']}")
        line("edit RL=9@2001Q1")
        o, v = w.ok("objects", path=F), verbs()
        check("R2 낡으면 — objects.stale 에 목록, 파일의 할 일에 수와 함께(폼 없이 바로)", [(x["object"], x["kind"], x.get("scenario")) for x in o["stale"]] ==
              [("eq_i", "equation", None), ("eq_w", "equation", None), ("nara", "solution", "baseline"), ("nara", "solution", "g5")]
              and v["file.refresh"]["label"] == "모두 다시 계산(4)" and v["file.refresh"]["do"] == {"run": "refresh", "values": {}} and v["file.refresh"]["changes"], f"{o['stale']}")
        many = verbs("eq_c", "eq_i", "eq_w")
        check("R3 고른 것의 '다시 계산' — 낡은 것만 이름으로, 낡지 않은 식에는 없다", verbs("eq_i")["eq.refresh"]["do"] == {"run": "refresh", "values": {"a:names": ["eq_i"]}}
              and "eq.refresh" not in verbs("eq_c") and many["eqs.refresh"]["do"]["values"] == {"a:names": ["eq_i", "eq_w"]} and "model.refresh" in verbs("nara")
              and verbs("nara:g5")["scen.refresh"]["do"]["values"] == {"a:names": ["nara:g5"]}, f"{many}"[:300])
        # 진행 줄과 멈춤
        w.seq += 1
        n = w.seq
        w.p.stdin.write((json.dumps({"id": n, "op": "run", "args": {"path": F, "action": "refresh", "values": {}}}, ensure_ascii=False) + "\n").encode("utf-8"))
        w.p.stdin.flush()
        steps = []
        while True:
            r = w.read()
            if "progress" not in r:
                break
            steps.append(r["progress"])
        d = r["result"]["data"]
        check("R4 run refresh — 폼 없이 바로, 답의 done · failed · left · 한 번에 하나의 고친 차례 · 다시 볼 줄은 없다", r["ok"] and r["result"]["changed"]
              and [(x["object"], x["kind"]) for x in d["done"]] == [("eq_i", "equation"), ("eq_w", "equation"), ("nara", "solution"), ("nara", "solution")]
              and d["failed"] == [] and d["left"] == [] and w.ok("objects", path=F)["stale"] == [] and r["result"]["revision"] == o["revision"] + 1, f"{r}"[:500])
        check("R5 진행 줄 — '다시 계산 — 이름', 끝낸 수와 전체(풀이까지)", all(p["text"].startswith("다시 계산 — ") and p["total"] == 4 for p in steps), f"{steps}")
        u = w.ok("undo", path=F)
        check("R6 되돌리기 한 번에 앞의 결과(낡은 채)로", len(w.ok("objects", path=F)["stale"]) == 4, f"{u}"[:200])
        r = w.ok("run", path=F, action="refresh", args={"names": ["eq_i"]})
        check("R7 이름을 준 것만 · 남은 것은 left 로", [x["object"] for x in r["data"]["done"]] == ["eq_i"] and {x["object"] for x in r["data"]["left"]} == {"eq_w", "nara"})
        none = [w.ok("run", path=F, action="refresh", args={"names": ["eq_c"]}), w.call("run", path=F, action="refresh", args={"names": ["없음"]})]
        check("R8 낡지 않은 이름은 changed 가 false · 모르는 이름은 input", none[0]["changed"] is False and none[1]["kind"] == "input", f"{none[1]}")
        sv, seen = Server(root), [0]

        def late():
            seen[0] += 1
            return seen[0] > 3
        raw = open(path, "rb").read()
        r = sv.handle({"id": 1, "op": "run", "args": {"path": F, "action": "refresh"}}, stopped=late)
        check("R9 도중에 멈추면 파일은 그대로", r.get("kind") == "cancelled" and open(path, "rb").read() == raw, f"{r}"[:200])
        # '다시 추정' 폼의 처음 값 — 그 식의 방법 그대로
        forms = {k: verbs(k)["eq.reest"]["do"]["values"] for k in ("eq_c", "eq_v", "eq_w")}
        was = {x["name"]: x for x in doc(path)["objects"]}
        for k, v in forms.items():
            w.ok("run", path=F, action="est", values=v)
        now = {x["name"]: x for x in doc(path)["objects"]}
        check("R10 '다시 추정' 폼을 그대로 누르면 방법 · 공분산 · 가중치가 그대로(보통 OLS 로 바뀌지 않는다)", forms["eq_c"]["o:cov"] == "hac" and forms["eq_c"]["o:lags"] == "3"
              and forms["eq_v"]["o:method"] == "gmm" and forms["eq_w"]["o:weights"] == "1/Y" and now["eq_c"] == was["eq_c"] and now["eq_v"] == was["eq_v"], f"{forms}")

        # 견주기
        shutil.copy(path, os.path.join(root, "옛것", "나라.equion"))
        shutil.copy(path, os.path.join(root, "둘째.equion"))
        v = verbs()["file.compare"]
        fm = w.ok("form", path=F, action="compare")
        fld = fm["fields"][0]
        check("R11 견주기 — 보기(고치지 않음)의 폼, 고르는 칸은 아는 낱말(select)에 이 폴더의 다른 작업 파일만", v["group"] == "보기" and v["changes"] is False and v["do"] == {"form": "compare", "values": {}}
              and fld["kind"] == "select" and [c["value"] for c in fld["choices"]] == ["", "둘째.equion", "옛것/나라.equion"], f"{fld}")
        a = w.ok("run", path=F, action="compare", values={"a:other": "옛것/나라.equion"})
        b = w.call("run", path=F, action="compare", args={"other": "../밖.equion"})
        c = w.call("run", path=F, action="compare", args={"other": ""})
        check("R12 견주기 — 파일을 고치지 않는다 · 폴더 밖은 denied · 고르지 않으면 input", a["changed"] is False and a["data"]["equal"] and "같습니다" in a["md"] and b["kind"] == "denied"
              and c["kind"] == "input", f"{a['md'][:200]} {b} {c}")

        # 이름 바꾸기
        ids = {n: [k for k in verbs(n) if k.endswith(".rename")] for n in ("CP", "eq_c", "nara", "CP_0", "nara:g5")}
        r = w.ok("run", path=F, action="rename", values={"a:old": "CP", "a:new": "CONS"})
        check("R13 이름 바꾸기 — 시리즈 · 식 · 모형의 할 일(풀이 결과 · 시나리오에는 없다) · 답의 renamed 로 열린 탭을 옮긴다",
              ids == {"CP": ["series.rename"], "eq_c": ["eq.rename"], "nara": ["model.rename"], "CP_0": [], "nara:g5": []}
              and r["data"]["renamed"] == [["CP", "CONS"], ["CP_0", "CONS_0"], ["CP_1", "CONS_1"]] and w.ok("screen", name="object", context={"path": F, "names": ["CONS"]})["names"] == ["CONS"], f"{ids} {r['data']}"[:400])
        r = w.ok("run", path=F, action="rename", args={"old": "CONS", "new": "CC"})
        u, d = w.ok("undo", path=F), w.ok("redo", path=F)
        w.ok("undo", path=F)
        w.ok("run", path=F, action="smpl", args={"start": "1985Q1", "end": "2019Q4"})
        u2 = w.ok("undo", path=F)
        h = w.ok("objects", path=F)
        go = [["CONS", "CC"], ["CONS_0", "CC_0"], ["CONS_1", "CC_1"]]
        check("R17 이름 바꾸기를 되돌리고 다시 한 답의 renamed — 방금까지의 이름과 지금 이름(되돌리면 거꾸로), 이름을 바꾼 일이 아니면 빈 목록", r["data"]["renamed"] == go == d["data"]["renamed"]
              and u["data"]["renamed"] == [x[::-1] for x in go] and u2["data"]["renamed"] == [] and set(u["undone"]) == {"cmd", "who", "at", "summary"} and set(h["redo"]) == set(u["undone"]),
              f"{u['data']} {d['data']['renamed']} {u2['data']}"[:600])
        c = [[x["insert"] for x in w.ok("complete", path=F, text=t)["items"]] for t in ("refresh n", "compare ", "rename CON")]
        check("R14 명령 줄의 제안 — 이름 · 작업 파일만", any(x.startswith("nara") for x in c[0]) and [x.strip().strip('"') for x in c[1]] == ["둘째.equion", "옛것/나라.equion"] and c[2] == ["CONS"], f"{c}")
        r = w.call("line", path=F, text="compare 둘째.equion", readonly=True)
        r2 = w.call("line", path=F, text="refresh", readonly=True)
        check("R15 명령 줄 — compare 는 보기, refresh 는 고치기(readonly 면 denied)", r["ok"] and "한쪽에만 있는 것" in r["result"]["md"] and r["result"]["changed"] is False and r2["kind"] == "denied", f"{r}"[:300])
        os.replace(os.path.join(root, "둘째.equion"), os.path.join(root, "거시 자료.equion"))
        c = {x["id"]: x for x in w.ok("verbs", path="거시 자료.equion", names=["Y"])["items"]}["series.show"]
        check("R16 이름에 빈칸이 있는 파일 — 명령에 큰따옴표로(터미널에 그대로 붙여 돈다)", c["command"] == 'equion "거시 자료.equion" show Y' and '"거시 자료.equion"' in c["tip"]
              and verbs("Y")["series.show"]["command"] == "equion 나라.equion show Y", f"{c}")
        w.close()


def _facts_section(tmp):
    print("[F] 앞글을 이름-값 짝으로 — facts (D80)")
    import re

    from equion.cli import ui as U
    root = os.path.join(tmp, "짝")
    os.makedirs(root)
    full = {k: list(v) for k, v in U.VOCAB.items()}
    old = {**full, "features": [x for x in full["features"] if x != "facts"]}
    w = Worker(root)
    w.ok("hello", protocol=3, client="Lectern Studio", client_version="0.142.0", ui=full)
    w.ok("run", action="new", values={"source": "example", "example": "macro_q"})
    F = w.ok("list")["files"][0]["path"]

    def run(action, args=None, opts=None, **more):
        return w.ok("run", path=F, action=action, args=args or {}, opts=opts or {}, **more)

    def pairs(r):
        return {x["label"]: x["value"] for x in r["facts"]}

    spec = "dlog(CP) c dlog(Y) dlog(CP(-1))"
    e = run("est", {"name": "eq_c", "spec": spec}, {"cov": "hac"})
    check("F1 식 — 목표변수 · 방법 · 표본 · 표준오차 · 식의 차례, 식과 이름은 code · md 의 앞글은 그대로",
          [x["label"] for x in e["facts"]] == ["목표변수", "방법", "표본", "표준오차", "식"] and pairs(e)["식"] == spec and pairs(e)["방법"] == "OLS" and pairs(e)["표준오차"].startswith("HAC")
          and [x["label"] for x in e["facts"] if x.get("code")] == ["목표변수", "식"] and "OLS 추정 · 목표변수 dlog(CP)" in e["md"].split("## ")[0], f"{e['facts']}")
    run("est", {"name": "eq_i", "spec": "dlog(I) c dlog(Y)"})
    run("est", {"name": "eq_m", "spec": "dlog(M) c dlog(Y)"})
    run("group", {"name": "grp", "members": ["Y", "CP", "I"]})
    run("model", {"name": "nara"}, {"add": ["eq_c", "eq_i", "eq_m"], "identity": ["Y = CP + I + G + X - M + SD"]})
    run("scenario", {"model": "nara", "name": "g5"}, {"shock": ["G=+5%@2015Q1:2019Q4"]})
    run("solve", {"model": "nara"}, {"start": "2010Q1", "end": "2019Q4"})
    s = run("solve", {"model": "nara"}, {"scenario": "g5", "start": "2010Q1", "end": "2019Q4"})
    check("F2 풀이 — 시나리오 · 구간 · 풀이(실패의 수까지) · 결과 시리즈", pairs(s)["시나리오"] == "g5(_1)" and pairs(s)["구간"] == "2010Q1~2019Q4" and "정상 40" in pairs(s)["풀이"]
          and "실패 0" in pairs(s)["풀이"] and "CP_1" in pairs(s)["결과 시리즈"] and "상태" not in pairs(s), f"{s['facts']}")

    # 앞글이 말하는 것은 짝에도 모두 있다 — 앞글 대신 보이므로 빠지면 알림(낡음 · 실패)을 놓친다
    run("edit", {"cells": ["CP=700@2015Q1"]})
    seen, lost, marks = 0, [], []
    for action, args, opts in [("show", {"target": n}, {}) for n in ("Y", "CP_1", "grp", "eq_c", "eq_i", "nara")] + [
            ("series", {"names": ["Y", "CP"]}, {"last": 8}), ("solution", {"model": "nara"}, {}), ("solution", {"model": "nara"}, {"scenario": "g5"}),
            ("wald", {"equation": "eq_c", "restrictions": "c(2)=1"}, {}), ("omitted", {"equation": "eq_i", "terms": ["dlog(G)"]}, {}), ("eqview", {"equation": "eq_c"}, {}),
            ("an", {"analysis": "unitroot", "target": ["Y"]}, {}), ("an", {"analysis": "granger", "target": ["dlog(CP)", "dlog(Y)"]}, {}),
            ("system", {"name": "sys1"}, {"add": ["eq_i", "eq_m"]}), ("forecast", {"model": "nara", "start": "2025Q1", "end": "2025Q4"}, {"exog_fill": "growth"})]:
        r = run(action, args, opts)
        lead = r["md"].split("\n## ")[0].split("\n", 1)[1]
        said = " ".join(f"{x['label']} {x['value']}" for x in r["facts"])
        miss = [x for x in re.findall(r"[A-Za-z0-9_.~%]+|낡음|실패|대체|귀무가설|마지막 값", lead) if x.strip(".~") and x.strip(".~") not in said]
        seen += 1
        lost += [(action, args, miss)] if miss else []
        marks += [x["value"] for x in r["facts"] if "**" in x["value"] or "`" in x["value"] or not x["value"]]
    check("F3 앞글의 이름 · 수 · 알림은 짝에 모두 있다(결과 열여섯 가지)", seen == 16 and not lost, f"{lost}"[:900])
    check("F4 값은 보일 글 그대로 — Markdown 표시도 빈 값도 없다", not marks, f"{marks}"[:300])
    st = run("show", {"target": "eq_c"})
    so = run("solution", {"model": "nara"}, {"scenario": "g5"})
    check("F5 낡은 결과는 '상태' 로 알린다 — 식과 풀이", pairs(st)["상태"].startswith("낡음") and pairs(so).get("상태", "").startswith("낡음"), f"{st['facts']} {so['facts']}"[:600])

    def view(*names):
        return next(b for b in w.ok("screen", name="object", context={"path": F, "names": list(names)})["blocks"] if b.get("id") == "view")

    v = {n: view(n) for n in ("Y", "CP_1", "grp", "eq_c", "nara")}
    check("F6 객체 창 — 머리가 이미 말한 것은 뺀다: 시리즈의 개요는 [], 그룹은 표본만, 식은 그대로", v["Y"]["facts"] == [] == v["CP_1"]["facts"] and [x["label"] for x in v["grp"]["facts"]] == ["표본"]
          and v["eq_c"]["facts"] == st["facts"] and v["nara"]["facts"], f"{[(k, x.get('facts')) for k, x in v.items()]}"[:600])
    a, b = run("show", {"target": "Y"}, context={"names": ["Y"]}), run("show", {"target": "Y"})
    c = run("show", {"target": "CP"}, context={"names": ["Y"]})
    check("F7 run 에 창의 이름(context.names)을 주면 창과 같은 규칙, 주지 않으면 모두", a["facts"] == [] and [x["label"] for x in b["facts"]][:2] == ["설명", "값이 있는 기간"] and c["facts"], f"{a['facts']} {b['facts']}")
    ln = w.ok("line", path=F, text="show eq_i")
    sm = run("smpl", {"start": "1985Q1", "end": "2019Q4"})
    check("F8 명령 줄의 답에도 · 짝이 없는 결과에는 칸이 없다", pairs(ln)["식"] == "dlog(I) c dlog(Y)" and "facts" not in sm and "facts" not in w.ok("line", path=F, text="?"))
    md = w.ok("run", path=F, action="show", args={"target": "eq_i"})["md"]
    w.close()
    w = Worker(root)
    w.ok("hello", protocol=3, client="Lectern Studio", client_version="0.141.0", ui=old)
    r = w.ok("run", path=F, action="show", args={"target": "eq_i"})
    check("F9 facts 를 알리지 않은 화면에는 보내지 않는다 — md 는 글자까지 같다", "facts" not in r and "facts" not in view("Y") and r["md"] == md)
    w.close()


def _joint_section(tmp):
    print("[E] 종류의 이름 · VAR 와 오차수정모형의 할 일 · 시리즈의 속성 (0.15.0, D81)")
    from equion.cli import ui as U
    from equion.workfile import kinds
    root = os.path.join(tmp, "부품")
    os.makedirs(root)
    w = Worker(root)
    w.ok("hello", protocol=3, client="Lectern Studio", client_version="0.147.0", ui={k: list(v) for k, v in U.VOCAB.items()})
    w.ok("run", action="new", values={"source": "example", "example": "toy_q"})
    F = w.ok("list")["files"][0]["path"]
    w.ok("run", path=F, action="smpl", args={"start": "1980Q1", "end": "2015Q4"})

    def verbs(*names):
        return {x["id"]: x for x in w.ok("verbs", path=F, names=list(names))["items"]}

    def submit(x, **values):
        """할 일의 폼을 열고 그대로(또는 몇 칸만 고쳐) 실행한다 — 화면이 하는 그대로."""
        form = w.ok("form", path=F, action=x["do"]["form"], values=x["do"]["values"])
        vals = {**(form.get("values") or {}), **{f["name"]: f.get("value", "") for f in form["fields"]}, **values}
        return form, w.ok("run", path=F, action=x["do"]["form"], values=vals)

    many = verbs("RL", "R")
    form, r = submit(many["many.var"], **{"o:lags": "2"})
    form2, r2 = submit(many["many.vecm"])
    form3, r3 = submit(verbs("CN", "Y", "G")["many.ecm"], **{"a:y": "log(CN)", "a:x": "log(Y)", "a:name": "ecm_cn"})
    check("E1 시리즈 여럿에서 VAR · VECM · 오차수정모형을 만들어 둔다 — 이름은 저절로, 파일을 고친다고 말한다", form["changes"] and r["changed"] and "var var1 RL R --lags 2" in r["command"]
          and r2["changed"] and r3["changed"] and r3["command"].startswith("ecm ecm_cn"), f"{r['command']} {r2['command']} {r3['command']}")
    ob = w.ok("objects", path=F)
    sec = {x["kind"]: x for x in ob["sections"]}
    check("E2 묶음의 이름은 영어, 뜻(tip)은 우리말", {k: x["label"] for k, x in sec.items()} == {"series": "Series", "equation": "Equation", "var": "VAR", "vecm": "VECM"}
          and all(x["tip"] == kinds.MEANING[k] and x["tip"] for k, x in sec.items()), f"{[(x['label'], x.get('tip')) for x in sec.values()]}")
    v = verbs("var1")
    looks = ["joint.irf", "joint.fevd", "joint.forecast", "joint.lags", "joint.granger", "joint.stability"]
    got = {k: w.ok("run", path=F, action=v[k]["do"]["run"], values=v[k]["do"]["values"]) for k in looks}
    check("E3 VAR 의 오른쪽 메뉴 — 충격반응 · 분산분해 · 전망 … 이 바로 나온다(파일은 그대로)", all(not v[k]["form"] and not x["changed"] and x["md"].startswith("# var1") for k, x in got.items())
          and "```vega-lite" in got["joint.irf"]["md"] and "joint.refresh" not in v and "joint.lags" not in verbs("vecm1"), f"{list(v)}")
    scr = w.ok("screen", name="object", context={"path": F, "names": ["var1"]})
    head = next(b for b in scr["blocks"] if b["type"] == "md")["md"]
    view = next(b for b in scr["blocks"] if b.get("id") == "view")
    check("E4 VAR 의 객체 화면 — 머리 · 계수 표 · 앞글의 짝", head.startswith("**VAR var1** — VAR(2)") and "t값" in view["md"] and [x["label"] for x in view["facts"]] == ["방법", "변수", "결정항", "표본"]
          and all(x["value"].split(" (")[0].split("~")[0] in view["md"].split("## ")[0] for x in view["facts"]), f"{head} {view['facts']}")
    mix = verbs("var1", "ecm_cn")
    form, r = submit(mix["eqs.model"], **{"a:name": "mod_a"})
    check("E5 VAR 와 식을 함께 골라 모형으로", r["changed"] and "--add var1 --add ecm_cn" in r["command"] and "VAR var1" in r["md"], r["command"] + r["md"][:600])
    d, e = verbs("var1_eq1"), verbs("ecm_cn")
    check("E6 VAR 에서 나온 식에는 손으로 다시 추정하기와 계수 검정이 없다 · 단기식의 다시 추정은 오차수정모형의 폼", not {"eq.reest", "eq.wald", "eq.omitted", "eq.redundant", "eq.recursive", "eq.ecm"} & set(d)
          and "eq.reest" not in e and e["eq.ecm"]["do"]["values"] == {"a:name": "ecm_cn", "a:y": "log(CN)", "a:x": ["log(Y)"], "o:lags": "0", "o:method": "two-step"} and "eq.wald" in e, f"{list(d)} {e.get('eq.ecm')}")
    w.ok("run", path=F, action="edit", args={"cells": ["R=9@2001Q1"]})
    st = {x["object"] for x in w.ok("objects", path=F)["stale"]}
    v = verbs("var1")
    form, r = submit(v["var.reest"])
    r2 = w.ok("run", path=F, action=v["joint.refresh"]["do"]["run"], values=v["joint.refresh"]["do"]["values"]) if "joint.refresh" in v else {}
    check("E7 낡으면 목록에 나오고 '다시 계산' 이 생긴다 · 다시 추정의 폼은 지금 설정 그대로", {"var1", "vecm1", "var1_eq1", "var1_eq2"} <= st and "joint.refresh" in v
          and {f["name"]: f.get("value") for f in form["fields"]}["o:lags"] == "2" and r["changed"] and not r2["changed"], f"{st} {r2.get('summary')}")

    # 속성
    s = verbs("CN")["series.meta"]
    form = w.ok("form", path=F, action="meta", values=s["do"]["values"])
    fl = {f["name"]: f for f in form["fields"]}
    check("E8 속성 — 지금 값이 채워져 있고 칸 이름은 우리말, 고칠 수 없는 사실은 미리보기에", s["label"] == "속성" and [fl[k]["label"] for k in ("o:rename", "o:desc", "o:unit", "o:source", "o:agg", "o:notes")]
          == ["이름", "설명", "단위", "출처", "집계 방식", "메모"] and fl["o:rename"]["value"] == "CN" and fl["o:desc"]["value"] == "소비" and fl["o:agg"]["value"] == "sum"
          and "Equation ecm_cn_lr, ecm_cn" in form["preview"]["md"] and "1970Q1~2019Q4" in form["preview"]["md"], f"{form['preview']} {[f.get('value') for f in fl.values()]}")
    form, r = submit(s, **{"o:source": "가상 통계", "o:unit": ""})
    check("E9 바꾼 칸만 보낸다 — 비운 칸은 지운다", r["command"] == "meta CN --unit= --source '가상 통계'" and r["changed"], r["command"])
    form, r = submit(s)
    check("E10 아무것도 바꾸지 않고 저장하면 파일을 고치지 않는다", not r["changed"] and r["command"] == "meta CN", r["md"][:200])
    vals = {**form["values"], **{f["name"]: f.get("value", "") for f in form["fields"]}}
    w.ok("run", path=F, action="meta", args={"name": ["CN"]}, opts={"desc": "다른 창에서"})
    r = w.ok("run", path=F, action="meta", values={**vals, "o:notes": "덧붙임"})
    check("E11 폼을 연 사이에 다른 창에서 고친 칸은 덮지 않는다", r["command"] == "meta CN --notes '덧붙임'" and r["data"]["meta"]["desc"] == "다른 창에서", f"{r['command']} {r['data']['meta']}")
    m = verbs("Y", "R")["many.meta"]
    form = w.ok("form", path=F, action="meta", values=m["do"]["values"])
    fl = {f["name"]: f for f in form["fields"]}
    _, r = submit(m, **{"o:source": "가상 통계"})
    check("E12 여럿이면 단위 · 출처 · 집계 방식 — 서로 다르면 그렇다고 하고, 두면 그대로", list(fl) == ["a:name", "o:unit", "o:source", "o:agg"] and fl["o:unit"]["placeholder"] == "(서로 다름)"
          and r["command"] == "meta Y R --source '가상 통계'" and r["data"]["meta"]["R"]["unit"] == "%", f"{fl} {r['command']}")
    again = w.ok("form", path=F, action="meta", values={**vals, "a:name": "G"}, changed="a:name")
    fl = {f["name"]: f for f in again["fields"]}
    lost = w.ok("form", path=F, action="meta", values={**vals, "a:name": "NOPE"}, changed="a:name")
    check("E13 시리즈를 바꾸면 그 시리즈의 값으로 다시 채운다 · 없는 이름은 그 칸의 오류", fl["o:rename"]["value"] == "G" and "정부지출" in fl["o:desc"]["value"] and not lost["ready"]
          and lost["fields"][0].get("error"), f"{fl['o:desc']} {lost['why']}")
    _, r = submit(s, **{"o:rename": "CONS"})
    check("E14 이름을 바꾸면 화면이 따라갈 짝(renamed)을 준다 — 그 이름을 쓰던 식까지 바뀐다", r["data"]["renamed"] == [["CN", "CONS"]]
          and w.ok("verbs", path=F, names=["CONS"])["kinds"] == ["series"] and "log(CONS)" in w.ok("run", path=F, action="show", args={"target": "ecm_cn"})["md"], f"{r['data'].get('renamed')}")
    c = w.ok("complete", path=F, text="varview v")["items"]
    c2 = w.ok("complete", path=F, text="model mod_a --add v")["items"]
    c3 = w.ok("complete", path=F, text="var v2 dlog(")
    ln = w.ok("line", path=F, text="var v2 dlog(Y) R --lags 1")
    check("E15 명령 줄 — varview 와 --add 에 VAR · VECM 이 나오고, 친 줄이 그대로 돈다", {"var1", "vecm1"} <= {x["insert"] for x in c} and {"var1", "vecm1"} <= {x["insert"] for x in c2}
          and c3["hint"]["action"] == "var" and ln["changed"], f"{c} {c2}")
    w.close()


def test_suite():
    """pytest 진입점 — 이 파일의 검사 묶음 전체(하나라도 실패하면 실패). `python tests/test_serve.py`와 같은 검사."""
    assert main() == 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        sys.exit(99)
