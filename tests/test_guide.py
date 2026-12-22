#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_guide.py — Claude용 모형 작업 안내·스킬 초안(개발 계획 E6) 테스트.

실행: uv run python tests/test_guide.py   (종료코드 = 실패 수)

  A. 안내: 제목·자동 표(명령·분석·허용 목록)가 채워져 있고 코드와 같다 · 모든 명령·분석 이름이 안내에 · 파일 이름이 CLAUDE.md로 읽히지 않는다
  B. 명령 예: 안내·스킬의 ```bash 블록에 든 `equion …` 줄이 모두 명령줄로 읽힌다(선택지·인자까지)
  C. 스킬: 앞머리(name: equion · description 1024자 이하) · 방정식 예가 분류대로 읽히고 예제 자료로 추정된다
  D. 명령줄: guide · --path · skill · skill --install project·user(다른 내용이면 --force 없이 덮지 않음) · --install은 스킬에만
  E. 예제 프로젝트: CLAUDE.md가 equion guide와 월간 스크립트를 가리킨다
"""

import contextlib
import io
import os
import re
import shlex
import shutil
import sys
import tempfile
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("EQUION_UNDO", "0")                  # 사용자 폴더에 되돌리기용 내용을 남기지 않게
os.chdir(ROOT)

import equion as eqn  # noqa: E402
from equion import help as guide  # noqa: E402
from equion import registry as reg  # noqa: E402
from equion.cli import main as cli  # noqa: E402
from equion.cli.commands import build_parser  # noqa: E402
from equion.formula.parser import classify_line  # noqa: E402
from equion.script.language import strip_comment  # noqa: E402

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f"  — {detail}" if detail else ""))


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


def bash_lines(text):
    """```bash 블록 안의 `equion …` 줄(줄 끝 주석 뺌)."""
    out, inside = [], False
    for line in text.split("\n"):
        s = line.strip()
        if s.startswith("```"):
            inside = s == "```bash"
            continue
        if inside and s.startswith("equion "):
            out.append(strip_comment(s).strip())
    return out


def parses(line):
    """명령줄로 읽히면 None, 아니면 까닭. `equion 파일.equion 동작 …`은 파일 명령의 읽기로(D68 F2)."""
    from equion.cli.filecmds import _parser as file_parser
    err = io.StringIO()
    words = shlex.split(line)[1:]
    try:
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            if words and words[0].lower().endswith(".equion"):
                file_parser(words[0]).parse_args(words[1:] or ["show"])
            else:
                build_parser().parse_args(words)
    except SystemExit:
        return err.getvalue().strip().splitlines()[-1] if err.getvalue().strip() else "SystemExit"
    return None


def main():
    t0 = time.time()
    tmp = tempfile.mkdtemp(prefix="eqn-guide-")
    old_verbose = eqn.verbose()
    eqn.verbose(0)
    try:
        return _main(tmp, t0)
    finally:
        eqn.verbose(old_verbose)
        shutil.rmtree(tmp, ignore_errors=True)


def _main(tmp, t0):
    g, sk = guide.guide_text(), guide.skill_text()

    print("\n== A. 안내 ==")
    check("A1 제목 · 쓴 파일이 그대로 읽힌다", g.splitlines()[0] == "# Equion — Claude를 위한 모형 작업 안내"
          and os.path.isfile(guide.GUIDE) and os.path.isfile(guide.SKILL))
    secs = re.findall(r"<!-- equion:auto ([\w-]+) -->\n(.*?)<!-- /equion:auto -->", g, re.S)
    check("A2 자동 표 넷이 채워져 있다(명령·분석·허용 목록·파일 동작)", sorted(n for n, _ in secs) == ["allowed", "analyses", "commands", "file-actions"]
          and all(body.startswith("| ") for _, body in secs))
    check("A3 파일의 표가 지금 코드와 같다(make_api --check와 같은 검사)", guide.sync(check=True) == [])
    import argparse
    p = build_parser()
    sub = next(a for a in p._actions if isinstance(a, argparse._SubParsersAction))
    missing = [n for n in sub.choices if f"`{n}`" not in g]
    check("A4 명령줄의 모든 명령이 안내에", not missing, ", ".join(missing))
    missing = [a.name for a in reg.analyses() if f"`{a.name}`" not in g]
    check("A5 등록부의 모든 분석이 안내에", not missing, ", ".join(missing))
    names = [n.lower() for n in os.listdir(os.path.dirname(guide.GUIDE))]
    check("A6 안내 파일이 CLAUDE.md로 읽히지 않는다(대소문자를 가리지 않는 OS)", "claude.md" not in names)
    check("A7 꼭 지킬 것 — 근거 기록·결과 불변·제안만·거른 후보·알아서 한 것", all(r in g for r in (
        "근거 기록의 이름", "결과는 고치지 않는다", "제안만", "거른 후보도 기록", "알아서 한 것")))

    lead = g.split("## 4. 프로젝트의 명령")[0]
    check("A8 지금 동작과 맞다 — p.hs는 record=True일 때만 기록 · 없는 메시지를 인용하지 않는다 · 그만둔 Desk·desk show를 말하지 않는다(D68)",
          'record=True' in lead and "기록이 같다" not in g and "견줄 지난 기록 없음" not in g and "desk show" not in g and "Desk" not in g)
    check("A9 정의를 고치는 명령이 규칙에 — block add·remove · data define · scenario define · note add · model/block/group define, "
          "되돌리는 milestone restore·history revert는 먼저 묻는다",
          all(f"`{x}" in lead for x in ("block add", "block remove", "data define", "scenario define", "note add", "model define",
                                        "milestone restore", "history revert")) and "사람에게 먼저 묻는다" in lead
          and "바깥" in lead and "명령이 없는 고침(블록 파일에 새 식" not in lead)
    mp = g.split("## 3. 프로젝트 지도")[1].split("## 4.")[0]
    check("A10 프로젝트 지도 — VIEWS/·work/milestones/·exports/ · SCENARIOS/는 scenario define도 · 블록 파일은 block add도",
          all(x in mp for x in ("`VIEWS/*.toml`", "`work/milestones/`", "`exports/`", "`scenario define`", "`block add`", "`model define`")))
    check("A11 알아서 한 것은 work show로 전부 · 스크립트 단계의 '누가'(스크립트 · run:) · 손으로 고친 구역(3 · 스크립트는 !) · 상대 경로 규칙",
          "`equion work show sim:…`" in g and "'누가'는 `스크립트`" in g and "그 단계가 `!`" in g and "지금 폴더에서 먼저" in g)
    check("A12 스킬은 길잡이(D75) — 설치된 판의 안내를 읽게 · 근거 기록 · 물리기 어려운 일은 먼저 묻는다 · --json",
          all(x in sk for x in ("`equion guide`", "근거 기록", "먼저 묻는다", "--json", "show", "log")))

    from equion.workfile import actions as A
    fs = g.split("## 2. `.equion` 파일로 일하기")[1].split("## 3.")[0]
    missing = [a.name for a in A.actions() if f"| `{a.name}` |" not in fs]
    check("A13 파일로 일하기 — 동작 모두(표) · JSON을 직접 고치지 않는다 · 낡음 · 한 일(log) · Lectern 탭 · snapshot · 스킬도",
          not missing and "JSON을 직접 고치지 않는다" in lead and "낡은 결과" in fs and "`log`" in fs and "Equion 탭" in fs
          and "equion snapshot" in fs and ".equion" in sk and "JSON 을 손으로 고치지 않는다" in sk and "Equion 탭" in sk, f"{missing}")

    print("\n== B. 명령 예 ==")
    lines = bash_lines(g) + bash_lines(sk)
    bad = [(ln, why) for ln in lines for why in [parses(ln)] if why]
    check(f"B1 ```bash의 equion 줄 {len(lines)}개가 모두 읽힌다", len(lines) >= 20 and not bad, str(bad[:3]))
    prose = "\n".join(x for x in g.split("\n") if not x.lstrip().startswith("|"))      # 표(자동 표의 도움말 글) 말고 글
    inline = re.findall(r"`(equion [^`…<>]+)`", prose)
    bad = [(ln, why) for ln in inline for why in [parses(ln)]
           if why and "인자가 필요합니다" not in why and "이름" not in ln and "x.eqs" not in ln]   # 이름만 가리킨 것(인자 없음)은 괜찮다
    check(f"B2 글 안의 `equion …` {len(inline)}개도 읽힌다(이름만 가리킨 것 말고)", len(inline) >= 8 and not bad, str(bad[:3]))

    print("\n== C. 스킬 ==")
    m = re.match(r"^---\nname: (\S+)\ndescription: (.+?)\n---\n", sk, re.S)
    check("C1 앞머리 — name: equion · description(1024자 이하)", m is not None and m[1] == "equion" and 50 < len(m[2]) <= 1024)
    check("C2 스킬에는 판마다 바뀔 문법 · 명령 목록을 싣지 않는다(D75) — 방정식 문법은 안내의 10절에",
          "## 방정식 파일" not in sk and "## 자주 쓰는 명령" not in sk and "## 10. 방정식 문법" in g)
    wf = eqn.wfopen(eqn.datasets.path("toy_q"))
    geqs = [strip_comment(x.strip()) for x in g.split("## 10. 방정식 문법")[1].split("| 쓸 수 있는 것")[0].split("\n")
            if x.startswith("    ") and x.strip()]
    check("C4 안내의 방정식 예 — 추정식·추정식·항등식·추정식·비선형", [classify_line(x) for x in geqs] ==
          ["estimated", "estimated", "identity", "estimated", "nls"], str(geqs))
    r = wf.equation("guide_fn").ls("CN c d(Y,1,4) abs(R) sqrt(Y) exp(R/100) @pca(P) @movsum(G,4) @seas @d(2008Q4) @step(2010Q1) @trend")
    check("C5 안내의 함수·지시자 표가 실제로 읽힌다", r is not None)

    print("\n== D. 명령줄 ==")
    code, out, _ = run(["guide"])
    check("D1 equion guide", code == 0 and out.startswith("# Equion — Claude를 위한 모형 작업 안내") and "| `est` |" in out)
    code, out, _ = run(["guide", "--path"])
    code2, out2, _ = run(["guide", "skill"])
    check("D2 --path · skill", code == 0 and os.path.samefile(out.strip(), guide.GUIDE) and code2 == 0 and out2.startswith("---\nname: equion"))
    prj = os.path.join(tmp, "prj")
    os.makedirs(prj)
    code, out, _ = run(["guide", "skill", "--install", "project", "-p", prj])
    dst = os.path.join(prj, ".claude", "skills", "equion", "SKILL.md")
    code2, _, _ = run(["guide", "skill", "--install", "project", "-p", prj])
    with open(dst, "a", encoding="utf-8") as f:
        f.write("\n내가 고친 줄\n")
    code3, _, err3 = run(["guide", "skill", "--install", "project", "-p", prj])
    code4, _, _ = run(["guide", "skill", "--install", "project", "-p", prj, "--force"])
    check("D3 --install project — 같은 내용은 다시 써도 되고, 손으로 고친 스킬은 --force 없이 덮지 않는다(3)",
          (code, code2, code3, code4) == (0, 0, 3, 0) and "--force" in err3
          and open(dst, encoding="utf-8").read() == guide.skill_text())
    import subprocess as _sp
    old = _sp.run(["git", "show", "v0.11.0:equion/help/skill/SKILL.md"], capture_output=True, cwd=ROOT).stdout.decode("utf-8")
    with open(dst, "w", encoding="utf-8", newline="\n") as f:
        f.write(old or "")
    code5, _, _ = run(["guide", "skill", "--install", "project", "-p", prj])
    sk_now = guide.skill_text()
    marked = guide.skill_by_equion(sk_now) and not guide.skill_by_equion(sk_now.replace("길잡이", "길잡이(고침)"))
    check("D3b equion 이 쓴 옛 판의 스킬(0.11.0)은 --force 없이 새 판으로 · 표의 해시가 손으로 고친 것을 가른다 · 파일의 표가 맞다",
          bool(old) and guide.skill_by_equion(old) and code5 == 0 and open(dst, encoding="utf-8").read() == sk_now and marked
          and open(guide.SKILL, encoding="utf-8").read() == sk_now)
    check("D3c 스킬은 짧은 길잡이 — 설치된 판의 equion guide 를 읽게 하고, 판마다 바뀌는 명령 표를 싣지 않는다",
          "`equion guide`" in sk_now and "equion guide docs" in sk_now and len(sk_now.splitlines()) < 45 and "| `" not in sk_now
          and os.path.isfile(os.path.join(guide.skill_dir(), "SKILL.md")))
    saved = {k: os.environ.get(k) for k in ("HOME", "USERPROFILE")}
    os.environ["HOME"] = os.environ["USERPROFILE"] = os.path.join(tmp, "home")
    try:
        path = guide.install_skill("user")
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    check("D4 --install user → ~/.claude/skills/equion/SKILL.md", path.replace(os.sep, "/").endswith("home/.claude/skills/equion/SKILL.md")
          and os.path.isfile(path))
    code, _, err = run(["guide", "--install", "user"])
    check("D5 --install은 스킬에만(3)", code == 3 and "스킬에만" in err)

    print("\n== E. 예제 프로젝트 ==")
    with contextlib.redirect_stdout(io.StringIO()):
        q = eqn.Project.create(os.path.join(tmp, "demo"))
    cm = open(os.path.join(q.root, "CLAUDE.md"), encoding="utf-8").read()
    check("E1 CLAUDE.md — equion guide · 월간 스크립트 · 받은 상자", "`equion guide`" in cm and "FLOWS/monthly.eqs" in cm
          and "DATA/raw/inbox/" in cm)
    inline = re.findall(r"`(equion [^`]+)`", cm)
    check("E2 CLAUDE.md의 명령도 읽힌다", inline and all(parses(x) is None for x in inline), str(inline))
    rd = open(os.path.join(q.root, "README.md"), encoding="utf-8").read()
    check("E3 README의 Python 예 — 기록을 남기려면 p.hs(…, record=True) · CLAUDE.md는 정의를 고치는 명령과 되돌리기는 묻기를",
          'p.hs("main", record=True)' in rd and "block add" in cm and "history revert" in cm)

    print("\n== F. 함께 설치하는 사람용 문서 (D73 · D75) ==")
    ds = guide.docs()
    groups = [d["group"] for d in ds]
    check("F1 Lectern 에서 · 따라하기 · 사용설명서 — 차례 · 묶음 · 제목은 첫 줄", [d["file"] for d in ds] == [n for n, _, _ in guide.DOCS]
          and groups == sorted(groups, key=["chapter", "guide", "manual"].index) and groups.count("chapter") == 10
          and groups.count("guide") == 5 and groups.count("manual") == 1 and set(guide.GROUPS) == set(groups)
          and ds[-1]["title"].startswith("Equion 사용설명서") and all(d["text"].startswith("# " + d["title"]) for d in ds))
    ch = [d for d in ds if d["group"] == "chapter"]
    check("F1b Lectern 에서 열 쪽 — 쪽마다 요약 한 줄 · '같은 일을 터미널에서' · 따라하기와 서로 링크",
          all(d["text"].split("\n")[2].startswith("> ") for d in ch) and all("## 같은 일을 터미널에서" in d["text"] for d in ch)
          and "](follow-01-quarterly.md)" in "".join(d["text"] for d in ch)
          and "](lectern-01-screen.md)" in next(d["text"] for d in ds if d["file"] == "follow-01-quarterly.md"))
    fol = [d for d in ds if d["group"] == "guide" and d["file"] != "follow.md"]
    check("F1c 따라하기 네 장 — 차례마다 '화면에서'(Equion 탭에서 누를 곳)가 명령 블록 앞에",
          all(d["text"].count("**화면에서**") >= 3 for d in fol)
          and all(d["text"].count("**화면에서**") >= d["text"].count("```console") - 2 for d in fol))
    links = [(d["file"], m) for d in ds for m in re.findall(r"\]\(([^()\s]+)\)", d["text"])]
    names = {n for n, _, _ in guide.DOCS}
    inner = [(f, m) for f, m in links if not m.startswith(("#", "http"))]
    check(f"F2 문서 사이의 링크 {len(inner)}개는 묶음 안의 이름으로 (../ 없음)", len(inner) >= 15
          and all(m.split("#")[0] in names for _, m in inner), str([x for x in inner if x[1].split("#")[0] not in names][:3]))
    web = [m for _, m in links if m.startswith("https://github.com/samiblog/equion/blob/")]
    from equion.version import project_version
    check("F3 묶음 밖의 문서는 GitHub 의 같은 판으로 — 그 파일이 저장소에 있다", len(web) >= 3
          and all(m.startswith(f"https://github.com/samiblog/equion/blob/v{project_version()}/docs/") for m in web)
          and all(os.path.isfile(os.path.join(ROOT, "docs", m.split("/docs/", 1)[1].split("#")[0])) for m in web), str(web[:3]))
    import tomllib
    with open(os.path.join(ROOT, "pyproject.toml"), "rb") as f:
        pj = tomllib.load(f)
    fi = pj["tool"]["hatch"]["build"]["targets"]["wheel"]["force-include"]
    inc = pj["tool"]["hatch"]["build"]["targets"]["sdist"]["include"]
    dirs = {"docs/" + src.rsplit("/", 1)[0] for _, src, _ in guide.DOCS}
    check("F4 휠에 문서가 든다 — force-include 가 DOCS 의 폴더를 모두 help/docs 로 · sdist 에도", all(
        fi.get(d) == "equion/help/" + d for d in dirs) and dirs <= set(inc), f"{fi} {inc}")
    code, out, _ = run(["guide", "docs"])
    code2, out2, _ = run(["guide", "docs", "follow-01-quarterly"])
    check("F5 equion guide docs — 목록(묶음 열) · 이름으로 한 문서", code == 0 and "| 사용설명서 | manual |" in out
          and "| 따라하기 | follow-04-with-claude |" in out and "| Lectern 에서 | lectern-01-screen |" in out
          and code2 == 0 and out2.startswith("# 따라하기 1."))
    code, _, err = run(["guide", "docs", "nope"])
    code2, _, err2 = run(["guide", "skill", "manual"])
    code3, out3, _ = run(["guide", "docs", "--path"])
    check("F6 모르는 문서 · 다른 주제에 이름(3) · --path 는 문서 폴더", code == 3 and "있는 것: lectern-01-screen" in err and code2 == 3
          and "docs에만" in err2 and code3 == 0 and os.path.samefile(out3.strip(), guide.docs_dir()))

    print()
    print(f"결과: {len(PASS)}/{len(PASS) + len(FAIL)} 통과 ({time.time() - t0:.1f}초)")
    if FAIL:
        print("실패:", ", ".join(FAIL))
    return len(FAIL)


def test_suite():
    """pytest 진입점 — 이 파일의 검사 묶음 전체(하나라도 실패하면 실패). `python tests/test_guide.py`와 같은 검사."""
    assert main() == 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        sys.exit(99)
