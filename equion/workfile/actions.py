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
import shlex
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from ..reporting import markdown as md
from . import eqfile
from .output import verbose


class ActionError(ValueError):
    """동작의 입력이 틀렸다(종료 코드 3) — 무엇이 틀렸고 어떻게 고치는지 글에."""


@dataclass
class Arg:
    """동작의 자리 인자 하나 — 명령줄의 자리와 화면 폼의 칸."""

    name: str
    help: str = ""
    nargs: Optional[str] = None       # None(하나) · "?"(없어도) · "+"(하나 이상) · "*"
    kind: str = "str"                 # str · series · object · equation · model · period · expr · path · text
    metavar: Optional[str] = None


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
        elif o.type == "list":
            for x in v:
                words += [flag, str(x)]
        else:
            words += [flag, str(v)]
    return shlex.join(words)


def run_action(path: str, name: str, args: dict = None, opts: dict = None, who: str = None, charts: bool = True) -> Result:
    """`.equion` 파일에 동작 하나 — 고치는 동작은 자물쇠 안에서 읽기 → 고치기 → 한 일 기록 → 쓰기.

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
            return a.run(eqfile.read(path), ctx, **args, **opts)
        eqfile.check_writable(path)                   # 계산하기 전에 — 읽기 전용이면 바로 알린다
        with eqfile.locked(path):
            wf = eqfile.read(path)
            res = a.run(wf, ctx, **args, **opts)
            if res.changed:
                wf._log.append({"at": eqfile.now_iso(), "who": who, "cmd": ctx.command, "summary": res.summary})
                eqfile.write(wf, path)
                res.data["revision"] = wf._source["revision"]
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
        eqfile.write(wf, path, force=force)
    finally:
        verbose(old)
    body = _overview_md(wf, os.path.basename(path))
    return Result(f"새 파일 {os.path.basename(path)}", body, data=_overview_data(wf, path), summary="새 파일", changed=True)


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
        eqfile.write(wf, path, force=True)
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
            return f"그림 {self.g}. {title} — 차트는 Lectern의 Equion 탭에서 보입니다(명령줄은 --charts)."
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
    enc = {"x": {"field": "기간", "type": "ordinal", "title": None, "axis": {"labelOverlap": True}},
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
        out.append({"name": str(c), "unit": meta.get("unit"), "desc": meta.get("desc"),
                    "first": wf._label(ok.index[0]) if len(ok) else None,
                    "last": wf._label(ok.index[-1]) if len(ok) else None,
                    "last_value": _num(ok.iloc[-1]) if len(ok) else None,
                    "result": wf._results.get(str(c).lower())})
    return out


def _object_info(o) -> str:
    from .objects import EquationObject, GraphObject, ModelObject, TableObject, TextObject
    if isinstance(o, EquationObject):
        if o.eq is None:
            return "(추정 전)"
        st = o.eq.statistics or {}
        r2 = st.get("r_squared")
        return f"{(st.get('method') or o.eq.method).upper()} {o.eq.dependent_var} · n={st.get('n_obs')}" + (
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
        df = pd.DataFrame([{"이름": o.name, "종류": _KIND_KO.get(o.kind, o.kind), "내용": _object_info(o)}
                           for o in wf._objects.values()])
        secs.append(("객체", T.table(f"객체 {len(df)}개", df)))
    st = eqfile.stale(wf)
    if st:
        secs.append(("낡은 결과", "추정·풀이 뒤에 식이나 자료가 바뀌었습니다 — 다시 추정하거나 풀면 맞습니다.\n\n"
                     + "\n".join(f"- {x['detail']}" for x in st)))
    if wf._log:
        df = pd.DataFrame([{"언제": str(x.get("at", ""))[:16].replace("T", " "), "누가": _WHO_KO.get(x.get("who"), x.get("who")),
                            "명령": f"`{x.get('cmd', '')}`", "결과": x.get("summary", "")} for x in wf._log[-5:]])
        secs.append(("최근에 한 일", T.table("최근에 한 일(끝 5개)", df)))
    return _doc(f"{fname} — {wf.title or wf.name}", lead, secs)


_KIND_KO = {"equation": "식", "model": "모형", "system": "시스템", "var": "VAR", "vecm": "VECM", "graph": "그래프",
            "table": "표", "text": "메모"}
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
        raise ActionError(f"'{target}'은(는) 이 파일의 시리즈도 객체도 아닙니다 — equion {fname} show 로 목록을 봅니다")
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
    lead = (f"{meta.get('desc') + ' · ' if meta.get('desc') else ''}값이 있는 기간 {stats['first']}~{stats['last']}({stats['n']}기)"
            + (f" · 단위 {unit}" if unit else "") + (f" · 풀이 결과({wf._results[col.lower()]})" if col.lower() in wf._results else "") + ".")
    ulabel = f"값({unit})" if unit else "값"
    st = pd.DataFrame([{"관측 수": stats["n"], "평균": stats["mean"], "표준편차": stats["sd"], "최소": stats["min"],
                        "최대": stats["max"], "마지막": stats["last_value"]}])
    tail = ok.tail(8)
    tl = pd.DataFrame({"기간": [wf._label(t) for t in tail.index], ulabel: tail.to_numpy()})
    s0, e0 = wf._bounds()
    frame = wf.data[[col]].iloc[s0:e0 + 1]
    secs = [("요약", T.table("요약 통계", st)), ("마지막 값", T.table("끝 8기", tl)),
            ("흐름", T.chart(f"{col}(표본 {wf._label(frame.index[0])}~{wf._label(frame.index[-1])})", _line_spec(frame, wf)))]
    return Result(col, _doc(f"{col} — {fname}", lead, secs), data={"name": col, "meta": meta, **stats})


def _show_object(wf, o, fname: str) -> Result:
    from .objects import EquationObject, GraphObject, ModelObject, TableObject, TextObject
    T = _Tables()
    title = f"{o.name} — {fname}"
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
        cols = o._columns()
        s0, e0 = wf._bounds(o.start, o.end)
        frame = wf.data[cols].iloc[s0:e0 + 1]
        lead = f"시리즈 {', '.join(cols)} · {wf._label(frame.index[0])}~{wf._label(frame.index[-1])}."
        return Result(o.name, _doc(title, lead, [("그래프", T.chart(o.title or o.name, _line_spec(frame, wf)))]),
                      data={"name": o.name, "kind": "graph", "series": cols})
    if isinstance(o, TableObject):
        return Result(o.name, _doc(title, f"{o.frame.shape[0]}행 {o.frame.shape[1]}열.",
                                   [("표", T.table(o.title or o.name, o.frame, index=True))]),
                      data={"name": o.name, "kind": "table", "frame": json.loads(o.frame.to_json(orient="split"))})
    out = o.output() if hasattr(o, "output") else None
    text = out.text() if out is not None else repr(o)
    return Result(o.name, _doc(title, f"{_KIND_KO.get(o.kind, o.kind)} 객체.", [("결과", "```text\n" + text + "\n```")]),
                  data={"name": o.name, "kind": o.kind, "text": text})


def _show_equation(wf, o, title, T) -> Result:
    if o.eq is None:
        return Result(o.name, _doc(title, f"추정 전입니다 — 식: `{o.spec}`"), data={"name": o.name, "kind": "equation", "spec": o.spec})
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
    lead = (f"{(st.get('method') or eq.method).upper()} 추정 · 목표변수 {eq.dependent_var} · 표본 {smpl}{covtxt}. 식 `{o.spec}`"
            + (" — **낡음**: 추정 뒤 식이나 자료가 바뀌었습니다(다시 추정하면 맞습니다)." if stale else "."))
    secs = [("계수", T.table("계수 추정값", coef)), ("통계", T.table("적합 통계", stat))]
    data = {"name": o.name, "kind": "equation", "spec": o.spec, "method": eq.method, "target": eq.dependent_var,
            "smpl": [eq.smpl_start, eq.smpl_end], "sample": sample, "cov": cov,
            "coefficients": {k: _num(rr["coefficients"][k]) for k in names},
            "std_errors": {k: _num((rr.get("std_errors") or {}).get(k)) for k in names},
            "p_values": {k: _num((rr.get("p_values") or {}).get(k)) for k in names},
            "statistics": {k: _num(st.get(k)) for k, _ in keys if k in st}, "stale": stale}
    return Result(o.name, _doc(title, lead, secs), data=data)


def _show_model(wf, o, title, T) -> Result:
    eqs = []
    for n in o._eq_names:
        e = wf._objects.get(n.lower())
        eqs.append({"이름": n, "목표변수": e.eq.dependent_var if e is not None and e.eq is not None else "",
                    "추정법": (e.eq.method.upper() if e is not None and e.eq is not None else "(추정 전)"),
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
    return Result(o.name, _doc(title, lead, secs), data=data)


@action(FileAction("series", "값 보기", "보기", False,
                   args=[Arg("names", "시리즈 이름(여럿)", nargs="+", kind="series", metavar="시리즈")],
                   options=[Opt("start", help="처음 기간(기본: 표본)", metavar="기간"), Opt("end", help="끝 기간(기본: 표본)", metavar="기간"),
                            Opt("last", "int", None, help="끝에서 N기만", metavar="N")],
                   help="시리즈 값 표(기간 × 시리즈)", example="equion toy.equion series Y CN --last 8"))
def _series(wf, ctx, names, start=None, end=None, last=None):
    T = _Tables()
    cols = _need_series(wf, names)
    s0, e0 = _span(wf, start, end)
    frame = wf.data[cols].iloc[s0:e0 + 1]
    if last:
        frame = frame.tail(int(last))
    labels = [wf._label(t) for t in frame.index]
    units = {c: (wf._meta.get(c) or {}).get("unit") for c in cols}
    df = pd.DataFrame({"기간": labels, **{(f"{c}({units[c]})" if units[c] else c): frame[c].to_numpy() for c in cols}})
    rng = f"{labels[0]}~{labels[-1]}" if labels else "(빈 구간)"
    data = {"periods": labels, "series": {c: [_num(v) for v in frame[c].to_numpy()] for c in cols}}
    return Result("값", _doc(f"{', '.join(cols)} — {os.path.basename(ctx.path)}", f"{rng} · {len(labels)}기.",
                             [("값", T.table(f"{', '.join(cols)} 값", df))]), data=data)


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
        lines = [f"equion {shlex.quote(fname)} {x['cmd']}" if not str(x.get("cmd", "")).startswith("new ")
                 else f"equion {x['cmd']}" for x in items if x.get("cmd")]
        body = "```powershell\n" + "\n".join(lines) + "\n```" if lines else "한 일이 없습니다."
        return Result("다시 돌릴 명령", _doc(f"{fname} — 다시 돌릴 명령", f"한 일 {len(lines)}개를 차례대로 — 그대로 치면 같은 파일이 됩니다.",
                                       [("명령", body)]), data={"script": lines})
    sel = items[-int(last):] if last else items
    if not sel:
        return Result("한 일", _doc(f"{fname} — 한 일", "아직 한 일이 없습니다."), data={"log": []})
    df = pd.DataFrame([{"언제": str(x.get("at", ""))[:16].replace("T", " "), "누가": _WHO_KO.get(x.get("who"), x.get("who")),
                        "명령": f"`{x.get('cmd', '')}`", "결과": x.get("summary", "")} for x in sel])
    return Result("한 일", _doc(f"{fname} — 한 일", f"한 일 {len(items)}개 가운데 끝 {len(sel)}개.", [("한 일", T.table("한 일", df))]),
                  data={"log": sel, "total": len(items)})


@action(FileAction("check", "검사", "보기", False, help="형식과 낡은 결과(지문이 맞지 않는 추정·풀이)",
                   example="equion toy.equion check"))
def _check(wf, ctx):
    rep = eqfile.check_file(ctx.path)
    fname = os.path.basename(ctx.path)
    secs = []
    if rep["problems"]:
        secs.append(("형식 문제", "\n".join(f"- {p}" for p in rep["problems"])))
    if rep["stale"]:
        secs.append(("낡은 결과", "\n".join(f"- {x['detail']}" for x in rep["stale"])))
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
                  data={"series": got}, summary=f"{os.path.basename(file)} → 시리즈 {len(got)}개", changed=True)


@action(FileAction("genr", "시리즈 만들기", "자료", True,
                   args=[Arg("expr", "이름 = 식(방정식 문법 — log·dlog·X(-1)·@pc …)", kind="expr", metavar="식")],
                   help="식으로 시리즈를 만들거나 바꾼다(표본 구간만 — 밖은 그대로)", example='equion toy.equion genr "YD = Y - G"'))
def _genr(wf, ctx, expr):
    if "=" not in expr:
        raise ActionError(f"'이름 = 식' 꼴이어야 합니다: {expr!r}")
    s = wf.genr(expr)
    name = str(getattr(s, "name", None) or expr.split("=", 1)[0].strip())
    ok = s.dropna()
    return Result("genr", _doc(f"{name} — {os.path.basename(ctx.path)}", f"`{expr}` — 값 {len(ok)}개"
                               + (f"({wf._label(ok.index[0])}~{wf._label(ok.index[-1])})" if len(ok) else "") + "."),
                  data={"name": name, "n": int(len(ok))}, summary=f"{name} — 값 {len(ok)}개", changed=True)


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


@action(FileAction("meta", "설명·단위", "자료", True,
                   args=[Arg("name", "시리즈", kind="series", metavar="시리즈")],
                   options=[Opt("unit", help="단위", metavar="글"), Opt("desc", help="설명", metavar="글"),
                            Opt("source", help="출처", metavar="글")],
                   help="시리즈의 설명·단위·출처", example='equion toy.equion meta CN --unit 조원 --desc 민간소비'))
def _meta(wf, ctx, name, unit=None, desc=None, source=None):
    col = _need_series(wf, [name])[0]
    fields = {k: v for k, v in (("unit", unit), ("desc", desc), ("source", source)) if v is not None}
    if not fields:
        raise ActionError("바꿀 것(--unit·--desc·--source)을 주세요")
    m = wf.meta(col, **{k: (v if v != "" else None) for k, v in fields.items()})
    ko = {"unit": "단위", "desc": "설명", "source": "출처", "notes": "메모", "agg": "집계"}
    return Result("meta", _doc(f"{col} — {os.path.basename(ctx.path)}", " · ".join(f"{ko.get(k, k)} {v}" for k, v in m.items()) or "(없음)"),
                  data={"name": col, "meta": m}, summary=f"{col} " + " · ".join(f"{k}={v}" for k, v in fields.items()), changed=True)


@action(FileAction("delete", "지우기", "자료", True,
                   args=[Arg("names", "시리즈·객체 이름(여럿)", nargs="+", kind="name", metavar="이름")],
                   help="시리즈나 객체를 지운다", example="equion toy.equion delete TMP eq_old"))
def _delete(wf, ctx, names):
    try:
        wf.delete(*names)
    except KeyError as e:
        raise ActionError(e.args[0] if e.args else str(e)) from None
    return Result("지우기", _doc(f"지우기 — {os.path.basename(ctx.path)}", f"지웠습니다: {', '.join(names)}."),
                  data={"deleted": list(names)}, summary="지움 " + ", ".join(names), changed=True)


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
    return res


# ---------------------------------------------------------------------------
# 모형
# ---------------------------------------------------------------------------
@action(FileAction("model", "모형 만들기", "모형", True,
                   args=[Arg("name", "모형 이름", kind="object", metavar="이름")],
                   options=[Opt("add", "list", help="더할 식(객체 이름 — 여러 번)", metavar="식"),
                            Opt("identity", "list", help="더할 항등식(여러 번, 예: 'Y = CN + I + G')", metavar="식"),
                            Opt("drop", "list", help="뺄 식·항등식 목표(여러 번)", metavar="이름")],
                   help="모형을 만들거나 고친다 — 추정한 식을 더하고 항등식을 붙인다",
                   example='equion toy.equion model m --add eq_cn --add eq_i --identity "Y = CN + I + G"'))
def _model(wf, ctx, name, add=(), identity=(), drop=()):
    from .objects import EquationObject, ModelObject
    if wf._col(name) is not None:
        raise ActionError(_name_clash(wf, name, "모형", f"{name.lower()}_model"))
    o = wf._objects.get(name.lower())
    if o is not None and not isinstance(o, ModelObject):
        raise ActionError(f"'{name}'은(는) {_KIND_KO.get(o.kind, o.kind)} 객체입니다")
    for e in add:
        x = wf._objects.get(e.lower())
        if not isinstance(x, EquationObject):
            raise ActionError(f"'{e}'은(는) 이 파일의 식이 아닙니다 — 먼저 est로 추정하세요")
    m = wf.model(name)
    if drop:
        m.drop(*drop)
    if add:
        m.merge(*add)
    if identity:
        m.append(*identity)
    res = _show_model(wf, m, f"{name} — {os.path.basename(ctx.path)}", _Tables())
    res.summary = f"추정식 {len(m._eq_names)} · 항등식 {len(m._identities)}"
    res.changed = True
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
                            Opt("alias", help="결과 시리즈 꼬리(기본 _1·_2 …)", metavar="_a"),
                            Opt("clear", "bool", False, help="이 시나리오를 비우고 다시")],
                   help="시나리오를 만들거나 고친다 — 충격·고정", example='equion toy.equion scenario m high_g --shock G=+10%@2015Q1:2019Q4'))
def _scenario(wf, ctx, model, name, shock=(), exclude=(), alias=None, clear=False):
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
    res = _show_model(wf, m, f"{m.name} · 시나리오 {sc.name} — {os.path.basename(ctx.path)}", _Tables())
    c = sc._sc
    res.summary = f"{m.name}·{sc.name}({sc.alias}) — 충격 {len(c.shocks)} · 고정 {len(c.excludes)}"
    res.data.update({"scenario": sc.name, "alias": sc.alias})
    res.changed = True
    return res


def _solve_md(wf, m, r, fname: str, kind: str) -> Result:
    T = _Tables()
    c = r.counts()
    vals = r.values
    alias = r.alias
    endo = [v for v in vals.columns]
    last = vals.tail(4)
    df = pd.DataFrame({"기간": [wf._label(t) for t in last.index], **{f"{v}{alias}": last[v].to_numpy() for v in endo[:8]}})
    lead = (f"{m.name} · 시나리오 {r.scenario}({alias}) · {r.start}~{r.end}: 정상 {c['ok']} · 일부 식 제외 {c['partial']} · "
            f"실패 대체 {c['fallback']} · 실패 {c['failed']}. 결과는 시리즈 {', '.join(v + alias for v in endo[:6])}"
            + (" …" if len(endo) > 6 else "") + "에 있습니다.")
    secs = [("끝 4기", T.table(f"풀이 결과(끝 4기{', 앞 8개 변수' if len(endo) > 8 else ''})", df))]
    ids = [s.split("=", 1)[0].strip() for s in m._identities]
    main = next((v for v in ids if v in endo), endo[0] if endo else None)
    if main is not None and wf._col(main) is not None:
        frame = pd.DataFrame({main: wf.data[wf._col(main)].reindex(vals.index), f"{main}{alias}": vals[main]})
        secs.append(("흐름", T.chart(f"{main} 실측과 {kind}", _line_spec(frame, wf))))
    data = {"model": m.name, "scenario": r.scenario, "alias": alias, "start": r.start, "end": r.end, "counts": c,
            "series": [v + alias for v in endo]}
    return Result(kind, _doc(f"{m.name} {kind} — {fname}", lead, secs), data=data,
                  summary=f"{r.scenario}({alias}) {r.start}~{r.end}: 정상 {c['ok']}"
                          + (f" · 실패 {c['failed']}" if c["failed"] else "") + (f" · 대체 {c['fallback']}" if c["fallback"] else ""),
                  changed=True)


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
        raise ActionError(f"'{name}'은(는) {_KIND_KO.get(o.kind, o.kind)} 객체입니다")
    body = text.replace("\\n", "\n")
    if append and o is not None and o.md:
        body = o.md.rstrip() + "\n\n" + body
    t = wf.text(name, body)
    first = next((ln.strip().lstrip("# ") for ln in t.md.splitlines() if ln.strip()), "")
    res = _show_object(wf, t, os.path.basename(ctx.path))
    res.summary, res.changed = f"메모 {name}: {first[:40]}", True
    return res


@action(FileAction("graph", "그래프", "메모", True,
                   args=[Arg("name", "그래프 이름", kind="object", metavar="이름"), Arg("series", "시리즈(여럿)", nargs="+", kind="series", metavar="시리즈")],
                   options=[Opt("title", help="제목", metavar="글"), Opt("start", help="처음 기간", metavar="기간"), Opt("end", help="끝 기간", metavar="기간")],
                   help="그래프 객체(선) — show로 본다", example="equion toy.equion graph g_y Y Y_0 --title 국민소득"))
def _graph(wf, ctx, name, series, title=None, start=None, end=None):
    _need_series(wf, [s for s in series if "*" not in s and "?" not in s])
    try:
        g = wf.graph(name, list(series), title=title, start=start, end=end)
    except KeyError as e:
        raise ActionError(e.args[0] if e.args else str(e)) from None
    except ValueError as e:
        raise ActionError(str(e)) from None
    res = _show_object(wf, g, os.path.basename(ctx.path))
    res.summary = f"그래프 {name}: {' '.join(series)}"
    res.changed = True
    return res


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
        return f"그림 {T.g}. {title} — 차트는 Lectern의 Equion 탭에서 보입니다(명령줄은 --charts)."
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
                            Opt("keep", help="결과를 이 이름의 메모로 이 파일에 남긴다", metavar="메모"),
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
    tgt = " ".join(str(t) for t in target)
    p = _FileProject(wf, ctx.path)
    old = wf._smpl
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
    finally:
        wf._smpl = old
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
    res = Result(a.label, body, data=data, summary="")
    if keep:
        from .objects import TextObject
        o = wf._objects.get(keep.lower())
        if o is not None and not isinstance(o, TextObject):
            raise ActionError(f"'{keep}'은(는) {_KIND_KO.get(o.kind, o.kind)} 객체입니다 — 메모 이름을 다르게")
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
