#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""명령줄 — `equion <명령>` (설치 시) 또는 `python -m equion <명령>` (DECISIONS D5·D6).

    equion run 스크립트.py [--smpl S:E] [--set 이름=값 ...] [--out 폴더] [--format csv,html] [-- 스크립트 인자]
    equion run FLOWS/monthly.eqs [--set 이름=값] [--from 단계] [--dry-run]  ·  equion run --replay run:이름   (스크립트 — D36)
    equion check 방정식.txt [--data 자료.xlsx] [--smpl S:E]    |  equion check 스크립트.py  |  equion check 스크립트.eqs
    equion info [경로]
    equion new 폴더 [--bare | --template project]  ·  equion convert 옛파일 새이름 [--allow-pickle]
    equion assemble [모형] [-p 프로젝트]  ·  equion ident 블록:목표 [--check]     (프로젝트 — equion.toml, D32)
    equion data list|add 파일|build [--use]|use 회차|diff [A B]|impact [A B]      (자료 회차 — D34)
    equion est · adopt · compare · hs · sim · propose · export · work · history   (작업 명령·기록 — D33)
    equion an · note · report  (분석·노트·보고서 — D37)  ·  equion script new·export  (스크립트 — D36)
    equion guide [skill|docs [문서]] [--path] [--install user|project]  (Claude용 모형 작업 안내·스킬 초안·사람용 문서)

종료 코드: 0 성공 · 1 스크립트 오류 · 2 풀이 실패(--fail-on) · 3 입력 오류 · 130 중단
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime

from ..version import project_version
from .runner import EXIT_INPUT, EXIT_INTERRUPT, EXIT_OK, EXIT_SCRIPT, STATUS_KO, RunOptions, normalize_smpl
from .errors import fail

PROG = "equion"
_ARGV: list = []
_THREAD_ENV = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")


_KO = {
    "usage: ": "사용법: ", "positional arguments": "인자", "options": "옵션",
    "show this help message and exit": "도움말을 보이고 끝낸다",
    "show program's version number and exit": "버전을 보이고 끝낸다",
    "the following arguments are required: %s": "다음 인자가 필요합니다: %s",
    "unrecognized arguments: %s": "알 수 없는 인자: %s",
    "argument %(argument_name)s: %(message)s": "인자 %(argument_name)s: %(message)s",
    "invalid choice: %(value)r (choose from %(choices)s)": "고를 수 없는 값: %(value)r (가능: %(choices)s)",
    "expected one argument": "값이 하나 필요합니다",
    "invalid %(type)s value: %(value)r": "올바르지 않은 %(type)s 값: %(value)r",
    "not allowed with argument %s": "%s 와(과) 함께 쓸 수 없습니다",
}
argparse._ = lambda text: _KO.get(text, text)  # argparse 고정 문구를 한국어로(모듈 안 이름 조회를 바꾼다)


class _Parser(argparse.ArgumentParser):
    """사용법 오류도 입력 오류(3)로 끝낸다(2는 풀이 실패에 쓴다)."""

    def error(self, message):
        from . import errors
        if errors.JSON:                         # --json이면 사용법 오류도 JSON 하나(표준출력)
            errors.fail(f"{self.prog}: {message}", usage=self.format_usage().strip())
            self.exit(EXIT_INPUT)
        self.print_usage(sys.stderr)
        self.exit(EXIT_INPUT, f"{self.prog}: 오류: {message}\n")


