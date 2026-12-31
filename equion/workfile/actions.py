#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""파일 동작 (D68 F2) — `.equion` 파일 하나를 대상으로 하는 일.

명령줄 `equion 파일.equion 동작 …`, Lectern 작업 프로세스(D70)의 요청, Claude용 안내의 표가 모두 여기 등록된 동작에서 나온다
(등록부 D37과 같은 생각 — 등록되지 않은 동작은 돌지 않는다).

- **고치는 동작**은 파일의 자물쇠를 쥔 채 읽기 → 고치기 → 한 일 기록(`log`) → 쓰기를 한 번에 한다. 그사이 다른 쪽(Lectern·Claude·
  터미널)이 끼어들지 못하고, 한 일 기록이 그대로 다시 돌릴 명령이 된다(`log --script`).
- **보는 동작**은 잠그지 않고 읽기만 한다.
- 결과는 md(Lectern 문서 모양 — 첫 줄 `# 제목`·한두 문장 요약·표 캡션은 표 위에·단위는 머리행·색을 적지 않은 차트, 차트 자료는 차트
  안에)와 `--json`으로 낼 사전.
"""

import json
import os
import re
import shlex
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from .. import progress
from ..reporting import markdown as md
from . import eqfile, undo
from .kinds import LABEL as _KIND
from .output import verbose


class ActionError(ValueError):
    """동작의 입력이 틀렸다(종료 코드 3) — 무엇이 틀렸고 어떻게 고치는지 글에. more 는 화면이 쓸 자료(틀린 칸의 자리 …)."""

    def __init__(self, message: str = "", **more):
        super().__init__(message)
        self.more = more


@dataclass
class Arg:
    """동작의 자리 인자 하나 — 명령줄의 자리와 화면 폼의 칸."""

    name: str
    help: str = ""
    nargs: Optional[str] = None       # None(하나) · "?"(없어도) · "+"(하나 이상) · "*"
    kind: str = "str"                 # str · series · object · equation · model · period · expr · path · workfile · text
    metavar: Optional[str] = None
    accept: Tuple[str, ...] = (".csv", ".xlsx")     # path 가 받는 파일(화면의 고르기가 이것만 보인다)
    label: Optional[str] = None       # 폼에서 칸의 이름(없으면 metavar — 명령줄의 자리 이름에는 띄어쓰기를 두지 않는다)


@dataclass
class Opt:
    """동작의 선택지 하나 — 명령줄 `--이름`과 화면 폼의 칸."""

    name: str
    type: str = "str"                 # str · int · bool · choice · list(여러 번 줄 수 있다)
    default: object = None
    choices: Tuple[str, ...] = ()
    help: str = ""
    metavar: Optional[str] = None


@dataclass
class FileAction:
    """파일 동작 하나 — 이름·이름표·묶음·고치는가·인자·선택지·도움말·예·계산."""

    name: str
    label: str
    group: str
    changes: bool
    args: List[Arg] = field(default_factory=list)
    options: List[Opt] = field(default_factory=list)
    help: str = ""
    example: str = ""
    run: Optional[Callable] = None    # run(wf, ctx, **kw) → Result
    changes_if: Optional[str] = None  # 이 선택지를 주면 고치는 동작이 된다(an --keep)

    def defaults(self) -> dict:
        return {o.name: ({} if o.type == "dict" else [] if o.type == "list" else o.default) for o in self.options}

    def changing(self, opts: dict) -> bool:
        return self.changes or bool(self.changes_if and opts.get(self.changes_if))


@dataclass
class Result:
    """동작 하나의 결과 — md(사람·Lectern), data(--json), summary(한 일 기록의 한 줄), changed(파일을 고쳤나)."""

    title: str
    md: str
    data: dict = field(default_factory=dict)
    summary: str = ""
    changed: bool = False
    command: Optional[str] = None     # 한 일에 남긴 명령(run_action 이 채운다)
    view: Optional[str] = None        # 고친 결과의 표를 다시 볼 보기 명령(같은 표가 나오는 것이 있을 때만 — D77)
    wrote: Optional[List[str]] = None # 이 동작이 쓴 시리즈 — 한 일에 함께 적는다(명령에 이름이 없는 import)
    written: bool = False             # 동작이 파일을 스스로 썼다(되돌리기 — 한 일에 적지 않는다)
    facts: Optional[List[dict]] = None    # 앞글(첫 절 앞의 문단)을 이름-값 짝으로(D80) — 앞글이 말하는 것을 모두 담는다. None 이면 짝이 없다


@dataclass
class Ctx:
    path: str
    who: str
    command: str
    charts: bool = True               # 차트 블록을 넣나(터미널에서는 빼고 한 줄로 — Lectern·문서로 보낼 때 넣는다)


ACTIONS: Dict[str, FileAction] = {}


def action(a: FileAction):
    """동작을 등록한다 — 데코레이터로 계산 함수를 붙인다."""
    def deco(fn):
        a.run = fn
        ACTIONS[a.name] = a
        return fn
    return deco


def actions(group: str = None) -> List[FileAction]:
    """등록된 동작(묶음으로 거를 수 있다)."""
    return [a for a in ACTIONS.values() if group is None or a.group == group]


def get(name: str) -> FileAction:
    try:
        return ACTIONS[name]
    except KeyError:
        raise ActionError(f"모르는 동작 {name!r} — 할 수 있는 것: {', '.join(ACTIONS)}") from None


# ---------------------------------------------------------------------------
# 실행
# ---------------------------------------------------------------------------
def file_word(path: str) -> str:
    """명령에 적을 파일 이름 — 빈칸이나 셸이 달리 읽는 글자가 있으면 큰따옴표로 싼다($ · ` 는 큰따옴표 안에서도 풀리므로 작은따옴표).

    예
        >>> from equion.workfile.actions import file_word
        >>> file_word("나라.equion"), file_word("거시 자료.equion")
        ('나라.equion', '"거시 자료.equion"')
    """
    path = str(path)
    if path and re.fullmatch(r"[\w.:/\\+=,~-]+", path) and not path.startswith(("-", "~")):
        return path
    return f"'{path}'" if re.search(r"[$`]", path) and "'" not in path else f'"{path}"'


def command_text(name: str, args: dict, opts: dict) -> str:
    """한 일 기록에 남길 명령 — 명령줄에 그대로 다시 칠 수 있게(기본값과 같은 선택지는 뺀다)."""
    a = get(name)
    words = [name]
    if name == "an":                              # an <분석> <대상…> [분석의 선택지] [--smpl] [--keep]
        from .. import registry as reg
        an = reg.get(args.get("analysis"))
        words += [args.get("analysis")] + [str(x) for x in (args.get("target") or [])]
        d = an.defaults()
        for k, v in (opts.get("options") or {}).items():
            if v is None or v == d.get(k):
                continue
            flag = "--" + k.replace("_", "-")
            words += ([flag] if v is True else ["--no-" + k.replace("_", "-")] if v is False else [flag, str(v)])
        for k in ("smpl", "keep"):
            if opts.get(k):
                words += ["--" + k, str(opts[k])]
        return shlex.join(words)
    for g in a.args:
        v = args.get(g.name)
        if v is None:
            continue
        words += [str(x) for x in v] if isinstance(v, (list, tuple)) else [str(v)]
    d = a.defaults()
    for o in a.options:
        v = opts.get(o.name)
        if v is None or v == d.get(o.name) or v == [] or o.type == "dict":
            continue
        flag = "--" + o.name.replace("_", "-")
        if o.type == "bool":
            if v:
                words.append(flag)
        else:
            for x in (v if o.type == "list" else [v]):
                words += [f"{flag}={x}"] if str(x).startswith("-") or x == "" else [flag, str(x)]     # -5:10 은 선택지로 읽히지 않게 · 빈 글은 셸이 버리지 않게 붙여 쓴다
    return shlex.join(words)


def run_action(path: str, name: str, args: dict = None, opts: dict = None, who: str = None, charts: bool = True,
               revision: int = None) -> Result:
    """`.equion` 파일에 동작 하나 — 고치는 동작은 자물쇠 안에서 읽기 → 고치기 → 한 일 기록 → 쓰기.

    revision(본 파일의 고친 차례)을 주면 자물쇠 안에서 견줘, 그사이 바뀌었으면 아무것도 하지 않고 ConflictError.

    오류: ActionError·ValueError(입력 — 종료 코드 3) · FileNotFoundError · EquionFileError(형식)."""
    from ..work.store import detect_who
    a = get(name)
    args, opts = dict(args or {}), {**a.defaults(), **{k: v for k, v in (opts or {}).items() if v is not None}}
    who = who or detect_who("terminal")
    ctx = Ctx(path=os.path.abspath(path), who=who, command=command_text(name, args, opts), charts=charts)
    _CHARTS[0] = charts
    if not os.path.isfile(path):
        raise FileNotFoundError(f"파일이 없습니다: {path} — 새로 만들려면 equion new {os.path.basename(path)}")
    old = verbose()
    verbose(0)
    try:
        if not a.changing(opts):
            res = a.run(eqfile.read(path), ctx, **args, **opts)
            res.command = ctx.command
            return res
        eqfile.check_writable(path)                   # 계산하기 전에 — 읽기 전용이면 바로 알린다
        with eqfile.locked(path):
            with open(path, "rb") as f:
                before = f.read()                     # 되돌리기용 — 고치기 앞의 글 그대로
            wf = eqfile.read(path)
            now = wf._source["revision"]
            if revision is not None and int(revision) != now:
                raise eqfile.ConflictError(f"{os.path.basename(path)}이(가) 그사이 바뀌었습니다(본 판 {revision} → 지금 {now}) — "
                                           "다시 읽은 뒤 고르세요. 아무것도 바꾸지 않았습니다")
            res = a.run(wf, ctx, **args, **opts)
            progress.check()                          # 여기까지는 멈출 수 있다 — 쓰기 시작하면 끝까지 쓴다
            res.command = ctx.command                 # 동작이 줄여 적었을 수 있다(edit)
            if res.changed and not res.written:
                done = {"at": eqfile.now_iso(), "who": who, "cmd": ctx.command, "summary": res.summary}
                if res.wrote is not None:
                    done["series"] = list(res.wrote)      # 가져온 시리즈 — 명령만으로는 무엇을 바꿨는지 알 수 없다(D79)
                wf._log.append(done)
                eqfile.write(wf, path)
                res.data["revision"] = wf._source["revision"]
                undo.record(path, before, {**done, "renamed": res.data.get("renamed")})
            return res
    finally:
        verbose(old)


def new_file(path: str, data: str = None, freq: str = None, start: str = None, end: str = None, title: str = None,
             force: bool = False, who: str = None, example: str = None) -> Result:
    """새 `.equion` 파일 — 자료 파일(xlsx·csv)에서, 예제 자료(`eqn.datasets` 이름 — 설명·단위 포함)에서, 또는 주기·기간만 주어 빈 파일로.
    있는 파일은 force일 때만 덮는다."""
    from ..work.store import detect_who
    from .workfile import wfcreate, wfopen
    if not path.lower().endswith(eqfile.EXT):
        raise ActionError(f"새 파일 이름은 {eqfile.EXT}로 끝나야 합니다: {path}")
    if os.path.exists(path) and not force:
        raise ActionError(f"{path}이(가) 이미 있습니다 — 덮어쓰려면 --force")
    name = os.path.splitext(os.path.basename(path))[0]
    old = verbose()
    verbose(0)
    try:
        if data and example:
            raise ActionError("--data와 --example 가운데 하나만 주세요")
        if example:
            from .. import datasets
            if example not in datasets.names():
                raise ActionError(f"예제 자료 '{example}'이(가) 없습니다 — {', '.join(datasets.names())}")
            wf = datasets.load(example)
            wf.name = name
            src = f"예제 자료 {example}"
        elif data:
            wf = wfopen(data, freq=freq, name=name)
            src = os.path.basename(data)
        else:
            if not (freq and start and end):
                raise ActionError("자료 파일(--data)·예제 자료(--example macro_q)·주기와 기간(--freq Q --start 2000Q1 --end 2030Q4) 가운데 하나를 주세요")
            wf = wfcreate(name, freq, start, end)
            src = None
        wf.title = title or None
        who = who or detect_who("terminal")
        words = ["new", os.path.basename(path)] + (["--example", example] if example else ["--data", data] if data
                                                   else ["--freq", freq, "--start", start, "--end", end])
        if title:
            words += ["--title", title]
        wf._log.append({"at": eqfile.now_iso(), "who": who, "cmd": shlex.join(words),
                        "summary": f"새 파일 — {_range_text(wf)} · 시리즈 {len(wf.data.columns)}" + (f" ({src}에서)" if src else "")})
        if force and os.path.exists(path):
            wf._source = None
        _write_new(wf, path, force)
    finally:
        verbose(old)
    body = _overview_md(wf, os.path.basename(path))
    return Result(f"새 파일 {os.path.basename(path)}", body, data=_overview_data(wf, path), summary="새 파일", changed=True)


def _write_new(wf, path: str, force: bool) -> None:
    """새 파일로 쓴다. 있던 파일을 덮었으면 되돌릴 수 있게 앞의 글을 남기고, 아니면 전에 같은 자리에 있던 파일의 것을 지운다."""
    with eqfile.locked(path):
        before = None
        if os.path.exists(path):
            with open(path, "rb") as f:
                before = f.read()
        eqfile.write(wf, path, force=force)
        if before is None:
            undo.forget(path)
        else:
            undo.record(path, before, wf._log[-1])


def snapshot(project, path: str, models: Sequence[str] = (), title: str = None, force: bool = False, who: str = None) -> Result:
    """프로젝트 폴더(`equion.toml`)의 지금 상태를 `.equion` 파일 하나로 — 자료(지금 회차)와 모형(채택 계수, 없으면 지금 자료로 추정).

    프로젝트는 그대로 두고 새 파일만 만든다(있는 파일은 force일 때만 덮는다). 파일을 받은 사람은 프로젝트 없이 `equion 파일.equion …`으로
    보고 다시 풀 수 있다."""
    from ..work.store import detect_who
    if not path.lower().endswith(eqfile.EXT):
        raise ActionError(f"만들 파일 이름은 {eqfile.EXT}로 끝나야 합니다: {path}")
    if os.path.exists(path) and not force:
        raise ActionError(f"{path}이(가) 이미 있습니다 — 덮어쓰려면 --force")
    old = verbose()
    verbose(0)
    try:
        wf = project.workfile
        if not models and project.config.hs.get("model"):
            models = [project.config.hs["model"]]
        for m in models:
            project.model(m)
        vint = getattr(project, "vintage", None)
        wf.title = title or f"{project.name}" + (f" — 자료 {vint}" if vint else "")
        who = who or detect_who("terminal")
        words = ["snapshot", "-p", project.root, os.path.basename(path)] + [w for m in models for w in ("--model", m)]
        wf._log.append({"at": eqfile.now_iso(), "who": who, "cmd": shlex.join(words),
                        "summary": f"프로젝트 {project.name}에서" + (f" · 자료 {vint}" if vint else "")
                                   + (f" · 모형 {', '.join(models)}" if models else "")})
        wf._source = None
        _write_new(wf, path, True)
    finally:
        verbose(old)
    body = _overview_md(wf, os.path.basename(path))
    return Result(f"스냅숏 {os.path.basename(path)}", body, data=_overview_data(wf, path), summary="스냅숏", changed=True)


# ---------------------------------------------------------------------------
# 도움 함수
# ---------------------------------------------------------------------------
FREQ_KO = {"Q": "분기", "M": "월", "A": "연"}


def _range_text(wf) -> str:
    if not len(wf.index):
        return f"{FREQ_KO.get(wf.freq, wf.freq)} (기간 없음)"
    return f"{FREQ_KO.get(wf.freq, wf.freq)} {wf._label(wf.index[0])}~{wf._label(wf.index[-1])}"


def _doc(title: str, lead: str, sections: Sequence[Tuple[str, str]] = ()) -> str:
    """Lectern 문서 모양 — `# 제목`, 요약 문단, `## 절`."""
    out = [f"# {title}", "", lead.strip(), ""]
    for h, body in sections:
        if body is None or str(body).strip() == "":
            continue
        out += [f"## {h}", "", str(body).rstrip(), ""]
    return "\n".join(out).rstrip() + "\n"


def _facts(*items) -> List[dict]:
    """앞글의 이름-값 짝 — (이름, 값) 또는 (이름, 값, "code"). 값은 그대로 보일 글이고(Markdown 이 아니다) 빈 것은 싣지 않는다."""
    return [{"label": x[0], "value": str(x[1]), **({"code": True} if len(x) > 2 else {})} for x in items if x[1] not in (None, "")]


_CHARTS = [True]                      # 이번 동작이 차트 블록을 넣나(run_action이 정한다)


class _Tables:
    """문서 안 표·그림 번호 — '표 1. 제목'(표 위에)."""

    def __init__(self):
        self.t = 0
        self.g = 0

    def table(self, title: str, df: pd.DataFrame, index: bool = False, digits: int = 4, note: str = None) -> str:
        self.t += 1
        body = f"표 {self.t}. {title}\n\n" + md.table(df, index=index, digits=digits)
        return body + (f"\n\n{note}" if note else "")

    def chart(self, title: str, spec: dict) -> str:
        self.g += 1
        if not _CHARTS[0]:
            return f"그림 {self.g}. {title} — 차트는 Lectern Studio 에서 보입니다(명령줄은 --charts)."
        spec = {"$schema": "https://vega.github.io/schema/vega-lite/v5.json", **spec}
        return f"그림 {self.g}. {title}\n\n```vega-lite\n" + json.dumps(spec, ensure_ascii=False) + "\n```"


def _num(v):
    if v is None or isinstance(v, (bool, np.bool_)):
        return v
    if isinstance(v, (int, np.integer)):
        return int(v)
    try:
        x = float(v)
    except (TypeError, ValueError):
        return v
    return None if not np.isfinite(x) else x


def _short(x: float) -> float:
    """차트에 넣는 값 — 유효숫자 7자리(보이는 데는 충분하고 글이 짧다)."""
    return float(f"{x:.7g}")


def _line_spec(frame: pd.DataFrame, wf, height: int = 220) -> dict:
    """선 차트(vega-lite) — 자료는 차트 안에(values), 색은 적지 않는다(계열은 '시리즈' 열로)."""
    rows = []
    for ts, r in frame.iterrows():
        lab = wf._label(ts)
        for c in frame.columns:
            v = _num(r[c])
            if v is not None:
                rows.append({"기간": lab, "시리즈": str(c), "값": _short(v)})
    enc = {"x": {"field": "기간", "type": "ordinal", "title": None, "axis": {"labelOverlap": True}, **md.keep_order(r["기간"] for r in rows)},
           "y": {"field": "값", "type": "quantitative", "scale": {"zero": False}, "title": None}}
    if len(frame.columns) > 1:
        enc["color"] = {"field": "시리즈", "type": "nominal", "title": None}
    return {"height": height, "width": "container", "data": {"values": rows}, "mark": {"type": "line"}, "encoding": enc}


