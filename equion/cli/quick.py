#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""빠른 실행 줄 (D76) — Lectern 의 Equion 메인 화면 맨 아래 명령 줄(화면 너비의 한 줄 입력)에 친 글 → 그 화면의 파일에 파일 동작 하나.

문법은 equion 자신의 명령 그대로다(`equion 파일.equion` 뒤에 칠 것). 다른 프로그램의 명령 문법(EViews 의 .prg 같은 것)은 받지 않는다(D13).
줄이기 셋만 더한다:

- `이름 = 식` · `series 이름 = 식` · `genr 이름 = 식` → `genr "이름 = 식"` (예: `YD = Y - T`)
- `ls·tsls·nls·gmm·liml·wls 이름 식…` → `est 이름 "식…" --method …` (예: `ls eq1 dlog(CP) c dlog(Y)`) — 이름을 빼면(식이 바로 오면)
  목표변수로 지은 이름(`eq_cp`, 있으면 `eq_cp2`)
- 마지막 자리가 식·글인 동작은 따옴표 없이 친 나머지를 한 덩어리로(예: `est eq1 CP c Y` · `memo m1 소비가 늘었다`)

`?`·`도움말` 은 이 글을 표로 보인다(`? est` 면 그 동작의 설명서). 친 줄은 터미널과 같은 길(run)로 돌고, 파일을 고치면 '한 일'에 그 명령으로 남는다.
치는 동안의 제안 · 흐린 글자 · 지금 칠 것의 설명은 `complete`, 기록은 `history` — 무엇을 제안할지는 동작 등록과 파일을 아는 여기서 정하고 화면은 그리기만 한다.
"""

import argparse
import contextlib
import io
import re
from typing import List, Tuple

HELP_WORDS = ("?", "help", "도움말", "h")
METHODS = ("ls", "tsls", "nls", "gmm", "liml", "wls")
_ASSIGN = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=(?!=)\s*(\S.*)$")
_CELL_VALUE = re.compile(r"^(NA|[+-]?[\d.,]+)\s*@\s*\d{4}\S*$", re.I)
JOIN_KINDS = ("equation", "expr", "text")
KEEP_HELP = "결과를 이 이름으로 파일에 남긴다 — 메모로(var · vecm · ecm 은 그 객체와 식으로)"
PLACEHOLDER = "빠른 실행 — 예: YD = Y - T · ls eq1 dlog(CP) c dlog(Y) · an granger Y CP · ? 도움말"


def _words(text: str) -> List[str]:
    from .ui import split_words
    return split_words(text)


def _join_tail(action, words: List[str]) -> List[str]:
    """자리 인자보다 낱말이 많고 마지막 자리가 식·글이면, 남는 낱말을 마지막 자리 하나로 잇는다(따옴표 없이 친 식)."""
    pos_end = next((i for i, w in enumerate(words) if w.startswith("--")), len(words))
    pos, rest = words[:pos_end], words[pos_end:]
    args = action.args
    if not args or args[-1].nargs is not None or args[-1].kind not in JOIN_KINDS:
        return words
    k = len(args)
    if len(pos) > k:
        pos = pos[:k - 1] + [" ".join(pos[k - 1:])]
    return pos + rest


def _spec_starts(words: List[str]) -> bool:
    """est 의 이름 자리 뒤가 곧 식의 둘째 항인가 — `ls CP c Y`(상수항 c) · `ls CP = c(1) + …`(NLS) 꼴이면 이름을 뺀 것."""
    return len(words) >= 3 and (words[2].lower() == "c" or words[2].startswith("=") or words[1].endswith("="))


def _eq_name(target: str, wf=None) -> str:
    from .objects import _ident, _unique
    head = re.split(r"[\s=]", target.strip(), maxsplit=1)[0]
    names = [m[1] for m in re.finditer(r"([A-Za-z_][A-Za-z0-9_]*)\s*(\((?!\s*[-+]?\d))?", head) if not m[2]]   # 함수 이름(dlog( …)은 빼고 · 시차 CP(-1)은 변수
    base = "eq_" + _ident(names[0] if names else head).lower()
    return _unique(wf, base) if wf is not None else base


def parse(text: str, fname: str = "파일.equion", wf=None) -> Tuple[str, dict, dict]:
    """한 줄 → (동작, 인자, 선택지). 틀리면 ActionError(무엇이 틀렸고 어떻게 치는지). wf 를 주면 이름을 뺀 식에 겹치지 않는 이름을 짓는다."""
    from ..workfile import actions as A
    from .filecmds import _parser
    line = str(text or "").strip()
    if line.lower().startswith("equion "):
        line = line[7:].strip()
    if not line:
        raise A.ActionError("빈 줄입니다 — ? 를 치면 쓸 수 있는 꼴이 나옵니다")
    words = _words(line)
    if words and words[0].lower().endswith(".equion"):
        raise A.ActionError("파일 이름은 빼고 칩니다 — 빠른 실행 줄은 지금 연 파일에 합니다")
    head = words[0].lower() if words else ""
    m = _ASSIGN.match(line)
    if head in ("series", "genr") and _ASSIGN.match(line.split(None, 1)[1] if len(words) > 1 else ""):
        words = ["genr", line.split(None, 1)[1].strip()]
        head = "genr"
    elif head in METHODS + ("est",) and head not in A.ACTIONS or head == "est":
        method = None if head == "est" else head
        opts_w = [w for w in words[1:] if w.startswith("--")]
        if any(w.startswith("--") for w in opts_w):
            i = next(i for i, w in enumerate(words) if w.startswith("--"))
            body, opts_w = words[1:i], words[i:]
        else:
            body = words[1:]
        if (len(body) >= 2 and _spec_starts(["x"] + body)) or (len(body) == 1 and (" " in body[0] or "=" in body[0])):
            body = [_eq_name(body[0], wf)] + body          # 이름을 뺐다(따옴표로 묶은 식 하나도) — 목표변수로 짓는다
        if len(body) < 2:
            raise A.ActionError(f"{head} 이름 식 — 예: {head} eq1 CP c Y (이름을 빼면 eq_목표변수)")
        words = ["est", body[0], " ".join(body[1:])] + opts_w + (["--method", method] if method else [])
        head = "est"
    elif head not in A.ACTIONS:
        if m and _CELL_VALUE.match(m[2]):                  # 'CP = 812.3@2019Q4' — 식이 아니라 칸 하나
            raise A.ActionError(f"값 하나를 고치려면 edit 를 앞에 칩니다 — edit {m[1]}={re.sub(r'\s+', '', m[2])}")
        if m:
            words = ["genr", f"{m[1]} = {m[2].strip()}"]
            head = "genr"
        else:
            raise A.ActionError(f"모르는 명령입니다: {words[0]} — 동작({', '.join(list(A.ACTIONS)[:12])} …) · 이름 = 식 · "
                                "ls 이름 식 꼴로 칩니다(? 를 치면 표)")
    a = A.get(head)
    if head not in ("an", "est"):
        words = [words[0]] + _join_tail(a, words[1:])
    p = _parser(fname)
    err = io.StringIO()
    try:
        with contextlib.redirect_stderr(err):
            ns = p.parse_args(words)
    except SystemExit:
        msg = [ln for ln in err.getvalue().splitlines() if ln.strip()]
        why = msg[-1] if msg else "명령을 읽지 못했습니다"
        why = re.sub(r"^equion \S+ ?\S*: (오류|error): ", "", why)
        raise A.ActionError(f"{why} — 꼴: {a.example.split(' ', 2)[-1] if a.example else head}") from None
    if getattr(ns, "out", None) is not None:
        raise A.ActionError("--out 은 터미널에서만 씁니다 — 여기서는 결과가 화면에 보이고, 보고서에는 결과 제목 오른쪽의 '문서로 보내기…' 로 옮깁니다")
    if head == "an":
        from .. import registry as reg
        if not getattr(ns, "analysis", None):
            raise A.ActionError("분석을 고르세요 — 예: an granger Y CP")
        x = reg.get(ns.analysis)
        args = {"analysis": ns.analysis, "target": ns.target}
        opts = {"smpl": getattr(ns, "smpl", None), "keep": ns.keep,
                "options": {o.name: getattr(ns, o.name) for o in x.options if getattr(ns, o.name) is not None}}
        opts = {k: v for k, v in opts.items() if v not in (None, {}, [])}
    else:
        args = {g.name: getattr(ns, g.name) for g in a.args if getattr(ns, g.name) is not None}
        d = a.defaults()
        opts = {o.name: getattr(ns, o.name) for o in a.options
                if o.type != "dict" and getattr(ns, o.name) is not None and getattr(ns, o.name) != d.get(o.name)}
    return head, args, opts


def help_md() -> str:
    """`?` 의 글 — 빠른 실행 줄에 칠 수 있는 꼴."""
    from ..workfile import actions as A
    rows = [("이름 = 식", "시리즈 만들기(genr)", "YD = Y - T"),
            ("series 이름 = 식", "같은 일(genr)", "series YD = Y - T"),
            ("ls 이름 식", "식 추정(OLS — tsls·nls·gmm·liml·wls 도)", "ls eq1 dlog(CP) c dlog(Y) dlog(CP(-1))"),
            ("ls 식", "이름을 빼면 eq_목표변수", "ls CP c Y"),
            ("an 분석 대상…", "분석(단위근·상관·Granger·VAR …)", "an granger dlog(Y) dlog(CP) --lags 4")]
    for name in ("show", "series", "edit", "smpl", "group", "seas", "wald", "model", "solve", "solution", "scenario", "forecast", "memo", "verbs"):
        a = A.ACTIONS.get(name)
        if a is not None and a.example:
            rows.append((name, a.label, a.example.split(" ", 2)[-1]))
    body = "\n".join(f"| {k} | {lab} | `{ex}` |" for k, lab, ex in rows)
    return ("# 빠른 실행 줄\n\n지금 연 파일에 명령 한 줄을 칩니다 — 터미널의 `equion 파일.equion` 뒤에 칠 것과 같습니다. "
            "파일을 고치면 '한 일'에 그 명령으로 남습니다. 몇 글자를 치면 맞는 이름이 뜨고 흐린 글자는 Tab 으로 받습니다. "
            "↑·↓ 로 앞서 친 줄을, 기록 창(Ctrl+R)에서 파일의 한 일을 다시 부릅니다.\n\n"
            "표 1. 칠 수 있는 꼴(예)\n\n| 꼴 | 하는 일 | 예 |\n|---|---|---|\n" + body
            + "\n\n동작 하나의 꼴 · 선택지 · 고를 값은 `? 동작`(예: `? est` · `? granger`)이나 F1 로 봅니다. 고른 것으로 할 수 있는 일은 `verbs 이름…`.\n")


# ---------------------------------------------------------------------------
# 제안 · 지금 칠 것의 설명 · 동작 하나의 설명서 · 기록 (D76 — 명령 줄을 터미널만큼 빠르게)
# ---------------------------------------------------------------------------
FUNCS = (("log(", "자연로그"), ("exp(", "지수"), ("abs(", "절댓값"), ("sqrt(", "제곱근"),
         ("dlog(", "로그 차분 — dlog(x[, n[, s]])"), ("d(", "차분 — d(x[, n[, s]])"),
         ("@pc(", "전기 대비 증가율(%)"), ("@pch(", "전기 대비 비율"), ("@pca(", "연율화 증가율(%)"), ("@pcy(", "전년 동기 대비(%)"),
         ("@pchy(", "전년 동기 대비 비율"), ("@movav(", "이동평균 — @movav(x, n)"), ("@movsum(", "이동합 — @movsum(x, n)"),
         ("@trend", "추세"), ("@seas", "계절 더미(분기·월)"), ("@d(", "시점 더미 — @d(2020Q2)"), ("@step(", "계단 더미 — @step(2008Q3)"),
         ("@inst", "도구변수 — 이 뒤에 적는다(2SLS)"), ("ar(", "AR 오차 — ar(1)"), ("pdl(", "다항 분포시차 — pdl(x, 시차, 차수)"))
SHORT_HELP = {"ls": "식 추정 — OLS", "tsls": "식 추정 — 2SLS(@inst)", "nls": "식 추정 — 비선형(c(1)…)", "gmm": "식 추정 — GMM",
              "liml": "식 추정 — LIML", "wls": "식 추정 — 가중(--weights)"}
MAX_ITEMS = 12
_TOK = re.compile(r'"[^"]*"?|\'[^\']*\'?|\S+')
_FRAG = re.compile(r"@?[A-Za-z_][A-Za-z0-9_]*$|@$")
_LEAD = re.compile(r"^\s*equion\s+", re.I)


def _flag(name: str) -> str:
    return "--" + name.replace("_", "-")


def _short(s, n: int = 60) -> str:
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[:n - 1] + "…"


class _Pool:
    """제안할 이름들 — 파일 하나에서 한 번 모은다(시리즈 설명·객체 한 줄)."""

    def __init__(self, wf, files=None, own=None):
        self.own = own                                             # 지금 파일(견줄 파일의 제안에서 뺀다)
        from ..workfile import actions as A
        self.wf = wf
        self.files = files
        self.rows = {r["name"]: r for r in A._series_rows(wf)} if wf is not None else {}
        self.A = A

    def series(self):
        for n, r in self.rows.items():
            yield n, "series", _short(" · ".join(x for x in (r.get("desc"), r.get("unit")) if x) or "Series")

    def objects(self, *kinds):
        if self.wf is None:
            return
        for o in self.wf._objects.values():
            if not kinds or o.kind in kinds:
                yield o.name, o.kind, _short(self.A._object_info(o))

    def scenarios(self, model=None):
        from ..workfile.objects import ModelObject
        if self.wf is None:
            return
        for o in self.wf._objects.values():
            if isinstance(o, ModelObject) and (model is None or o.name.lower() == str(model).lower()):
                for sc in o._scenarios.values():
                    if sc.name.lower() != "baseline":
                        yield (sc.name if model else f"{o.name}:{sc.name}"), "scenario", f"Model {o.name} · 별칭 {sc.alias}"

    def periods(self, frag: str, all_word: bool = False):
        wf = self.wf
        if wf is None or not len(wf.index):
            return
        out = []
        if all_word:
            out.append(("all", "period", "전체"))
        if re.fullmatch(r"\d{4}", frag or "") and wf.freq in ("Q", "M"):
            k = 4 if wf.freq == "Q" else 12
            out += [(f"{frag}{wf.freq}{i}", "period", "") for i in range(1, k + 1)]
        s0, s1 = wf.smpl()
        for lab, what in ((wf._label(wf.index[0]), "자료 처음"), (s0, "표본 처음"), (s1, "표본 끝"), (wf._label(wf.index[-1]), "자료 끝")):
            out.append((lab, "period", what))
        seen = set()
        for x in out:
            if x[0] not in seen:
                seen.add(x[0])
                yield x

    def analyses(self):
        from .. import registry as reg
        from .ui import _analyses_by_group
        for n in _analyses_by_group():
            x = reg.get(n)
            yield n, "analysis", f"{x.label} · {x.group}"

    def funcs(self):
        for f, d in FUNCS:
            yield f, "function", d

    def paths(self):
        for p in self.files() if callable(self.files) else (self.files or []):
            yield p, "file", ""


def _items(cands, frag: str, limit: int = MAX_ITEMS):
    """앞 글자가 맞는 것 — 대소문자까지 맞는 것 먼저, 같은 이름은 한 번."""
    f = (frag or "").lower()
    exact, other, seen = [], [], set()
    for insert, kind, detail in cands:
        key = insert.lower()
        if key in seen or (f and not key.startswith(f)) or key == f:
            continue
        seen.add(key)
        (exact if insert.startswith(frag or "") else other).append({"label": insert, "insert": insert, "kind": kind, "detail": detail})
    return (exact + other)[:limit]


def _scan(action, done: List[str], an=None):
    """동작 뒤의 다 친 낱말들 → (자리 값들, 값을 기다리는 선택지, 친 선택지들)."""
    opts = {(_flag(o.name)): o for o in (an.options if an is not None else action.options) if o.type != "dict"}
    if an is not None:
        opts.update({"--smpl": None, "--keep": None})
    pos, pending, seen = [], None, {}
    for w in done:
        if pending is not None:
            seen[pending] = w
            pending = None
            continue
        if w.startswith("--"):
            o = opts.get(w.split("=", 1)[0])
            if w in opts and (o is None or o.type != "bool"):
                pending = w
            continue
        pos.append(w)
    return pos, pending, seen, opts


def _expr_cands(pool, extra=()):
    yield from extra
    yield from pool.series()
    yield from pool.objects("group")
    yield from pool.funcs()


def _arg_cands(pool, action: str, arg, pos: List[str]):
    """자리 인자 하나에 맞는 이름들."""
    k = arg.kind
    if k in ("series",):
        yield from pool.series()
        if action in ("series", "graph", "fcsteval", "var", "vecm", "ecm", "meta"):
            yield from pool.objects("group")
    elif k == "cells":                                             # 칸 — '이름=' 까지 받는다(값은 사람이)
        for n, kind, detail in pool.series():
            if pool.wf is not None and n.lower() not in pool.wf._results:
                yield f"{n}=", kind, detail
    elif k == "model":
        yield from pool.objects("model")
    elif k == "period":
        return
    elif k == "path":
        yield from pool.paths()
    elif k == "workfile":
        yield from ((n, kind, detail) for n, kind, detail in pool.paths() if n.lower().endswith(".equion") and n != pool.own)
    elif k == "analysis":
        yield from pool.analyses()
    elif action == "refresh":                                      # 낡음을 보는 것 — 식 · 함께 추정한 것 · 모형 · 시나리오
        yield from pool.objects("equation", "system", "var", "vecm", "model")
        yield from pool.scenarios()
    elif action == "rename" and k == "name":                       # 풀이 결과의 이름은 변수를 따라가므로 뺀다
        yield from ((n, kind, detail) for n, kind, detail in pool.series() if pool.wf is None or n.lower() not in pool.wf._results)
        yield from pool.objects()
    elif k == "name" or k == "target":
        yield from pool.series()
        yield from pool.objects()
        if action == "verbs":
            yield from pool.scenarios()
    elif k == "object":
        want = {"wald": ("equation",), "omitted": ("equation",), "redundant": ("equation",), "eqview": ("equation",),
                "est": ("equation",), "model": ("model",), "system": ("system",), "memo": ("text",), "graph": ("graph",),
                "group": ("group",), "var": ("var",), "vecm": ("vecm",), "ecm": ("equation",), "varview": ("var", "vecm")}.get(action)
        if want:
            yield from pool.objects(*want)
    elif k == "str" and action == "scenario" and pos:
        yield from pool.scenarios(pos[0])


def _opt_cands(pool, action: str, flag: str, o, pos: List[str]):
    """값을 기다리는 선택지 하나에 맞는 값들."""
    if o is not None and getattr(o, "choices", None):
        for c in o.choices:
            yield str(c), "choice", ""
        return
    name = flag[2:].replace("-", "_")
    if name in ("add", "drop"):
        yield from pool.objects(*(("equation",) if action == "system" else ("equation", "system", "var", "vecm")))
    elif name == "scenario":
        yield from pool.scenarios(pos[0] if pos else None)
    elif name in ("start", "end"):
        return
    elif name in ("indicator", "weights", "identity", "shock", "override", "addfactor", "control", "exclude", "inst"):
        yield from _expr_cands(pool)
    elif name == "keep":
        yield from pool.objects("text")


def _optval(o) -> str:
    if getattr(o, "choices", None):
        return "|".join(map(str, o.choices))
    if o.type == "bool":
        return ""
    return o.metavar or ("N" if o.type == "int" else "수" if o.type == "float" else "값")


def _usage(head: str, action, an=None, cur_arg: int = None, cur_opt: str = None) -> list:
    """`est 이름 식 [--method …]` — 칸마다 지금 칠 것(current)을 표시."""
    parts = [{"text": head, "kind": "action"}]
    args = action.args if an is None else [action.args[1]]
    for i, g in enumerate(args):
        t = g.metavar or g.name
        if g.nargs in ("+", "*"):
            t += "…"
        if g.nargs in ("?", "*"):
            t = f"[{t}]"
        parts.append({"text": t, "kind": "arg", "current": cur_arg == i and cur_opt is None})
    for o in (an.options if an is not None else action.options):
        if o.type == "dict" or (head in METHODS and o.name == "method"):
            continue
        val = _optval(o)
        parts.append({"text": f"[{_flag(o.name)}{(' ' + val) if val else ''}]", "kind": "option", "current": cur_opt == _flag(o.name)})
    if an is not None:
        parts += [{"text": "[--smpl S:E]", "kind": "option", "current": cur_opt == "--smpl"},
                  {"text": "[--keep 이름]", "kind": "option", "current": cur_opt == "--keep"}]
    return parts


def _hint(head: str, action, an=None, cur_arg=None, cur_opt=None, opts=None) -> dict:
    if opts is not None and cur_opt is not None and cur_opt not in opts:      # 반쯤 친 선택지 — 하나로 정해지면 그것
        hit = [f for f in opts if f.startswith(cur_opt)]
        cur_opt = hit[0] if len(hit) == 1 else None
    parts = _usage(f"an {an.name}" if an is not None else head, action, an, cur_arg, cur_opt)
    if an is not None:
        label, helptext, example = an.label, an.help, (an.example or "").replace("equion an ", "an ", 1)
        args = [action.args[1]]
    else:
        label, helptext = action.label, action.help
        example = action.example.split(" ", 2)[-1] if action.example else ""
        args = action.args
    what = None
    if cur_opt is not None and opts is not None:
        o = opts.get(cur_opt)
        what = {"name": cur_opt, "help": getattr(o, "help", "") or ("표본 — 1990Q1:2019Q4 · last-39:last" if cur_opt == "--smpl" else
                                                                 KEEP_HELP if cur_opt == "--keep" else "")}
    elif cur_arg is not None and args:
        g = args[min(cur_arg, len(args) - 1)]
        what = {"name": g.metavar or g.name, "help": g.help}
    if head in METHODS:
        label, helptext = SHORT_HELP[head], f"`est 이름 식 --method {head}` 과 같다 — 이름을 빼면 eq_목표변수"
        example = f"{head} eq1 dlog(CP) c dlog(Y)"
    return {"action": action.name if an is None else f"an {an.name}", "label": label, "help": _short(helptext, 160),
            "parts": parts, "usage": " ".join(p["text"] for p in parts), "now": what, "example": example,
            "changes": bool(action.changes) if an is None else False}


def complete(wf, text: str, cursor: int = None, files=None, history=None, own: str = None) -> dict:
    """명령 줄의 제안 — 지금 치는 낱말에 맞는 이름들(items), 흐린 글자(ghost)와 받으면 바꿀 곳(accept), 지금 칠 것의 설명(hint).

    text 는 친 글, cursor 는 커서 자리(없으면 끝). files 는 프로젝트의 자료 파일 목록(경로 칸에만 — 함수도 된다), history 는 화면이 기억한 최근 줄(새것 먼저).
    own 은 files 에서 지금 파일의 이름(견줄 파일로는 제안하지 않는다).
    흐린 글자는 커서가 끝이고 두 글자 넘게 쳤을 때 앞서 친 줄(화면의 기록 → 파일의 한 일)이 이어지면 그 줄의 나머지, 아니면 첫 제안의 나머지."""
    from .. import registry as reg
    from ..workfile import actions as A
    text = str(text or "")
    cursor = len(text) if cursor is None else max(0, min(int(cursor), len(text)))
    m = _LEAD.match(text)
    base = m.end() if m and m.end() <= cursor else 0
    before = text[base:cursor]
    pool = _Pool(wf, files, own)
    toks = [(t.group(0), t.start(), t.end()) for t in _TOK.finditer(before)]
    if toks and toks[-1][2] == len(before) and not before[-1:].isspace():
        cur, done = toks[-1], toks[:-1]
    else:
        cur, done = ("", len(before), len(before)), toks
    words = [t[0] for t in done]
    fm = _FRAG.search(before)
    frag_expr = fm.group(0) if fm else ""
    out = {"text": text, "cursor": cursor, "items": [], "ghost": "", "accept": None, "hint": None, "state": "start", "token": None}

    def finish(cands, frag, start, state, hint=None):
        its = _items(cands, frag)
        out.update(items=its, state=state, hint=hint, token={"from": base + start, "to": cursor, "text": frag})
        first = next((x for x in its if x["insert"].lower().startswith(frag.lower())), None) if frag else None
        if first is not None and cursor == len(text):
            out["ghost"] = first["insert"][len(frag):]
            out["accept"] = {"from": base + start, "to": cursor, "text": first["insert"]}
        return out

    def with_history(res):
        line = text.strip()
        if cursor == len(text) and len(line) >= 2:
            for h in list(history or []) + _log_lines(wf):
                if h.lower().startswith(text.lower()) and h != text:
                    res["ghost"] = h[len(text):]
                    res["accept"] = {"from": 0, "to": len(text), "text": h}
                    res["ghost_from"] = "history"
                    break
        return res

    if not words:                                                  # 첫 낱말 — 동작 · 줄이기 · 새 시리즈 이름
        frag = cur[0]
        if not frag:
            seen, its = set(), []
            for h, where in [(h, "이 화면에서") for h in (history or [])] + [(h, "한 일") for h in _log_lines(wf)]:
                if h not in seen:
                    seen.add(h)
                    its.append({"label": h, "insert": h, "kind": "history", "detail": where})
            out["items"] = its[:MAX_ITEMS]
            out["state"] = "history" if its else "start"
            return out
        cands = [(n, "action", a.label) for n, a in A.ACTIONS.items()] + [(k, "action", v) for k, v in SHORT_HELP.items()] \
            + [("?", "help", "칠 수 있는 꼴 · ? 동작 은 그 동작의 설명서")]
        cands += list(pool.series())
        key = frag.lower()
        hint = _hint(key, A.get("est")) if key in METHODS else _hint(key, A.get(key)) if key in A.ACTIONS else None
        return with_history(finish(cands, frag, cur[1], "action", hint))
    head = words[0].lower()
    rest_before = before[done[0][2]:] if done else ""
    if _ASSIGN.match(before) or (head in ("series", "genr") and "=" in rest_before):
        res = finish(_expr_cands(pool), frag_expr, len(before) - len(frag_expr), "expr",
                     _hint("genr", A.get("genr"), cur_arg=0))
        return with_history(res)
    if head in HELP_WORDS:
        cands = [(n, "action", a.label) for n, a in A.ACTIONS.items()] + list(pool.analyses())
        return finish(cands, cur[0], cur[1], "help")
    if head in METHODS or head == "est":
        action = A.get("est")
        pos, pending, seen, opts = _scan(action, words[1:])
        if cur[0].startswith("--"):
            cands = [(f, "option", getattr(o, "help", "")) for f, o in opts.items()]
            return with_history(finish(cands, cur[0], cur[1], "option", _hint(head, action, cur_opt=cur[0], opts=opts)))
        if pending is not None:
            return with_history(finish(_opt_cands(pool, "est", pending, opts.get(pending), pos), cur[0], cur[1], "value",
                                       _hint(head, action, cur_opt=pending, opts=opts)))
        if not pos:                                                # 이름 — 있는 식(다시 추정) · 이름을 빼면 목표변수
            cands = list(pool.objects("equation")) + list(pool.series())
            return with_history(finish(cands, cur[0], cur[1], "arg", _hint(head, action, cur_arg=0)))
        return with_history(finish(_expr_cands(pool), frag_expr, len(before) - len(frag_expr), "expr", _hint(head, action, cur_arg=1)))
    if head not in A.ACTIONS:
        out["hint"] = {"error": f"모르는 명령입니다: {words[0]} — ? 를 치면 꼴이 나옵니다"}
        return with_history(out)
    action = A.get(head)
    an = None
    if head == "an":
        if len(words) < 2:
            hint = _hint(head, action, cur_arg=0)
            if cur[0].lower() in A.file_analyses():
                hint = _hint(head, action, reg.get(cur[0].lower()), cur_arg=0)
            return finish(pool.analyses(), cur[0], cur[1], "arg", hint)
        try:
            an = reg.get(words[1])
        except KeyError:
            out["hint"] = {"error": f"모르는 분석입니다: {words[1]} — an 뒤에 분석 이름(목록이 나옵니다)"}
            return out
        pos, pending, seen, opts = _scan(action, words[2:], an)
        hint = _hint(head, action, an, cur_arg=0)
        if cur[0].startswith("--"):
            cands = [(f, "option", getattr(o, "help", "") if o is not None else ("표본" if f == "--smpl" else "파일에 남기기"))
                     for f, o in opts.items()]
            return with_history(finish(cands, cur[0], cur[1], "option", _hint(head, action, an, cur_opt=cur[0], opts=opts)))
        if pending is not None:
            o = opts.get(pending)
            cands = _opt_cands(pool, "an", pending, o, pos) if o is not None or pending == "--keep" else ()
            return with_history(finish(cands, cur[0], cur[1], "value", _hint(head, action, an, cur_opt=pending, opts=opts)))
        if "model" in an.targets:
            cands = pool.objects("model")
        elif "equation" in an.targets:
            cands = list(pool.objects("equation")) + list(_expr_cands(pool))
        else:
            cands = _expr_cands(pool)
        return with_history(finish(cands, frag_expr, len(before) - len(frag_expr), "expr", hint))
    pos, pending, seen, opts = _scan(action, words[1:])
    if cur[0].startswith("--"):
        cands = [(f, "option", o.help) for f, o in opts.items()]
        return with_history(finish(cands, cur[0], cur[1], "option", _hint(head, action, cur_opt=cur[0], opts=opts)))
    if pending is not None:
        o = opts.get(pending)
        if o is not None and o.type in ("str", "list") and pending[2:] in ("start", "end"):
            cands = pool.periods(cur[0])
        else:
            cands = _opt_cands(pool, head, pending, o, pos)
        return with_history(finish(cands, cur[0], cur[1], "value", _hint(head, action, cur_opt=pending, opts=opts)))
    args = action.args
    if not args:
        out["hint"] = _hint(head, action)
        return with_history(out)
    i = len(pos)
    last = args[-1]
    if i >= len(args) and not (last.nargs in ("+", "*") or last.kind in JOIN_KINDS):
        res = finish([(f, "option", o.help) for f, o in opts.items()], cur[0], cur[1], "option", _hint(head, action))
        return with_history(res)
    g = args[min(i, len(args) - 1)]
    hint = _hint(head, action, cur_arg=min(i, len(args) - 1))
    if g.kind in ("expr", "equation"):
        return with_history(finish(_expr_cands(pool), frag_expr, len(before) - len(frag_expr), "expr", hint))
    if g.kind == "period":
        return with_history(finish(pool.periods(cur[0], all_word=(head == "smpl" and i == 0)), cur[0], cur[1], "arg", hint))
    if g.kind == "series":
        return with_history(finish(_arg_cands(pool, head, g, pos), frag_expr if "(" in cur[0] else cur[0],
                                   (len(before) - len(frag_expr)) if "(" in cur[0] else cur[1], "arg", hint))
    return with_history(finish(_arg_cands(pool, head, g, pos), cur[0], cur[1], "arg", hint))


def _log_lines(wf) -> List[str]:
    """파일의 한 일에 남은 명령들 — 새것 먼저, 같은 줄은 한 번(누가 쳤든 — 터미널의 Claude 가 친 것도)."""
    if wf is None:
        return []
    out, seen = [], set()
    for e in reversed(getattr(wf, "_log", []) or []):
        c = str(e.get("cmd") or "").strip()
        if c and not c.startswith(("new ", "snapshot ")) and c not in seen:
            seen.add(c)
            out.append(c)
    return out


def history(wf, limit: int = 100) -> List[dict]:
    """파일의 한 일 — 명령 · 누가 · 언제 · 결과 한 줄(새것 먼저). 보기만 한 명령(show · an)은 파일에 남지 않으므로 화면이 따로 기억한다."""
    out = []
    for e in reversed(getattr(wf, "_log", []) or []):
        c = str(e.get("cmd") or "").strip()
        if c:
            out.append({"cmd": c, "who": e.get("who"), "at": e.get("at"), "summary": e.get("summary")})
        if len(out) >= limit:
            break
    return out


def help_topic(text: str):
    """`? est` · `est ?` · `help est` · `도움말 granger` → 'est' (동작이나 분석 하나의 설명서). `?` 하나면 ''. 아니면 None."""
    words = str(text or "").split()
    if not words:
        return None
    w0 = words[0].lower()
    if len(words) == 1 and w0 in HELP_WORDS:
        return ""
    if len(words) == 2 and w0 in HELP_WORDS:
        return words[1]
    if len(words) == 2 and words[1] in ("?", "--help", "-h"):
        return words[0]
    return None


def topic_md(name: str) -> str:
    """동작 하나(줄이기 ls … 도)나 분석 하나의 설명서 — 꼴 · 자리 · 선택지(고를 값·기본) · 예 · 파일을 고치나."""
    from .. import registry as reg
    from ..workfile import actions as A
    key = str(name or "").strip().lower()
    if key in METHODS:
        a = A.get("est")
        head = f"# {key} — {SHORT_HELP[key]}\n\n`est 이름 식 --method {key}` 의 줄임입니다. 이름을 빼면 목표변수로 짓습니다(eq_cp, 있으면 eq_cp2).\n\n"
        return head + _action_body(a, key) + f"\n예: `{key} eq1 dlog(CP) c dlog(Y) dlog(CP(-1))` · `{key} CP c Y`\n"
    if key in A.ACTIONS:
        a = A.get(key)
        return (f"# {key} — {a.label}\n\n{a.help}. {'파일을 고치고 한 일에 남습니다' if a.changes else '파일을 바꾸지 않습니다'}.\n\n"
                + _action_body(a, key) + (f"\n예: `{a.example.split(' ', 2)[-1]}`\n" if a.example else ""))
    try:
        x = reg.get(key)
    except KeyError:
        raise ValueError(f"'{name}' 은(는) 동작도 분석도 아닙니다 — ? 를 치면 칠 수 있는 꼴이 나옵니다") from None
    if key not in A.file_analyses():
        raise ValueError(f"분석 {key} 는 파일에서 돌지 않습니다 — 프로젝트에서(equion an {key} …)")
    rows = [f"| `{_flag(o.name)}` | {_optval(o).replace('|', '·') or '켜기'} | "
            f"{'' if o.default is None else o.default} | {o.help} |" for o in x.options]
    opts = ("\n표 1. 선택지\n\n| 선택지 | 값 | 기본 | 뜻 |\n|---|---|---|---|\n" + "\n".join(rows) + "\n") if rows else ""
    ex = (x.example or "").replace("equion an ", "an ", 1)
    return (f"# an {key} — {x.label}\n\n{x.help}. 갈래 {x.group} · 대상 {', '.join(reg.TARGET_KO.get(t, t) for t in x.targets)} · "
            f"결과 {x.results}. 파일을 바꾸지 않습니다(--keep 이름 을 주면 결과를 {'그 객체로' if key in ('var', 'vecm', 'ecm') else '메모로'} 남깁니다).\n\n"
            f"꼴: `an {key} 대상…{''.join(' [' + _flag(o.name) + (' ' + _optval(o) if _optval(o) else '') + ']' for o in x.options)}"
            f"{' [--smpl S:E]' if x.smpl else ''} [--keep 이름]`\n"
            + opts + (f"\n예: `{ex}`\n" if ex else ""))


def _action_body(a, head: str) -> str:
    usage = " ".join(p["text"] for p in _usage(head, a))
    rows = [f"| {g.metavar or g.name} | {g.help}{' (여럿)' if g.nargs in ('+', '*') else ''}{' (빼도 됨)' if g.nargs in ('?', '*') else ''} |"
            for g in a.args]
    body = f"꼴: `{usage}`\n"
    if rows:
        body += "\n표 1. 자리\n\n| 자리 | 뜻 |\n|---|---|\n" + "\n".join(rows) + "\n"
    orows = [f"| `{_flag(o.name)}` | {_optval(o).replace('|', '·') or '켜기'} | "
             f"{'' if o.default in (None, False, ()) else o.default} | {o.help} |" for o in a.options if o.type != "dict"]
    if orows:
        body += f"\n표 {2 if rows else 1}. 선택지\n\n| 선택지 | 값 | 기본 | 뜻 |\n|---|---|---|---|\n" + "\n".join(orows) + "\n"
    return body


__all__ = ["parse", "help_md", "complete", "history", "help_topic", "topic_md", "HELP_WORDS", "PLACEHOLDER", "METHODS"]
