#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""파일 명령 — `equion 파일.equion 동작 …` (D68 F2).

동작과 선택지는 `equion.workfile.actions`의 등록에서 만든다(명령줄·Lectern 폼·Claude용 안내가 같은 것을 본다). 결과는 md(기본 —
사람·AI가 그대로 읽는 Lectern 문서 모양) 또는 `--json`(사전 하나). 종료 코드: 0 성공 · 3 입력 오류(없는 이름·틀린 식·형식 문제 ·
다른 쪽이 고치는 중) · 1 예상 못 한 오류.
"""

import argparse
import json
import os
import sys

from .ancmds import _esc                  # 도움말의 % 를 argparse 가 서식으로 읽지 않게 (충격 '+10%@…')
from .errors import fail
from .runner import EXIT_INPUT, EXIT_OK


def _parser(fname: str) -> argparse.ArgumentParser:
    from ..workfile import actions as A
    from .commands import _Parser               # 사용법 오류도 입력 오류(3) · --json이면 JSON 하나
    p = _Parser(prog=f"equion {A.file_word(fname)}", description="`.equion` 파일 하나를 대상으로 하는 동작 — 보기·자료·추정·모형·메모",
                                formatter_class=argparse.RawDescriptionHelpFormatter,
                                epilog="예:\n  " + "\n  ".join(a.example for a in A.actions() if a.example))
    sub = p.add_subparsers(dest="action", metavar="동작", parser_class=_Parser)
    for a in A.actions():
        if a.name == "an":
            _an_parser(sub, a, _Parser)
            continue
        sp = sub.add_parser(a.name, help=_esc(f"{a.label} — {a.help}" + (" (파일을 고친다)" if a.changes else "")),
                            description=a.help + (f"\n\n예: {a.example}" if a.example else ""),
                            formatter_class=argparse.RawDescriptionHelpFormatter)
        for g in a.args:
            kw = {"help": _esc(g.help), "metavar": g.metavar or g.name}
            if g.nargs:
                kw["nargs"] = g.nargs
            sp.add_argument(g.name, **kw)
        for o in a.options:
            flag = "--" + o.name.replace("_", "-")
            if o.type == "bool":
                sp.add_argument(flag, dest=o.name, action="store_true", help=_esc(o.help))
            elif o.type == "list":
                sp.add_argument(flag, dest=o.name, action="append", default=[], metavar=o.metavar or "값", help=_esc(o.help))
            elif o.type == "choice":
                sp.add_argument(flag, dest=o.name, choices=o.choices, default=o.default, help=_esc(o.help))
            elif o.type == "int":
                sp.add_argument(flag, dest=o.name, type=int, default=o.default, metavar=o.metavar or "N", help=_esc(o.help))
            else:
                sp.add_argument(flag, dest=o.name, default=o.default, metavar=o.metavar or "값", help=_esc(o.help))
        sp.add_argument("--json", action="store_true", help="결과를 JSON으로")
        sp.add_argument("--charts", action="store_true", help="md에 차트(vega-lite) 블록을 넣는다(기본: 한 줄로 — Lectern Studio 에서 보인다)")
        _cite_out(sp)
    return p


def _cite_out(p) -> None:
    p.add_argument("--cite", action="store_true", help="보고서에 옮길 때 — 표·차트마다 자료 줄을 단다(차트도 넣는다). Lectern Studio 가 나중에 그 표가 낡았는지 알린다")
    p.add_argument("--out", metavar="파일.md", help="결과를 화면 대신 이 파일에 쓴다(UTF-8 — PowerShell 의 > 는 한글을 깨뜨린다). 이미 있으면 --force")
    p.add_argument("--force", action="store_true", help="--out 의 파일이 이미 있어도 바꿔 쓴다")


def _an_parser(sub, a, parser_class):
    """`an <분석> <대상…>` — 분석마다 선택지를 등록부(D37)에서."""
    from .. import registry as reg
    from ..workfile import actions as A
    from .ancmds import _add_option, _esc
    sp = sub.add_parser("an", help=_esc(f"{a.label} — {a.help}"), description=a.help + f"\n\n예: {a.example}",
                        formatter_class=argparse.RawDescriptionHelpFormatter)
    asub = sp.add_subparsers(dest="analysis", metavar="분석", parser_class=parser_class)
    for name in A.file_analyses():
        x = reg.get(name)
        ap = asub.add_parser(name, help=_esc(f"{x.label} — {x.results}"), description=_esc(x.help))
        ap.add_argument("target", nargs="+", metavar="대상",
                        help=" · ".join(reg.TARGET_KO[t] for t in x.targets if t in ("series", "group", "expr", "model")))
        for o in x.options:
            _add_option(ap, o)
        if x.smpl:
            ap.add_argument("--smpl", metavar="S:E", help="표본(상대 기간 가능 — 1990Q1:last)")
        ap.add_argument("--keep", metavar="이름", help="결과를 이 이름으로 이 파일에 남긴다(파일을 고친다) — " + ("그 객체와 식으로" if name in ("var", "vecm", "ecm") else "메모로"))
        ap.add_argument("--json", action="store_true", help="결과를 JSON으로")
        ap.add_argument("--charts", action="store_true", help="md에 차트(vega-lite) 블록을 넣는다")
        _cite_out(ap)


def main_file(argv) -> int:
    """`equion 파일.equion 동작 …` — argv[0]이 파일."""
    from ..formula.parser import DSLError
    from ..work.lock import FileBusy, ProjectBusy
    from ..workfile import actions as A
    from ..workfile import eqfile
    path, rest = argv[0], list(argv[1:])
    fname = os.path.basename(path)
    p = _parser(fname)
    if not rest:
        rest = ["show"]
    if rest[0] in ("-h", "--help"):
        p.print_help()
        return EXIT_OK
    try:
        args = p.parse_args(rest)
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else EXIT_INPUT
    if args.action is None:
        p.print_help()
        return EXIT_INPUT
    a = A.get(args.action)
    if a.name == "an":
        from .. import registry as reg
        if not getattr(args, "analysis", None):
            return fail(f"분석을 고르세요 — equion {A.file_word(fname)} an --help", EXIT_INPUT)
        x = reg.get(args.analysis)
        pos = {"analysis": args.analysis, "target": args.target}
        opts = {"smpl": getattr(args, "smpl", None), "keep": args.keep,
                "options": {o.name: getattr(args, o.name) for o in x.options if getattr(args, o.name) is not None}}
    else:
        pos = {g.name: getattr(args, g.name) for g in a.args}
        opts = {o.name: getattr(args, o.name) for o in a.options}
    why = _out_problem(args.out, args.force, path) if args.out is not None else ""
    if why:                                     # 파일을 고치기 전에 — 고친 뒤에 쓰지 못하면 결과만 잃는다
        return fail(why, EXIT_INPUT)
    try:
        res = A.run_action(path, a.name, pos, opts, charts=args.charts or args.cite)
        text = _sourced(path, res) if args.cite and not args.json else res.md
    except KeyError as e:                       # str(KeyError)는 따옴표로 싸인다 — 글만
        return fail(e.args[0] if e.args else str(e), EXIT_INPUT)
    except (A.ActionError, eqfile.EquionFileError, DSLError, FileNotFoundError, ProjectBusy, FileBusy) as e:
        return fail(str(e), EXIT_INPUT)
    except ValueError as e:                     # 엔진의 입력 오류(없는 변수·관측 부족·틀린 기간 …)
        return fail(str(e), EXIT_INPUT)
    if args.json:
        text = json.dumps({"ok": True, "action": a.name, "file": fname, "changed": res.changed, **res.data},
                          ensure_ascii=False, indent=2, default=str) + "\n"
    if args.out is None:
        sys.stdout.write(text)
        return EXIT_OK
    try:
        _write_out(args.out, text)
    except OSError as e:
        return fail(f"결과를 {args.out} 에 쓰지 못했습니다: {e.strerror or e}" + (f" — {fname} 은 이미 고쳤습니다" if res.changed else ""), EXIT_INPUT)
    lead = f"{res.summary} — " if res.summary else ""
    print(json.dumps({"ok": True, "action": a.name, "file": fname, "changed": res.changed, "out": args.out}, ensure_ascii=False) if args.json
          else f"{lead}결과를 {args.out} 에 썼습니다.")
    return EXIT_OK


def _out_problem(out: str, force: bool, path: str) -> str:
    """--out 의 파일에 쓸 수 있나 — 쓸 수 있으면 ''."""
    if not out.strip():
        return "--out 에 파일 이름을 주세요(예: --out 결과.md)"
    if os.path.isdir(out):
        return f"{out} 은(는) 폴더입니다 — 파일 이름까지 주세요(예: {os.path.join(out, '결과.md')})"
    if out.lower().endswith(".equion") or (os.path.exists(path) and os.path.exists(out) and os.path.samefile(path, out)):
        return "작업 파일(.equion)에는 결과를 쓰지 않습니다 — 다른 이름을 주세요(예: --out 결과.md)"
    folder = os.path.dirname(os.path.abspath(out))
    if not os.path.isdir(folder):
        return f"폴더가 없습니다: {folder}"
    if os.path.exists(out) and not force:
        return f"{out} 이(가) 이미 있습니다 — 다른 이름을 주거나, 바꿔 쓰려면 --force"
    return ""


def _write_out(out: str, text: str) -> None:
    """옆에 쓰고 옮긴다 — 쓰다 멈추어도 앞의 파일이 남게."""
    from ..workfile.runtime import record_output
    tmp = f"{out}.tmp-{os.getpid()}"
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.replace(tmp, out)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    record_output(out, "result")


def _sourced(path: str, res) -> str:
    """결과의 표·차트마다 자료 줄 — 보고서에 그대로 옮길 글. 경로는 지금 폴더(프로젝트의 맨 위)에서 본 것이다."""
    import shlex
    from ..reporting.sources import with_sources
    from ..workfile import eqfile
    wf = eqfile.read(path)
    try:
        rel = os.path.relpath(os.path.abspath(path)).replace("\\", "/")
    except ValueError:                          # 다른 드라이브
        rel = ".."
    outside = rel == ".." or rel.startswith("../")
    view = res.view or (None if res.changed else res.command)
    looks = []
    if view and not outside:
        now = res.md if view == res.command else _look(wf, path, view)
        looks = [(view, now)] if now else []
    if outside:
        print("equion: 알림: 파일이 지금 폴더 밖이라 자료 글만 달았습니다 — 문서가 있는 프로젝트의 맨 위 폴더에서 치면 Lectern Studio 가 이어 봅니다", file=sys.stderr)
    known = {c.lower() for c in wf.data.columns} | set(wf._objects)
    names = []
    for w in shlex.split(view or res.command)[1:]:
        if w.lower() in known and w not in names:
            names.append(w)
    shown = [f"{' · '.join(names[:2])} 외 {len(names) - 2}"] if len(names) > 3 else names
    return with_sources(res.md, " · ".join([os.path.basename(path), *shown]), rel, wf._source["revision"], looks) + "\n"


def _look(wf, path: str, view: str):
    """보기 명령의 결과 글 — 볼 수 없으면 None(그 표는 자료 글만 단다)."""
    from ..workfile import actions as A
    from . import quick as Q
    try:
        action, args, opts = Q.parse(view, os.path.basename(path), wf=wf)
        return A.view_action(wf, path, action, args, opts, who="terminal").md
    except (ValueError, KeyError):
        return None


def cmd_new_file(args) -> int:
    """`equion new 파일.equion [--data 자료] [--freq Q --start 2000Q1 --end 2030Q4] [--title 글] [--force]`."""
    from ..workfile import actions as A
    from ..workfile import eqfile
    try:
        res = A.new_file(args.path, data=args.data, freq=args.freq, start=args.start, end=args.end, title=args.title,
                         force=args.force, example=args.example)
    except (A.ActionError, eqfile.EquionFileError, FileNotFoundError, ValueError) as e:
        return fail(str(e), EXIT_INPUT)
    if getattr(args, "json", False):
        print(json.dumps({"ok": True, "action": "new", "file": os.path.basename(args.path), "changed": True, **res.data},
                         ensure_ascii=False, indent=2, default=str))
    else:
        sys.stdout.write(res.md)
    return EXIT_OK