def _series_rows(wf) -> List[dict]:
    out = []
    for c in wf.data.columns:
        s = wf.data[c]
        ok = s.dropna()
        meta = wf._meta.get(c) or {}
        mark = wf._data.indicators.get(c)                  # 사람이 만들지 않은 열 — 무엇인지 말해 둔다
        out.append({"name": str(c), "unit": meta.get("unit"), "desc": meta.get("desc") or (f"식의 {mark} 이 만든 열" if mark else None),
                    "first": wf._label(ok.index[0]) if len(ok) else None,
                    "last": wf._label(ok.index[-1]) if len(ok) else None,
                    "last_value": _num(ok.iloc[-1]) if len(ok) else None,
                    "result": wf._results.get(str(c).lower())})
    return out


def _object_info(o) -> str:
    from .objects import EquationObject, GraphObject, GroupObject, ModelObject, TableObject, TextObject
    if isinstance(o, GroupObject):
        return " ".join(o.members)
    if o.kind in ("system", "var", "vecm"):
        if o.fit is None:
            return "(추정 전)"
        from .jointacts import _method, _nobs
        return f"{_method(o)} · {' '.join(o.series) if o.kind != 'system' else f'식 {len(o._lines)}개'} · n={_nobs(o)}"
    if isinstance(o, EquationObject):
        if o.eq is None:
            return "(추정 전)"
        if (o.origin or {}).get("series"):
            return f"{_how(o._wf, o)} · {o.eq.dependent_var}"
        st = o.eq.statistics or {}
        r2 = st.get("r_squared")
        return f"{'오차수정 ' if (o.origin or {}).get('ecm') else ''}{(st.get('method') or o.eq.method).upper()} {o.eq.dependent_var} · n={st.get('n_obs')}" + (
            f" · R²={r2:.4f}" if isinstance(r2, float) and np.isfinite(r2) else "")
    if isinstance(o, ModelObject):
        return f"추정식 {len(o._eq_names)} · 항등식 {len(o._identities)} · 시나리오 {len(o._scenarios)} · 푼 것 {len(o._solved)}"
    if isinstance(o, GraphObject):
        return " ".join(o.series)
    if isinstance(o, TableObject):
        return f"{o.frame.shape[0]}행 {o.frame.shape[1]}열"
    if isinstance(o, TextObject):
        return next((ln.strip().lstrip("# ") for ln in o.md.splitlines() if ln.strip()), "(빈 메모)")[:60]
    return getattr(o, "kind", "")


def _overview_data(wf, path: str) -> dict:
    src = wf._source or {}
    return {"file": os.path.basename(path), "title": wf.title or wf.name, "note": wf.note, "freq": wf.freq,
            "range": [wf._label(wf.index[0]), wf._label(wf.index[-1])] if len(wf.index) else None,
            "smpl": list(wf.smpl()) if len(wf.index) else None, "revision": src.get("revision"),
            "series": _series_rows(wf),
            "objects": [{"name": o.name, "kind": o.kind, "info": _object_info(o)} for o in wf._objects.values()],
            "stale": eqfile.stale(wf), "log": list(wf._log[-10:])}


def _overview_md(wf, fname: str, limit: int = 40) -> str:
    T = _Tables()
    rows = _series_rows(wf)
    smpl = "–" if not len(wf.index) else "~".join(wf.smpl())
    lead = (f"{_range_text(wf)} · 시리즈 {len(rows)}개 · 객체 {len(wf._objects)}개 · 표본 {smpl}"
            + (f" · 고친 차례 {wf._source['revision']}" if wf._source else "") + ".")
    if wf.note:
        lead += "\n\n" + wf.note
    secs = []
    if rows:
        df = pd.DataFrame([{"이름": r["name"], "단위": r["unit"] or "", "설명": r["desc"] or "",
                            "값이 있는 기간": f"{r['first']}~{r['last']}" if r["first"] else "(값 없음)",
                            "마지막 값": r["last_value"], "풀이 결과": "예" if r["result"] else ""} for r in rows])
        for c in ("풀이 결과", "단위", "설명"):
            if not df[c].astype(bool).any():
                df = df.drop(columns=[c])
        more = f"(처음 {limit}개 — 전체 {len(df)}개는 `series` 또는 `--json`)" if len(df) > limit else None
        secs.append(("시리즈", T.table(f"시리즈 {len(df)}개", df.head(limit), note=more)))
    if wf._objects:
        df = pd.DataFrame([{"이름": o.name, "종류": _KIND.get(o.kind, o.kind), "내용": _object_info(o)}
                           for o in wf._objects.values()])
        secs.append(("객체", T.table(f"객체 {len(df)}개", df)))
    st = eqfile.stale(wf)
    if st:
        secs.append(("낡은 결과", _stale_text(st)))
    if wf._log:
        df = pd.DataFrame([{"언제": str(x.get("at", ""))[:16].replace("T", " "), "누가": _WHO_KO.get(x.get("who"), x.get("who")),
                            "명령": f"`{x.get('cmd', '')}`", "결과": x.get("summary", "")} for x in wf._log[-5:]])
        secs.append(("최근에 한 일", T.table("최근에 한 일(끝 5개)", df)))
    return _doc(f"{fname} — {wf.title or wf.name}", lead, secs)


def _stale_text(items: List[dict]) -> str:
    """낡은 결과의 목록과 다시 계산하는 길."""
    return "\n".join(f"- {x['detail']}" for x in items) + "\n\n`refresh` 를 치면 처음의 설정 그대로 한꺼번에 다시 계산합니다."


_WHO_KO = {"terminal": "터미널", "claude": "Claude", "lectern": "Lectern", "python": "Python", "script": "스크립트"}


def _name_clash(wf, name: str, kind: str, example: str) -> str:
    """객체 이름이 시리즈와 겹칠 때의 글 — 이름은 대소문자를 가리지 않으므로 겹친 시리즈를 그 표기대로 보인다."""
    col = wf._col(name)
    same = "" if col == name else f"(이름은 대소문자를 가리지 않아 {col}과 같습니다)"
    return f"'{name}'은(는) 시리즈 {col}의 이름입니다{same} — {kind} 이름은 시리즈와 겹치지 않게(예: {example})"


def _need_series(wf, names: Sequence[str]) -> List[str]:
    out, miss = [], []
    for n in names:
        c = wf._col(n)
        if c is None:
            miss.append(n)
        else:
            out.append(c)
    if miss:
        raise ActionError(f"없는 시리즈: {', '.join(miss)} — 있는 시리즈는 show로 봅니다")
    return out


def _span(wf, start, end) -> Tuple[int, int]:
    try:
        return wf._bounds(start, end)
    except ValueError as e:
        raise ActionError(str(e)) from None


# ---------------------------------------------------------------------------
# 보기
# ---------------------------------------------------------------------------
@action(FileAction("show", "보기", "보기", False,
                   args=[Arg("target", "볼 것 — 시리즈·객체 이름(없으면 파일 개요)", nargs="?", kind="name", metavar="이름")],
                   options=[Opt("limit", "int", 40, help="개요의 시리즈 표 행 수")],
                   help="파일 개요(시리즈·객체·낡은 결과·최근에 한 일) 또는 시리즈·객체 하나",
                   example="equion toy.equion show eq_cn"))
def _show(wf, ctx, target=None, limit=40):
    fname = os.path.basename(ctx.path)
    if not target:
        return Result(fname, _overview_md(wf, fname, limit), data=_overview_data(wf, ctx.path))
    low = target.lower()
    if low in wf._objects:
        return _show_object(wf, wf._objects[low], fname)
    col = wf._col(target)
    if col is None:
        raise ActionError(f"'{target}'은(는) 이 파일의 시리즈도 객체도 아닙니다 — equion {file_word(fname)} show 로 목록을 봅니다")
    return _show_series(wf, col, fname)


def _show_series(wf, col: str, fname: str) -> Result:
    T = _Tables()
    s = wf.data[col]
    ok = s.dropna()
    meta = dict(wf._meta.get(col) or {})
    if not len(ok):
        return Result(col, _doc(f"{col} — {fname}", "값이 없는 시리즈입니다."), data={"name": col, "meta": meta, "n": 0})
    stats = {"n": int(len(ok)), "first": wf._label(ok.index[0]), "last": wf._label(ok.index[-1]), "mean": float(ok.mean()),
             "sd": float(ok.std()) if len(ok) > 1 else None, "min": float(ok.min()), "max": float(ok.max()),
             "last_value": float(ok.iloc[-1])}
    unit = meta.get("unit")
    from .props import AGG
    agg = AGG.get(meta.get("agg"), meta.get("agg"))
    lead = (f"{meta.get('desc') + ' · ' if meta.get('desc') else ''}값이 있는 기간 {stats['first']}~{stats['last']}({stats['n']}기)"
            + (f" · 단위 {unit}" if unit else "") + (f" · 출처 {meta['source']}" if meta.get("source") else "") + (f" · 집계 {agg}" if agg else "") + (f" · 풀이 결과({wf._results[col.lower()]})" if col.lower() in wf._results else "") + ".")
    if meta.get("notes"):
        lead += f"\n\n메모 — {meta['notes']}"
    ulabel = f"값({unit})" if unit else "값"
    st = pd.DataFrame([{"관측 수": stats["n"], "평균": stats["mean"], "표준편차": stats["sd"], "최소": stats["min"],
                        "최대": stats["max"], "마지막": stats["last_value"]}])
    tail = ok.tail(8)
    tl = pd.DataFrame({"기간": [wf._label(t) for t in tail.index], ulabel: tail.to_numpy()})
    s0, e0 = wf._bounds()
    frame = wf.data[[col]].iloc[s0:e0 + 1]
    secs = [("요약", T.table("요약 통계", st)), ("마지막 값", T.table("끝 8기", tl)),
            ("흐름", T.chart(f"{col}(표본 {wf._label(frame.index[0])}~{wf._label(frame.index[-1])})", _line_spec(frame, wf)))]
    return Result(col, _doc(f"{col} — {fname}", lead, secs), data={"name": col, "meta": meta, **stats},
                  facts=_facts(("설명", meta.get("desc")), ("값이 있는 기간", f"{stats['first']}~{stats['last']} ({stats['n']}기)"), ("단위", unit),
                               ("출처", meta.get("source")), ("집계 방식", agg), ("메모", meta.get("notes")), ("풀이 결과", wf._results.get(col.lower()))))


def _show_object(wf, o, fname: str) -> Result:
    from .objects import EquationObject, GraphObject, GroupObject, ModelObject, TableObject, TextObject
    T = _Tables()
    title = f"{o.name} — {fname}"
    if isinstance(o, GroupObject):
        return _show_group(wf, o, title, T)
    if isinstance(o, TextObject):
        body = o.md.strip()
        if body.startswith("# "):              # 메모가 제목을 가지면 그 제목을 쓴다
            return Result(o.name, body + "\n", data={"name": o.name, "kind": "text", "md": o.md})
        return Result(o.name, _doc(title, body or "(빈 메모)"), data={"name": o.name, "kind": "text", "md": o.md})
    if isinstance(o, EquationObject):
        return _show_equation(wf, o, title, T)
    if isinstance(o, ModelObject):
        return _show_model(wf, o, title, T)
    if isinstance(o, GraphObject):
        cols, lead, chart = _graph_chart(wf, o, T)
        return Result(o.name, _doc(title, lead, [("그래프", chart)]),
                      data={"name": o.name, "kind": "graph", "series": cols, "look": graph_look(o)})
    if isinstance(o, TableObject):
        return Result(o.name, _doc(title, f"{o.frame.shape[0]}행 {o.frame.shape[1]}열.",
                                   [("표", T.table(o.title or o.name, o.frame, index=True))]),
                      data={"name": o.name, "kind": "table", "frame": json.loads(o.frame.to_json(orient="split"))})
    from . import jointacts                      # 시스템 · VAR · VECM
    return jointacts.show(wf, o, title, T)


def _show_group(wf, o, title, T) -> Result:
    s0, e0 = wf._bounds()
    frame = o.frame().iloc[s0:e0 + 1]
    tail = frame.dropna(how="all").tail(8)
    df = pd.DataFrame({"기간": [wf._label(t) for t in tail.index], **{m: tail[m].to_numpy() for m in o.members}})
    lead = (f"구성원 {len(o.members)}개: {', '.join(o.members)} · 표본 {wf._label(frame.index[0])}~{wf._label(frame.index[-1])}."
            if len(frame) else f"구성원 {len(o.members)}개: {', '.join(o.members)}.")
    secs = [("끝 8기", T.table(f"그룹 {o.name} 값(끝 8기)", df))]
    if len(frame):
        secs.append(("흐름", T.chart(f"그룹 {o.name}", _line_spec(frame, wf))))
    return Result(o.name, _doc(title, lead, secs), data={"name": o.name, "kind": "group", "members": list(o.members)},
                  facts=_facts(("구성원", f"{len(o.members)}개: {', '.join(o.members)}"),
                               ("표본", f"{wf._label(frame.index[0])}~{wf._label(frame.index[-1])}" if len(frame) else None)))


def _show_equation(wf, o, title, T) -> Result:
    if o.eq is None:
        return Result(o.name, _doc(title, f"추정 전입니다 — 식: `{o.spec}`"), data={"name": o.name, "kind": "equation", "spec": o.spec},
                      facts=_facts(("상태", "추정 전"), ("식", o.spec, "code")))
    eq = o.eq
    rr = eq.regression_results or {}
    st = eq.statistics or {}
    names = list((rr.get("coefficients") or {}).keys())
    coef = pd.DataFrame({"계수": names, "추정값": [rr["coefficients"][k] for k in names],
                         "표준오차": [(rr.get("std_errors") or {}).get(k) for k in names],
                         "t값": [(rr.get("t_values") or {}).get(k) for k in names],
                         "p값": [(rr.get("p_values") or {}).get(k) for k in names]})
    keys = [("r_squared", "R²"), ("adj_r_squared", "조정 R²"), ("se_regression", "회귀 표준오차"), ("durbin_watson", "DW"),
            ("n_obs", "관측 수"), ("aic", "AIC"), ("bic", "BIC")]
    stat = pd.DataFrame([{lab: _num(st.get(k)) for k, lab in keys if k in st}])
    r = getattr(eq, "residuals", None)
    used = r.dropna().index if r is not None else []
    sample = [wf._label(used[0]), wf._label(used[-1])] if len(used) else None     # 실제로 쓴 기간(결측·시차로 줄어든 뒤)
    smpl = f"{sample[0]}~{sample[1]}" if sample else f"{eq.smpl_start or '처음'}~{eq.smpl_end or '끝'}"
    stale = any(x["object"] == o.name for x in eqfile.stale(wf))
    cov = getattr(eq, "cov_type", "nonrobust") or "nonrobust"
    covtxt = "" if cov == "nonrobust" else f" · 표준오차 {cov.upper()}" + (f"(시차 {eq.cov_lags})" if cov == "hac" and eq.cov_lags else "")
    from .jointacts import equation_parts
    src, more, extra, odata = equation_parts(wf, o, T)
    if src:                                        # 통계와 표준오차는 함께 추정한 객체의 것이다 — 여기서 다시 세면 표본이 달라 다른 수가 된다
        lead = f"{src} 에서 나온 식입니다 — 계수는 {src} 의 추정값 그대로이고, 그것을 다시 추정하면 함께 바뀝니다. 목표변수 {eq.dependent_var}. 식 `{o.spec}`" + (
            " — **낡음**: 추정 뒤 자료가 바뀌었습니다(다시 계산하면 맞습니다)." if stale else ".")
        return Result(o.name, _doc(title, lead, [("계수", T.table("계수", coef[["계수", "추정값"]]))]),
                      data={"name": o.name, "kind": "equation", "spec": o.spec, "method": eq.method, "target": eq.dependent_var,
                            "coefficients": {k: _num(rr["coefficients"][k]) for k in names}, "stale": stale, **odata},
                      facts=_facts(("목표변수", eq.dependent_var, "code"), *more, ("식", o.spec, "code"),
                                   ("상태", "낡음 — 추정 뒤 자료가 바뀌었습니다(다시 계산하면 맞습니다)" if stale else None)))
    how = "계수를 정해 둔 식" if eq.method == "fixed" else f"{(st.get('method') or eq.method).upper()} 추정"
    if eq.method == "fixed":
        coef = coef[["계수", "추정값"]]             # 표준오차는 함께 추정한 객체에 있다
    lead = (f"{how} · 목표변수 {eq.dependent_var} · 표본 {smpl}{covtxt}. 식 `{o.spec}`"
            + (" — **낡음**: 추정 뒤 식이나 자료가 바뀌었습니다(다시 추정하면 맞습니다)." if stale else "."))
    secs = [*extra, ("계수", T.table("계수 추정값", coef)), ("통계", T.table("적합 통계", stat))]
    data = {"name": o.name, "kind": "equation", "spec": o.spec, "method": eq.method, "target": eq.dependent_var,
            "smpl": [eq.smpl_start, eq.smpl_end], "sample": sample, "cov": cov,
            "coefficients": {k: _num(rr["coefficients"][k]) for k in names},
            "std_errors": {k: _num((rr.get("std_errors") or {}).get(k)) for k in names},
            "p_values": {k: _num((rr.get("p_values") or {}).get(k)) for k in names},
            "statistics": {k: _num(st.get(k)) for k, _ in keys if k in st}, "stale": stale, **odata}
    facts = _facts(("목표변수", eq.dependent_var, "code"), ("방법", "정해 둔 계수" if eq.method == "fixed" else (st.get("method") or eq.method).upper()),
                   *more, ("표본", smpl),
                   ("표준오차", covtxt.replace(" · 표준오차 ", "")), ("식", o.spec, "code"),
                   ("상태", "낡음 — 추정 뒤 식이나 자료가 바뀌었습니다(다시 추정하면 맞습니다)" if stale else None))
    return Result(o.name, _doc(title, lead, secs), data=data, facts=facts)


def _how(wf, e) -> str:
    """식의 추정법 한 낱말 — 함께 추정한 객체에서 나온 식은 그 객체를 말한다."""
    from . import joint
    if e is None or e.eq is None:
        return "(추정 전)"
    src = joint.source_of(wf, e)
    if src is not None:
        return f"{_KIND.get(src.kind, src.kind)} {src.name}"
    return "정해 둔 계수" if e.eq.method == "fixed" else e.eq.method.upper()