def build_parser() -> argparse.ArgumentParser:
    p = _Parser(prog=PROG, description="Equion — 방정식 추정·연립 모델 풀이: 스크립트 실행·검사·정보·새 프로젝트·조립 검사·자료 회차·작업 명령",
                epilog="종료 코드: 0 성공 · 1 스크립트 오류 · 2 풀이 실패(--fail-on) · 3 입력 오류 · 130 중단")
    p.add_argument("--version", action="version",
                   version=f"equion {project_version()}")
    sub = p.add_subparsers(dest="command", metavar="명령", parser_class=_Parser)

    r = sub.add_parser("run", help="스크립트를 실행한다 — .py는 보고서 폴더(out/), Equion 스크립트 .eqs는 실행 기록(work/run/)",
                       description="Python 스크립트(.py)를 실행하거나(스크립트에 넘길 인자는 -- 뒤에), Equion 스크립트(.eqs — 한 줄이 "
                                   "equion 명령 하나)를 프로젝트에서 실행한다. .eqs의 종료 코드: 멈춘 단계의 코드 · expect --stop에 "
                                   "걸리면 2 · --fail-on에 걸리면 2.")
    r.add_argument("script", nargs="?", help="실행할 스크립트(.py · .eqs)")
    r.add_argument("--smpl", metavar="S:E", help="새로 여는 워크파일의 기본 표본(예: 2000Q1:2022Q4, @all)")
    r.add_argument("--set", dest="sets", action="append", default=[], metavar="이름=값",
                   help="스크립트 매개변수(eqn.params)를 덮는다. 여러 번 쓸 수 있다")
    r.add_argument("--params", metavar="FILE.json", help="매개변수 JSON 파일(--set이 그 위에 덮는다)")
    r.add_argument("--out", default="out", metavar="폴더", help="보고서를 둘 폴더(기본: out)")
    r.add_argument("--run-id", metavar="ID", help="보고서 하위 폴더 이름(기본: 날짜-시각_스크립트이름)")
    r.add_argument("--format", default="csv,html", metavar="목록",
                   help="출력 형식 csv·xlsx·json·html 중 쉼표로(기본: csv,html)")
    r.add_argument("--no-report", action="store_true", help="보고서 폴더를 만들지 않는다")
    r.add_argument("--plotlyjs", choices=("copy", "cdn"), default="copy",
                   help="그래프 스크립트: copy(보고서에 넣음, 인터넷 없이 열림·기본) · cdn")
    r.add_argument("--fail-on", choices=("failed", "fallback", "partial", "never"), default="failed",
                   help="이 상태의 기간이 있으면 종료 코드 2(기본: failed)")
    r.add_argument("--threads", type=int, metavar="N", help="BLAS 스레드 수 고정(재현성)")
    g = r.add_mutually_exclusive_group()
    g.add_argument("-q", "--quiet", action="store_true", help="요약 줄과 오류만 보인다")
    g.add_argument("-v", "--verbose", action="store_true", help="엔진 상세 로그까지 보인다")
    r.add_argument("--log", metavar="FILE", help="실행 로그를 이 파일에도 쓴다")
    r.add_argument("-i", "--interactive", action="store_true", help="실행 뒤 스크립트 변수를 가진 Python 대화창으로")
    r.add_argument("--watch", action="store_true", help="스크립트·입력 파일이 바뀌면 다시 실행한다(Ctrl+C로 끝)")
    r.add_argument("--interval", type=float, default=1.0, metavar="초", help="--watch 확인 간격(기본 1초)")
    r.add_argument("--dry-run", action="store_true", help="실행하지 않고 문법·설정만 확인한다")
    r.add_argument("--redact", action="store_true",
                   help="공유용 보고서: 작업 폴더·실행 파일 경로·git 브랜치를 빼고 경로를 줄인다")
    r.add_argument("--from", dest="from_step", metavar="단계", help="(.eqs) 이 단계 번호 또는 ## 제목부터(앞 단계는 건너뛴다)")
    r.add_argument("--replay", metavar="run:이름", help="(.eqs) 실행 기록을 그때 그대로 다시 — 단계마다 같음·다름(다르면 종료 코드 2)")
    r.add_argument("--project", "-p", metavar="폴더", help="(.eqs) 프로젝트 폴더(기본: 스크립트에서 위로 equion.toml을 찾는다)")
    r.add_argument("--json", action="store_true", help="(.eqs) 결과를 JSON으로")
    r.add_argument("--manifest-to", help=argparse.SUPPRESS)

    c = sub.add_parser("check", help="실행 없이 방정식 파일·스크립트·.equion 파일을 검사한다")
    c.add_argument("path", help="방정식 파일(.txt) · 스크립트(.py) · Equion 스크립트(.eqs) · .equion 파일(형식과 낡은 결과)")
    c.add_argument("--data", metavar="FILE", help="데이터 파일·워크파일 — 변수 존재와 결측 입력까지 검사")
    c.add_argument("--freq", choices=("Q", "M", "A"), help="주기(데이터가 없거나 추론이 안 될 때)")
    c.add_argument("--smpl", metavar="S:E", help="결측 입력을 볼 구간(기본: 데이터 전체)")
    c.add_argument("--json", action="store_true", help="결과를 JSON으로")
    c.add_argument("--strict", action="store_true", help="경고도 실패(종료 코드 3)로 본다(.equion이면 낡은 결과도)")
    c.add_argument("--set", dest="sets", action="append", default=[], metavar="이름=값", help="(.eqs) 매개변수도 검사")
    c.add_argument("--project", "-p", metavar="폴더", help="프로젝트 폴더(기본: 스크립트·지금 폴더에서 위로) — 상대 경로는 지금 폴더에서 없으면 이 폴더에서")

    i = sub.add_parser("info", help="데이터·워크파일·방정식 파일·보고서 폴더 요약(경로 없으면 실행 환경)")
    i.add_argument("path", nargs="?", help="경로")
    i.add_argument("--freq", choices=("Q", "M", "A"), help="데이터 주기(추론이 안 될 때)")
    i.add_argument("--all", action="store_true", help="시리즈별 마지막 관측까지")
    i.add_argument("--json", action="store_true", help="결과를 JSON으로")

    cv = sub.add_parser("convert", help="옛 저장 형식(.eqw·.mmw·.wt·레거시 pickle)과 데이터 파일을 .equion 파일로")
    cv.add_argument("src", help="원본: 워크파일 폴더(.eqw/·.mmw/) · .wt/ 번들 · 레거시 pickle 파일 · 데이터 파일(xlsx·csv)")
    cv.add_argument("dst", help="만들 파일(확장자가 없으면 .equion을 붙인다 — .eqw로 끝나면 옛 폴더). 있으면 덮지 않는다")
    cv.add_argument("--allow-pickle", action="store_true",
                    help="레거시 pickle을 연다(열 때 코드가 실행될 수 있음 — 믿을 수 있는 파일만)")
    cv.add_argument("--name", help="워크파일 이름")

    sn = sub.add_parser("snapshot", help="프로젝트 폴더의 지금 상태(자료 회차·모형)를 .equion 파일 하나로")
    sn.add_argument("path", help="만들 파일(파일.equion)")
    sn.add_argument("--project", "-p", default=".", metavar="폴더", help="프로젝트 폴더(기본: 지금 폴더)")
    sn.add_argument("--model", action="append", default=[], metavar="모형", help="넣을 모형(여러 번 — 기본: equion.toml [hs] model)")
    sn.add_argument("--title", metavar="글", help="파일 제목(기본: 프로젝트 이름 — 자료 회차)")
    sn.add_argument("--force", action="store_true", help="있는 파일을 덮는다")
    sn.add_argument("--json", action="store_true", help="결과를 JSON으로")

    n = sub.add_parser("new", help="새 .equion 파일 · 새 프로젝트 폴더(예시 데이터·방정식·스크립트)")
    n.add_argument("path", nargs="?", help="만들 .equion 파일(파일.equion) 또는 폴더 — .equion 은 빼도 된다: 자료에서 이름을 정한다"
                   "(예제 macro_q·macro_m·macro_a → 나라·월·연, 자료 파일 → 그 이름, 빈 파일 → 모형, 있으면 -2)")
    n.add_argument("--data", metavar="파일", help="(.equion) 자료 파일(xlsx·csv)에서 — 첫 열이 시점")
    n.add_argument("--example", metavar="이름", help="(.equion) 예제 자료에서(설명·단위 포함) — macro_q·macro_m·macro_a(가상 나라) · toy_q·toy_a·toy_m · klein_like")
    n.add_argument("--freq", choices=("Q", "M", "A"), help="(.equion) 자료 없이 만들 때 주기(또는 자료 주기를 직접)")
    n.add_argument("--start", metavar="기간", help="(.equion) 자료 없이 만들 때 처음 기간")
    n.add_argument("--end", metavar="기간", help="(.equion) 자료 없이 만들 때 끝 기간")
    n.add_argument("--title", metavar="글", help="(.equion) 제목")
    n.add_argument("--json", action="store_true", help="(.equion) 결과를 JSON으로")
    n.add_argument("--template", choices=("script", "project", "desk"), default=None,
                   help="(폴더) script: 스크립트 예시(기본) · project: 블록·모형 조립 프로젝트(equion.toml — 옛 이름 desk)")
    n.add_argument("--bare", action="store_true", help="(폴더) 예시 없이 빈 뼈대만(script)")
    n.add_argument("--force", action="store_true", help="있는 .equion 파일을 덮는다 · 비어 있지 않은 폴더에도 쓴다(같은 이름 파일을 덮음)")

    a = sub.add_parser("assemble", help="프로젝트의 모형을 조립해 검사한다(계산 없이 — 내생·외생·겹친 목표·모르는 변수)")
    a.add_argument("model", nargs="?", help="모형 또는 블록 이름(기본: equion.toml [hs] model)")
    a.add_argument("--project", "-p", default=".", metavar="폴더", help="프로젝트 폴더(기본: 지금 폴더)")
    a.add_argument("--json", action="store_true", help="결과를 JSON으로")

    mo = sub.add_parser("model", help="프로젝트의 모형 정의 — equion.toml의 [model.이름]을 더하거나 고친다")
    msub = mo.add_subparsers(dest="define_command", metavar="동작")
    msub.required = True
    md = msub.add_parser("define", help="모형을 더하거나 고친다(블록·끼울 모형·뺄 식·설명) — 준 것만 바꾼다")
    md.add_argument("name", help="모형 이름(없으면 새로 만든다)")
    md.add_argument("--blocks", metavar="블록들", help="블록 이름들(쉼표로 — 빈 글이면 지운다)")
    md.add_argument("--include", metavar="모형들", help="끼울 모형들(쉼표로)")
    md.add_argument("--exclude", metavar="식들", help="뺄 식들(블록:목표, 쉼표로 — 그 목표는 외생이 된다)")
    md.add_argument("--desc", metavar="글", help="설명")
    bl = sub.add_parser("block", help="프로젝트의 블록 — equion.toml의 [block]에 블록(방정식 파일 하나)을 더하거나 고친다")
    bsub = bl.add_subparsers(dest="define_command", metavar="동작")
    bsub.required = True
    bd = bsub.add_parser("define", help="블록을 더한다 — 파일이 없으면 빈 블록 파일을 함께 만든다")
    bd.add_argument("name", help="블록 이름")
    bd.add_argument("--file", metavar="파일", help="블록 파일(기본 EQUATIONS/<이름>.txt)")
    bd.add_argument("--desc", metavar="글", help="설명")
    ba = bsub.add_parser("add", help="블록에 식 한 줄을 더한다 — --from이면 그 식을 옮긴다(개별 식을 모형의 블록으로)")
    ba.add_argument("name", help="블록 이름")
    ba.add_argument("equation", metavar="식", help='식 한 줄(예: "M2 c Y RL" — # 뒤는 설명)')
    ba.add_argument("--desc", metavar="글", help="설명")
    ba.add_argument("--from", dest="from_part", metavar="블록:목표", help="이 식을 옮긴다(원래 줄과 채택표의 줄을 뺀다)")
    br = bsub.add_parser("remove", help="블록에서 식 한 줄을 뺀다(블록:목표) — 채택표의 그 줄도 함께")
    br.add_argument("part", metavar="블록:목표", help="뺄 식")
    gr = sub.add_parser("group", help="프로젝트의 묶음 — equion.toml의 [group](이름 붙인 시리즈 묶음 — 분석의 대상)")
    gsub = gr.add_subparsers(dest="group_command", metavar="동작")
    gsub.required = True
    gl = gsub.add_parser("list", help="묶음 목록")
    gd = gsub.add_parser("define", help="묶음을 더하거나 고친다(시리즈·설명·변환) — 준 것만 바꾼다")
    gd.add_argument("name", help="묶음 이름(영문으로 시작)")
    gd.add_argument("--series", metavar="시리즈들", help="시리즈 이름들(쉼표로 — 순서를 지킨다)")
    gd.add_argument("--desc", metavar="글", help="설명")
    gd.add_argument("--transform", metavar="함수", help="시리즈마다 씌울 변환(예: dlog — 빈 글이면 지움)")
    grm = gsub.add_parser("remove", help="묶음을 지운다(시리즈·기록은 그대로)")
    grm.add_argument("name", help="묶음 이름")
    for sp in (gl, gd, grm, ba, br):
        sp.add_argument("--project", "-p", default=".", metavar="폴더", help="프로젝트 폴더(기본: 지금 폴더)")
        sp.add_argument("--json", action="store_true", help="결과를 JSON으로")
    for sp in (md, bd):
        sp.add_argument("--project", "-p", default=".", metavar="폴더", help="프로젝트 폴더(기본: 지금 폴더)")
        sp.add_argument("--json", action="store_true", help="결과를 JSON으로")

    vw = sub.add_parser("view", help="프로젝트의 보기(VIEWS/*.toml) — 어느 시리즈를 어떤 모양으로 볼지")
    vsub = vw.add_subparsers(dest="view_command", metavar="동작")
    vsub.required = True
    vl = vsub.add_parser("list", help="저장한 보기 목록")
    vd = vsub.add_parser("define", help="보기를 더하거나 고친다(시리즈·보이기·제목·구간) — 준 것만 바꾼다")
    vd.add_argument("name", help="보기 이름(없으면 새로 만든다)")
    vd.add_argument("--series", metavar="시리즈들", help="시리즈 이름들(쉼표로)")
    vd.add_argument("--show", choices=("level", "qoq", "yoy", "annual", "diff"), help="보이기 — 수준·전기비·전년동기비·연간·기준선 대비")
    vd.add_argument("--title", metavar="글", help="제목")
    vd.add_argument("--range", metavar="S:E", help="구간(상대 기간 가능 — 2015Q1:last)")
    for sp in (vl, vd):
        sp.add_argument("--project", "-p", default=".", metavar="폴더", help="프로젝트 폴더(기본: 지금 폴더)")
        sp.add_argument("--json", action="store_true", help="결과를 JSON으로")

    ms = sub.add_parser("milestone", help="이정표 — 중요한 때의 정의·자료 회차·고정한 기록을 이름으로 묶어 두고, 지금과 견주고, 되돌린다")
    mssub = ms.add_subparsers(dest="milestone_command", metavar="동작")
    mssub.required = True
    msl = mssub.add_parser("list", help="이정표 목록")
    msm = mssub.add_parser("make", help="이정표를 만든다(work/milestones/이름/ — 정의 파일은 바꾸지 않는다)")
    msm.add_argument("name", metavar="이름")
    msm.add_argument("--note", metavar="글", help="메모(예: 11월 전망 확정)")
    mss = mssub.add_parser("show", help="이정표와 지금 — 바뀐 정의 파일과 차이, 자료 회차")
    mss.add_argument("name", metavar="이름")
    mss.add_argument("--diff", action="store_true", help="차이 글도 보인다")
    msr = mssub.add_parser("restore", help="정의를 이정표 때로 되돌린다(바뀜 기록에 남는다 — 그것도 되돌릴 수 있다)")
    msr.add_argument("name", metavar="이름")
    msr.add_argument("--file", action="append", dest="files", metavar="경로", help="이 파일만(여러 번)")
    bd = sub.add_parser("bundle", help="프로젝트 묶어 보내기(zip) · 묶음 열기 — 다른 PC로 옮길 때")
    bdsub = bd.add_subparsers(dest="bundle_command", metavar="동작")
    bdsub.required = True
    bdm = bdsub.add_parser("make", help="정의·노트·보고서·지금 자료 회차·남길 기록을 zip 하나로(원자료는 --raw일 때만)")
    bdm.add_argument("--out", metavar="파일", help="zip 경로(기본 exports/<프로젝트>_<날짜>.zip — 상대 경로는 프로젝트 폴더 기준)")
    bdm.add_argument("--raw", action="store_true", help="원자료(DATA/raw/)도 넣는다")
    bdm.add_argument("--records", choices=("keep", "all", "none"), default="keep", help="기록 — keep: 채택·고정·가리키는 것(기본) · all · none")
    bdo = bdsub.add_parser("open", help="묶음을 빈 폴더에 풀어 프로젝트로")
    bdo.add_argument("zip", metavar="묶음", help="묶음 파일(.zip)")
    bdo.add_argument("dest", metavar="폴더", help="풀 폴더(없거나 비어 있어야 한다)")
    for sp in (msl, msm, mss, msr, bdm):
        sp.add_argument("--project", "-p", default=".", metavar="폴더", help="프로젝트 폴더(기본: 지금 폴더)")
    for sp in (msl, msm, mss, msr, bdm, bdo):
        sp.add_argument("--json", action="store_true", help="결과를 JSON으로")

    sc = sub.add_parser("scenario", help="프로젝트의 시나리오(SCENARIOS/*.toml) — 목록·보기·쓰기·지우기(풀기는 equion sim)")
    scsub = sc.add_subparsers(dest="scenario_command", metavar="동작")
    scsub.required = True
    scl = scsub.add_parser("list", help="시나리오 목록")
    scs = scsub.add_parser("show", help="시나리오 하나 — 충격과 식 보정")
    scs.add_argument("name", metavar="이름")
    scd = scsub.add_parser("define", help="시나리오를 더하거나 고친다 — 준 것만 바꾸고, --shock·--addfactor를 주면 그 목록을 통째로 바꾼다")
    scd.add_argument("name", metavar="이름", help="시나리오 이름(없으면 새로)")
    scd.add_argument("--desc", metavar="글", help="설명(빈 글이면 지움)")
    scd.add_argument("--base", metavar="가정", help="가정 세트(ASSUMPTIONS/이름.csv)")
    scd.add_argument("--addfactors", metavar="보정항", help="보정항(ADDFACTORS/이름.toml)")
    scd.add_argument("--model", metavar="모형", help="풀 모형")
    scd.add_argument("--shock", action="append", metavar="변수=크기[%][@처음[:끝]]",
                     help="외생 충격 — POIL=+20%%(끝까지) · R=+0.5@start:start+3 · WY=-2%%@2026Q1:2026Q4 (여럿이면 거듭)")
    scd.add_argument("--addfactor", action="append", metavar="블록:목표=값[@처음[:끝]]", help="식 보정 — demand:CN=-0.2@start:start+3 (여럿이면 거듭)")
    scd.add_argument("--clear", action="store_true", help="충격과 식 보정을 모두 지우고 준 것만 둔다")
    scr = scsub.add_parser("remove", help="시나리오 파일을 지운다(바뀜 기록에 남는다 — 푼 기록은 그대로)")
    scr.add_argument("name", metavar="이름")
    for sp in (scl, scs, scd, scr):
        sp.add_argument("--project", "-p", default=".", metavar="폴더", help="프로젝트 폴더(기본: 지금 폴더)")
        sp.add_argument("--json", action="store_true", help="결과를 JSON으로")

    d = sub.add_parser("ident", help="프로젝트의 항등식을 보이거나(--check) 실측으로 계산해 견준다")
    d.add_argument("part", help="항등식 이름 블록:목표(예: demand:Y)")
    d.add_argument("--check", action="store_true", help="실측으로 좌변·우변을 계산해 견준다")
    d.add_argument("--range", metavar="S:E", help="검사 구간(기본: 자료 전체)")
    d.add_argument("--tol", type=float, default=1e-6, help="허용오차(|차이| ≤ tol·max(1,|좌변|), 기본 1e-6)")
    d.add_argument("--strict", action="store_true", help="어긋나면 실패(종료 코드 3)로 본다")
    d.add_argument("--project", "-p", default=".", metavar="폴더", help="프로젝트 폴더(기본: 지금 폴더)")
    d.add_argument("--json", action="store_true", help="결과를 JSON으로")

    da = sub.add_parser("data", help="프로젝트의 자료 회차 — 목록·원자료 넣기·만들기·바꾸기·차이·영향")
    dsub = da.add_subparsers(dest="data_command", metavar="동작")
    dsub.required = True

    def _common(sp):
        sp.add_argument("--project", "-p", default=".", metavar="폴더", help="프로젝트 폴더(기본: 지금 폴더)")
        sp.add_argument("--json", action="store_true", help="결과를 JSON으로")
        return sp

    _common(dsub.add_parser("list", help="자료 회차 목록(* 지금 회차)"))
    dad = _common(dsub.add_parser("add", help="원자료 파일을 DATA/raw/에 넣는다(받은 그대로 — --source로 출처를 그 파일로)"))
    dad.add_argument("file", help="넣을 파일(csv·xlsx — 엑셀 97-2003 .xls는 .xlsx로 저장해서)")
    dad.add_argument("--source", metavar="출처", help="series.toml의 [source.출처]가 이 파일을 읽게(틀이 맞을 때만)")
    dad.add_argument("--as", dest="as_name", metavar="이름", help="DATA/raw/에 둘 이름(기본: 파일 이름)")
    dad.add_argument("--note", metavar="메모", help="출처 메모(옆 파일 *.source.toml에)")
    db = _common(dsub.add_parser("build", help="원자료를 정의대로 읽어 새 자료 회차를 만든다(같은 내용이면 만들지 않음)"))
    db.add_argument("--use", action="store_true", help="만든 회차를 지금 회차로")
    db.add_argument("--inbox", choices=("ask", "auto", "no"), help="먼저 받은 원자료(DATA/raw/inbox/)를 출처와 짝지어 넣는다 — "
                    "ask: 터미널이면 파일마다 묻는다(아니면 auto) · auto: 짝이 하나이고 틀이 맞으면 넣는다")
    db.add_argument("--allow-shorter", action="store_true", help="지금 회차보다 짧은 자료(시리즈의 시작이 늦거나 끝이 이름)도 만든다 — "
                    "기본은 거절(지난 파일을 다시 받았거나 일부 기간만 든 파일)")
    _common(dsub.add_parser("inbox", help="받은 원자료(DATA/raw/inbox/) — 파일마다 짝지을 출처와 틀 검사(미리보기)"))

    def _frame(sp):
        sp.add_argument("--sheet", metavar="시트", help="엑셀의 시트(이름 또는 번호 — 기본 첫 시트)")
        sp.add_argument("--header-row", metavar="줄", help="열 이름이 있는 줄(1부터, 기본 1) — 여러 줄이면 3,4(이어 붙인 이름)")
        sp.add_argument("--unit-row", type=int, metavar="줄", help="단위가 있는 줄(없으면 생략)")
        sp.add_argument("--time-col", metavar="열", help="시점 열(이름·A·B… 또는 번호 — 기본 첫 열)")
        sp.add_argument("--missing", action="append", metavar="표시", help="결측으로 볼 글자(여러 번 — 예: --missing - --missing …)")
        sp.add_argument("--thousands", metavar="글자", help="천 단위 구분 글자(예: ,)")
        sp.add_argument("--freq", metavar="주기", help="원자료의 주기 Q·M·A(기본: 시점에서 읽는다)")
        sp.add_argument("--time-axis", choices=("rows", "columns"), help="시점이 행으로(rows, 기본) · 열로(columns — 줄마다 시리즈)")
        sp.add_argument("--time-row", type=int, metavar="줄", help="(columns) 시점이 적힌 줄(기본 1)")
        sp.add_argument("--name-col", metavar="열", help="(columns) 시리즈 이름 열(A·번호 — 여러 열이면 A,B)")
        sp.add_argument("--unit-col", metavar="열", help="(columns) 단위 열")
        return sp

    dpv = _frame(_common(dsub.add_parser("preview", help="원자료 파일을 미리 본다 — 읽은 그대로의 줄과 그 틀로 읽어 본 결과(쓰지 않는다)")))
    dpv.add_argument("file", help="원자료 파일(csv·xlsx)")
    dpv.add_argument("--rows", type=int, default=12, metavar="줄", help="읽은 그대로 보일 줄 수(기본 12)")
    dpv.add_argument("--column", metavar="열", help="이 열을 변환대로 만들어 본다(--convert·--seas와 함께)")
    dpv.add_argument("--convert", metavar="방법", help="주기 변환(mean·sum·last… · constant·linear·denton)")
    dpv.add_argument("--seas", metavar="방법", help="계절조정 stl·classical(승법은 stl:multiplicative)")
    ddf = _frame(_common(dsub.add_parser("define", help="자료 정의 쓰기 — series.toml에 출처(불러오기 틀)와 시리즈를 더하거나 고친다")))
    ddf.add_argument("source", help="출처 이름([source.이름] — 없으면 새로 만든다)")
    ddf.add_argument("--file", metavar="파일", help="원자료 파일(프로젝트 안 — 보통 DATA/raw/). 새 출처에는 꼭")
    ddf.add_argument("--desc", metavar="글", help="출처 설명")
    ddf.add_argument("--series", action="append", default=[], metavar="이름=열", help="시리즈를 그 열로(여러 번)")
    ddf.add_argument("--set", dest="sets", action="append", default=[], metavar="이름.키=값",
                     help="시리즈의 키(unit·desc·convert·denton·seas·scale·fill — 예: --set CN.unit=조원 --set CN.seas=stl:multiplicative)")
    ddf.add_argument("--replace", action="store_true", help="이미 있는 시리즈를 다른 열로 바꿔도 된다")
    du = _common(dsub.add_parser("use", help="지금 자료 회차를 바꾼다(equion.toml [data] vintage)"))
    du.add_argument("vintage", help="회차(equion data list)")
    for nm, hl in (("diff", "두 회차의 차이 — 새·없어진 시리즈, 새 기간·개정"),
                   ("impact", "회차를 바꾸면 영향받는 식·모형(다시 계산하지 않음)")):
        sp = _common(dsub.add_parser(nm, help=hl))
        sp.add_argument("a", nargs="?", help="앞 회차(기본: 지금 회차)")
        sp.add_argument("b", nargs="?", help="뒤 회차(기본: 가장 새 회차)")

    from .workcmds import add_parsers
    add_parsers(sub)
    from .ancmds import add_parsers as add_an_parsers
    add_an_parsers(sub)
    from .scriptcmds import add_parsers as add_script_parsers
    add_script_parsers(sub)

    gd = sub.add_parser("guide", help="Claude(AI)용 모형 작업 안내 · Claude Code 스킬 초안",
                        description="Equion 프로젝트에서 일하는 Claude가 먼저 읽는 안내(규칙·프로젝트 지도·명령·분석·판단 기준·보고 꼴)와 "
                                    "Claude Code 스킬 초안. 스킬은 --install로 시킬 때만 쓴다.")
    gd.add_argument("topic", nargs="?", choices=("claude", "skill", "docs"), default="claude",
                    help="claude: 모형 작업 안내(기본) · skill: 스킬 초안(SKILL.md) · docs: 함께 설치된 사람용 문서(사용설명서·따라하기)")
    gd.add_argument("name", nargs="?", metavar="문서",
                    help="(docs) 문서 이름 — manual · follow · follow-01-quarterly … (없으면 목록)")
    gd.add_argument("--path", action="store_true", help="파일 경로만 — Claude에게 '이 파일을 읽어'")
    gd.add_argument("--install", choices=("user", "project"),
                    help="(skill) 스킬 폴더에 쓴다 — user: ~/.claude/skills/equion/ · project: <프로젝트>/.claude/skills/equion/")
    gd.add_argument("--project", "-p", default=".", metavar="폴더", help="(--install project) 프로젝트 폴더")
    gd.add_argument("--force", action="store_true", help="(--install) 다른 내용의 스킬이 있어도 덮는다")
    sv = sub.add_parser("serve", help="작업 프로세스 — Lectern Studio 가 띄운다(JSON 한 줄씩, 규약 판 1~3)",
                        description="표준 입출력으로 JSON 한 줄씩 요청을 받아 .equion 파일을 읽고 고치는 작업 프로세스. "
                                    "Lectern Studio(와 옛 Lectern 의 Equion 탭)가 띄워 둔다 — 사람이 직접 칠 일은 드물다. 규약: docs/reference/protocol.md")
    sv.add_argument("folder", nargs="?", default=".", metavar="폴더", help="프로젝트 폴더(기본: 지금 폴더) — 경로는 모두 이 안만")
    sv.add_argument("--stdio", action="store_true", help="표준 입출력으로(지금은 이것만)")
    sv.add_argument("--who", default="lectern", choices=("lectern", "terminal", "claude"),
                    help="한 일 기록의 '누가'(기본 lectern)")

    lc = sub.add_parser("lectern", help="옛 Lectern(0.131~0.137)에 등록 — 사이드바에 Equion 탭(install · uninstall · status)",
                        description="설치된 Lectern의 설정 폴더(%APPDATA%\\Lectern\\addons\\equion.json)에 이 equion을 등록한다. "
                                    "Lectern(0.131~0.137)을 다시 켜면 사이드바에 Equion 탭이 보이고, 그 탭이 이 equion을 작업 프로세스로 띄운다. Lectern Studio 에는 equion 이 함께 들어 있어 등록하지 않는다.")
    lsub = lc.add_subparsers(dest="lectern_action", metavar="할 일", parser_class=type(p))
    lsub.required = True
    li = lsub.add_parser("install", help="등록(있으면 바꾼다)")
    li.add_argument("--exe", metavar="경로", help="등록할 equion 실행 파일(기본: 지금 도는 equion의 것)")
    li.add_argument("--tab", default="Equion", metavar="이름", help="탭 이름(기본 Equion, 20자까지)")
    li.add_argument("--no-check", action="store_true", help="실행 파일을 --version 으로 확인하지 않는다")
    li.add_argument("--if-under", metavar="폴더", help="이미 있는 등록이 이 폴더 안의 실행 파일의 것일 때만 판을 맞춘다 — 없으면 새로 등록하지 않는다(설치 파일이 쓴다)")
    lu = lsub.add_parser("uninstall", help="등록을 지운다(.equion 파일은 그대로)")
    lu.add_argument("--if-under", metavar="폴더", help="등록한 실행 파일이 이 폴더 안의 것일 때만 지운다(설치 파일의 제거가 쓴다)")
    lsub.add_parser("status", help="등록 상태 — 이 equion과 맞는지")
    for sp in (li, *[lsub.choices[n] for n in ("uninstall", "status")]):
        sp.add_argument("--json", action="store_true", help="결과를 JSON으로")
    return p


