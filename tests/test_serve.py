#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_serve.py — 작업 프로세스 규약 판 1·2(D70 F3 · D74): `equion serve --stdio 폴더` — Lectern 없이 규약만 시험한다.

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
    check("A1 첫 줄 ready — 규약 판·equion 판·폴더", r and r["ready"] and r["protocol"] == PROTOCOL == 2
          and r["equion"] == eqn.__version__ and os.path.samefile(r["root"], root), f"{r}")
    h = w.ok("hello", protocol=1, client="lectern", client_version="0.131.0")
    check("A2 hello — 맞는 판이면 compatible · 확장자 .equion", h["compatible"] and h["message"] is None
          and h["extension"] == ".equion" and h["supported"] == [1, 2] and h["protocol"] == 1 and "ui" not in h)
    h2 = w.ok("hello", protocol=3, client="Lectern")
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
    kinds = {g["kind"] for a in cat["actions"] for g in a["args"]}
    types = {o_["type"] for a in cat["actions"] for o_ in a["options"]}
    check("D2 인자 종류·선택지 형이 정해진 것만(화면이 칸을 고른다)",
          kinds <= {"str", "series", "object", "equation", "model", "period", "expr", "path", "text", "name", "analysis",
                    "target", "pct"} and types <= {"str", "int", "float", "bool", "choice", "list", "dict"}, f"{kinds} {types}")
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
          and set(h["ui"]["fields"]) == set(U.VOCAB["fields"]) and set(h["prompts"]) == {"start", "file", "object"}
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

    print("[J] Lectern에 등록 — equion lectern install · status · uninstall (F5)")
    from equion.cli import lectern as L
    cfg = os.path.join(tmp, "lectern-config")
    old_cfg = os.environ.get("LECTERN_CONFIG_DIR")
    os.environ["LECTERN_CONFIG_DIR"] = cfg
    try:
        c, o_, e = term(["lectern", "status", "--json"], tmp)
        st = json.loads(o_)
        check("J1 처음에는 등록 없음", c == 0 and st["registered"] is False and st["protocol"] == PROTOCOL, o_)
        exe = shutil.which("equion") or os.path.join(os.path.dirname(sys.executable), "equion.exe" if os.name == "nt" else "equion")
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


def test_suite():
    """pytest 진입점 — 이 파일의 검사 묶음 전체(하나라도 실패하면 실패). `python tests/test_serve.py`와 같은 검사."""
    assert main() == 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        sys.exit(99)