def _show_model(wf, o, title, T) -> Result:
    eqs = []
    for n in o._eq_names:
        e = wf._objects.get(n.lower())
        eqs.append({"이름": n, "목표변수": e.eq.dependent_var if e is not None and e.eq is not None else "",
                    "추정법": _how(wf, e),
                    "식": f"`{e.spec}`" if e is not None else "(없음)"})
    for s in o._identities:
        eqs.append({"이름": "(항등식)", "목표변수": s.split("=", 1)[0].strip(), "추정법": "", "식": f"`{s}`"})
    scs = []
    for sc in o._scenarios.values():
        c = sc._sc
        scs.append({"시나리오": sc.name, "별칭": sc.alias, "덮어쓰기": len(c.exo_overrides), "고정": len(c.excludes),
                    "조정항": len(c.add_factors), "충격": len(c.shocks)})
    stale = {x.get("scenario") for x in eqfile.stale(wf) if x["object"] == o.name}
    solved = [{"시나리오": r["scenario"], "별칭": r.get("alias"), "구간": f"{r['options'].get('start')}~{r['options'].get('end')}",
               "방식": r["options"].get("mode"), "상태": "낡음" if r["scenario"] in stale else "맞음"} for r in o._solved.values()]
    lead = f"추정식 {len(o._eq_names)}개 · 항등식 {len(o._identities)}개 · 시나리오 {len(o._scenarios)}개(지금 {o._active})."
    secs = [("식", T.table("식", pd.DataFrame(eqs))) if eqs else ("식", "아직 식이 없습니다."),
            ("시나리오", T.table("시나리오", pd.DataFrame(scs)))]
    if solved:
        secs.append(("푼 것", T.table("푼 것", pd.DataFrame(solved))))
    data = {"name": o.name, "kind": "model", "equations": list(o._eq_names), "identities": list(o._identities),
            "scenarios": [s["시나리오"] for s in scs], "active": o._active,
            "solved": [dict(r, stale=r["scenario"] in stale) for r in o._solved.values()]}
    return Result(o.name, _doc(title, lead, secs), data=data,
                  facts=_facts(("추정식", f"{len(o._eq_names)}개"), ("항등식", f"{len(o._identities)}개"),
                               ("시나리오", f"{len(o._scenarios)}개(지금 {o._active})")))


@action(FileAction("series", "값 보기", "보기", False,
                   args=[Arg("names", "시리즈 이름(여럿)", nargs="+", kind="series", metavar="시리즈")],
                   options=[Opt("start", help="처음 기간(기본: 표본)", metavar="기간"), Opt("end", help="끝 기간(기본: 표본)", metavar="기간"),
                            Opt("last", "int", None, help="끝에서 N기만", metavar="N")],
                   help="시리즈 값 표(기간 × 시리즈)", example="equion toy.equion series Y CN --last 8"))
def _series(wf, ctx, names, start=None, end=None, last=None):
    T = _Tables()
    cols = _series_frame_cols(wf, _expand_groups(wf, names))
    s0, e0 = _span(wf, start, end)
    full = pd.DataFrame({c: (wf.data[c] if wf._col(c) == c else wf._eval_series(c)) for c in cols}, index=wf.index)
    frame = full.iloc[s0:e0 + 1]
    if last:
        frame = frame.tail(int(last))
    labels = [wf._label(t) for t in frame.index]
    units = {c: (wf._meta.get(c) or {}).get("unit") for c in cols}
    df = pd.DataFrame({"기간": labels, **{(f"{c}({units[c]})" if units[c] else c): frame[c].to_numpy() for c in cols}})
    rng = f"{labels[0]}~{labels[-1]}" if labels else "(빈 구간)"
    data = {"periods": labels, "series": {c: [_num(v) for v in frame[c].to_numpy()] for c in cols}}
    secs = [("값", T.table(f"{', '.join(cols)} 값", df))]
    if 1 < len(cols) <= 8 and len(frame) > 1:              # 여럿을 함께 볼 때는 흐름도(그룹·여러 시리즈를 고른 객체 화면)
        secs.append(("흐름", T.chart(f"{', '.join(cols)}", _line_spec(frame, wf))))
    return Result("값", _doc(f"{', '.join(cols)} — {os.path.basename(ctx.path)}", f"{rng} · {len(labels)}기.", secs), data=data,
                  facts=_facts(("기간", f"{rng} ({len(labels)}기)")))


def _series_frame_cols(wf, names) -> List[str]:
    """값 보기의 열 — 시리즈는 그 표기대로, 식(dlog(Y) 처럼 그룹 구성원)은 계산할 수 있을 때 그대로."""
    out, miss = [], []
    for n in names:
        c = wf._col(n)
        if c is not None:
            out.append(c)
            continue
        try:
            wf._eval_series(n)
            out.append(str(n))
        except Exception:  # noqa: BLE001 — 없는 이름·틀린 식
            miss.append(str(n))
    if miss:
        raise ActionError(f"없는 시리즈: {', '.join(miss)} — 있는 시리즈는 show로 봅니다")
    return out


def _expand_groups(wf, words) -> List[str]:
    """그룹 이름을 구성원으로 펼친다(D76 — 나머지 낱말은 그대로)."""
    from .objects import GroupObject
    out = []
    for w in words or ():
        o = wf._objects.get(str(w).lower())
        out += list(o.members) if isinstance(o, GroupObject) else [w]
    return out


@action(FileAction("log", "한 일", "보기", False,
                   options=[Opt("last", "int", 20, help="끝에서 N개", metavar="N"),
                            Opt("script", "bool", False, help="다시 돌릴 명령 줄(스크립트)로")],
                   help="누가·언제·무엇을 했나(명령·결과). --script면 그대로 다시 돌릴 명령 줄",
                   example="equion toy.equion log --script"))
def _log(wf, ctx, last=20, script=False):
    T = _Tables()
    fname = os.path.basename(ctx.path)
    items = list(wf._log)
    if script:
        lines = [f"equion {file_word(fname)} {x['cmd']}" if not str(x.get("cmd", "")).startswith("new ")
                 else f"equion {x['cmd']}" for x in items if x.get("cmd")]
        body = "```powershell\n" + "\n".join(lines) + "\n```" if lines else "한 일이 없습니다."
        return Result("다시 돌릴 명령", _doc(f"{fname} — 다시 돌릴 명령", f"한 일 {len(lines)}개를 차례대로 — 그대로 치면 같은 파일이 됩니다.",
                                       [("명령", body)]), data={"script": lines})
    sel = items[-int(last):] if last else items
    undone = undo.state(ctx.path)["undone"]
    gone = f" 되돌려 둔 일 {len(undone)}개 — `{undone[-1]['cmd']}` 부터 redo 로 다시 합니다." if undone else ""
    if not sel:
        return Result("한 일", _doc(f"{fname} — 한 일", "아직 한 일이 없습니다." + gone), data={"log": [], "undone": undone})
    df = pd.DataFrame([{"언제": str(x.get("at", ""))[:16].replace("T", " "), "누가": _WHO_KO.get(x.get("who"), x.get("who")),
                        "명령": f"`{x.get('cmd', '')}`", "결과": x.get("summary", "")} for x in sel])
    return Result("한 일", _doc(f"{fname} — 한 일", f"한 일 {len(items)}개 가운데 끝 {len(sel)}개." + gone, [("한 일", T.table("한 일", df))]),
                  data={"log": sel, "total": len(items), "undone": undone})


def _step_text(x: dict) -> str:
    return f"`{x['cmd']}` ({_WHO_KO.get(x.get('who'), x.get('who'))} · {str(x.get('at', ''))[:16].replace('T', ' ')})"


def _moved(ctx, back: bool) -> Result:
    """되돌리기 · 다시 하기 — 파일을 그때의 내용으로 바꿔 쓴 뒤 무엇을 했고 다음은 무엇인지."""
    fname = os.path.basename(ctx.path)
    x = undo.move(ctx.path, back)
    names = x.pop("renamed")
    wf = eqfile.read(ctx.path)
    left = undo.state(ctx.path)
    old = eqfile.stale(wf)
    what = "되돌렸습니다" if back else "다시 했습니다"
    lines = [f"{_step_text(x)} — {x.get('summary') or ''}".rstrip(" —")]
    if left["undo"]:
        lines.append(f"- 한 번 더 되돌리면(`undo`): {_step_text(left['undo'])}")
    if left["redo"]:
        lines.append(f"- 다시 하려면(`redo`): {_step_text(left['redo'])}")
    secs = [("한 것", "\n".join([lines[0], ""] + lines[1:]).rstrip())]
    if old:
        secs.append(("낡은 결과", _stale_text(old)))
    rev = wf._source["revision"]
    return Result(what, _doc(f"{fname} — {what}", f"파일은 {'그 일을 하기 전' if back else '그 일을 한 뒤'}의 내용이고, 고친 차례는 {rev} 입니다.", secs),
                  data={"undone" if back else "redone": x, "undo": left["undo"], "redo": left["redo"], "stale": old, "revision": rev,
                        "renamed": names},
                  summary=f"{what} — {x['cmd']}", changed=True, written=True)


@action(FileAction("undo", "되돌리기", "파일", True,
                   help="마지막으로 이 파일을 고친 명령 하나를 되돌린다 — 이 PC에서 최근 30일, 50번까지. 누가 한 일인지 함께 보인다",
                   example="equion toy.equion undo"))
def _undo(wf, ctx):
    return _moved(ctx, True)


@action(FileAction("redo", "되돌린 것 다시 하기", "파일", True, help="되돌린 명령을 다시 한다 — 그 뒤에 새로 고친 것이 없을 때",
                   example="equion toy.equion redo"))
def _redo(wf, ctx):
    return _moved(ctx, False)


@action(FileAction("check", "검사", "보기", False, help="형식과 낡은 결과(지문이 맞지 않는 추정·풀이)",
                   example="equion toy.equion check"))
def _check(wf, ctx):
    rep = eqfile.check_file(ctx.path)
    fname = os.path.basename(ctx.path)
    secs = []
    if rep["problems"]:
        secs.append(("형식 문제", "\n".join(f"- {p}" for p in rep["problems"])))
    if rep["stale"]:
        secs.append(("낡은 결과", _stale_text(rep["stale"])))
    lead = ("문제 없음" if rep["ok"] and not rep["stale"] else
            "형식 문제가 있습니다" if not rep["ok"] else f"형식은 맞고 낡은 결과가 {len(rep['stale'])}개 있습니다") + "."
    return Result("검사", _doc(f"{fname} — 검사", lead, secs), data=rep)


# ---------------------------------------------------------------------------
# 자료
# ---------------------------------------------------------------------------
@action(FileAction("import", "자료 가져오기", "자료", True,
                   args=[Arg("file", "자료 파일(xlsx·csv) — 첫 열이 시점", kind="path", metavar="파일")],
                   options=[Opt("names", "list", help="가져올 시리즈(여러 번 — 기본: 모두)", metavar="이름")],
                   help="자료 파일의 시리즈를 이 파일로 — 같은 이름은 바꾸고, 파일 끝이 더 뒤면 기간을 늘린다",
                   example="equion toy.equion import 새자료.xlsx --names CPI"))
def _import(wf, ctx, file, names=()):
    if not os.path.isfile(file):
        raise ActionError(f"자료 파일이 없습니다: {file}")
    got = wf.read(file, list(names) or None)
    return Result("가져오기", _doc(f"가져오기 — {os.path.basename(ctx.path)}",
                                f"{os.path.basename(file)}에서 시리즈 {len(got)}개: {', '.join(got)}. 지금 {_range_text(wf)}."),
                  data={"series": got}, summary=f"{os.path.basename(file)} → 시리즈 {len(got)}개", changed=True, wrote=got)


@action(FileAction("genr", "시리즈 만들기", "자료", True,
                   args=[Arg("expr", "이름 = 식(방정식 문법 — log·dlog·X(-1)·@pc …)", kind="expr", metavar="식")],
                   help="식으로 시리즈를 만들거나 바꾼다(표본 구간만 — 밖은 그대로)", example='equion toy.equion genr "YD = Y - G"'))
def _genr(wf, ctx, expr):
    if "=" not in expr:
        raise ActionError(f"'이름 = 식' 꼴이어야 합니다: {expr!r}")
    had = set(wf._data.indicators)
    s = wf.genr(expr)
    more = [str(c) for c in wf._data.indicators if c not in had]
    name = str(getattr(s, "name", None) or expr.split("=", 1)[0].strip())
    ok = s.dropna()
    return Result("genr", _doc(f"{name} — {os.path.basename(ctx.path)}", f"`{expr}` — 값 {len(ok)}개"
                               + (f"({wf._label(ok.index[0])}~{wf._label(ok.index[-1])})" if len(ok) else "") + "."
                               + (f" 식의 지시자가 쓰는 열도 이 파일에 생겼습니다: {', '.join(more)}." if more else "")),
                  data={"name": name, "n": int(len(ok)), **({"indicators": more} if more else {})},
                  summary=f"{name} — 값 {len(ok)}개" + (f" · 지시자 열 {', '.join(more)}" if more else ""), changed=True)


@action(FileAction("smpl", "표본", "자료", True,
                   args=[Arg("start", "처음 기간 · all(전체)", kind="period", metavar="처음"),
                         Arg("end", "끝 기간", nargs="?", kind="period", metavar="끝")],
                   help="추정·풀이·genr의 기본 구간을 정한다(all이면 전체)", example="equion toy.equion smpl 1990Q1 2019Q4"))
def _smpl(wf, ctx, start, end=None):
    try:
        if str(start).lower() in ("all", "@all") and end is None:
            wf.smpl("@all")
        else:
            if end is None:
                raise ActionError("끝 기간도 주세요(전체는 smpl all)")
            wf.smpl(start, end)
    except ValueError as e:
        raise ActionError(str(e)) from None
    s = "~".join(wf.smpl())
    return Result("표본", _doc(f"표본 — {os.path.basename(ctx.path)}", f"표본 {s}."), data={"smpl": list(wf.smpl())},
                  summary=f"표본 {s}", changed=True)


@action(FileAction("meta", "속성", "자료", True,
                   args=[Arg("name", "시리즈(여럿이면 단위 · 출처 · 집계 방식을 함께 정한다)", nargs="+", kind="series", metavar="시리즈")],
                   options=[Opt("rename", help="새 이름 — 식 · 모형 · 그래프에 쓰인 것까지 함께 바꾼다(시리즈 하나일 때)", metavar="이름"),
                            Opt("desc", help="설명", metavar="글"), Opt("unit", help="단위", metavar="글"), Opt("source", help="출처", metavar="글"),
                            Opt("agg", help="집계 방식 — 낮은 주기로 바꿀 때 mean 평균 · sum 합계 · first · last · max · min", metavar="방식"),
                            Opt("notes", help="메모", metavar="글")],
                   help="시리즈의 이름 · 설명 · 단위 · 출처 · 집계 방식 · 메모를 정한다. 빈 글(--unit=)은 지운다. 선택지가 없으면 지금 속성을 보인다",
                   example='equion toy.equion meta CN --unit 조원 --desc 민간소비'))
def _meta(wf, ctx, name, rename=None, desc=None, unit=None, source=None, agg=None, notes=None):
    from .props import AGG, FIELDS, properties
    cols = list(dict.fromkeys(_need_series(wf, _expand_groups(wf, [name] if isinstance(name, str) else name))))
    given = {k: str(v).strip() for k, v in (("desc", desc), ("unit", unit), ("source", source), ("agg", agg), ("notes", notes)) if v is not None}
    if given.get("agg"):
        a = next((k for k, v in AGG.items() if given["agg"].lower() in (k, v)), None)
        if a is None:
            raise ActionError(f"집계 방식은 {' · '.join(f'{k} {v}' for k, v in AGG.items())} 가운데 하나입니다(받은 것: {given['agg']})")
        given["agg"] = a
    new = (rename or "").strip()
    if new and len(cols) > 1:
        raise ActionError("이름은 시리즈 하나를 골라 바꿉니다")
    did = []
    for k, v in given.items():
        if any((wf._meta.get(c) or {}).get(k, "") != v for c in cols):
            did.append((k, v))
            for c in cols:
                wf.meta(c, **{k: v or None})
    ren = None
    if new and new != cols[0]:
        try:
            ren = wf.rename(cols[0], new)
        except ValueError as e:
            raise ActionError(str(e)) from None
    ctx.command = command_text("meta", {"name": cols}, {**dict(did), **({"rename": ren["new"]} if ren else {})})
    cols = [ren["new"]] if ren else cols
    T, all_ = _Tables(), [properties(wf, c) for c in cols]
    bits = ([f"이름 {ren['old']} → {ren['new']}"] if ren else []) + [f"{FIELDS[k]} {AGG.get(v, v) if k == 'agg' else v}" if v else f"{FIELDS[k]} 지움" for k, v in did]
    lead = ("바꾸었습니다: " + " · ".join(bits) + ".") if bits else "바뀐 것이 없습니다." if given or new else f"{', '.join(cols)} 의 속성."
    if ren and ren["changed"]:
        lead += f" 그 이름을 쓰던 {', '.join(x['name'] for x in ren['changed'])} 도 함께 바꾸었습니다."
    body = T.table("속성", props_table(wf, all_))
    data = {"name": cols[0] if len(cols) == 1 else cols, "meta": wf.meta(cols[0]) if len(cols) == 1 else {c: wf.meta(c) for c in cols},
            "properties": all_, **({"renamed": ren["renamed"], "changed_objects": ren["changed"]} if ren else {})}
    return Result("속성", _doc(f"{', '.join(cols)} — {os.path.basename(ctx.path)}", lead, [("속성", body)]), data=data,
                  summary=f"{', '.join([ren['old']] if ren else cols)} — " + " · ".join(bits), changed=bool(bits))


def props_table(wf, rows: List[dict]) -> pd.DataFrame:
    """속성 표 — 하나면 항목마다 한 줄, 여럿이면 시리즈마다 한 줄."""
    from .props import AGG, FIELDS
    if len(rows) > 1:
        df = pd.DataFrame([{"시리즈": r["name"], **{lab: (AGG.get(r[k], r[k]) if k == "agg" else r[k]) or "" for k, lab in FIELDS.items()},
                            "값이 있는 기간": "~".join(r["range"]) if r["range"] else "(값 없음)"} for r in rows])
        return df.drop(columns=[c for c in ("메모", "집계 방식", "설명") if not df[c].astype(bool).any()])
    r = rows[0]
    out = [("이름", r["name"])] + [(lab, AGG.get(r[k], r[k]) if k == "agg" else r[k]) for k, lab in FIELDS.items()]
    out += [("주기", FREQ_KO.get(r["freq"], r["freq"])), ("값이 있는 기간", f"{r['range'][0]}~{r['range'][1]} ({r['n']}기)" if r["range"] else "(값 없음)"),
            ("만든 식", f"`{r['formula']}`" if r["formula"] else None), ("풀이 결과", r["result"])]
    out += [(f"쓰는 {_KIND[k]}", ", ".join(v)) for k, v in r["used_by"].items()]
    return pd.DataFrame([{"항목": a, "값": b if b not in (None, "") else "–"} for a, b in out if b not in (None, "") or a in FIELDS.values()])


@action(FileAction("delete", "지우기", "자료", True,
                   args=[Arg("names", "시리즈·객체 이름(여럿)", nargs="+", kind="name", metavar="이름")],
                   help="시리즈나 객체를 지운다", example="equion toy.equion delete TMP eq_old"))