def cmd_serve(args) -> int:
    if not args.stdio:
        fail("serve는 --stdio로만 띄웁니다: equion serve --stdio 폴더")
        return EXIT_INPUT
    from .serve import serve_stdio
    return serve_stdio(args.folder, who=args.who)


# ---------------------------------------------------------------------------
# run
# ---------------------------------------------------------------------------
def _parse_sets(items, params_file):
    params = {}
    if params_file:
        with open(params_file, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("--params 파일은 JSON 객체({이름: 값})여야 합니다")
        params.update(data)
    for it in items:
        if "=" not in it:
            raise ValueError(f"--set 형식은 이름=값 입니다: {it!r}")
        k, v = it.split("=", 1)
        k = k.strip()
        if not k.isidentifier():
            raise ValueError(f"--set 이름이 올바르지 않습니다: {k!r}")
        params[k] = v
    return params


def _check_run_id(rid: str):
    """--run-id는 보고서 폴더(--out) 안의 폴더 이름 하나 — 경로 구분자·'..'·절대 경로는 받지 않는다."""
    if (not rid.strip() or rid.strip() in (".", "..") or any(ch in rid for ch in '/\\:*?"<>|')
            or os.path.isabs(rid)):
        raise ValueError(f"--run-id는 폴더 이름 하나여야 합니다(경로·'..'·빈 값·특수문자 불가): {rid!r}")


def _formats(text: str):
    from .report import ALL_FORMATS
    fs = tuple(dict.fromkeys(f.strip().lower() for f in text.split(",") if f.strip()))
    if not fs:
        raise ValueError(f"--format이 비었습니다 (가능: {', '.join(ALL_FORMATS)})")
    bad = [f for f in fs if f not in ALL_FORMATS]
    if bad:
        raise ValueError(f"알 수 없는 형식: {', '.join(bad)} (가능: {', '.join(ALL_FORMATS)})")
    return fs


def _summary_line(res, report_path=None) -> str:
    c = res.solve_counts()
    parts = [f"[equion] {STATUS_KO.get(res.status, res.status)} · {res.elapsed:.1f}초"]
    if res.record.solves:
        parts.append(f"풀이 {len(res.record.solves)}회(정상 {c['ok']} · 일부식 제외 {c['partial']} · "
                     f"실패대체 {c['fallback']} · 실패 {c['failed']})")
    if res.unused_params():
        parts.append(f"쓰이지 않은 --set: {', '.join(res.unused_params())}")
    if report_path:
        parts.append(f"보고서 {report_path}")
    parts.append(f"종료 코드 {res.exit_code}")
    return " · ".join(parts)


def _reexec_with_threads(n: int, argv) -> int:
    env = dict(os.environ)
    for k in _THREAD_ENV:
        env[k] = str(n)
    env["EQUION_THREADS"] = str(n)
    return subprocess.call([sys.executable, "-m", "equion", *argv], env=env)


def _strip_watch_args(argv):
    out, skip = [], False
    for a in argv:
        if skip:
            skip = False
            continue
        if a == "--watch":
            continue
        if a == "--interval":
            skip = True
            continue
        if a.startswith("--interval="):
            continue
        out.append(a)
    return out


def _with_manifest(argv, path):
    """하위 실행에 --manifest-to를 붙인다(스크립트 인자 구분자 -- 앞에)."""
    if "--" in argv:
        k = argv.index("--")
        return [*argv[:k], "--manifest-to", path, *argv[k:]]
    return [*argv, "--manifest-to", path]


def _rel(path):
    try:
        return os.path.relpath(path)
    except ValueError:  # Windows: 다른 드라이브
        return path


def _mtimes(paths):
    out = {}
    for p in paths:
        try:
            if os.path.isdir(p):
                out[p] = max([os.path.getmtime(os.path.join(r, f)) for r, _, fs in os.walk(p) for f in fs] or [0])
            else:
                out[p] = os.path.getmtime(p)
        except OSError:
            out[p] = None
    return out


def watch(argv, script: str, interval: float = 1.0, max_runs: int = None) -> int:
    """스크립트를 하위 프로세스로 실행하고, 스크립트·읽은 입력 파일이 바뀌면 다시 실행한다."""
    child = _strip_watch_args(argv)
    code, runs = EXIT_OK, 0
    try:
        while True:
            fd, mf = tempfile.mkstemp(prefix="equion-", suffix=".json")
            os.close(fd)
            try:
                code = subprocess.call([sys.executable, "-m", "equion", *_with_manifest(child, mf)])
                watched = [os.path.abspath(script)]
                try:
                    with open(mf, encoding="utf-8") as f:
                        watched += [os.path.abspath(d["path"]) for d in json.load(f).get("inputs", [])]
                except (OSError, ValueError):
                    pass
            finally:
                os.unlink(mf)
            runs += 1
            if max_runs is not None and runs >= max_runs:
                return code
            watched = list(dict.fromkeys(watched))
            print(f"[watch] 파일 {len(watched)}개를 지켜보는 중 — 바뀌면 다시 실행합니다 (Ctrl+C로 끝)", flush=True)
            before = _mtimes(watched)
            while True:
                time.sleep(interval)
                now = _mtimes(watched)
                changed = [p for p in watched if now.get(p) != before.get(p)]
                if changed:
                    rel = ", ".join(_rel(p) for p in changed[:3])
                    print(f"\n[watch] {datetime.now():%H:%M:%S} 바뀜: {rel} → 다시 실행", flush=True)
                    break
    except KeyboardInterrupt:
        print("\n[watch] 끝", flush=True)
        return code


def cmd_run(args, argv, script_args) -> int:
    from . import report, runner

    if args.threads is not None:
        if args.threads < 1:
            fail(f"--threads는 1 이상이어야 합니다")
            return EXIT_INPUT
        if os.environ.get("EQUION_THREADS") != str(args.threads):
            return _reexec_with_threads(args.threads, argv)
    if args.replay or (args.script and args.script.lower().endswith(".eqs")):
        from .scriptcmds import cmd_run_eqs
        return cmd_run_eqs(args, argv, script_args)
    if not args.script:
        fail(f"실행할 스크립트가 필요합니다(.py · .eqs) — 실행 기록을 다시 하려면 --replay run:이름")
        return EXIT_INPUT
    eqs_only = [f for f, v in (("--from", args.from_step), ("-p", args.project), ("--json", args.json)) if v]
    if eqs_only:
        fail(f"{', '.join(eqs_only)}는 Equion 스크립트(.eqs)에서만 씁니다")
        return EXIT_INPUT
    if not os.path.isfile(args.script):
        fail(f"스크립트가 없습니다: {args.script}")
        return EXIT_INPUT
    if not args.script.lower().endswith(".py"):
        fail(f"스크립트는 .py 또는 .eqs 파일이어야 합니다: {args.script}")
        return EXIT_INPUT
    try:
        params = _parse_sets(args.sets, args.params)
        formats = _formats(args.format)
        smpl = normalize_smpl(args.smpl)
        if args.run_id is not None:
            _check_run_id(args.run_id)
        if args.interval is not None and not args.interval > 0:
            raise ValueError(f"--interval은 0보다 커야 합니다(받은 값 {args.interval})")
    except (OSError, ValueError) as e:
        fail(f"{e}")
        return EXIT_INPUT
    if args.watch:
        if args.interactive:
            fail(f"--watch와 -i는 함께 쓸 수 없습니다")
            return EXIT_INPUT
        return watch(argv, args.script, args.interval)

    if args.dry_run:
        from .check import check_script
        rep = check_script(args.script)
        print(rep.text())
        print(f"매개변수(--set): {params or '(없음)'} · 기본 표본: {smpl or '(스크립트가 정함)'} · "
              f"보고서: {'만들지 않음' if args.no_report else os.path.join(args.out, args.run_id or '<날짜-시각_이름>')}"
              f" · 형식: {','.join(formats)}")
        return EXIT_OK if rep.ok else EXIT_SCRIPT

    verbosity = 0 if args.quiet else (2 if args.verbose else 1)
    opts = RunOptions(script=args.script, params=params, smpl=smpl, out=args.out, run_id=args.run_id,
                      formats=formats, report=not args.no_report, plotlyjs=args.plotlyjs, fail_on=args.fail_on,
                      verbosity=verbosity, log=args.log, script_args=list(script_args), argv=[PROG, *argv],
                      redact=args.redact)
    res = runner.run_script(opts)

    report_path = None
    if opts.report:
        stem = os.path.splitext(os.path.basename(args.script))[0]
        run_id = args.run_id or f"{res.started:%Y%m%d-%H%M%S}_{stem}"
        try:
            d = report.prepare_dir(args.out, run_id, explicit=bool(args.run_id))
            res.report_dir = d
            report.write_report(res, d)
            with open(os.path.join(args.out, "LATEST"), "w", encoding="utf-8") as f:
                f.write(os.path.basename(d) + "\n")
            report_path = os.path.join(d, "report.html" if "html" in formats else "manifest.json")
        except Exception as e:  # noqa: BLE001 — 보고서 실패가 스크립트 결과를 가리지 않게
            print(f"{PROG}: 보고서를 쓰지 못했습니다: {type(e).__name__}: {e}", file=sys.stderr)
            if res.exit_code == EXIT_OK:
                res.exit_code = EXIT_SCRIPT
    if args.manifest_to:
        report._write_json(args.manifest_to, report.safe_manifest(res))
    if args.log:
        os.makedirs(os.path.dirname(os.path.abspath(args.log)), exist_ok=True)   # logs/처럼 아직 없는 폴더도
        with open(args.log, "w", encoding="utf-8") as f:
            f.write(report.scrub(res.log, report.collect_secrets(res)))
    print(_summary_line(res, report_path), file=sys.stderr if res.exit_code else sys.stdout)

    if args.interactive:
        import code
        ns = res.namespace
        banner = (f"Equion 대화창 — 스크립트 {args.script}의 변수가 들어 있습니다 "
                  f"(종료: exit() 또는 Ctrl+D)")
        try:
            code.interact(banner=banner, local=ns, exitmsg="")
        except SystemExit:
            pass
    return res.exit_code


# ---------------------------------------------------------------------------
# check / info / new
# ---------------------------------------------------------------------------
def cmd_check(args) -> int:
    if args.path.lower().endswith(".eqs"):
        from .scriptcmds import cmd_check_eqs
        return cmd_check_eqs(args)
    if args.path.lower().endswith(".equion"):
        from ..workfile.eqfile import check_file, check_text
        if not os.path.isfile(args.path):
            fail(f"파일이 없습니다: {args.path}")
            return EXIT_INPUT
        rep = check_file(args.path)
        print(json.dumps(rep, ensure_ascii=False, indent=2) if args.json else check_text(rep))
        return EXIT_INPUT if not rep["ok"] or (args.strict and rep["stale"]) else EXIT_OK
    from .check import check_path
    path, data = args.path, args.data
    root = _project_root(args.project)
    if root:                      # 프로젝트 안(또는 -p): 상대 경로는 지금 폴더에서 먼저, 없으면 프로젝트 폴더에서
        from ..projects.project import resolve_path
        path = path if os.path.exists(path) else resolve_path(root, path, inside_only=False, fallback=True)
        data = data if not data or os.path.exists(data) else resolve_path(root, data, inside_only=False, fallback=True)
    elif args.project:
        fail(f"프로젝트(equion.toml)를 찾지 못했습니다: {args.project}")
        return EXIT_INPUT
    try:
        rep = check_path(path, data=data, freq=args.freq, smpl=args.smpl)
    except Exception as e:  # noqa: BLE001 — 파일 없음·데이터 읽기 실패
        fail(f"{e}")
        return EXIT_INPUT
    print(json.dumps(rep.to_dict(), ensure_ascii=False, indent=2) if args.json else rep.text())
    failed = not rep.ok or (args.strict and rep.issues)
    return EXIT_INPUT if failed else EXIT_OK


def _project_root(project=None, start: str = "."):
    """-p 폴더, 아니면 지금 폴더에서 위로 찾은 프로젝트 폴더 — 없으면 None."""
    from ..projects.config import ProjectError, find_config
    try:
        return os.path.dirname(find_config(project or start))
    except ProjectError:
        return None


def cmd_info(args) -> int:
    from .info import describe, to_text
    try:
        info = describe(args.path, freq=args.freq, show_all=args.all)
    except Exception as e:  # noqa: BLE001
        fail(f"{e}")
        return EXIT_INPUT
    print(json.dumps(info, ensure_ascii=False, indent=2, default=str) if args.json else to_text(info))
    return EXIT_OK


def cmd_convert(args) -> int:
    from .convert import convert
    try:
        out = convert(args.src, args.dst, allow_pickle=args.allow_pickle, name=args.name)
    except Exception as e:  # noqa: BLE001 — 파일 없음·pickle 거부·형식 오류
        fail(f"{e}")
        return EXIT_INPUT
    print(f"변환 완료: {args.src} → {out}")
    return EXIT_OK


def cmd_snapshot(args) -> int:
    """equion snapshot 파일.equion -p 프로젝트 — 프로젝트의 지금 상태를 파일 하나로(D69)."""
    from ..projects import ProjectError
    from ..workfile import actions as A
    try:
        p = _open_project(args.project)
        res = A.snapshot(p, args.path, models=args.model, title=args.title, force=args.force)
    except (ProjectError, A.ActionError, KeyError, ValueError) as e:
        fail(f"{e.args[0] if isinstance(e, KeyError) else e}")
        return EXIT_INPUT
    if args.json:
        print(json.dumps({"ok": True, "action": "snapshot", "changed": True, **res.data}, ensure_ascii=False, indent=2, default=str))
    else:
        sys.stdout.write(res.md)
    return EXIT_OK


def cmd_guide(args) -> int:
    from .. import help as guide
    if args.name and args.topic != "docs":
        fail(f"문서 이름은 docs에만: equion guide docs {args.name}")
        return EXIT_INPUT
    if args.topic == "docs":
        if args.install:
            fail("--install은 스킬에만: equion guide skill --install user")
            return EXIT_INPUT
        if args.path:
            print(guide.docs_dir())
            return EXIT_OK
        try:
            if args.name:
                print(guide.doc_text(args.name))
                return EXIT_OK
            items = guide.docs()
        except (KeyError, FileNotFoundError) as e:
            fail(str(e.args[0]) if isinstance(e, KeyError) and e.args else str(e))
            return EXIT_INPUT
        print("# 함께 설치된 문서\n\n표 1. 문서\n\n| 묶음 | 이름 | 제목 |\n|---|---|---|")
        for d in items:
            print(f"| {guide.GROUPS.get(d.get('group'), '')} | {d['file'][:-3]} | {d['title']} |")
        print("\n읽기: `equion guide docs 이름` — Lectern Studio 에서는 사용설명서(F1)의 11장과 분석 공간의 '설명서'")
        return EXIT_OK
    if args.install:
        if args.topic != "skill":
            fail(f"--install은 스킬에만: equion guide skill --install user")
            return EXIT_INPUT
        try:
            dst = guide.install_skill(args.install, project=args.project, force=args.force)
        except (FileExistsError, ValueError, OSError) as e:
            fail(f"{e}")
            return EXIT_INPUT
        print(f"[guide skill] {dst} — Claude Code를 다시 열면 스킬 equion이 보입니다")
        return EXIT_OK
    if args.path:
        print(guide.SKILL if args.topic == "skill" else guide.GUIDE)
        return EXIT_OK
    print(guide.skill_text() if args.topic == "skill" else guide.guide_text())
    return EXIT_OK


def cmd_new(args) -> int:
    if not args.path:                                     # 이름을 빼면 자료에서 (Lectern 의 새 파일 폼과 같은 규칙 — D74)
        from . import ui as U
        src = "example" if args.example else "data" if args.data else "empty" if (args.freq or args.start or args.end) else None
        if src is None or args.template or args.bare:
            fail("만들 .equion 파일이나 폴더 이름을 주세요 — 예: equion new 나라.equion --example macro_q · "
                 "equion new --example macro_q(이름은 자료에서) · equion new demo(예시 프로젝트 폴더)")
            return EXIT_INPUT
        stem = U.stem_for(src, example=args.example, data=args.data)
        args.path = U.suggest_name(os.getcwd(), "", stem) + ".equion"
    if args.path.lower().endswith(".equion"):
        if args.template or args.bare:
            fail("--template·--bare는 폴더에서만 씁니다 — .equion 파일은 --data 또는 --freq·--start·--end")
            return EXIT_INPUT
        from .filecmds import cmd_new_file
        return cmd_new_file(args)
    if any(getattr(args, k) for k in ("data", "example", "freq", "start", "end", "title")):
        fail("--data·--example·--freq·--start·--end·--title은 .equion 파일을 만들 때 씁니다(예: equion new 분석.equion --data 자료.csv)")
        return EXIT_INPUT
    args.template = args.template or "script"
    from .new import create_project
    prj = None
    try:
        if args.template in ("project", "desk"):
            if args.bare:
                raise ValueError("--bare는 --template script에서만 씁니다")
            from ..projects import Project, ProjectError
            from ..workfile.output import verbose
            old = verbose()
            verbose(0)
            try:
                prj = Project.create(args.path, force=args.force)
            except ProjectError as e:
                raise ValueError(str(e)) from None
            finally:
                verbose(old)
            files = prj.created_files
        else:
            files = create_project(args.path, bare=args.bare, force=args.force)
    except (OSError, FileExistsError, ValueError) as e:
        fail(f"{e}")
        return EXIT_INPUT
    print(f"새 프로젝트 {args.path}:")
    for f in files:
        print(f"  {f}")
    if prj is not None:
        print(f"자료 회차 {prj.vintage}를 만들어 지금 회차로 정했습니다(work/data/{prj.vintage}/)")
        print(f"\n다음:\n  cd {args.path}\n  equion assemble main")
    elif not args.bare:
        print(f"\n다음:\n  cd {args.path}\n  equion run scripts/main.py")
    return EXIT_OK


# ---------------------------------------------------------------------------
# 프로젝트: assemble / ident
# ---------------------------------------------------------------------------
def _open_project(path):
    from ..projects import Project
    return Project.open(path)


def _summary_quiet(fn):
    """명령의 결과 글만 보이게 — 실행하는 동안 요약 줄(자료 열기 등)을 감추고 끝나면 되돌린다."""
    def wrapped(*args, **kwargs):
        from ..workfile.output import verbose
        old = verbose()
        verbose(0)
        try:
            return fn(*args, **kwargs)
        finally:
            verbose(old)
    return wrapped


@_summary_quiet
def cmd_assemble(args) -> int:
    from ..projects import ProjectError
    try:
        p = _open_project(args.project)
        rep = p.assemble(args.model)
    except (ProjectError, KeyError) as e:
        fail(f"{e.args[0] if isinstance(e, KeyError) else e}")
        return EXIT_INPUT
    print(json.dumps(rep.to_dict(), ensure_ascii=False, indent=2) if args.json else rep.text())
    return EXIT_OK if rep.ok else EXIT_INPUT


@_summary_quiet
def cmd_view(args) -> int:
    """equion view list · equion view define — 보기(VIEWS/*.toml)."""
    from ..projects import ProjectError
    from ..work.store import detect_who
    try:
        p = _open_project(args.project)
        if args.view_command == "list":
            rows = p.views()
            out = rows if args.json else (f"[view list] {p.name} — 보기 {len(rows)}" + "".join(
                f"\n  {v['name']:<14} {v['show']:<7} {', '.join(v['series'])}" + (f"  — {v['title']}" if v["title"] else "") for v in rows))
        else:
            res = p.view_define(args.name, series=args.series, show=args.show, title=args.title, range=args.range,
                                who=detect_who("terminal"), command=_cmdline(_ARGV))
            out = res.to_dict() if args.json else res.text()
    except (ProjectError, KeyError, ValueError) as e:
        fail(f"{e.args[0] if isinstance(e, KeyError) else e}")
        return EXIT_INPUT
    print(json.dumps(out, ensure_ascii=False, indent=2) if args.json else out)
    return EXIT_OK


@_summary_quiet
def _ms_data_notes(p, name):
    from ..projects.milestones import data_notes
    try:
        return data_notes(p, name)
    except Exception:  # noqa: BLE001 — 알림을 못 만들어도 되돌리기 결과는 보인다
        return []


def cmd_milestone(args) -> int:
    """equion milestone list · make · show · restore — 이정표."""
    from ..projects import ProjectError
    from ..work.store import detect_who
    try:
        p = _open_project(args.project)
        act = args.milestone_command
        if act == "list":
            rows = p.milestones()
            out = rows if args.json else (f"[milestone list] {p.name} — 이정표 {len(rows)}" + "".join(
                f"\n  {r['name']:<16} {r['created'][:16]} · 자료 {r['vintage'] or '-'} · 정의 {r['files']} · 기록 {len(r['records'])}"
                + (f"  — {r['note']}" if r["note"] else "") for r in rows))
        elif act == "make":
            m = p.milestone_make(args.name, note=args.note, who=detect_who("terminal"))
            out = m.to_dict() if args.json else m.text()
        elif act == "show":
            d = p.milestone_diff(args.name)
            out = d.to_dict() if args.json else d.text() + (("\n" + d.diff) if args.diff and d.diff else "")
        else:
            ch = p.milestone_restore(args.name, files=args.files, who=detect_who("terminal"), command=_cmdline(_ARGV))
            notes = (getattr(ch, "notes", None) if ch else None) or _ms_data_notes(p, args.name)   # 자료 회차·원자료를 어떻게 했나
            out = ({"change": ch.id if ch else None, "data": notes} if args.json else
                   (f"[milestone restore] {args.name} — 정의 파일 {len(ch.files)}개를 그때로\n  바뀜 기록  {ch.id}" if ch else
                    f"[milestone restore] {args.name} — 지금과 같습니다(바꾼 것 없음)")
                   + "".join(f"\n  자료   {x}" for x in notes))
    except (ProjectError, KeyError, ValueError) as e:
        fail(f"{e.args[0] if isinstance(e, KeyError) else e}")
        return EXIT_INPUT
    print(json.dumps(out, ensure_ascii=False, indent=2) if args.json else out)
    return EXIT_OK


@_summary_quiet
def cmd_bundle(args) -> int:
    """equion bundle make · open — 프로젝트 묶어 보내기 · 묶음 열기."""
    from ..projects import Project, ProjectError
    from ..work.store import detect_who
    try:
        if args.bundle_command == "make":
            p = _open_project(args.project)
            out = args.out                 # 만드는 파일의 상대 경로는 프로젝트 폴더 기준(export --xlsx와 같다)
            if out and not os.path.isabs(out):
                out = os.path.join(p.root, out)
            res = p.bundle(out=out, raw=args.raw, records=args.records, who=detect_who("terminal"))
            out = res.to_dict() if args.json else res.text()
        else:
            q = Project.from_bundle(args.zip, args.dest)
            out = ({"path": q.root, "project": q.name, "vintage": q.vintage} if args.json else
                   f"[bundle open] {q.root} — 프로젝트 {q.name} · 자료 회차 {q.vintage or '(자료 파일)'}\n  다음   cd {q.root} · equion assemble")
    except (ProjectError, KeyError, ValueError, OSError) as e:
        fail(f"{e.args[0] if isinstance(e, KeyError) else e}")
        return EXIT_INPUT
    print(json.dumps(out, ensure_ascii=False, indent=2) if args.json else out)
    return EXIT_OK


@_summary_quiet
def cmd_scenario(args) -> int:
    """equion scenario list · show · define · remove — 시나리오(SCENARIOS/*.toml)."""
    from ..projects import ProjectError
    from ..projects.scenarios import addfactor_word, shock_word
    from ..work.store import detect_who
    try:
        p = _open_project(args.project)
        act = args.scenario_command
        if act == "list":
            rows = p.scenarios()
            out = rows if args.json else (f"[scenario list] {p.name} — 시나리오 {len(rows)}" + "".join(
                f"\n  {r['name']:<14} " + (f"읽지 못함 — {r['error']}" if r.get("error") else
                                           " · ".join([shock_word(dict(s, **{('pct' if s['kind'] == 'pct' else 'value'): s['value']})) for s in r["shocks"]]
                                                      + [addfactor_word(a) for a in r["addfactor"]]) + (f"  — {r['desc']}" if r["desc"] else ""))
                for r in rows))
        elif act == "show":
            row = next((r for r in p.scenarios() if r["name"] == args.name), None)
            if row is None:
                raise ProjectError(f"시나리오가 없습니다: SCENARIOS/{args.name}.toml")
            if row.get("error"):
                raise ProjectError(row["error"])
            out = row if args.json else "\n".join(
                [f"[scenario] {row['file']}" + (f" — {row['desc']}" if row["desc"] else ""),
                 f"  가정 세트 {row['base'] or '(기준선과 같음)'} · 보정항 {row['addfactors'] or '-'} · 모형 {row['model'] or '(기본)'}"]
                + [f"  충격   {s['var']} {s['value']:+g}{'%' if s['kind'] == 'pct' else ''} · {s['from']}~{s['to']}" for s in row["shocks"]]
                + [f"  식 보정 {a['eq']} {a['value']:+g} · {a['from']}~{a['to']}" for a in row["addfactor"]])
        elif act == "remove":
            res = p.scenario_remove(args.name, who=detect_who("terminal"), command=_cmdline(_ARGV))
            out = res.to_dict() if args.json else res.text()
        else:
            shocks = [] if args.clear and not args.shock else args.shock
            addf = [] if args.clear and not args.addfactor else args.addfactor
            res = p.scenario_define(args.name, desc=args.desc, base=args.base, addfactors=args.addfactors, model=args.model,
                                    shocks=shocks, addfactor=addf, who=detect_who("terminal"), command=_cmdline(_ARGV))
            out = res.to_dict() if args.json else res.text()
    except (ProjectError, KeyError, ValueError) as e:
        fail(f"{e.args[0] if isinstance(e, KeyError) else e}")
        return EXIT_INPUT
    print(json.dumps(out, ensure_ascii=False, indent=2) if args.json else out)
    return EXIT_OK


@_summary_quiet
def cmd_define(args) -> int:
    """equion model define · equion block define — 설정(equion.toml)의 모형·블록을 쓴다."""
    from ..projects import ProjectError
    from ..work.store import detect_who
    try:
        p = _open_project(args.project)
        who, cmdline = detect_who("terminal"), _cmdline(_ARGV)
        if args.command == "model":
            res = p.model_define(args.name, blocks=args.blocks, include=args.include, exclude=args.exclude, desc=args.desc,
                                 who=who, command=cmdline)
        elif args.define_command == "add":
            res = p.part_add(args.name, args.equation, desc=args.desc, from_part=args.from_part, who=who, command=cmdline)
        elif args.define_command == "remove":
            res = p.part_remove(args.part, who=who, command=cmdline)
        else:
            res = p.block_define(args.name, file=args.file, desc=args.desc, who=who, command=cmdline)
    except (ProjectError, KeyError, ValueError) as e:
        fail(f"{e.args[0] if isinstance(e, KeyError) else e}")
        return EXIT_INPUT
    text = res.summary() if hasattr(res, "summary") else res.text()
    print(json.dumps(res.to_dict(), ensure_ascii=False, indent=2) if args.json else text)
    return EXIT_OK


@_summary_quiet
def cmd_group(args) -> int:
    """equion group list · define · remove — 묶음(equion.toml [group])."""
    from ..projects import ProjectError
    from ..work.store import detect_who
    try:
        p = _open_project(args.project)
        if args.group_command == "list":
            rows = [{"name": g.name, "series": list(g.series), "desc": g.desc, "transform": g.transform} for g in p.config.groups.values()]
            out = rows if args.json else (f"[group list] {p.name} — 묶음 {len(rows)}" + "".join(
                f"\n  {r['name']:<12} {', '.join(r['series'])}" + (f"  ({r['transform']})" if r["transform"] else "") + (f"  — {r['desc']}" if r["desc"] else "")
                for r in rows))
        elif args.group_command == "define":
            res = p.group_define(args.name, series=args.series, desc=args.desc, transform=args.transform,
                                 who=detect_who("terminal"), command=_cmdline(_ARGV))
            out = res.to_dict() if args.json else res.text()
        else:
            res = p.group_remove(args.name, who=detect_who("terminal"), command=_cmdline(_ARGV))
            out = res.to_dict() if args.json else res.text()
    except (ProjectError, KeyError, ValueError) as e:
        fail(f"{e.args[0] if isinstance(e, KeyError) else e}")
        return EXIT_INPUT
    print(json.dumps(out, ensure_ascii=False, indent=2) if args.json else out)
    return EXIT_OK


@_summary_quiet
def cmd_ident(args) -> int:
    from ..projects import ProjectError
    try:
        p = _open_project(args.project)
        part = p.part(args.part)
        if part.kind != "identity":
            raise ValueError(f"{part.id} — 항등식이 아니라 추정식입니다: {part.text}")
        if not args.check:
            info = {"part": part.id, "where": part.where, "text": part.text, "desc": part.desc,
                    "used_by": p.used_by(part.id)}
            if args.json:
                print(json.dumps(info, ensure_ascii=False, indent=2))
            else:
                print(f"[ident {part.id}] {part.text}   ({part.where})"
                      + (f"\n  설명   {part.desc}" if part.desc else "")
                      + f"\n  쓰는 곳  {', '.join(info['used_by']) or '없음'}"
                      + "\n  실측으로 검사: --check")
            return EXIT_OK
        start = end = None
        if args.range:
            if ":" not in args.range:
                raise ValueError(f"--range는 시작:끝 꼴입니다: {args.range!r}")
            start, end = [t.strip() or None for t in args.range.split(":", 1)]
        res = p.ident(part.id, start=start, end=end, tol=args.tol)
    except (ProjectError, KeyError, ValueError) as e:
        fail(f"{e.args[0] if isinstance(e, KeyError) else e}")
        return EXIT_INPUT
    print(json.dumps(res.to_dict(), ensure_ascii=False, indent=2) if args.json else res.text())
    return EXIT_INPUT if (args.strict and not res.ok) else EXIT_OK


def _data_list_text(name, rows, current=None) -> str:
    gone = (f"\n  ! 지금 회차 {current}의 폴더(work/data/{current}/)가 없습니다 — 다른 회차로 바꾸거나(equion data use <회차>) "
            "다시 만드세요(equion data build --use — 새 이름의 회차가 된다)") if current and not any(r["current"] for r in rows) else ""
    if not rows:
        return f"[data list] {name}: 자료 회차 없음 — equion data build" + gone
    L = [f"[data list] {name}: 자료 회차 {len(rows)}"]
    for r in rows:
        span = "~".join(r["span"]) if r.get("span") else ""
        L.append(f"  {'*' if r['current'] else ' '} {r['id']:<12} {r.get('created') or '':<20} {span:<16} "
                 f"시리즈 {r.get('n_series')}")
    return "\n".join(L) + gone


@_summary_quiet
def cmd_data(args) -> int:
    from ..projects import ProjectError
    try:
        p = _open_project(args.project)
        act = args.data_command
        code = EXIT_OK
        from ..work.store import detect_who
        who, cmdline = detect_who("terminal"), _cmdline(_ARGV)
        if act == "list":
            rows = p.data_list()
            out = rows if args.json else _data_list_text(p.name, rows, p.vintage)
        elif act == "add":
            res = p.data_add(args.file, source=args.source, as_name=args.as_name, note=args.note, who=who,
                             command=cmdline)
            out = res.to_dict() if args.json else res.text()
            code = EXIT_INPUT if res.problems else EXIT_OK
        elif act == "build":
            tty = args.inbox == "ask" and _interactive()
            res = p.data_build(use=args.use, inbox=args.inbox, ask=_ask_inbox if tty else None, who=who, command=cmdline,
                               allow_shorter=args.allow_shorter)
            d = res.to_dict()
            d["current"] = p.vintage
            note = ("\n  (터미널이 아니라 묻지 않았습니다 — 짝이 하나이고 틀이 맞는 파일만 넣음)"
                    if args.inbox == "ask" and not tty and res.inbox else "")
            out = d if args.json else res.text() + note + (f"\n  지금 회차 {p.vintage}" if args.use else
                                                           ("" if res.id == p.vintage else
                                                            f"\n  다음   equion data use {res.id}"))
        elif act == "inbox":
            items = p.data_inbox()
            out = [x.to_dict() for x in items] if args.json else (
                f"[data inbox] 받은 원자료 {len(items)} — DATA/raw/inbox/" + "".join(f"\n  {x.text()}" for x in items)
                + ("\n  넣기   스크립트의 자료 단계(예: equion run FLOWS/monthly.eqs) — 따로 넣으려면 equion data build --inbox ask --use"
                   if items else ""))
            code = EXIT_OK if all(x.ok for x in items) else EXIT_INPUT
        elif act == "preview":
            frame = dict(sheet=args.sheet, header_row=args.header_row, unit_row=args.unit_row, time_col=args.time_col,
                         missing=args.missing, thousands=args.thousands, freq=args.freq, time_axis=args.time_axis,
                         time_row=args.time_row, name_col=args.name_col, unit_col=args.unit_col)
            one = ({"column": args.column, **({"convert": args.convert} if args.convert else {}),
                    **({"seas": args.seas} if args.seas else {})} if args.column else None)
            res = p.data_preview(args.file, rows=args.rows, series=one, **frame)
            out = res.to_dict() if args.json else res.text()
            code = EXIT_OK if res.ok else EXIT_INPUT
        elif act == "define":
            series = {}
            for item in args.series:
                name, eq, col = item.partition("=")
                if not eq or not name.strip() or not col.strip():
                    raise ProjectError(f"--series {item!r} — 이름=열 꼴")
                series[name.strip()] = {"column": col.strip()}
            for item in args.sets:
                left, eq, value = item.partition("=")
                name, dot, key = left.partition(".")
                if not eq or not dot or name.strip() not in series:
                    raise ProjectError(f"--set {item!r} — 이름.키=값 꼴이고, 이름은 --series로 준 시리즈여야 합니다")
                series[name.strip()][key.strip()] = value
            res = p.data_define(args.source, file=args.file, sheet=args.sheet, header_row=args.header_row, unit_row=args.unit_row,
                                time_col=args.time_col, missing=args.missing, thousands=args.thousands, freq=args.freq,
                                desc=args.desc, series=series or None, replace=args.replace, who=who, command=cmdline,
                                time_axis=args.time_axis, time_row=args.time_row, name_col=args.name_col, unit_col=args.unit_col)
            out = res.to_dict() if args.json else res.text()
        elif act == "use":
            old = p.data_use(args.vintage, who=who, command=cmdline)
            from ..projects.vintage import move_notes
            warn = move_notes(p.root, old, p.vintage)       # 더 옛 회차·짧은 회차로 — 하라는 대로 하되 알린다
            out = ({"vintage": p.vintage, "previous": old, "warnings": warn} if args.json else
                   f"[data use] 지금 자료 회차 {p.vintage}" + (f" (전: {old})" if old and old != p.vintage else "")
                   + "".join(f"\n  ! {w}" for w in warn))
        elif act == "diff":
            res = p.data_diff(args.a, args.b)
            out = res.to_dict() if args.json else res.text()
        else:  # impact
            res = p.data_impact(args.a, args.b)
            out = res.to_dict() if args.json else res.text()
    except (ProjectError, KeyError, ValueError) as e:
        from ..projects.vintage import ShorterError
        if isinstance(e, ShorterError):          # 사람이 확인할 일 — 스크립트에서는 그 단계를 '!'로 남기고 이어 간다
            from .errors import soft
            soft(str(e).splitlines()[-1].strip(" -") if "\n" in str(e) else str(e))
        fail(f"{e.args[0] if isinstance(e, KeyError) else e}")
        return EXIT_INPUT
    print(json.dumps(out, ensure_ascii=False, indent=2) if args.json else out)
    return code


def _interactive() -> bool:
    """사람에게 물을 수 있나 — 표준입력이 콘솔(터미널)일 때만. Windows의 NUL·파이프(자동화·Claude의 터미널)·재연(EQUION_NO_ASK)은 아니다."""
    if os.environ.get("EQUION_NO_ASK") == "1" or os.environ.get("CI"):
        return False
    s = sys.__stdin__
    try:
        if s is None or not s.isatty():
            return False
        if os.name == "nt":                        # NUL도 isatty()가 참 — 콘솔인지 콘솔 모드로 본다
            import ctypes
            import msvcrt
            mode = ctypes.c_uint32()
            return bool(ctypes.windll.kernel32.GetConsoleMode(msvcrt.get_osfhandle(s.fileno()), ctypes.byref(mode)))
        return True
    except (OSError, ValueError, AttributeError):
        return False


def _ask_inbox(item) -> bool:
    """받은 파일 하나를 넣을지 터미널에서 묻는다(출력이 갈무리되어도 터미널로)."""
    err, inp = sys.__stderr__, sys.__stdin__
    err.write(f"[data build] {item.text()} — 넣을까요? [Y/n] ")
    err.flush()
    ans = (inp.readline() or "").strip().lower()
    return ans in ("", "y", "yes", "예", "네", "ㅇ")


def _cmdline(argv) -> str:
    """기록에 적을 명령(equion …) — 묶어 보내도 이 PC의 경로가 남지 않게, 프로젝트 고르기(-p 폴더)는 빼고 절대 경로는
    지금 폴더 기준(밖이면 파일 이름만)으로 적는다."""
    import shlex
    from ..registry import names_project
    words, skip = [], False
    toks = list(argv)
    for i, t in enumerate(toks):
        if skip:
            skip = False
            continue
        if t in ("-p", "--project") or (names_project(t) and "=" not in t and not (t.startswith("-p") and len(t) > 2)):
            skip = True
            continue
        if names_project(t):
            continue
        words.append(_scrub_path(t))
    return "equion " + shlex.join(words)


def _scrub_path(t: str) -> str:
    """낱말이 절대 경로(또는 --opt=절대 경로)면 지금 폴더 기준으로 — 밖이면 '…/파일 이름'."""
    import re
    head, eq, val = t.partition("=") if t.startswith("--") else ("", "", t)
    target = val if (eq or not head) else t
    if not (os.path.isabs(target) or re.match(r"^[A-Za-z]:[\\/]", target)):
        return t
    here = os.path.abspath(".")
    full = os.path.abspath(target)
    try:
        inside = os.path.commonpath([os.path.normcase(full), os.path.normcase(here)]) == os.path.normcase(here)
    except ValueError:
        inside = False
    new = os.path.relpath(full, here).replace(os.sep, "/") if inside else "…/" + os.path.basename(full.rstrip("\\/"))
    return f"{head}={new}" if eq else new


def _chosen_encoding() -> bool:
    """사람이 출력 인코딩을 정했나 — PYTHONIOENCODING의 인코딩(`:오류 처리`만 준 것은 아님) 또는 UTF-8 모드(PYTHONUTF8=1 · -X utf8).

    Python이 환경 변수를 읽지 않을 때(-I·-E — Windows 설치본의 실행기가 -I로 띄운다)는 PYTHONIOENCODING이 있어도 정하지 않은 것이다:
    그 값은 스트림에 닿지 않았으니, 정한 것으로 보면 파이프로 나가는 출력이 시스템 코드 페이지(cp949)로 남는다 (0.11.1에서 고침)."""
    env = "" if sys.flags.ignore_environment else os.environ.get("PYTHONIOENCODING", "")
    return bool(env.split(":", 1)[0].strip()) or bool(sys.flags.utf8_mode)


def _safe_streams():
    """표준출력·오류의 인코딩을 정한다.

    - Windows에서 콘솔이 아닌 곳(파이프·파일 — Claude Code의 셸, 자동화, `> 파일`)으로 나가고 사람이 인코딩을 정하지 않았으면
      UTF-8로 쓴다. 정하지 않으면 Python이 시스템 코드 페이지(한국어 Windows는 cp949)를 써서 UTF-8로 읽는 쪽에서 글자가 깨진다.
      Python 3.15부터는 이것이 기본이다(PEP 686). Windows 콘솔은 그대로(이미 유니코드로 쓴다).
    - 사람이 UTF-8이 아닌 인코딩을 정했으면(PYTHONIOENCODING=cp949 등) 그대로 두고, 그 인코딩에 없는 문자(cp949의 '—',
      cp1252의 한글 등)만 \\uXXXX로 쓴다 — 출력 때문에 실행이 멈추지 않게."""
    import codecs
    chosen = _chosen_encoding()
    for stream in (sys.stdout, sys.stderr):
        try:
            if codecs.lookup(stream.encoding or "ascii").name == "utf-8":
                continue
            if os.name == "nt" and not chosen and not stream.isatty():
                stream.reconfigure(encoding="utf-8", errors="backslashreplace")
            else:
                stream.reconfigure(errors="backslashreplace")
        except (AttributeError, LookupError, ValueError, OSError):  # 바꿀 수 없는 스트림(테스트용 StringIO 등)
            pass


def main(argv=None) -> int:
    """명령줄 진입점 — 종료 코드를 돌려준다. `--json`이면 오류도 JSON 하나(equion.cli.errors)."""
    from . import errors
    from ..workfile.output import verbose
    argv = list(sys.argv[1:] if argv is None else argv)
    old, old_soft, old_v = errors.JSON, errors.SOFT, verbose()
    errors.JSON = "--json" in (argv[:argv.index("--")] if "--" in argv else argv)
    errors.SOFT = []
    if errors.JSON:                     # --json이면 표준출력은 JSON 하나 — 자료를 열 때의 요약 줄([pj] 열기 …)도 감춘다
        verbose(0)
    try:
        return _main(argv)
    except KeyboardInterrupt:
        return errors.fail("중단했습니다(Ctrl+C)", EXIT_INTERRUPT) if errors.JSON else EXIT_INTERRUPT
    except Exception as e:  # noqa: BLE001 — 예상 못 한 오류: --json이면 JSON으로, 아니면 트레이스백 그대로
        busy = errors.busy_text(e)          # 다른 프로그램이 파일을 쥐고 있음·다른 명령이 고치는 중 — 버그가 아니라 입력 오류(3)
        if busy:
            return errors.fail(busy, EXIT_INPUT)
        if not errors.JSON:
            raise
        return errors.internal(e)
    finally:
        errors.LAST_SOFT = list(errors.SOFT or [])
        errors.JSON, errors.SOFT = old, old_soft
        verbose(old_v)


def _main(argv) -> int:
    _safe_streams()
    script_args = []
    if "--" in argv:
        k = argv.index("--")
        argv, script_args = argv[:k], argv[k + 1:]
    global _ARGV
    _ARGV = list(argv)
    if argv and argv[0].lower().endswith(".equion") and not argv[0].startswith("-"):
        from .filecmds import main_file           # equion 파일.equion 동작 … (D68 F2)
        return main_file(argv)
    parser = build_parser()
    if not argv:
        parser.print_help()
        return EXIT_OK
    try:
        args = parser.parse_args(argv)
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else EXIT_INPUT
    if args.command == "run":
        return cmd_run(args, argv + (["--", *script_args] if script_args else []), script_args)
    if script_args:
        fail(f"'--' 뒤 인자는 run에서만 쓸 수 있습니다")
        return EXIT_INPUT
    try:
        if args.command == "check":
            return cmd_check(args)
        if args.command == "info":
            return cmd_info(args)
        if args.command == "new":
            return cmd_new(args)
        if args.command == "guide":
            return cmd_guide(args)
        if args.command == "serve":
            return cmd_serve(args)
        if args.command == "lectern":
            from .lectern import cmd_lectern
            return cmd_lectern(args)
        if args.command == "convert":
            return cmd_convert(args)
        if args.command == "snapshot":
            return cmd_snapshot(args)
        if args.command == "assemble":
            return cmd_assemble(args)
        if args.command == "ident":
            return cmd_ident(args)
        if args.command in ("model", "block"):
            return cmd_define(args)
        if args.command == "view":
            return cmd_view(args)
        if args.command == "scenario":
            return cmd_scenario(args)
        if args.command == "milestone":
            return cmd_milestone(args)
        if args.command == "bundle":
            return cmd_bundle(args)
        if args.command == "group":
            return cmd_group(args)
        if args.command == "data":
            return cmd_data(args)
        from .workcmds import COMMANDS, dispatch
        if args.command in COMMANDS:
            return dispatch(args, _cmdline(argv))
        from . import ancmds
        if args.command in ancmds.COMMANDS:
            return ancmds.dispatch(args, _cmdline(argv))
        from . import scriptcmds
        if args.command in scriptcmds.COMMANDS:
            return scriptcmds.dispatch(args, _cmdline(argv))
    except KeyboardInterrupt:
        return EXIT_INTERRUPT
    parser.print_help()
    return EXIT_OK