def _delete(wf, ctx, names):
    from . import joint
    made = {e.name: o.name for o in wf._objects.values() if o.kind in joint.JOINT and o.name.lower() in {str(n).lower() for n in names}
            for e in joint.derived(wf, o.name)}             # 함께 추정한 것을 지우면 — 모형이 쓰지 않는 식은 함께, 쓰는 식은 계수를 정해 둔 식으로
    try:
        wf.delete(*names)
    except KeyError as e:
        raise ActionError(e.args[0] if e.args else str(e)) from None
    kept = [n for n in made if n.lower() in wf._objects]
    gone = [n for n in made if n not in kept and n.lower() not in {str(x).lower() for x in names}]
    lead = f"지웠습니다: {', '.join([*names, *gone])}."
    if kept:
        lead += f" 모형이 쓰는 식 {', '.join(kept)} 은(는) 지금 계수를 정해 둔 식으로 남겼습니다 — 자료가 바뀌어도 다시 추정되지 않습니다."
    return Result("지우기", _doc(f"지우기 — {os.path.basename(ctx.path)}", lead),
                  data={"deleted": [*names, *gone], "kept": kept}, summary="지움 " + ", ".join([*names, *gone]), changed=True)


# ---------------------------------------------------------------------------
# 추정
# ---------------------------------------------------------------------------
_METHODS = ("ls", "tsls", "nls", "gmm", "liml", "wls")


@action(FileAction("est", "식 추정", "추정", True,
                   args=[Arg("name", "식 이름(객체 — 시리즈 이름과 겹치면 안 된다)", kind="object", metavar="이름"),
                         Arg("spec", "추정식(방정식 문법 — 'CN c Y CN(-1)' · '@inst …' · 'Y = c(1) + c(2)*X')", kind="equation", metavar="식")],
                   options=[Opt("method", "choice", None, _METHODS, help="추정법(기본: ls — @inst가 있으면 tsls, c(n) 식은 비선형)"),
                            Opt("cov", "choice", None, ("white", "hc0", "hc1", "hc2", "hc3", "hac"), help="계수 공분산(강건 표준오차)"),
                            Opt("lags", "int", None, help="hac의 시차", metavar="N"),
                            Opt("weights", "str", None, help="wls의 가중치 — 시리즈 이름이나 식(1/분산의 뜻, 예: 1/POP)", metavar="식")],
                   help="식을 추정해 이 파일에 둔다(같은 이름이면 다시 추정) — 결과표와 함께",
                   example='equion toy.equion est eq_cn "CN c Y CN(-1)"'))
def _est(wf, ctx, name, spec, method=None, cov=None, lags=None, weights=None):
    if wf._col(name) is not None:
        raise ActionError(_name_clash(wf, name, "식", f"eq_{name.lower()}"))
    weights = (weights or "").strip() or None
    m = method or ("wls" if weights else "tsls" if "@inst" in spec.lower() and "c(" not in spec.lower().replace(" ", "") else "ls")
    if m == "wls" and not weights:
        raise ActionError('wls(가중 최소제곱)는 가중치가 필요합니다 — --weights 에 시리즈 이름이나 식(1/분산의 뜻), 예: --weights "1/POP"')
    if weights and m != "wls":
        raise ActionError(f"--weights 는 wls 에만 씁니다 — --method wls 로 하거나 --weights 를 빼세요(지금 {m})")
    obj = wf.equation(name)
    fn = getattr(obj, m)
    kw = {"weights": weights} if m == "wls" else {}
    if cov:
        kw["cov"] = cov
    if lags is not None:
        kw["lags"] = lags
    fn(spec, **kw)
    res = _show_equation(wf, obj, f"{name} — {os.path.basename(ctx.path)}", _Tables())
    st = obj.eq.statistics or {}
    r2 = st.get("r_squared")
    res.summary = f"{(st.get('method') or obj.eq.method).upper()} {obj.eq.dependent_var} — n={st.get('n_obs')}" + (
        f", R²={r2:.4f}" if isinstance(r2, float) and np.isfinite(r2) else "")
    res.changed = True
    res.view = command_text("show", {"target": obj.name}, {})
    return res


# ---------------------------------------------------------------------------
# 모형
# ---------------------------------------------------------------------------
@action(FileAction("model", "모형 만들기", "모형", True,
                   args=[Arg("name", "모형 이름", kind="object", metavar="이름")],
                   options=[Opt("add", "list", help="더할 것 — 식 · VAR · VECM · 시스템(객체 이름, 여러 번). VAR 와 VECM 은 변수마다 식 하나로 들어간다", metavar="식"),
                            Opt("identity", "list", help="더할 항등식(여러 번, 예: 'Y = CN + I + G')", metavar="식"),
                            Opt("drop", "list", help="뺄 식 · 항등식 목표 · VAR(그 식 모두) — 여러 번", metavar="이름")],
                   help="모형을 만들거나 고친다 — 추정한 식과 VAR · VECM 을 더하고 항등식을 붙인다",
                   example='equion toy.equion model m --add eq_cn --add eq_i --identity "Y = CN + I + G"'))
def _model(wf, ctx, name, add=(), identity=(), drop=()):
    from .objects import ModelObject
    if wf._col(name) is not None:
        raise ActionError(_name_clash(wf, name, "모형", f"{name.lower()}_model"))
    o = wf._objects.get(name.lower())
    if o is not None and not isinstance(o, ModelObject):
        raise ActionError(f"'{name}'은(는) {_KIND.get(o.kind, o.kind)} 객체입니다")
    for e in add:
        x = wf._objects.get(e.lower())
        if x is None or x.kind not in ("equation", "system", "var", "vecm"):
            raise ActionError(f"'{e}'은(는) 이 파일의 식이 아닙니다 — 먼저 est(VAR 는 var, VECM 은 vecm)로 추정하세요")
        if x.kind != "equation" and x.fit is None:
            raise ActionError(f"'{e}'은(는) 아직 추정하지 않았습니다")
    m = wf.model(name)
    if drop:
        try:
            m.drop(*drop)
        except KeyError as e:
            raise ActionError(e.args[0]) from None
    if add:
        m.merge(*add)
    if identity:
        m.append(*identity)
    res = _show_model(wf, m, f"{name} — {os.path.basename(ctx.path)}", _Tables())
    res.summary = f"추정식 {len(m._eq_names)} · 항등식 {len(m._identities)}"
    res.changed = True
    res.view = command_text("show", {"target": m.name}, {})
    return res


def _parse_when(token: str, wf) -> Tuple[str, Optional[str]]:
    if not token:
        raise ActionError("기간을 적으세요 — 예: G=+10%@2020Q1:2020Q4 · R=+0.5@2020Q1")
    a, _, b = token.partition(":")
    return a, (b or None)


@action(FileAction("scenario", "시나리오", "모형", True,
                   args=[Arg("model", "모형 이름", kind="model", metavar="모형"), Arg("name", "시나리오 이름", kind="str", metavar="이름")],
                   options=[Opt("shock", "list", help="충격 — 변수=크기[%]@처음[:끝](예: G=+10%@2020Q1:2020Q4 — 외생은 경로, 식의 목표는 조정항)",
                                metavar="충격"),
                            Opt("exclude", "list", help="식 대신 실측으로 고정할 내생변수(여러 번)", metavar="변수"),
                            Opt("override", "list", help="외생 경로 바꾸기 — 변수=값@처음[:끝] 또는 변수=시리즈(예: G=120@2020Q1:2020Q4 · G=G_ALT)",
                                metavar="경로"),
                            Opt("addfactor", "list", help="식 조정항(좌변 단위) — 목표변수=값@처음[:끝] 또는 =시리즈(예: CP=0.01@2020Q1:2020Q4)",
                                metavar="조정항"),
                            Opt("control", "list", help="목표 맞추기 — 목표=수단:경로시리즈(예: Y=G:Y_T — 풀 때 Y 가 Y_T 를 따르게 G 를 함께 푼다)",
                                metavar="목표"),
                            Opt("alias", help="결과 시리즈 꼬리(기본 _1·_2 …)", metavar="_a"),
                            Opt("clear", "bool", False, help="이 시나리오를 비우고 다시")],
                   help="시나리오를 만들거나 고친다 — 충격·고정·외생 경로·조정항·목표 맞추기",
                   example='equion toy.equion scenario m high_g --shock G=+10%@2015Q1:2019Q4'))
def _scenario(wf, ctx, model, name, shock=(), exclude=(), override=(), addfactor=(), control=(), alias=None, clear=False):
    from ..projects.scenarios import SHOCK_RE
    from .objects import ModelObject
    m = wf._objects.get(model.lower())
    if not isinstance(m, ModelObject):
        raise ActionError(f"'{model}'은(는) 이 파일의 모형이 아닙니다 — 먼저 model로 만드세요")
    if name.lower() == "baseline" and (shock or exclude):
        pass
    if clear and name.lower() in m._scenarios:
        old = m._scenarios.pop(name.lower())
        alias = alias or old.alias
    sc = m.scenario(name, alias=alias)
    m._active = "baseline" if "baseline" in m._scenarios else m._active
    for text in shock:
        mm = SHOCK_RE.match(str(text))
        if not mm:
            raise ActionError(f"충격 {text!r} — 변수=크기[%]@처음[:끝] 꼴(예: G=+10%@2020Q1:2020Q4)")
        var, size, pct, a, b = mm[1], float(mm[2]), bool(mm[3]), mm[4], mm[5]
        if not a:
            raise ActionError(f"충격 {text!r} — 기간을 적으세요(@2020Q1 또는 @2020Q1:2020Q4)")
        try:
            sc.shock(var, size, a, b, kind="pct" if pct else "level")
        except (ValueError, KeyError) as e:
            raise ActionError(f"충격 {text!r}: {e}") from None
    for v in exclude:
        sc.exclude(v)
    for text in override:
        var, path = _path_arg(wf, text, "외생 경로")
        try:
            sc.override(var, path)
        except (ValueError, KeyError) as e:
            raise ActionError(f"외생 경로 {text!r}: {e}") from None
    for text in addfactor:
        var, path = _path_arg(wf, text, "조정항")
        try:
            sc.add_factor(var, path)
        except (ValueError, KeyError) as e:
            raise ActionError(f"조정항 {text!r}: {e}") from None
    for text in control:
        mm = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*([A-Za-z_][A-Za-z0-9_]*)\s*:\s*([A-Za-z_][A-Za-z0-9_]*)\s*$", str(text))
        if not mm:
            raise ActionError(f"목표 맞추기 {text!r} — 목표=수단:경로시리즈 꼴(예: Y=G:Y_T)")
        if wf._col(mm[3]) is None:
            raise ActionError(f"목표 맞추기 {text!r}: 경로 시리즈 {mm[3]}이(가) 없습니다 — 먼저 genr 로 만드세요")
        try:
            sc.control(mm[1], mm[2], wf._col(mm[3]))
        except (ValueError, KeyError) as e:
            raise ActionError(f"목표 맞추기 {text!r}: {e}") from None
    res = _show_model(wf, m, f"{m.name} · 시나리오 {sc.name} — {os.path.basename(ctx.path)}", _Tables())
    c = sc._sc
    more = [f"{k} {n}" for k, n in (("외생 경로", len(c.exo_overrides)), ("조정항", len(c.add_factors)),
                                    ("목표", len(getattr(c, "controls", None) or ()))) if n]
    res.summary = f"{m.name}·{sc.name}({sc.alias}) — 충격 {len(c.shocks)} · 고정 {len(c.excludes)}" + "".join(f" · {x}" for x in more)
    res.data.update({"scenario": sc.name, "alias": sc.alias})
    res.changed = True
    res.view = command_text("show", {"target": m.name}, {})
    return res


_PATH_RE = None


def _path_arg(wf, text: str, what: str):
    """'변수=값@처음[:끝]' · '변수=값'(모든 기간) · '변수=시리즈' · '변수=식[@처음[:끝]]'(예: G=G*1.05@2020Q1:2020Q4) → (변수, 경로)
    — 시나리오의 외생 경로·조정항."""
    global _PATH_RE
    if _PATH_RE is None:
        _PATH_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*(?:\([^()]*\))?)\s*=\s*([^@]+?)\s*(?:@\s*([^:\s]+)\s*(?::\s*(\S+))?)?\s*$")
    mm = _PATH_RE.match(str(text))
    if not mm:
        raise ActionError(f"{what} {text!r} — 변수=값@처음[:끝] 또는 변수=시리즈 꼴(예: G=120@2020Q1:2020Q4)")
    var, val, a, b = mm[1], mm[2].strip(), mm[3], mm[4]
    try:
        num = float(val)
    except ValueError:
        num = None
    if num is None:
        col = wf._col(val)
        if col is not None and not a:
            return var, col
        try:                                             # 식(예: G*1.05) — 그 값의 시리즈, 기간을 주면 그 기간만
            ser = wf._eval_series(val)
        except Exception as e:  # noqa: BLE001 — 식을 읽지 못하면 무엇이 틀렸는지
            raise ActionError(f"{what} {text!r}: 값도 시리즈 이름도 읽을 수 있는 식도 아닙니다 — {val} ({e})") from None
        if not a:
            return var, ser.dropna()
        s0, e0 = _span(wf, a, b or a)
        out = {wf._label(wf.index[i]): float(ser.iloc[i]) for i in range(s0, e0 + 1) if pd.notna(ser.iloc[i])}
        if not out:
            raise ActionError(f"{what} {text!r}: 그 기간에 {val}의 값이 없습니다")
        return var, out
    if not a:
        return var, num
    s0, e0 = _span(wf, a, b or a)
    return var, {wf._label(wf.index[i]): num for i in range(s0, e0 + 1)}


def _solve_md(wf, m, r, fname: str, kind: str) -> Result:
    """풀이·전망의 결과 — 표는 `solution`(풀이 결과 보기)과 같은 함수가 만든다."""
    c = r.counts()
    rec = m._solved.get(str(r.scenario).lower())
    why = r.why()
    if rec is not None and why:
        rec["why"] = why                                     # 다시 볼 때(solution)도 같은 까닭을 — 풀지 않고
    res = _solution_doc(wf, m, fname, kind, r.scenario, r.alias, r.start, r.end, c, r.values, why=why)
    res.summary = (f"{r.scenario}({r.alias}) {r.start}~{r.end}: 정상 {c['ok']}"
                   + (f" · 실패 {c['failed']}" if c["failed"] else "") + (f" · 대체 {c['fallback']}" if c["fallback"] else "")
                   + (f" — {_why_short(why[0])}" if why else ""))
    res.changed = True
    res.view = command_text("solution", {"model": m.name}, {"scenario": None if str(r.scenario).lower() == "baseline" else r.scenario})
    return res


WHY_SHORT = {"feedback": "같은 기의 되먹임이 너무 큼", "no_solution": "맞는 값이 없음", "far_start": "시작값에서 찾아가지 못함",
             "dependent": "식이 서로 겹침", "domain": "로그 · 나눗셈을 계산할 수 없음", "missing": "들어갈 값이 없음", "other": "수렴하지 않음"}


def _why_short(w: dict) -> str:
    """까닭 한 마디 — 한 일의 한 줄과 화면의 알림에."""
    who = " · ".join(w.get("variables", [])[:3]) + (" …" if (w.get("size") or 0) > 3 else "")
    gain = f"({w['gain']:.2f})" if w.get("kind") == "feedback" and w.get("gain") is not None else ""
    return f"{who + ': ' if who else ''}{WHY_SHORT.get(w.get('kind'), '풀지 못함')}{gain}"


def _why_md(m, why: Sequence[dict], T) -> str:
    """풀리지 않은 까닭의 절 — 까닭마다 기간 · 글 · 할 일, 되먹임이면 지나가는 식의 표."""
    out = []
    specs = {o.name: " ".join(str(o.spec).split()) for o in m.equations}
    specs.update({s.split("=", 1)[0].strip(): s for s in m._identities})
    for w in why:
        out.append(f"**{w['when']}** — {w['text']}")
        if w["n"] > 1 and w["kind"] in ("feedback", "no_solution", "far_start", "domain"):
            out[-1] += " (첫 기를 들여다본 것입니다.)"
        rows = [q for q in w.get("equations") or [] if q.get("share") is not None]
        if rows and w.get("gain") is not None and w["kind"] in ("feedback", "far_start"):
            df = pd.DataFrame({"식": [q.get("equation") or q["target"] for q in rows], "변수": [q["target"] for q in rows],
                               "되먹임에서의 몫": [q["share"] for q in rows], "이 식이 같은 기에 반응하지 않으면": [q["without"] for q in rows],
                               "적은 식": [specs.get(q.get("equation") or q["target"], "") for q in rows]})
            out.append(T.table(f"{w['variable']}의 되먹임 {w['gain']:.2f}이 지나가는 식", df, digits=2))
        if w.get("advice"):
            out.append(w["advice"])
        if w.get("carried"):
            out.append(f"앞 기의 값이 없어 이어서 막힌 기간: {w['carried']}. 앞 기가 풀리면 함께 풀립니다.")
    return "\n\n".join(out)


def _solution_doc(wf, m, fname: str, kind: str, scenario: str, alias: str, start: str, end: str, c: Optional[dict], vals: pd.DataFrame,
                  note: str = "", why: Sequence[dict] = ()) -> Result:
    T = _Tables()
    endo = [v for v in vals.columns]
    last = vals.tail(4)
    df = pd.DataFrame({"기간": [wf._label(t) for t in last.index], **{f"{v}{alias}": last[v].to_numpy() for v in endo[:8]}})
    state = (f": 정상 {c['ok']} · 일부 식 제외 {c['partial']} · 실패 대체 {c['fallback']} · 실패 {c['failed']}" if c else "")
    lead = (f"{m.name} · 시나리오 {scenario}({alias}) · {start}~{end}{state}. 결과는 시리즈 {', '.join(v + alias for v in endo[:6])}"
            + (" …" if len(endo) > 6 else "") + "에 있습니다." + note)
    secs = [("풀리지 않은 까닭", _why_md(m, why, T))] if why else []
    secs += [("끝 4기", T.table(f"풀이 결과(끝 4기{', 앞 8개 변수' if len(endo) > 8 else ''})", df))]
    ids = [s.split("=", 1)[0].strip() for s in m._identities]
    main = next((v for v in ids if v in endo), endo[0] if endo else None)
    if main is not None and wf._col(main) is not None:
        frame = pd.DataFrame({main: wf.data[wf._col(main)].reindex(vals.index), f"{main}{alias}": vals[main]})
        secs.append(("흐름", T.chart(f"{main} 실측과 {kind}", _line_spec(frame, wf))))
    data = {"model": m.name, "scenario": scenario, "alias": alias, "start": start, "end": end, "counts": c,
            "series": [v + alias for v in endo], **({"why": list(why)} if why else {})}
    facts = _facts(("모형", m.name), ("시나리오", f"{scenario}({alias})"), ("구간", f"{start}~{end}"), ("풀이", state[2:]),
                   ("결과 시리즈", ", ".join(v + alias for v in endo[:6]) + (" …" if len(endo) > 6 else ""), "code"),
                   ("상태", note.replace("**", "").strip().replace("낡음: ", "낡음 — ").rstrip(".")))
    return Result(kind, _doc(f"{m.name} {kind} — {fname}", lead, secs), data=data, facts=facts)


def _model_obj(wf, name):
    from .objects import ModelObject
    m = wf._objects.get(str(name).lower())
    if not isinstance(m, ModelObject):
        raise ActionError(f"'{name}'은(는) 이 파일의 모형이 아닙니다 — 먼저 model로 만드세요")
    return m


@action(FileAction("solve", "풀기", "모형", True,
                   args=[Arg("model", "모형 이름", kind="model", metavar="모형")],
                   options=[Opt("scenario", help="시나리오(기본: baseline)", metavar="이름"),
                            Opt("start", help="처음 기간(기본: 표본)", metavar="기간"), Opt("end", help="끝 기간(기본: 표본)", metavar="기간"),
                            Opt("mode", "choice", "dynamic", ("dynamic", "static", "fit"), help="dynamic(시차에 풀이 값) · static(시차에 실측) · fit")],
                   help="모형을 풀어 결과를 별칭 시리즈(Y_0 …)로 둔다 — 과거 재현·시나리오", example="equion toy.equion solve m --start 2010Q1 --end 2019Q4"))
def _solve(wf, ctx, model, scenario=None, start=None, end=None, mode="dynamic"):
    m = _model_obj(wf, model)
    sc = scenario or "baseline"
    if sc.lower() not in m._scenarios:
        raise ActionError(f"시나리오 '{sc}'이(가) 없습니다: {', '.join(m._scenarios)}")
    _span(wf, start, end)
    r = m.solve(start, end, mode=mode, scenario=sc)
    return _solve_md(wf, m, r, os.path.basename(ctx.path), "풀이")


@action(FileAction("solution", "풀이 결과", "모형", False,
                   args=[Arg("model", "모형 이름", kind="model", metavar="모형")],
                   options=[Opt("scenario", help="시나리오(기본: baseline)", metavar="이름")],
                   help="이미 푼 결과를 다시 본다 — solve·forecast 가 낸 것과 같은 표·흐름(다시 풀지 않는다)",
                   example="equion toy.equion solution m --scenario high_g"))
def _solution(wf, ctx, model, scenario=None):
    m = _model_obj(wf, model)
    sc = str(scenario or "baseline")
    rec = m._solved.get(sc.lower())
    if rec is None:
        done = ", ".join(r["scenario"] for r in m._solved.values())
        raise ActionError(f"{m.name}·{sc}은(는) 아직 풀지 않았습니다 — solve {m.name}" + (f" --scenario {sc}" if sc.lower() != "baseline" else "")
                          + (f" (푼 것: {done})" if done else ""))
    alias, o = rec.get("alias") or "", rec.get("options") or {}
    own = f"모델 {m.name}·시나리오 {rec['scenario']}({alias})"
    endo = rec.get("series") or [str(c)[:len(str(c)) - len(alias)] for c in wf.data.columns if wf._results.get(str(c).lower()) == own]
    cols = {v: wf._col(f"{v}{alias}") for v in endo}
    gone = [f"{v}{alias}" for v, c in cols.items() if c is None]
    if gone or not cols:
        raise ActionError(f"{m.name}·{rec['scenario']}의 결과 시리즈가 지워졌습니다{': ' + ', '.join(gone[:6]) if gone else ''} — 다시 푸세요")
    s0, e0 = _span(wf, o.get("start"), o.get("end"))
    vals = pd.DataFrame({v: wf.data[c].iloc[s0:e0 + 1] for v, c in cols.items()})
    old = any(x["object"] == m.name and str(x.get("scenario") or "").lower() == sc.lower() for x in eqfile.stale(wf))
    note = " **낡음**: 푼 뒤 식·계수·시나리오·자료가 바뀌었습니다(다시 풀면 맞습니다)." if old else ""
    res = _solution_doc(wf, m, os.path.basename(ctx.path), "전망" if rec.get("action") == "forecast" else "풀이", rec["scenario"], alias,
                        o.get("start"), o.get("end"), rec.get("counts"), vals, note, rec.get("why") or ())
    res.data["stale"] = old
    return res


@action(FileAction("forecast", "전망", "모형", True,
                   args=[Arg("model", "모형 이름", kind="model", metavar="모형"), Arg("start", "처음 기간", kind="period", metavar="처음"),
                         Arg("end", "끝 기간", kind="period", metavar="끝")],
                   options=[Opt("scenario", help="시나리오(기본: baseline)", metavar="이름"),
                            Opt("exog_fill", "choice", None, ("last", "growth", "trend"), help="비어 있는 외생 경로를 채울 규칙")],
                   help="필요하면 기간을 늘리고 외생 경로를 채운 뒤 푼다", example="equion toy.equion forecast m 2020Q1 2021Q4 --exog-fill last"))
def _forecast(wf, ctx, model, start, end, scenario=None, exog_fill=None):
    m = _model_obj(wf, model)
    sc = scenario or "baseline"
    if sc.lower() not in m._scenarios:
        raise ActionError(f"시나리오 '{sc}'이(가) 없습니다: {', '.join(m._scenarios)}")
    r = m.forecast(start, end, exog_fill=exog_fill, scenario=sc)
    res = _solve_md(wf, m, r, os.path.basename(ctx.path), "전망")
    fb = getattr(r, "fill_fallback", None)
    if fb:
        note = f"증가율로 늘릴 수 없는 외생변수(최근 값에 0·음수가 있음)는 마지막 값으로 채웠습니다: {', '.join(fb)}."
        head, sep, rest = res.md.partition("\n\n## ")
        res.md = f"{head}\n\n{note}{sep}{rest}" if sep else f"{res.md}\n\n{note}"
        res.facts += _facts(("외생변수", note.rstrip(".")))
        res.data["fill_fallback"] = fb
        res.summary += f" · 마지막 값으로 채움 {', '.join(fb)}"
    return res


# ---------------------------------------------------------------------------
# 메모·그래프·파일
# ---------------------------------------------------------------------------
@action(FileAction("memo", "메모", "메모", True,
                   args=[Arg("name", "메모 이름", kind="object", metavar="이름"), Arg("text", "Markdown 글", kind="text", metavar="글")],
                   options=[Opt("append", "bool", False, help="있는 메모 끝에 덧붙인다")],
                   help="메모(Markdown 글)를 쓴다 — 분석의 설명·판단·할 일", example='equion toy.equion memo note "소비함수는 2SLS로"'))
def _memo(wf, ctx, name, text, append=False):
    from .objects import TextObject
    o = wf._objects.get(name.lower())
    if o is not None and not isinstance(o, TextObject):
        raise ActionError(f"'{name}'은(는) {_KIND.get(o.kind, o.kind)} 객체입니다")
    body = text.replace("\\n", "\n")
    if append and o is not None and o.md:
        body = o.md.rstrip() + "\n\n" + body
    t = wf.text(name, body)
    first = next((ln.strip().lstrip("# ") for ln in t.md.splitlines() if ln.strip()), "")
    res = _show_object(wf, t, os.path.basename(ctx.path))
    res.summary, res.changed = f"메모 {name}: {first[:40]}", True
    return res


def _graph_chart(wf, o, T) -> Tuple[List[str], str, str]:
    """그래프 객체 하나를 그린다 → (시리즈, 앞머리 한 줄, 차트 글). 모양을 정했든 아니든 한 길로 — 무엇 하나를 정했을 때 다른 것이 함께 바뀌지 않게."""
    from . import look as L
    cols = o._columns()
    try:
        p = o.plot()
    except ValueError as e:
        raise ActionError(f"그래프 {o.name}: {e}") from None
    return cols, L.sentence(p, o.chart), T.chart(o.title or o.name, L.vega(p))


def graph_look(o) -> dict:
    """그래프에서 사람이 정한 것만 — 자동으로 둔 것은 없다(제목 · 종류 · 구간 · 모양)."""
    out = {"title": o.title, "kind": o.chart if o.chart != "line" else None, "start": str(o.start) if o.start is not None else None,
           "end": str(o.end) if o.end is not None else None}
    return {**{k: v for k, v in out.items() if v}, **o.look}


_AXIS_OPTS = {"ytitle": ("left", "title"), "yrange": ("left", "range"), "yscale": ("left", "scale"),
              "y2title": ("right", "title"), "y2range": ("right", "range"), "y2scale": ("right", "scale")}


def graph_options(o) -> dict:
    """그래프 객체 → 동작 graph 의 선택지(폼의 처음 값 · 다시 만들 명령)."""
    from . import look as L
    lk = o.look
    out: dict = {k: v for k, v in graph_look(o).items() if k in ("title", "kind", "start", "end", "transform", "base", "legend", "forecast")}
    if lk.get("set"):
        out["set"] = [f"{n}={L.words_text(d)}" for n, d in lk["set"].items()]
    for k, (side, q) in _AXIS_OPTS.items():
        v = (lk.get(side) or {}).get(q)
        if v:
            out[k] = L.range_text(v) if q == "range" else v
    if lk.get("lines"):
        out["line"] = [L.line_text(x) for x in lk["lines"]]
    return out


def make_graph(wf, name: str, series: Sequence[str], opts: dict, old=None):
    """선택지로 그래프 객체를 만든다(파일에 넣지는 않는다) — 폼의 미리보기와 동작 graph 가 함께 쓴다.

    series 가 비면 old 를 고친다: 준 선택지만 바꾸고 'auto' 는 자동으로 되돌린다. 틀린 것은 ActionError."""
    from . import look as L
    from .objects import GraphObject
    opts = {k: v for k, v in opts.items() if v not in (None, "", [])}
    have = dict(graph_options(old)) if old is not None and not series else {}
    if have or (old is not None and not series):
        series = old.series
    try:
        sets: Dict[str, dict] = {}
        for src in (have.pop("set", []), opts.pop("set", [])):
            for text in src:
                n, eq, words = str(text).partition("=")
                n = n.strip()
                if not eq or not n:
                    raise ValueError(f"--set 은 '시리즈=낱말' 로 적습니다(예: R=right · \"R=right bar level\") — 받은 것: {text}")
                key = next((k for k in sets if k.lower() == n.lower()), str(wf._col(n) or n))
                sets[key] = {} if words.strip().lower() == "auto" else {**sets.get(key, {}), **L.parse_words(words)}
        v = {**have, **opts}
        v = {k: x for k, x in v.items() if not (str(x).strip().lower() == "auto" or (isinstance(x, list) and [str(y).lower() for y in x] == ["auto"]))}
        look: dict = {k: v.get(k) for k in ("transform", "base", "legend", "forecast")}
        look["set"] = sets
        for k, (side, q) in _AXIS_OPTS.items():
            if v.get(k):
                look.setdefault(side, {})[q] = L.parse_range(v[k], f"{L.AXES[side]} 축 범위") if q == "range" else str(v[k])
        look["lines"] = [L.parse_line(wf, x) for x in v.get("line", [])]
        series = [str(s) for s in _expand_groups(wf, series)]
        _need_series(wf, [s for s in series if not any(c in s for c in "*?[")])
        g = GraphObject(wf, name, series, kind=v.get("kind") or "line", title=v.get("title"), start=v.get("start"), end=v.get("end"))
        g.look = L.check(wf, g._columns(), g.chart, look)
        wf._bounds(g.start, g.end)
        if g.styled:
            g.plot()
        return g
    except KeyError as e:
        raise ActionError(e.args[0] if e.args else str(e)) from None
    except ValueError as e:
        raise e if isinstance(e, ActionError) else ActionError(str(e)) from None


def _choice(name: str, table, help: str) -> Opt:
    return Opt(name, "choice", None, (*table, "auto"), help=help)


def _graph_opts() -> List[Opt]:
    from . import look as L
    return [
        Opt("title", help="제목", metavar="글"), Opt("start", help="처음 기간", metavar="기간"), Opt("end", help="끝 기간", metavar="기간"),
        _choice("kind", L.KINDS, "모양 — " + " · ".join(f"{k} {v}" for k, v in L.KINDS.items()) + "(기본 line)"),
        _choice("transform", L.TRANSFORMS, "값 — " + " · ".join(f"{k} {v}" for k, v in L.TRANSFORMS.items()) + "(기본 level)"),
        Opt("base", help="index 의 기준 기간(그 값이 100 — 기본은 그래프의 처음)", metavar="기간"),
        Opt("set", "list", help="시리즈 하나의 축·모양·값 — 여러 번 줄 수 있다(예: R=right · \"G=bar level\")", metavar="이름=낱말"),
        Opt("ytitle", help="왼쪽 축 제목", metavar="글"), Opt("yrange", help="왼쪽 축 범위(0:100 · 0: · 음수는 --yrange=-5:5)", metavar="처음:끝"),
        _choice("yscale", L.SCALES, "왼쪽 축 눈금(log 는 값이 모두 양수일 때)"),
        Opt("y2title", help="오른쪽 축 제목", metavar="글"), Opt("y2range", help="오른쪽 축 범위", metavar="처음:끝"),
        _choice("y2scale", L.SCALES, "오른쪽 축 눈금"),
        _choice("legend", L.LEGENDS, "범례 자리(기본 bottom — 시리즈가 하나면 없음)"),
        Opt("line", "list", help="기준선 — 기간이면 세로, 값이면 가로(예: 2020Q1=충격 · 2=목표 · right:0). 여러 번 줄 수 있다", metavar="자리=글"),
        Opt("forecast", help="전망의 처음 기간 — 거기부터 끝까지 옅게 칠한다", metavar="기간")]


@action(FileAction("graph", "그래프", "메모", True,
                   args=[Arg("name", "그래프 이름", kind="object", metavar="이름"),
                         Arg("series", "시리즈(여럿) — 있는 그래프의 모양만 고치려면 적지 않는다", nargs="*", kind="series", metavar="시리즈")],
                   options=_graph_opts(),
                   help="그래프 객체를 만들거나 고친다 — 모양·축·값·기준선. 시리즈를 적으면 새로 정하고, 적지 않으면 준 것만 고친다(auto 는 자동으로)",
                   example='equion toy.equion graph g_y Y CN R --transform yoy --set "R=right level" --title 국민소득'))
def _graph(wf, ctx, name, series=None, **opts):
    from .objects import GraphObject
    old = wf._objects.get(str(name).lower())
    if old is not None and not isinstance(old, GraphObject):
        raise ActionError(f"'{name}'은(는) {_KIND.get(old.kind, old.kind)} 객체입니다 — 그래프 이름을 다르게(예: g_{str(name).lower()})")
    if wf._col(name) is not None:
        raise ActionError(_name_clash(wf, name, "그래프", f"g_{str(name).lower()}"))
    given = [k for k, v in opts.items() if v not in (None, "", [])]
    if not series:
        if old is None:
            raise ActionError(f"그래프 '{name}' 이(가) 없습니다 — 새로 만들려면 시리즈를 적습니다(예: graph {name} Y CP)")
        if not given:
            raise ActionError(f"고칠 것을 적습니다(예: graph {name} --kind bar) — 보기만 하려면 show {name}")
    g = make_graph(wf, old.name if old is not None and not series else name, list(series or []), opts, old)
    wf._objects.pop(str(name).lower(), None)
    try:
        wf._register(g)
    except ValueError as e:
        raise ActionError(str(e)) from None
    res = _show_object(wf, g, os.path.basename(ctx.path))
    res.summary = f"그래프 {g.name}: {' '.join(g.series)}" + ("" if series else f" — {' · '.join(given)} 고침")
    res.changed = True
    res.view = command_text("show", {"target": g.name}, {})
    return res


@action(FileAction("refresh", "다시 계산", "파일", True,
                   args=[Arg("names", "식 · VAR · VECM · 시스템 · 모형 · 모형:시나리오 — 비우면 낡은 것 모두", nargs="*", kind="name", metavar="이름")],
                   options=[Opt("series", "bool", False, help="식(genr)으로 만든 시리즈 가운데 지금 재료와 맞지 않는 것도 만든 식으로 다시")],
                   help="낡은 식을 다시 추정하고 그것을 쓰는 풀이까지 다시 푼다 — 추정법·표본·공분산·풀이 구간은 처음 계산할 때의 것 그대로",
                   example="equion toy.equion refresh"))
def _refresh(wf, ctx, names=(), series=False):
    def _during(x):
        return x["first"] if x["first"] == x["last"] else f"{x['first']}~{x['last']}"
    try:
        r = wf.refresh(*list(names or ()), series=bool(series))
    except ValueError as e:
        raise ActionError(str(e)) from None
    T, fname = _Tables(), os.path.basename(ctx.path)
    eqs, sols = ([x for x in r.done if x["kind"] == k] for k in ("equation", "solution"))
    joints = [x for x in r.done if x["kind"] in ("system", "var", "vecm")]
    n = [f"{lab} {len(xs)}개를 다시 {did}" for lab, xs, did in (
        ("시리즈", r.made, "만들고"), *((_KIND[k], [x for x in joints if x["kind"] == k], "추정하고") for k in ("system", "var", "vecm")),
        ("식", eqs, "추정하고"), ("시나리오", sols, "풀고")) if xs]
    if n:
        head, did = n[-1].rsplit(" ", 1)
        n[-1] = f"{head} {({'만들고': '만들었습니다', '추정하고': '추정했습니다', '풀고': '풀었습니다'})[did]}"
        lead = ", ".join(n) + "." + (" 표본 · 추정법 · 풀이 구간은 처음 계산할 때의 것 그대로입니다." if r.done else "")
    else:
        lead = "다시 계산한 것이 없습니다 — 낡은 결과가 없습니다." if not (r.failed or r.left) else "다시 계산한 것이 없습니다."
    if r.failed:
        lead += f" 못 한 것이 {len(r.failed)}개 있습니다. 앞의 결과를 그대로 두었습니다."
    if r.fresh:
        lead += f" 낡지 않아 그대로 둔 것: {', '.join(r.fresh)}."
    secs = []
    if r.made:
        secs.append(("다시 만든 시리즈", T.table("다시 만든 시리즈", pd.DataFrame(
            [{"시리즈": x["name"], "만든 식": x["expr"], "달라진 기간": _during(x), "기간 수": x["n"]} for x in r.made]))))
    if joints:
        rows = []
        for x in joints:
            g = x["largest"] or {}
            rows.append({"이름": x["object"], "방법": x["method"], "앞 관측 수": x["n_obs"][0], "관측 수": x["n_obs"][1],
                         "가장 달라진 계수": g.get("name") or "(그대로)", "앞 값": g.get("before"), "새 값": g.get("after"),
                         "계수를 새로 넣은 식": ", ".join(x["equations"]) or "–"})
        secs.append(("다시 추정한 VAR · VECM · 시스템", T.table("함께 추정한 것 — 앞과 뒤", pd.DataFrame(rows))))
    if eqs:
        rows = []
        for x in eqs:
            g = x["largest"] or {}
            se = g.get("se")
            rows.append({"식": x["object"], "추정법": x["method"], "앞 관측 수": x["n_obs"][0], "관측 수": x["n_obs"][1], "앞 R²": x["r_squared"][0],
                         "R²": x["r_squared"][1], "가장 달라진 계수": g.get("name") or "(그대로)", "앞 값": g.get("before"), "새 값": g.get("after"),
                         "차이(표준오차의 배)": (g["after"] - g["before"]) / se if se else None})
        secs.append(("다시 추정한 식", T.table("다시 추정한 식 — 앞과 뒤", pd.DataFrame(rows),
                                         note="가장 달라진 계수는 앞의 표준오차에 견주어 고른 것입니다.")))
    if sols:
        rows = []
        for x in sols:
            g, c = x["largest"] or {}, x["counts"]
            rows.append({"모형": x["object"], "시나리오": x["scenario"], "구간": f"{x['start']}~{x['end']}", "정상": c["ok"] + c["partial"],
                         "실패": c["fallback"] + c["failed"], "가장 달라진 값": f"{g['name']} {g['period']}" if g else "(그대로)",
                         "앞 값": g.get("before"), "새 값": g.get("after"), "변화(%)": g.get("pct")})
        body = T.table("다시 푼 모형 — 앞과 뒤", pd.DataFrame(rows), note="가장 달라진 값은 그 변수의 평균 크기에 견주어 고른 것입니다.")
        lost = [x for x in sols if x.get("why")]
        if lost:
            body += "\n\n풀리지 않은 기간이 있습니다. 까닭은 풀이 결과(solution)에 있습니다.\n\n" + "\n".join(
                f"- {x['object']} · {x['scenario']} — {_why_short(x['why'][0])}" for x in lost)
        secs.append(("다시 푼 모형", body))
    if r.failed:
        secs.append(("하지 못한 것", T.table("하지 못한 것", pd.DataFrame(
            [{"이름": x["object"] + (f" · {x['scenario']}" if x.get("scenario") else ""), "까닭": x["why"]} for x in r.failed]))))
    rest = [x for x in r.left if (x["object"], x.get("scenario")) not in {(f["object"], f.get("scenario")) for f in r.failed}]
    if rest:
        secs.append(("아직 낡은 결과", "\n".join(f"- {x['detail']}" for x in rest)))
    if r.series:
        secs.append(("재료와 맞지 않는 시리즈", "식으로 만든 시리즈의 재료가 뒤에 바뀌었습니다. 값은 만든 때 그대로 두었습니다. 다시 만들려면 `refresh --series` 를 치세요"
                     " — 그것을 쓰는 식과 모형까지 이어서 다시 계산합니다.\n\n"
                     + "\n".join(f"- {x['name']} — `{x['expr']}` ({_during(x)}{f' 가운데 {x["n"]}기' if x['n'] > 1 else ''})" for x in r.series)))
    data = {"done": [{**{k: v for k, v in x.items() if k != "smpl"}} for x in r.done], "failed": r.failed, "left": r.left, "series": r.series,
            "made": r.made}
    return Result("다시 계산", _doc(f"다시 계산 — {fname}", lead, secs), data=data, summary=r.text() or "다시 계산한 것이 없음",
                  changed=bool(r.done or r.made))


@action(FileAction("title", "제목", "파일", True,
                   args=[Arg("text", "제목", kind="text", metavar="제목")],
                   options=[Opt("note", help="파일 메모(머리의 note — 한두 문장)", metavar="글")],
                   help="파일의 제목·메모", example='equion toy.equion title "소비함수 점검" --note "2026년 1분기 자료"'))
def _title(wf, ctx, text, note=None):
    wf.title = text
    if note is not None:
        wf.note = note
    return Result("제목", _doc(f"{text} — {os.path.basename(ctx.path)}", wf.note or "제목을 바꿨습니다."),
                  data={"title": wf.title, "note": wf.note}, summary=f"제목 {text}", changed=True)


# ---------------------------------------------------------------------------
# 분석 — 등록부(D37)의 분석을 파일에
# ---------------------------------------------------------------------------
_FILE_TARGETS = {"series", "group", "expr", "model", "part"}     # part — 파일에서는 식 객체(est로 만든 것)


def file_analyses() -> List[str]:
    """파일에서 돌 수 있는 분석 — 대상이 시리즈·식·모형·식 객체이고 정의 파일을 만들지 않는 것(요약·단위근·식 진단·기초 통계·VAR …)."""
    from .. import registry as reg
    from ..projects import analyses  # noqa: F401 — 등록
    return [a.name for a in reg.ANALYSES.values() if set(a.targets) & _FILE_TARGETS and a.makes not in ("definition", "derived")]


class _FileProject:
    """파일을 프로젝트처럼 — 등록부의 분석이 쓰는 것만(워크파일 · 구간 · 모형). 묶음·자료 회차·정의 파일은 없다."""

    is_file = True

    def __init__(self, wf, path: str):
        from types import SimpleNamespace
        self.workfile = wf
        self.name = wf.name
        self.vintage = None
        self.root = os.path.join(os.path.dirname(os.path.abspath(path)), ".equion-no-project")   # 없는 자리 — 정의 파일 없음
        self.config = SimpleNamespace(groups={}, uses_vintages=False, freq=wf.freq, blocks={}, hs={})

    def span(self, spec: str):
        from ..data.periods import resolve_span
        wf = self.workfile
        cols = [c for c in wf.data.columns if str(c).lower() not in wf._results]     # 풀이 결과(X_0 …)는 빼고 — 프로젝트와 같게
        ok = wf.data[cols].notna().any(axis=1).to_numpy() if cols else wf.data.notna().any(axis=1).to_numpy()
        first = int(ok.argmax()) if ok.any() else 0
        last = len(ok) - 1 - int(ok[::-1].argmax()) if ok.any() else len(ok) - 1
        return resolve_span(spec, wf.data.index, wf.freq, first=first, last=last)

    def _range(self, start, end):
        s, e = self.workfile.smpl()
        return (start or s, end or e)

    def model(self, name):
        return _model_obj(self.workfile, name)

    def part(self, name):
        """식 객체 → 부품처럼(kind·expr·id·text) — 식 진단(diag)이 쓴다."""
        from types import SimpleNamespace
        from .objects import EquationObject
        o = self.workfile._objects.get(str(name).strip().lower())
        if not isinstance(o, EquationObject):
            raise ActionError(f"'{name}'은(는) 이 파일의 식이 아닙니다 — 식 진단은 est로 만든 식 이름(예: eq_cn)")
        return SimpleNamespace(kind="equation", expr=o.spec, id=o.name, text=o.spec)


def _rows(df: pd.DataFrame) -> List[dict]:
    """표 → 차트 자료(values) — 색인은 첫 열, 결측은 뺀다, 수는 유효숫자 7자리."""
    x = df.index.name or "기간"
    out = []
    for idx, r in df.iterrows():
        row = {x: str(idx)}
        for c in df.columns:
            v = _num(r[c])
            row[str(c)] = _short(v) if isinstance(v, float) else v
        out.append(row)
    return out


def _split_tables(tables):
    """보이는 표 — 두 층 열(VAR 계수의 식 × 계수·표준오차·t값)은 첫 층마다 표 하나로 나눈다(열이 많지 않게). JSON은 원래 표 그대로."""
    for title, df in tables:
        if isinstance(df.columns, pd.MultiIndex) and df.columns.nlevels == 2:
            for key in dict.fromkeys(df.columns.get_level_values(0)):
                yield f"{title} — {key}", df[key]
        else:
            yield title, df


def _an_chart(T, chart) -> str:
    title, df, series = chart[:3]
    spec = chart[3] if len(chart) > 3 else {}
    kind = spec.get("kind", "line")
    T.g += 1
    if not _CHARTS[0]:
        return f"그림 {T.g}. {title} — 차트는 Lectern Studio 에서 보입니다(명령줄은 --charts)."
    rows = _rows(df)
    x = df.index.name or "기간"
    if kind == "bar":
        body = md.vega_bar(rows, x, spec.get("y", series[0]), band=spec.get("band"), line=spec.get("line"))
    elif kind == "heat":
        body = md.vega_heat(df.reset_index().to_dict("records") if "행" in df.columns or df.index.name == "행" else rows)
    elif kind == "scatter":
        body = md.vega_scatter(rows, spec["x"], spec["y"])
    else:
        body = md.vega_line(rows, x, [str(s) for s in series])
    return f"그림 {T.g}. {title}\n\n{body}"


@action(FileAction("an", "분석", "분석", False,
                   args=[Arg("analysis", "분석 이름(equion 파일 an --help)", kind="analysis", metavar="분석"),
                         Arg("target", "대상 — 시리즈·식(여럿, 예: CN Y · 'dlog(CN)') 또는 모형", nargs="+", kind="target", metavar="대상")],
                   options=[Opt("smpl", help="표본(상대 기간 가능 — 1990Q1:last, last-39:last)", metavar="S:E"),
                            Opt("keep", help="결과를 이 이름으로 이 파일에 남긴다 — 메모로(var · vecm · ecm 은 그 객체와 식으로)", metavar="이름"),
                            Opt("options", "dict", help="분석의 선택지(명령줄은 --이름 값)")],
                   help="등록부의 분석 — 요약·단위근·공적분·기초 통계·히스토그램·자기상관·상관·그랜저·VAR·안정성·승수 …",
                   example="equion toy.equion an unitroot CN Y --trend ct", changes_if="keep"))
def _an(wf, ctx, analysis, target, smpl=None, keep=None, options=None):
    from .. import registry as reg
    from ..projects.analyses import AnOut  # noqa: F401
    from ..workfile.runtime import quiet
    names = file_analyses()
    if analysis not in names:
        raise ActionError(f"파일에서 돌 수 있는 분석이 아닙니다: {analysis} — 할 수 있는 것: {', '.join(names)}")
    a = reg.get(analysis)
    opts = a.defaults()
    by = {o.name: o for o in a.options}
    for k, v in (options or {}).items():
        if k not in opts:
            raise ActionError(f"{analysis}: 모르는 선택지 --{k} (선택지: {', '.join('--' + o for o in opts) or '없음'})")
        if v is not None:
            why = by[k].check(v)
            if why:
                raise ActionError(f"{a.label}: {why}")
            opts[k] = v
    tgt = " ".join(str(t) for t in _expand_groups(wf, target))
    p = _FileProject(wf, ctx.path)
    old, had = wf._smpl, set(wf._objects)
    try:
        if smpl:
            if not a.smpl:
                raise ActionError(f"{a.label}는 표본(--smpl)을 쓰지 않습니다")
            s0, e0 = p.span(smpl)
            quiet(wf.smpl, s0, e0)
        try:
            out = a.run(p, tgt, **opts)
        except ActionError:
            raise
        except (ValueError, KeyError, RuntimeError, np.linalg.LinAlgError) as ex:
            raise ActionError(f"{a.label}({tgt}): {ex.args[0] if isinstance(ex, KeyError) and ex.args else ex}") from None
        for k in set(wf._objects) - had:           # 계산에 쓴 임시 객체(an_var 와 그 식들) — --keep 때 파일에 남지 않게
            del wf._objects[k]
        from . import jointacts
        kept = jointacts.keep(wf, ctx, analysis, keep, tgt, opts) if keep and analysis in jointacts.KEEPS else None
    finally:
        wf._smpl = old
        if keep is None or analysis not in ("var", "vecm", "ecm"):
            for k in set(wf._objects) - had:
                del wf._objects[k]
    T = _Tables()
    fname = os.path.basename(ctx.path)
    lead = " · ".join(x for x in (f"대상 {out.target}", f"표본 {out.sample[0]}~{out.sample[1]}" if out.sample else None) if x) + "."
    secs = []
    if out.lines:
        secs.append(("결과", "\n".join(f"- {ln.strip()}" for ln in out.lines)))
    for title, df in _split_tables(out.tables):
        more = None
        if len(df) > 24:
            more, df = f"(끝 12행 — 전체 {len(df)}행은 --json)", df.tail(12)
        secs.append((title, T.table(title, df, index=not isinstance(df.index, pd.RangeIndex), note=more)))
    for chart in out.charts:
        secs.append((chart[0], _an_chart(T, chart)))
    if out.implicit:
        secs.append(("알아서 한 것", "\n".join(f"- {x}" for x in out.implicit)))
    body = _doc(f"{a.label} — {out.target}", lead, secs)
    data = {"analysis": analysis, "label": a.label, "target": out.target, "options": opts, "smpl": smpl,
            "sample": list(out.sample) if out.sample else None, "lines": out.lines, "implicit": out.implicit,
            "result": out.payload,
            "tables": [{"title": t, "frame": json.loads(df.to_json(orient="split", force_ascii=False))} for t, df in out.tables]}
    res = Result(a.label, body, data=data, summary="",
                 facts=_facts(("대상", out.target, "code"), ("표본", f"{out.sample[0]}~{out.sample[1]}" if out.sample else None)))
    if keep and kept is not None:
        k = wf._objects[keep.lower()].kind
        res.md = res.md.rstrip() + f"\n\n## 남긴 것\n\n이 결과를 {_KIND[k]} {keep} (으)로 파일에 두었습니다. 모형에 넣거나 자료가 바뀌면 다시 계산할 수 있습니다.\n"
        res.summary, res.changed = kept.summary, True
        res.data["keep"], res.data["kept_as"] = keep, k
    elif keep:
        from .objects import TextObject
        o = wf._objects.get(keep.lower())
        if o is not None and not isinstance(o, TextObject):       # 메모는 메모만 바꾼다
            raise ActionError(f"'{keep}'은(는) {_KIND.get(o.kind, o.kind)} 객체입니다 — 메모 이름을 다르게")
        if wf._col(keep) is not None:
            raise ActionError(_name_clash(wf, keep, "메모", f"note_{keep.lower()}"))
        _CHARTS[0], was = True, _CHARTS[0]
        try:                                    # 메모에는 차트까지 넣는다(Lectern에서 그대로 그려진다)
            T2 = _Tables()
            secs2 = [s for s in secs if not str(s[1]).startswith("그림 ") and not str(s[1]).startswith("표 ")]
            secs2 = [("결과", secs[0][1])] if out.lines else []
            for title, df in out.tables:
                secs2.append((title, T2.table(title, df.tail(24) if len(df) > 24 else df, index=True)))
            for chart in out.charts:
                secs2.append((chart[0], _an_chart(T2, chart)))
            if out.implicit:
                secs2.append(("알아서 한 것", "\n".join(f"- {x}" for x in out.implicit)))
            memo = _doc(f"{a.label} — {out.target}", lead + f"\n\n명령: `{ctx.command}`", secs2)
        finally:
            _CHARTS[0] = was
        wf.text(keep, memo)
        res.summary, res.changed = f"{a.label} {out.target} → 메모 {keep}", True
        res.data["keep"] = keep
    return res


def catalog() -> List[dict]:
    """동작 목록(Lectern 폼·Claude용 안내) — 이름·이름표·묶음·고치는가·인자·선택지·도움말·예."""
    out = []
    for a in ACTIONS.values():
        out.append({"name": a.name, "label": a.label, "group": a.group, "changes": a.changes, "changes_if": a.changes_if,
                    "help": a.help, "example": a.example,
                    "args": [{"name": g.name, "label": g.metavar or g.name, "help": g.help, "nargs": g.nargs, "kind": g.kind} for g in a.args],
                    "options": [{"name": o.name, "type": o.type, "default": o.default, "choices": list(o.choices),
                                 "help": o.help} for o in a.options]})
    return out


# ---------------------------------------------------------------------------
# 0.12.0 — 그룹·계절조정·낮은 주기 나누기·식 검정·시스템·예측 평가·할 수 있는 일 (D76)
# ---------------------------------------------------------------------------
def view_action(wf, path: str, name: str, args: dict = None, opts: dict = None, who: str = None, charts: bool = True) -> Result:
    """읽어 둔 워크파일에 보는 동작 하나(파일을 고치지 않는 것만) — 객체 화면의 기본 보기가 파일을 다시 읽지 않게."""
    a = get(name)
    args, opts = dict(args or {}), {**a.defaults(), **{k: v for k, v in (opts or {}).items() if v is not None}}
    if a.changing(opts):
        raise ActionError(f"{name}은(는) 파일을 고치는 동작입니다 — run_action 으로")
    ctx = Ctx(path=os.path.abspath(path), who=who or "lectern", command=command_text(name, args, opts), charts=charts)
    _CHARTS[0] = charts
    old = verbose()
    verbose(0)
    try:
        return a.run(wf, ctx, **args, **opts)
    finally:
        verbose(old)


@action(FileAction("edit", "값 고치기", "자료", True,
                   args=[Arg("cells", "고칠 칸(여럿) — 이름=값@기간 · 이어지는 기간은 '이름=값 값 값@처음' · 같은 값은 이름=값@처음:끝 · 결측은 NA",
                             nargs="+", kind="cells", metavar="칸")],
                   options=[Opt("extend", "bool", False, help="파일 끝 뒤의 기간이면 기간을 거기까지 늘린다"),
                            Opt("new", "bool", False, help="없는 시리즈는 새로 만든다")],
                   help="시리즈의 값을 손으로 고친다 — 칸 여럿을 한 번에(하나라도 틀리면 아무것도 고치지 않는다), 풀이 결과는 못 고친다",
                   example='equion toy.equion edit CN=812.3@2019Q4 "Y=1900 1912.5@2019Q3"'))
def _edit(wf, ctx, cells, extend=False, new=False):
    from . import cells as C
    fname = os.path.basename(ctx.path)
    before = {x["detail"] for x in eqfile.stale(wf)}
    r = C.edit_cells(wf, cells, new=bool(new), extend=bool(extend))
    ctx.command = command_text("edit", {"cells": r["text"]}, {"extend": bool(r["extended"]), "new": bool(r["created"])})
    ch = r["changes"]
    fresh = [x for x in eqfile.stale(wf) if x["detail"] not in before]
    data = {"cells": len(ch), "given": r["given"], "series": r["series"], "created": r["created"], "extended": r["extended"],
            "changes": ch, "stale": fresh, "revision": (wf._source or {}).get("revision")}
    if not ch and not r["created"] and not r["extended"]:
        return Result("값 고치기", _doc(f"값 고치기 — {fname}", f"{r['given']}칸이 이미 그 값이라 파일을 고치지 않았습니다."), data=data)
    count = {n: sum(1 for c in ch if c["name"] == n) for n in r["series"]}
    what = " · ".join(f"{n} {k}칸" for n, k in list(count.items())[:8]) + (f" 외 {len(count) - 8}개 시리즈" if len(count) > 8 else "")
    when = f"{r['first']}~{r['last']}" if r["first"] != r["last"] else r["first"]
    lead = f"{len(ch)}칸을 고쳤습니다 — {what}({when})." if ch else "값은 그대로입니다."
    if r["created"]:
        lead += f" 새 시리즈: {', '.join(r['created'])}."
    if r["extended"]:
        lead += f" 파일의 기간을 {r['extended'][1]}까지 늘렸습니다(다른 시리즈의 새 기간은 결측)."
        s1 = wf.smpl()[1]
        if s1 != r["extended"][1]:
            lead += f" 표본은 그대로 {s1}까지입니다."
    T = _Tables()
    rows = pd.DataFrame([{"시리즈": c["name"], "기간": c["period"], "앞 값": c["old"], "새 값": c["new"]} for c in ch[:20]])
    secs = [("고친 칸", T.table("고친 칸" + (f"(앞 20개 / {len(ch)}개)" if len(ch) > 20 else ""), rows))] if ch else []
    if fresh:
        secs.append(("이제 낡은 결과", _stale_text(fresh)))
    if len(ch) == 1:
        c = ch[0]
        summary = f"{c['name']} {c['period']}: " + " → ".join("NA" if v is None else C.value_text(v) for v in (c["old"], c["new"]))
    else:
        summary = f"{what} — {when}" if ch else "값은 그대로"
    if r["extended"]:
        summary += f" · 기간을 {r['extended'][1]}까지 늘림"
    return Result("값 고치기", _doc(f"값 고치기 — {fname}", lead, secs), data=data, summary=summary, changed=True)


@action(FileAction("group", "그룹 만들기", "자료", True,
                   args=[Arg("name", "그룹 이름(객체 — 시리즈 이름과 겹치면 안 된다)", kind="object", metavar="이름"),
                         Arg("members", "구성원 — 시리즈·식(여럿, 예: Y CP dlog(I))", nargs="+", kind="series", metavar="구성원")],
                   help="시리즈·식 여럿에 이름을 붙인다 — 상관·Granger·VAR·함께 보기의 대상으로 다시 쓴다(같은 이름이면 바꾼다)",
                   example="equion toy.equion group g_dem CN I G"))
def _group(wf, ctx, name, members):
    if wf._col(name) is not None:
        raise ActionError(_name_clash(wf, name, "그룹", f"g_{name.lower()}"))
    items = _expand_groups(wf, members)
    try:
        g = wf.group(name, *items)
    except ValueError as e:
        raise ActionError(str(e)) from None
    res = _show_object(wf, g, os.path.basename(ctx.path))
    res.summary, res.changed = f"그룹 {g.name}: {' '.join(g.members)}", True
    return res


@action(FileAction("seas", "계절조정", "자료", True,
                   args=[Arg("series", "시리즈(분기·월 파일)", kind="series", metavar="시리즈")],
                   options=[Opt("method", "choice", "stl", ("stl", "classical"), help="stl(기본 — 계절 모양이 천천히 바뀌어도) · classical(고전 분해)"),
                            Opt("model", "choice", "additive", ("additive", "multiplicative"),
                                help="additive(가법 — 계절 차이) · multiplicative(승법 — 계절 요인, 로그에서 분해)"),
                            Opt("name", help="결과 이름의 앞부분(기본: 그 시리즈) — 이름_SA(조정 계열)·이름_SF(계절 성분)", metavar="이름")],
                   help="계절 성분을 떼어 조정 계열(이름_SA)과 계절 성분(이름_SF)을 만든다 — 표본 안의 관측 구간",
                   example="equion 월.equion seas IP --model multiplicative"))
def _seas(wf, ctx, series, method="stl", model="additive", name=None):
    col = _need_series(wf, [series])[0]
    if wf.freq not in ("Q", "M"):
        raise ActionError(f"계절조정은 분기·월 파일에서 합니다 — 이 파일은 {FREQ_KO.get(wf.freq, wf.freq)}")
    base = (name or col).strip()
    for suf in ("_SA", "_SF"):
        o = wf._objects.get((base + suf).lower())
        if o is not None:
            raise ActionError(f"'{base}{suf}'은(는) 이미 {_KIND.get(o.kind, o.kind)} 객체 이름입니다 — --name 으로 다른 앞부분을")
    try:
        r = wf.seas(col, method=method, model=model, name=base)
    except ValueError as e:
        raise ActionError(f"계절조정({col}): {e}") from None
    T = _Tables()
    tab = r.table
    tail = tab.tail(8)
    df = pd.DataFrame({"기간": [wf._label(t) for t in tail.index], **{str(c): tail[c].to_numpy() for c in tab.columns}})
    frame = tab[[c for c in ("실측", "조정") if c in tab.columns]]
    how = f"{'STL' if method == 'stl' else '고전 분해'} · {'가법' if model == 'additive' else '승법'}"
    lead = (f"{col}을(를) {how}으로 조정했습니다({wf._label(tab.index[0])}~{wf._label(tab.index[-1])}) — "
            f"조정 계열 {base}_SA · 계절 성분 {base}_SF.")
    secs = [("끝 8기", T.table("계절조정 결과(끝 8기)", df)), ("흐름", T.chart(f"{col} 실측과 조정", _line_spec(frame, wf)))]
    return Result("계절조정", _doc(f"{col} 계절조정 — {os.path.basename(ctx.path)}", lead, secs),
                  data={"series": col, "made": [f"{base}_SA", f"{base}_SF"], "method": method, "model": model},
                  summary=f"{col} 계절조정({how}) → {base}_SA · {base}_SF", changed=True)


_FREQ_RANK = {"A": 0, "Q": 1, "M": 2}


@action(FileAction("disagg", "낮은 주기 자료 나누기", "자료", True,
                   args=[Arg("file", "낮은 주기 자료가 든 파일(.equion·xlsx·csv — 이 프로젝트 안)", kind="path", metavar="파일",
                             accept=(".equion", ".csv", ".xlsx")),
                         Arg("series", "그 파일의 시리즈 이름", kind="str", metavar="시리즈")],
                   options=[Opt("name", help="이 파일에 쓸 이름(기본: 같은 이름 — 이 파일에 이미 있으면 이름_Q·이름_M, 있던 시리즈를 덮지 않는다)", metavar="이름"),
                            Opt("method", "choice", "denton", ("denton", "chow-lin", "linear", "constant", "split"),
                                help="denton(기본 — 지표의 흐름을 따라 매끄럽게) · chow-lin(지표에 회귀) · linear · constant(반복) · split(합을 나눔)"),
                            Opt("indicator", help="이 파일의 지표 시리즈(denton 은 있으면 따라가고, chow-lin 은 꼭 필요)", metavar="시리즈"),
                            Opt("conversion", "choice", None, ("sum", "average", "first", "last"),
                                help="낮은 주기 값이 무엇인가(기본: 그 시리즈의 집계가 sum 이면 sum, 아니면 average)"),
                            Opt("start", help="나눌 낮은 주기의 처음(기본: 지표·이 파일이 다 덮는 첫 해)", metavar="기간"),
                            Opt("end", help="나눌 낮은 주기의 끝(기본: 낮은 주기 자료의 끝 — 지표가 짧으면 거기까지)", metavar="기간")],
                   help="연간 자료를 분기·월로(분기를 월로) 나눠 이 파일에 둔다 — 낮은 주기 값을 정확히 지키면서 지표를 따라",
                   example="equion 나라.equion disagg 연.equion Y --name Y_AQ --indicator Y"))
def _disagg(wf, ctx, file, series, name=None, method="denton", indicator=None, conversion=None, start=None, end=None):
    from .workfile import wfopen
    if not os.path.isfile(file):
        raise ActionError(f"파일이 없습니다: {file}")
    if os.path.normcase(os.path.abspath(file)) == os.path.normcase(os.path.abspath(ctx.path)):
        raise ActionError("다른 파일의 낮은 주기 자료를 고르세요 — 이 파일 자신입니다")
    base = os.path.basename(file)
    try:
        src = eqfile.read(file) if file.lower().endswith(eqfile.EXT) else wfopen(file)
    except (ValueError, KeyError, OSError) as e:
        raise ActionError(f"{base}을(를) 읽지 못했습니다: {e}") from None
    if _FREQ_RANK.get(src.freq, -1) >= _FREQ_RANK.get(wf.freq, -1):
        raise ActionError(f"{base}은(는) {FREQ_KO.get(src.freq, src.freq)} 자료입니다 — 이 파일({FREQ_KO.get(wf.freq, wf.freq)})보다 "
                          "낮은 주기여야 나눕니다(높은 주기를 낮추려면 an convert)")
    col = src._col(series)
    if col is None:
        have = ", ".join(str(c) for c in list(src.data.columns)[:20])
        raise ActionError(f"{base}에 시리즈 {series}이(가) 없습니다 — 있는 것: {have}")
    new = (name or (col if wf._col(col) is None else f"{col}_{wf.freq}")).strip()   # 이름을 주지 않으면 있던 시리즈를 덮지 않는다
    o = wf._objects.get(new.lower())
    if o is not None:
        raise ActionError(f"'{new}'은(는) 이 파일의 {_KIND.get(o.kind, o.kind)} 객체 이름입니다 — --name 으로 다른 이름을")
    if method == "chow-lin" and not indicator:
        raise ActionError("chow-lin 은 지표(--indicator — 이 파일의 높은 주기 시리즈)가 있어야 합니다")
    ind = _need_series(wf, [indicator])[0] if indicator else None
    if start is None or end is None:
        a0, b0 = _covered(src, col, wf, ind)
        start, end = start or a0, end or b0
        if start is None:
            raise ActionError(f"{base}의 {col}과(와) 이 파일{(' 지표 ' + ind) if ind else ''}이(가) 함께 덮는 기간이 없습니다")
    try:
        out = src.convert(col, wf, method=method, name=new, indicator=ind, conversion=conversion, start=start, end=end)
    except (ValueError, KeyError) as e:
        raise ActionError(f"나누기({base} {col} → {new}): {e.args[0] if isinstance(e, KeyError) and e.args else e}") from None
    T = _Tables()
    ok = wf.data[wf._col(new)].dropna()
    info = getattr(out, "attrs", {}).get("convert") or {}
    conv = info.get("conversion") or conversion or ""
    lead = (f"{base}의 {col}({FREQ_KO.get(src.freq, src.freq)})을(를) {method}" + (f"·지표 {ind}" if ind else "")
            + f"로 나눠 {new}에 두었습니다 — 값 {len(ok)}개" + (f"({wf._label(ok.index[0])}~{wf._label(ok.index[-1])})" if len(ok) else "")
            + (f" · 낮은 주기 값은 {conv}" if conv else "") + ".")
    tail = ok.tail(8)
    secs = [("끝 8기", T.table(f"{new}(끝 8기)", pd.DataFrame({"기간": [wf._label(t) for t in tail.index], new: tail.to_numpy()})))]
    s0, e0 = wf._bounds()
    frame = wf.data[[wf._col(new)] + ([ind] if ind else [])].iloc[s0:e0 + 1]
    if frame.notna().any().any():
        secs.append(("흐름", T.chart(f"{new}" + (f"와 지표 {ind}" if ind else ""), _line_spec(frame, wf))))
    return Result("나누기", _doc(f"{new} — {os.path.basename(ctx.path)}", lead, secs),
                  data={"name": new, "source": base, "series": col, "method": method, "indicator": ind, "n": int(len(ok))},
                  summary=f"{base} {col} → {new}({method}" + (f"·{ind}" if ind else "") + ")", changed=True)


def _covered(src, col: str, wf, ind: Optional[str]):
    """나눌 수 있는 낮은 주기 구간 — 낮은 주기 값이 있고, 그 기간의 높은 주기가 이 파일에 다 있고(지표가 있으면 지표 값도) 있는 처음~끝.
    끝은 지표가 더 길면 낮은 주기 끝까지(그 뒤는 convert 가 지표로 늘린다)."""
    low = src.data[col]
    idx = src.index
    have = wf.data[ind].notna() if ind else pd.Series(True, index=wf.index)
    ok = []
    for i, t in enumerate(idx):
        if pd.isna(low.iloc[i]):
            ok.append(False)
            continue
        nxt = idx[i + 1] if i + 1 < len(idx) else t + (idx[i] - idx[i - 1] if i else pd.DateOffset(years=1))
        sub = have[(have.index >= t) & (have.index < nxt)]
        need = {"A": {"Q": 4, "M": 12}, "Q": {"M": 3}}.get(src.freq, {}).get(wf.freq, 0)
        ok.append(bool(need) and len(sub) == need and bool(sub.all()))
    good = [i for i, v in enumerate(ok) if v]
    if not good:
        return None, None
    return src._label(idx[good[0]]), src._label(idx[good[-1]])


def _eq_obj(wf, name):
    from .objects import EquationObject
    o = wf._objects.get(str(name).lower())
    if not isinstance(o, EquationObject):
        raise ActionError(f"'{name}'은(는) 이 파일의 식이 아닙니다 — 먼저 est 로 만드세요")
    if o.eq is None:
        raise ActionError(f"식 {o.name}은(는) 아직 추정 전입니다 — est 로 추정하세요")
    return o


def _fmt(v) -> str:
    v = _num(v)
    if v is None:
        return "–"
    if isinstance(v, float):
        return f"{v:.4g}" if abs(v) >= 1e-3 or v == 0 else f"{v:.3e}"
    return str(v)


def _test_md(wf, ctx, o, r, what: str) -> Result:
    """검정 결과(TestResult) → 결과 문서 — 한 줄 판정, 표, 머리의 설명."""
    T = _Tables()
    rej = r.reject()
    verdict = "" if rej is None else (" → 5%에서 기각" if rej else " → 5%에서 기각 못 함")
    lead = f"{r.name}: 통계량 {_fmt(r.statistic)} · p값 {_fmt(r.pvalue)}{verdict}." + (f" 귀무가설: {r.null}." if r.null else "")
    secs = []
    body = r.table if r.table is not None else r.frame()
    secs.append(("결과", T.table(r.name, body, index=not isinstance(body.index, pd.RangeIndex))))
    if r.rows:
        secs.append(("함께 본 통계", "\n".join(f"- {k}: {_fmt(v) if not isinstance(v, str) else v}" for k, v in r.rows.items())))
    notes = [f"{k}: {v if isinstance(v, str) else _fmt(v)}" for k, v in r.info.items()] + [str(x) for x in r.notes]
    if notes:
        secs.append(("설명", "\n".join(f"- {x}" for x in notes)))
    data = {"equation": o.name, "test": r.name, "statistic": _num(r.statistic), "pvalue": _num(r.pvalue), "null": r.null,
            "reject": rej, "rows": {k: _num(v) for k, v in r.rows.items()}}
    return Result(what, _doc(f"{o.name} {what} — {os.path.basename(ctx.path)}", lead, secs), data=data,
                  facts=_facts(("검정", r.name), ("귀무가설", r.null), ("통계량", _fmt(r.statistic)), ("p값", _fmt(r.pvalue)), ("판정", verdict[3:])))


@action(FileAction("wald", "Wald 계수 제약", "추정", False,
                   args=[Arg("equation", "식 이름", kind="object", metavar="식"),
                         Arg("restrictions", "제약 — c(n)은 식에 쓴 항 순서(상수항 c 가 c(1)), 여럿은 쉼표로(예: c(2)=1, c(3)=0)",
                             kind="expr", metavar="제약")],
                   help="계수 제약이 맞는가 — F·카이제곱(추정 때의 공분산 그대로 — 강건 표준오차면 강건 Wald)",
                   example='equion toy.equion wald eq_cn "c(2)+c(3)=1"'))
def _wald(wf, ctx, equation, restrictions):
    o = _eq_obj(wf, equation)
    try:
        r = o.wald(restrictions)
    except (ValueError, KeyError) as e:
        raise ActionError(f"Wald({o.name}): {e}") from None
    return _test_md(wf, ctx, o, r, "Wald 계수 제약")


@action(FileAction("omitted", "누락 변수 검정", "추정", False,
                   args=[Arg("equation", "식 이름", kind="object", metavar="식"),
                         Arg("terms", "더해 볼 항(여럿 — 예: dlog(G) R(-1))", nargs="+", kind="expr", metavar="항")],
                   help="항들을 더하면 설명력이 유의하게 느는가 — F·LR(두 식을 공통 표본에서 다시 추정)",
                   example='equion toy.equion omitted eq_cn "R(-1)"'))
def _omitted(wf, ctx, equation, terms):
    o = _eq_obj(wf, equation)
    try:
        r = o.omitted(*terms)
    except (ValueError, KeyError) as e:
        raise ActionError(f"누락 변수 검정({o.name}): {e}") from None
    return _test_md(wf, ctx, o, r, "누락 변수 검정")


@action(FileAction("redundant", "불필요 변수 검정", "추정", False,
                   args=[Arg("equation", "식 이름", kind="object", metavar="식"),
                         Arg("terms", "빼 볼 항 — 식에 쓴 그대로(상수항은 c)", nargs="+", kind="expr", metavar="항")],
                   help="식의 항들을 빼도 되는가(계수가 함께 0) — F·LR",
                   example='equion toy.equion redundant eq_cn "CN(-1)"'))
def _redundant(wf, ctx, equation, terms):
    o = _eq_obj(wf, equation)
    try:
        r = o.redundant(*terms)
    except (ValueError, KeyError) as e:
        raise ActionError(f"불필요 변수 검정({o.name}): {e}") from None
    return _test_md(wf, ctx, o, r, "불필요 변수 검정")


@action(FileAction("eqview", "식의 다른 보기", "추정", False,
                   args=[Arg("equation", "식 이름", kind="object", metavar="식")],
                   options=[Opt("what", "choice", "resid", ("resid", "recursive", "lags"),
                                help="resid(실측·적합·잔차) · recursive(재귀 계수 — 계수가 시간에 따라 안정한가) · lags(pdl 항의 시차 분포)")],
                   help="식의 실측·적합·잔차, 재귀 계수, 시차 분포(PDL)", example="equion toy.equion eqview eq_cn --what recursive"))
def _eqview(wf, ctx, equation, what="resid"):
    o = _eq_obj(wf, equation)
    T = _Tables()
    fname = os.path.basename(ctx.path)
    if what == "resid":
        a, f, r = o.actual, o.fitted, o.resid
        frame = pd.DataFrame({"실측": a, "적합": f, "잔차": r}).dropna()
        if not len(frame):
            raise ActionError(f"식 {o.name}의 잔차가 없습니다 — 다시 추정하세요")
        tail = frame.tail(8)
        df = pd.DataFrame({"기간": [wf._label(t) for t in tail.index], **{c: tail[c].to_numpy() for c in frame.columns}})
        big = frame["잔차"].abs()
        sd = float(frame["잔차"].std()) if len(frame) > 1 else float("nan")
        out = frame.index[big > 2 * sd] if np.isfinite(sd) and sd > 0 else []
        lead = (f"목표변수 {o.eq.dependent_var} · {wf._label(frame.index[0])}~{wf._label(frame.index[-1])} · 잔차 표준편차 {_fmt(sd)}"
                + (f" · 2 표준편차 밖 {len(out)}기({', '.join(wf._label(t) for t in out[:6])}{' …' if len(out) > 6 else ''})" if len(out) else "") + ".")
        secs = [("끝 8기", T.table("실측·적합·잔차(끝 8기)", df)),
                ("실측과 적합", T.chart(f"{o.eq.dependent_var} 실측과 적합", _line_spec(frame[["실측", "적합"]], wf))),
                ("잔차", T.chart("잔차", _line_spec(frame[["잔차"]], wf)))]
        return Result("잔차", _doc(f"{o.name} 실측·적합·잔차 — {fname}", lead, secs),
                      data={"equation": o.name, "sd": _num(sd), "outliers": [wf._label(t) for t in out]},
                      facts=_facts(("목표변수", o.eq.dependent_var, "code"), ("기간", f"{wf._label(frame.index[0])}~{wf._label(frame.index[-1])}"),
                                   ("잔차 표준편차", _fmt(sd)),
                                   ("2 표준편차 밖", f"{len(out)}기({', '.join(wf._label(t) for t in out[:6])}{' …' if len(out) > 6 else ''})" if len(out) else None)))
    if what == "recursive":
        try:
            rc = o.recursive()
        except (ValueError, KeyError) as e:
            raise ActionError(f"재귀 계수({o.name}): {e}") from None
        rc = rc.dropna(how="all")
        tail = rc.tail(8)
        df = pd.DataFrame({"기간": [wf._label(t) for t in tail.index], **{str(c): tail[c].to_numpy() for c in rc.columns}})
        lead = f"처음 관측치로 시작해 한 기씩 늘려 다시 추정한 계수 — {wf._label(rc.index[0])}~{wf._label(rc.index[-1])} · 계수 {rc.shape[1]}개."
        secs = [("끝 8기", T.table("재귀 계수(끝 8기)", df))]
        for c in list(rc.columns)[:6]:
            secs.append((f"{c}", T.chart(f"재귀 계수 {c}", _line_spec(rc[[c]], wf))))
        return Result("재귀 계수", _doc(f"{o.name} 재귀 계수 — {fname}", lead, secs), data={"equation": o.name, "coefficients": list(map(str, rc.columns))})
    terms = getattr(o.eq, "pdl_terms", None) or []
    if not terms:
        raise ActionError(f"식 {o.name}에 pdl 항이 없습니다 — 시차 분포는 pdl(X, 시차, 차수) 항이 있을 때")
    secs, info = [], []
    for i in range(len(terms)):
        t = o.lag_distribution(i)
        head = " · ".join(t.head) if getattr(t, "head", None) else ""
        secs.append((t.title, (head + "\n\n" if head else "") + T.table(t.title, t.data, index=True)))
        info.append(terms[i].get("term"))
    return Result("시차 분포", _doc(f"{o.name} 시차 분포 — {fname}", f"pdl 항 {len(terms)}개: {', '.join(map(str, info))}.", secs),
                  data={"equation": o.name, "pdl": info})


_SYS_METHODS = ("sur", "ols", "tsls", "3sls", "fiml")


@action(FileAction("system", "시스템 추정", "추정", True,
                   args=[Arg("name", "시스템 이름(객체)", kind="object", metavar="이름")],
                   options=[Opt("add", "list", help="넣을 식 객체(여러 번 — 둘 이상)", metavar="식"),
                            Opt("method", "choice", "sur", _SYS_METHODS, help="sur(기본 — 오차의 상관) · ols · tsls · 3sls(동시성) · fiml"),
                            Opt("inst", help="도구변수(tsls·3sls — 비우면 식들의 @inst 를 모아서)", metavar="변수들"),
                            Opt("shared", "bool", False, help="같은 c(n) 번호를 식 사이에 같은 계수로(식 사이 제약 — c(n) 식일 때)")],
                   help="식 여럿을 함께 추정한다(SUR·3SLS·FIML — 오차의 상관과 동시성) — 결과는 시스템 객체로",
                   example="equion 나라.equion system sys1 --add eq_cp --add eq_i --method 3sls"))
def _system(wf, ctx, name, add=(), method="sur", inst=None, shared=False):
    from ..projects.analyses import _renumber, _tokens
    from .objects import EquationObject
    from .runtime import quiet
    names = list(dict.fromkeys(add or ()))
    if len(names) < 2:
        raise ActionError("시스템에는 식이 둘 이상 들어갑니다 — --add 식이름 을 두 번 이상")
    if wf._col(name) is not None:
        raise ActionError(_name_clash(wf, name, "시스템", f"sys_{name.lower()}"))
    old = wf._objects.get(name.lower())
    if old is not None and old.kind != "system":
        raise ActionError(f"'{name}'은(는) {_KIND.get(old.kind, old.kind)} 객체입니다 — 시스템 이름을 다르게")
    exprs, insts = [], []
    for n in names:
        o = wf._objects.get(str(n).lower())
        if not isinstance(o, EquationObject) or not o.spec:
            raise ActionError(f"'{n}'은(는) 이 파일의 식이 아닙니다 — est 로 만든 식 이름을")
        parts = re.split(r"(?i)\s@inst\s", " " + o.spec + " ", maxsplit=1)
        exprs.append(parts[0].strip())
        if len(parts) > 1:
            insts += _tokens(re.split(r"\s@", " " + parts[1])[0])
    if inst is None and method in ("tsls", "3sls") and insts:
        inst = " ".join(dict.fromkeys(insts))
    if method in ("tsls", "3sls") and not inst:
        raise ActionError(f"{method} 는 도구변수가 필요합니다 — --inst 나 식의 @inst")
    exprs, moved = _renumber(exprs, shared)
    if old is not None:
        quiet(wf.delete, name)
    s = wf.system(name)
    try:
        s.append(*exprs)
        if inst:
            s.append("@inst " + " ".join(_tokens(inst.replace(",", " "))))
        fn = {"ols": s.ols, "sur": s.sur, "tsls": s.tsls, "3sls": s.three_sls, "fiml": s.fiml}[method]
        quiet(fn)
    except (ValueError, KeyError, RuntimeError, np.linalg.LinAlgError) as e:
        wf._objects.pop(name.lower(), None)
        raise ActionError(f"시스템 추정({method}): {e.args[0] if isinstance(e, KeyError) and e.args else e}") from None
    T = _Tables()
    out = s.output()
    secs = [("계수", T.table(f"시스템 {name} — {method.upper()}", out.data, index=True)),
            ("식마다", T.table("식마다", s.equation_stats(), index=True))]
    notes = []
    if s.nonlinear:
        notes.append("계수에 비선형인 식이 있어 비선형 추정(시작값은 식 끝의 @start, 없으면 0)")
    if moved:
        notes.append("c(n)은 식마다 따로 — 시스템에서는 번호를 이어 붙였다(같은 계수로 묶으려면 --shared)")
    if inst:
        notes.append(f"도구변수: {inst}")
    if notes:
        secs.append(("알아서 한 것", "\n".join(f"- {x}" for x in notes)))
    lead = f"{method.upper()}{' · 비선형' if s.nonlinear else ''} · 식 {len(names)}개: {', '.join(names)}."
    return Result("시스템 추정", _doc(f"시스템 {name} — {os.path.basename(ctx.path)}", lead, secs),
                  data={"name": name, "method": method, "equations": names, "inst": inst, "nonlinear": bool(s.nonlinear)},
                  facts=_facts(("방법", method.upper() + (" · 비선형" if s.nonlinear else "")), ("식", f"{len(names)}개: {', '.join(names)}")),
                  summary=f"시스템 {name} {method.upper()} — 식 {', '.join(names)}", changed=True)


@action(FileAction("fcsteval", "예측 평가", "모형", False,
                   args=[Arg("actual", "실측 — 시리즈·식", kind="series", metavar="실측"),
                         Arg("forecasts", "예측들 — 시리즈·식(여럿, 예: Y_0 Y_1)", nargs="+", kind="series", metavar="예측")],
                   options=[Opt("start", help="처음 기간(기본: 표본)", metavar="기간"), Opt("end", help="끝 기간(기본: 표본)", metavar="기간"),
                            Opt("h", "int", 1, help="몇 기 앞 예측인가(Diebold-Mariano 의 오차 구조)", metavar="N")],
                   help="RMSE·MAE·MAPE·Theil U — 예측이 둘이면 Diebold-Mariano 검정(두 예측의 정확도가 같은가)",
                   example="equion 나라.equion fcsteval Y Y_0 Y_1 --start 2015Q1 --end 2019Q4"))
def _fcsteval(wf, ctx, actual, forecasts, start=None, end=None, h=1):
    T = _Tables()
    fs = _expand_groups(wf, forecasts)
    _span(wf, start, end)
    try:
        tab = wf.forecast_eval(actual, *fs, start=start, end=end)
    except (ValueError, KeyError) as e:
        raise ActionError(f"예측 평가: {e.args[0] if isinstance(e, KeyError) and e.args else e}") from None
    secs = [("평가", T.table(tab.title, tab.data, index=True))]
    lines = list(getattr(tab, "head", None) or [])
    data = {"actual": actual, "forecasts": fs, "table": json.loads(tab.data.to_json(orient="split", force_ascii=False))}
    if len(fs) == 2:
        try:
            r = wf.dm_test(actual, fs[0], fs[1], h=int(h or 1), start=start, end=end)
            rej = r.reject()
            lines.append(f"Diebold-Mariano({fs[0]} 대 {fs[1]}, h={int(h or 1)}): 통계량 {_fmt(r.statistic)} · p값 {_fmt(r.pvalue)}"
                         + ("" if rej is None else (" → 정확도가 다르다(5%)" if rej else " → 정확도가 같다고 볼 수 있다(5%)"))
                         + (f" · 음수면 {fs[0]} 이 더 정확" if np.isfinite(r.statistic) else ""))
            data["dm"] = {"statistic": _num(r.statistic), "pvalue": _num(r.pvalue), "h": int(h or 1)}
        except (ValueError, KeyError) as e:
            lines.append(f"Diebold-Mariano 는 하지 못했습니다: {e}")
    foot = list(getattr(tab, "foot", None) or [])
    if foot:
        secs.append(("읽는 법", "\n".join(f"- {x}" for x in foot)))
    lead = f"실측 {actual} · 예측 {', '.join(fs)}." + ("" if not lines else "\n\n" + "\n".join(f"- {x}" for x in lines))
    return Result("예측 평가", _doc(f"예측 평가 — {os.path.basename(ctx.path)}", lead, secs), data=data)


@action(FileAction("verbs", "할 수 있는 일", "보기", False,
                   args=[Arg("names", "고른 이름 — 시리즈·그룹·식·모형 …(여럿, 없으면 파일)", nargs="*", kind="name", metavar="이름")],
                   help="고른 것으로 할 수 있는 일과 그 명령 — 화면의 오른쪽 메뉴·객체 창과 같은 표",
                   example="equion 나라.equion verbs Y CP I"))
def _verbs(wf, ctx, names=()):
    from ..cli import objects as O
    return O.verbs_result(wf, ctx.path, list(names or ()))


@action(FileAction("rename", "이름 바꾸기", "자료", True,
                   args=[Arg("old", "지금 이름 — 시리즈 · 식 · 모형 · 그룹 · 그래프 …", kind="name", metavar="지금이름", label="지금 이름"),
                         Arg("new", "새 이름(영문자 · 숫자 · 밑줄)", kind="str", metavar="새이름", label="새 이름")],
                   help="시리즈나 객체의 이름을 바꾸고 그 이름을 쓰는 식·항등식·시나리오·그룹·그래프까지 함께 바꾼다(다시 계산하지 않는다)",
                   example="equion toy.equion rename CN CONS"))
def _rename(wf, ctx, old, new):
    try:
        r = wf.rename(old, new)
    except ValueError as e:
        raise ActionError(str(e)) from None
    ko = _KIND
    T = _Tables()
    more = r["renamed"][1:]
    lead = f"{ko.get(r['kind'], r['kind'])} {r['old']}을(를) {r['new']}(으)로 바꾸었습니다. 값과 추정 결과는 그대로입니다."
    if more:
        lead += f" 풀이 결과 시리즈도 함께: {', '.join(f'{a} → {b}' for a, b in more)}."
    secs = []
    if r["changed"]:
        rows = [{"종류": ko.get(x["kind"], x["kind"]), "이름": x["name"], "바뀐 뒤": _object_text(wf._objects[x["name"].lower()])} for x in r["changed"]]
        secs.append(("함께 바뀐 것", T.table("그 이름을 쓰던 객체", pd.DataFrame(rows))))
    if r["texts"]:
        secs.append(("그대로 둔 글", f"메모의 글은 바꾸지 않았습니다. 옛 이름이 나오는 메모: {', '.join(r['texts'])}."))
    return Result("이름 바꾸기", _doc(f"이름 바꾸기 — {os.path.basename(ctx.path)}", lead, secs), data=r,
                  summary=f"{r['old']} → {r['new']}" + (f" · 함께 바뀐 객체 {len(r['changed'])}" if r["changed"] else ""), changed=True,
                  view=command_text("show", {"target": r["new"]}, {}) if r["kind"] in ("series", "equation", "model") else None)


def _object_text(o) -> str:
    """객체가 무엇을 쓰는지 한 줄로 — 식의 글, 모형의 식과 항등식, 그룹과 그래프의 구성원."""
    if o.kind == "equation":
        return " ".join(str(o.spec or "").split())
    if o.kind == "model":
        return " · ".join([*o._eq_names, *o._identities])
    if o.kind == "system":
        return " · ".join(str(x) for x in o._lines)
    return _object_info(o)


@action(FileAction("compare", "다른 파일과 견주기", "보기", False,
                   args=[Arg("other", "견줄 작업 파일(.equion)", kind="workfile", metavar="다른파일", label="견줄 파일")],
                   help="다른 작업 파일과 견준다 — 한쪽에만 있는 것, 값이 다른 시리즈, 다른 식(계수까지)과 모형. 어느 파일도 고치지 않는다",
                   example="equion toy.equion compare toy-2.equion"))
def _compare(wf, ctx, other):
    if not os.path.isfile(other):
        raise ActionError(f"견줄 파일이 없습니다: {other}")
    if not str(other).lower().endswith(eqfile.EXT):
        raise ActionError(f"작업 파일(.equion)끼리 견줍니다: {other} — 자료 파일이면 먼저 new 로 작업 파일을 만드세요")
    if os.path.normcase(os.path.realpath(other)) == os.path.normcase(os.path.realpath(ctx.path)):
        raise ActionError("같은 파일입니다 — 다른 작업 파일을 고르세요")
    b = eqfile.read(other)
    r = wf.compare(b)
    na, nb = os.path.basename(ctx.path), os.path.basename(other)
    if na.lower() == nb.lower():                           # 이름이 같으면 폴더까지
        na, nb = "이 파일", str(other).replace(os.sep, "/")
    ko = _KIND
    T, secs = _Tables(), []
    s, z, o = r["series"], r["results"], r["objects"]
    if r["equal"]:
        lead = f"{na} 과(와) {nb} 은(는) 같습니다 — 시리즈 {s['same']}개, 풀이 결과 {z['same']}개, 객체 {o['same']}개를 견주었습니다."
    else:
        n = [f"{lab} {k}" for lab, k in (("값이 다른 시리즈", len(s["diff"])), ("다른 식", len(r["equations"])), ("다른 모형", len(r["models"])),
                                         ("다른 풀이 결과", len(z["diff"])), ("그 밖의 다른 객체", len(r["others"]) + len(o["kinds"]))) if k]
        only = [len(s[k]) + len(z[k]) + len(o[k]) for k in ("only_a", "only_b")]
        lead = " · ".join(n) + ("." if n else "")
        if any(only):
            lead += f"{' ' if n else ''}{na} 에만 있는 것 {only[0]}, {nb} 에만 있는 것 {only[1]}."
        lead += f"{' ' if lead else ''}같은 것은 시리즈 {s['same']}, 풀이 결과 {z['same']}, 객체 {o['same']}."
        if not r["comparable"]:
            lead += " 주기가 달라 시리즈의 값은 견주지 않았습니다."
    if r["file"]:
        rows = [{"무엇": x["what"], na: FREQ_KO.get(x["a"], x["a"]), nb: FREQ_KO.get(x["b"], x["b"])} for x in r["file"]]
        secs.append(("파일", T.table("파일의 다른 점", pd.DataFrame(rows))))
    lone = [{"종류": ko[k], "이름": n, "있는 파일": f} for k, q in (("series", s), ("result", z)) for f, side in ((na, "only_a"), (nb, "only_b"))
            for n in q[side]] + [{"종류": ko.get(x["kind"], x["kind"]), "이름": x["name"], "있는 파일": f}
                                 for f, side in ((na, "only_a"), (nb, "only_b")) for x in o[side]]
    if lone:
        secs.append(("한쪽에만 있는 것", _cut(T, "한쪽에만 있는 것", pd.DataFrame(lone))))
    for q, title in ((s, "값이 다른 시리즈"), (z, "값이 다른 풀이 결과")):
        if q["diff"]:
            rows = []
            for x in q["diff"]:
                g = x["largest"] or {}
                rows.append({"시리즈": x["name"], "처음 다른 기간": x["first"] or "(설명만 다름)", "다른 기간 수": x["n"], "한쪽만 값": x["one_side"],
                             "가장 큰 차이": g.get("period"), na: g.get("a"), nb: g.get("b"), "차이(%)": g.get("pct")})
            secs.append((title, _cut(T, title, pd.DataFrame(rows))))
    if r["equations"]:
        rows = [{"식": x["name"], "무엇": c["what"], na: _fact(c["a"]), nb: _fact(c["b"])} for x in r["equations"] for c in x["settings"]]
        coef = [{"식": x["name"], "계수": c["name"], na: c["a"], nb: c["b"], "차이(표준오차의 배)": c["se"]} for x in r["equations"] for c in x["coefs"]]
        body = [_cut(T, "식의 설정과 통계", pd.DataFrame(rows))] if rows else []
        body += [_cut(T, "다른 계수", pd.DataFrame(coef))] if coef else []
        secs.append(("다른 식", "\n\n".join(body)))
    if r["models"]:
        rows = [{"모형": x["name"], "무엇": c["what"], na: " · ".join(c["a"]) or "(없음)", nb: " · ".join(c["b"]) or "(없음)"}
                for x in r["models"] for c in x["parts"]]
        secs.append(("다른 모형", _cut(T, "모형의 다른 점 — 한쪽에만 있는 것", pd.DataFrame(rows))))
    if r["others"] or o["kinds"]:
        what = {"series": "시리즈", "members": "구성원", "md": "글", "title": "제목", "look": "모양", "kind": "모양", "lines": "식", "inst": "도구변수",
                "options": "추정 설정", "lags": "시차", "start": "구간", "end": "구간", "frame": "표의 값"}
        rows = [{"종류": ko.get(x["kind"], x["kind"]), "이름": x["name"], "다른 것": " · ".join(dict.fromkeys(what.get(k, k) for k in x["what"]))} for x in r["others"]]
        rows += [{"종류": f"{ko.get(x['a'], x['a'])} · {ko.get(x['b'], x['b'])}", "이름": x["name"], "다른 것": "이름은 같고 종류가 다름"} for x in o["kinds"]]
        secs.append(("그 밖의 객체", _cut(T, "그 밖의 다른 객체", pd.DataFrame(rows))))
    return Result("견주기", _doc(f"견주기 — {na} · {nb}", lead, secs), data=dict(r, a=na, b=str(other).replace(os.sep, "/")))


def _cut(T, title: str, df: pd.DataFrame, limit: int = 40) -> str:
    return T.table(title, df.head(limit), note=f"앞의 {limit}개 — 전체 {len(df)}개는 `--json`." if len(df) > limit else None)


def _fact(v) -> str:
    return "(없음)" if v is None else f"{v:.4f}" if isinstance(v, float) else str(v)


from . import jointacts  # noqa: E402,F401 — VAR · VECM · 오차수정모형의 동작을 등록한다
