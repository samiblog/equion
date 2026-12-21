#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""작업 프로세스 — `equion serve --stdio [폴더]` (D70, 규약 판 1·2). Lectern의 Equion 탭이 띄워 두고 표준 입출력으로 JSON 한 줄씩 주고받는다.

Lectern은 equion을 불러오지 않는다 — 등록된 equion 실행 파일을 전체 경로로 띄우고, 돌려받은 글(Lectern 문서 md와 화면 자료 JSON)만 그린다.
규약의 정의는 docs/reference/protocol.md.

- 뜨면 한 줄: `{"ready": true, "protocol": 2, "equion": 판, "root": 폴더, "pid": …, "seconds": …}` (폴더가 없으면 `ready: false`와 끝, 종료 코드 3)
- 판 1(Lectern 0.131~0.133): 요청 아홉 가지(hello · list · outline · catalog · view · run · new · check · docs).
- 판 2(D74 — Lectern 0.134~): 화면은 hello 에 아는 화면 낱말(`ui`)을 알리고, 시작 화면(screen)·폼(form)을 화면 자료로 받는다. run 은 폼의 값
  그대로(values) — 칸·처음 값·이름 후보·요청 글을 모두 equion 이 정하므로 기능·흐름이 늘어도 화면은 그대로다(낱말은 cli/ui.py).
- 요청 `{"id": …, "op": 이름, "args": {…}}` → 응답 `{"id": …, "ok": true, "result": …, "seconds": …, "said": …}`
  또는 `{"id": …, "ok": false, "error": 글, "kind": input·denied·busy·conflict·internal, "seconds": …, "said": …}`
- 한 번에 하나씩 한다. 표준 입력이 닫히거나 `bye`면 끝난다(종료 코드 0). 취소는 프로세스를 끝내는 것 — 파일은 임시 파일에 쓴 뒤
  바꿔 끼우므로 반쯤 쓴 채 남지 않는다.
- 경로는 모두 그 폴더 안의 상대 경로만(밖·숨김·`\\\\서버` 경로는 denied). 동작은 등록(`equion.workfile.actions`)에 있는 것만.
  Python 단계는 돌리지 않는다(EQUION_NO_PYTHON).
"""

import contextlib
import inspect
import io
import json
import math
import os
import re
import sys
import time
import traceback
from typing import Any, Dict, List, Optional

PROTOCOL = 2
SUPPORTED = (1, 2)
EXTENSION = ".equion"
SKIP_DIRS = {"node_modules", "__pycache__", "venv", "env", "site-packages", "work", "out", "WT", "HS", "dist", "build"}
MAX_LIST = 2000


class Denied(Exception):
    """받지 않는 요청 — 폴더 밖·숨김 경로, 모르는 요청·동작."""


# ---------------------------------------------------------------------------
# 경로
# ---------------------------------------------------------------------------
def inside(root: str, rel: str, must_exist: bool = True, suffix: Optional[str] = EXTENSION) -> str:
    """폴더 안의 상대 경로 → 절대 경로. 밖·숨김·링크·네트워크 경로는 Denied. 글자만으로 먼저 보고(네트워크 경로를 열어 보지 않게)
    그다음 실제 경로로 다시 본다. suffix: 받을 확장자(None이면 아무 파일, "/"면 폴더)."""
    if not isinstance(rel, str) or not rel.strip():
        raise Denied("경로가 비었습니다")
    raw = rel.strip().replace("\\", "/")
    if raw.startswith("//") or re.match(r"^[A-Za-z]:", raw) or raw.startswith("/"):
        raise Denied(f"폴더 안의 상대 경로만 받습니다: {rel}")
    parts = [p for p in raw.split("/") if p not in ("", ".")]
    if not parts or any(p == ".." for p in parts):
        raise Denied(f"폴더 밖을 가리키는 경로입니다: {rel}")
    if any(p.startswith(".") for p in parts):
        raise Denied(f"숨김 경로는 받지 않습니다: {rel}")
    if suffix and suffix != "/" and not parts[-1].lower().endswith(suffix):
        raise Denied(f"{suffix} 파일만 받습니다: {rel}")
    path = os.path.join(root, *parts)
    real_root = os.path.realpath(root)
    real = os.path.realpath(path)
    try:
        same = os.path.normcase(os.path.commonpath([real_root, real])) == os.path.normcase(real_root)
    except ValueError:                                     # 다른 드라이브
        same = False
    if not same:
        raise Denied(f"폴더 밖을 가리키는 경로입니다(링크): {rel}")
    walk = root
    for p in parts:                                        # Windows 숨김·시스템 속성(점으로 시작하지 않아도)
        walk = os.path.join(walk, p)
        try:
            if getattr(os.stat(walk, follow_symlinks=False), "st_file_attributes", 0) & 0x6:
                raise Denied(f"숨김 경로는 받지 않습니다: {rel}")
        except FileNotFoundError:
            break
    if suffix == "/":
        if not os.path.isdir(path):
            raise FileNotFoundError(f"폴더가 없습니다: {'/'.join(parts)}")
    elif must_exist and not os.path.isfile(path):
        raise FileNotFoundError(f"파일이 없습니다: {'/'.join(parts)}")
    return path


def _rel(root: str, path: str) -> str:
    return os.path.relpath(path, root).replace(os.sep, "/")


def _is_link(entry: os.DirEntry) -> bool:
    try:
        if entry.is_symlink():
            return True
        st = entry.stat(follow_symlinks=False)
        return bool(getattr(st, "st_reparse_tag", 0))          # 정션(Windows)
    except OSError:
        return True


def _hidden(entry: os.DirEntry) -> bool:
    if entry.name.startswith("."):
        return True
    try:
        attrs = getattr(entry.stat(follow_symlinks=False), "st_file_attributes", 0)
        return bool(attrs & 0x6)                                # 숨김·시스템(Windows)
    except OSError:
        return True


def _head(path: str) -> dict:
    """파일 머리만 읽어 고친 차례·제목 — 목록을 빨리 그리려고(파일 전체를 읽지 않는다)."""
    out = {"revision": None, "title": None}
    try:
        with open(path, "rb") as f:
            head = f.read(8192).decode("utf-8", errors="replace")
    except OSError:
        return out
    m = re.search(r'"revision"\s*:\s*(\d+)', head)
    if m:
        out["revision"] = int(m.group(1))
    m = re.search(r'"title"\s*:\s*("(?:[^"\\]|\\.)*")', head)
    if m:
        try:
            out["title"] = json.loads(m.group(1))
        except ValueError:
            pass
    return out


# ---------------------------------------------------------------------------
# 값 → JSON
# ---------------------------------------------------------------------------
def plain(value: Any) -> Any:
    """JSON으로 쓸 수 있는 값 — numpy 값·NaN(→ null)·튜플·그 밖의 것(글)."""
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [plain(v) for v in value]
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if hasattr(value, "item"):
        try:
            return plain(value.item())
        except (ValueError, TypeError):
            pass
    if hasattr(value, "to_dict"):
        try:
            return plain(value.to_dict())
        except (TypeError, ValueError):
            pass
    return str(value)


# ---------------------------------------------------------------------------
# 요청
# ---------------------------------------------------------------------------
class Server:
    """폴더 하나의 작업 프로세스. `handle(요청 dict) → 응답 dict` — 표준 입출력 없이도 시험할 수 있다."""

    def __init__(self, root: str, who: str = "lectern"):
        from . import ui
        self.root = os.path.abspath(root)
        self.who = who
        self.protocol = 1                                  # hello 로 정한 판 (그 전에는 판 1)
        self.ui = ui.UI()                                  # 화면이 아는 낱말 (판 2 의 hello 로)
        self._cache: dict = {}                             # 예제 자료·읽어 본 자료 파일 (폼을 다시 부를 때 빠르게)
        self.ops = {"hello": self.hello, "list": self.list, "outline": self.outline, "catalog": self.catalog,
                    "view": self.view, "run": self.run, "new": self.new, "check": self.check, "docs": self.docs,
                    "screen": self.screen, "form": self.form}

    # -- 요청마다 ------------------------------------------------------------
    def hello(self, protocol: int = PROTOCOL, client: str = "lectern", client_version: str = None, ui: dict = None) -> dict:
        import equion
        from . import ui as U
        try:
            want = int(protocol)
        except (TypeError, ValueError):
            want = -1
        ok = want in SUPPORTED
        if ok:
            self.protocol = want
            self.ui = U.UI(ui) if want >= 2 else U.UI()
        msg = None
        if not ok:
            newer = want > max(SUPPORTED)
            msg = (f"{client}의 규약 판 {protocol}을(를) 이 equion({equion.__version__} — 규약 판 {', '.join(map(str, SUPPORTED))})은 모릅니다 — "
                   + ("equion을 새 판으로 올리세요(uv tool upgrade equion 또는 Equion 설치 파일)" if newer else f"{client}을(를) 새 판으로 올리세요"))
        out = {"equion": equion.__version__, "protocol": want if ok else PROTOCOL, "supported": list(SUPPORTED), "compatible": ok,
               "message": msg, "python": sys.version.split()[0], "root": self.root, "extension": EXTENSION, "who": self.who,
               "ops": list(self.ops)}   # 0.10.1 — 화면이 쓸 수 있는 요청 (docs 처럼 늘어난 것이 있는지 본다)
        if ok and want >= 2:                               # 판 2 — 쓸 낱말(화면이 아는 것 안에서)과 Claude 에게 줄 요청 글
            out.update({"ui": self.ui.used(), "prompts": dict(U.PROMPTS)})
        return out

    def list(self, folder: str = None) -> dict:
        base = self.root if not folder or folder.strip() in (".", "./") else inside(self.root, folder, suffix="/")
        files: List[dict] = []
        more = False
        stack = [base]
        while stack:
            d = stack.pop()
            try:
                entries = sorted(os.scandir(d), key=lambda e: e.name.lower())
            except OSError:
                continue
            subs = []
            for e in entries:
                if _hidden(e) or _is_link(e):
                    continue
                if e.is_dir(follow_symlinks=False):
                    if e.name not in SKIP_DIRS and not e.name.endswith(".eqw"):
                        subs.append(e.path)
                elif e.name.lower().endswith(EXTENSION):
                    if len(files) >= MAX_LIST:
                        more = True
                        break
                    st = e.stat()
                    files.append({"path": _rel(self.root, e.path), "name": e.name, "size": st.st_size,
                                  "modified": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(st.st_mtime)), **_head(e.path)})
            stack.extend(reversed(subs))
        files.sort(key=lambda f: f["path"].lower())
        return {"files": files, "more": more}

    def outline(self, path: str) -> dict:
        from ..workfile import actions as A
        from ..workfile import eqfile
        full = inside(self.root, path)
        wf = eqfile.read(full)
        data = A._overview_data(wf, full)
        stale = data["stale"]
        stale_objects = {x["object"] for x in stale}
        objs = []
        for o, row in zip(wf._objects.values(), data["objects"]):
            row = {**row, "label": A._KIND_KO.get(o.kind, o.kind), "stale": o.name in stale_objects}
            if o.kind == "model":
                bad = {str(x.get("scenario") or "").lower() for x in stale if x["object"] == o.name}
                row["scenarios"] = [{"name": s.name, "alias": s.alias, "solved": k in o._solved, "stale": k in bad}
                                    for k, s in o._scenarios.items()]
            objs.append(row)
        data["objects"] = objs
        data["path"] = _rel(self.root, full)
        if self.protocol >= 2:                             # 판 2 — 아이콘(낱말)과 머리 한 줄도 equion 이
            from . import ui as U
            for row in objs:
                row["icon"] = U.icon(row.get("kind", ""), self.ui)
            data["head"] = U.head_text(data)
        return data

    def catalog(self) -> dict:
        from .. import registry as reg
        from ..workfile import actions as A
        acts = A.catalog()
        names = A.file_analyses()
        ans = []
        for n in names:
            a = reg.get(n)
            ans.append({"name": a.name, "label": a.label, "group": a.group, "targets": list(a.targets), "count": a.count,
                        "smpl": a.smpl, "help": a.help, "example": a.example,
                        "options": [{"name": o.name, "type": o.type, "default": o.default, "choices": list(o.choices), "help": o.help,
                                     "min": o.min, "max": o.max} for o in a.options]})
        for a in acts:
            if a["name"] == "an":
                a["analyses"] = ans
        groups = list(dict.fromkeys(a["group"] for a in acts))
        from .. import datasets
        examples = [{"name": n, "desc": datasets.describe(n).splitlines()[0].split(". ")[0]} for n in datasets.names()]   # 새 파일 폼의 예제 자료
        return {"actions": acts, "groups": groups, "examples": examples, "protocol": self.protocol}

    def view(self, path: str, name: str = None, charts: bool = True) -> dict:
        from ..workfile import actions as A
        full = inside(self.root, path)
        res = A.run_action(full, "show", {"target": name} if name else {}, who=self.who, charts=bool(charts))
        return {"title": res.title, "md": res.md, "data": res.data}

    def run(self, action: str, path: str = None, args: dict = None, opts: dict = None, charts: bool = True,
            revision: int = None, values: dict = None, context: dict = None) -> dict:
        from ..workfile import actions as A
        from ..workfile import eqfile
        from . import ui as U
        if not path:                                       # 판 2 — 프로젝트 동작(새 파일): 폼의 값 그대로
            if action not in U.PROJECT_FORMS:
                raise Denied(f"파일 없이 하는 동작이 아닙니다: {action} — 할 수 있는 것: {', '.join(U.PROJECT_FORMS)}")
            if args or opts:
                raise ValueError(f"{action}: 파일 없이 하는 동작은 values 로 줍니다")
            res = U.run_new(self.root, values, context, who=self.who, ui=self.ui, cache=self._cache)
            res["outline"] = self.outline(res["path"])
            return res
        if values is not None:                             # 판 2 — 폼의 값 → 인자 (칸을 정한 쪽이 바꾼다)
            if args or opts:
                raise ValueError(f"{action}: values 와 args·opts 는 함께 주지 않습니다")
            if action not in A.ACTIONS:
                raise Denied(f"모르는 동작입니다: {action} — 할 수 있는 것: {', '.join(A.ACTIONS)}")
            args, opts = U.request(action, values)
        full = inside(self.root, path)
        if revision is not None:                           # 폼을 채운 때 본 판 — 그사이 터미널(Claude)이 고쳤으면 알린다
            now = _head(full)["revision"]
            if now is not None and int(revision) != now:
                raise eqfile.ConflictError(f"{_rel(self.root, full)}이(가) 그사이 바뀌었습니다(본 판 {revision} → 지금 {now}) — "
                                           "다시 읽은 뒤 고르세요. 아무것도 바꾸지 않았습니다")
        if action not in A.ACTIONS:
            raise Denied(f"모르는 동작입니다: {action} — 할 수 있는 것: {', '.join(A.ACTIONS)}")
        a = A.get(action)
        args = dict(args or {})
        opts = dict(opts or {})
        known = {g.name for g in a.args}
        extra = set(args) - known
        if extra:
            raise ValueError(f"{action}: 모르는 인자 {', '.join(sorted(extra))} (인자: {', '.join(g.name for g in a.args) or '없음'})")
        kopts = {o.name for o in a.options}
        extra = set(opts) - kopts
        if extra:
            raise ValueError(f"{action}: 모르는 선택지 {', '.join(sorted(extra))} (선택지: {', '.join(sorted(kopts)) or '없음'})")
        for g in a.args:                                   # 자료 파일 같은 경로 인자도 폴더 안만 — 한 일 기록에는 폴더 안 상대 경로로
            if g.kind == "path" and args.get(g.name):
                args[g.name] = _rel(self.root, inside(self.root, args[g.name], suffix=None))
        with contextlib.chdir(self.root):                  # 상대 경로는 폴더에서
            res = A.run_action(full, action, args, opts, who=self.who, charts=bool(charts))
        out = {"title": res.title, "md": res.md, "data": res.data, "changed": bool(res.changed), "summary": res.summary,
               "revision": res.data.get("revision") if isinstance(res.data, dict) else None,
               "command": A.command_text(action, args, {**a.defaults(), **opts})}
        if res.changed:
            out["outline"] = self.outline(path)
        return out

    def new(self, path: str, data: str = None, example: str = None, freq: str = None, start: str = None, end: str = None,
            title: str = None) -> dict:
        from ..workfile import actions as A
        full = inside(self.root, path, must_exist=False)
        if os.path.exists(full):
            raise ValueError(f"이미 있는 파일입니다: {_rel(self.root, full)} — 다른 이름을 고르세요(덮어쓰지 않습니다)")
        if not os.path.isdir(os.path.dirname(full)):
            raise ValueError(f"폴더가 없습니다: {_rel(self.root, os.path.dirname(full)) or '.'}")
        src = _rel(self.root, inside(self.root, data, suffix=None)) if data else None
        with contextlib.chdir(self.root):
            res = A.new_file(full, data=src, example=example, freq=freq, start=start, end=end, title=title, force=False, who=self.who)
        return {"title": res.title, "md": res.md, "data": res.data, "path": _rel(self.root, full), "outline": self.outline(path)}

    def screen(self, name: str = "start", context: dict = None) -> dict:
        """판 2 — 화면 하나의 자료. 지금은 시작 화면(start)뿐: 파일이 없으면 '예제로 바로 시작', 새 파일 폼, 이 프로젝트의 Equion 파일."""
        import equion
        from . import ui as U
        if name != "start":
            raise ValueError(f"모르는 화면입니다: {name} — 있는 것: start")
        return U.start_screen(self.list()["files"], equion.__version__, self.ui)

    def form(self, action: str, path: str = None, values: dict = None, changed: str = None, context: dict = None) -> dict:
        """판 2 — 폼 하나(칸 · 처음 값 · 이름 후보 · 오류 · 미리보기 · 단추의 글). 값이 바뀔 때 다시 부르면 그 값에 맞게 고쳐 준다.
        path 가 있으면 그 파일의 동작, 없으면 프로젝트 동작(new). 파일을 바꾸지 않는다."""
        from ..workfile import actions as A
        from ..workfile import eqfile
        from . import ui as U
        if values is not None and not isinstance(values, dict):
            raise ValueError("values 는 JSON 객체여야 합니다")
        if context is not None and not isinstance(context, dict):
            raise ValueError("context 는 JSON 객체여야 합니다")
        if not path:
            if action not in U.PROJECT_FORMS:
                raise Denied(f"파일 없이 하는 동작이 아닙니다: {action} — 할 수 있는 것: {', '.join(U.PROJECT_FORMS)}")
            ctx = dict(context or {})
            if ctx.get("folder"):                          # 지금 보던 폴더 — 폴더 안이고 있을 때만 처음 값으로
                try:
                    inside(self.root, U.clean_folder(ctx["folder"]), suffix="/")
                except (Denied, FileNotFoundError):
                    ctx.pop("folder")
            return U.PROJECT_FORMS[action](self.root, values, changed, ctx, self.ui, self._cache)
        if action not in A.ACTIONS:
            raise Denied(f"모르는 동작입니다: {action} — 할 수 있는 것: {', '.join(A.ACTIONS)}")
        full = inside(self.root, path)
        wf = eqfile.read(full)
        out = U.file_form(wf, action, values, changed, context, self.ui)
        out["revision"] = (wf._source or {}).get("revision")
        return out

    def docs(self) -> dict:
        """함께 설치된 사람용 문서(사용설명서·따라하기) — Equion 탭의 '설명서' 창 (0.10.1, D73)"""
        from .. import help as guide
        import equion
        return {"docs": guide.docs(), "equion": equion.__version__}

    def check(self, path: str) -> dict:
        from ..workfile import eqfile
        full = inside(self.root, path)
        return eqfile.check_file(full)

    # -- 한 요청 --------------------------------------------------------------
    def handle(self, req: Any) -> dict:
        began = time.perf_counter()
        said = io.StringIO()
        rid = req.get("id") if isinstance(req, dict) else None

        def fail(text: str, kind: str, **more) -> dict:
            return {"id": rid, "ok": False, "error": text, "kind": kind, "seconds": time.perf_counter() - began,
                    "said": said.getvalue(), **more}

        if not isinstance(req, dict):
            return fail("요청은 JSON 객체여야 합니다 — {\"id\": 1, \"op\": \"hello\", \"args\": {}}", "input")
        op, args = req.get("op"), req.get("args") or {}
        if op not in self.ops:
            return fail(f"모르는 요청입니다: {op!r} — 할 수 있는 것: {', '.join(self.ops)}", "denied")
        if not isinstance(args, dict):
            return fail("args는 JSON 객체여야 합니다", "input")
        fn = self.ops[op]
        params = inspect.signature(fn).parameters
        extra = sorted(set(args) - set(params))
        if extra:
            return fail(f"{op}: 모르는 args {', '.join(extra)} (받는 것: {', '.join(params) or '없음'})", "input")
        missing = [n for n, p in params.items() if p.default is inspect.Parameter.empty and n not in args]
        if missing:
            return fail(f"{op}: 빠진 args {', '.join(missing)}", "input")
        from ..workfile import eqfile
        from ..work.lock import FileBusy, ProjectBusy
        from ..workfile.actions import ActionError
        try:
            with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
                result = fn(**args)
            return {"id": rid, "ok": True, "result": plain(result), "seconds": time.perf_counter() - began, "said": said.getvalue()}
        except Denied as e:
            return fail(str(e), "denied")
        except eqfile.ConflictError as e:
            return fail(str(e), "conflict")
        except (ProjectBusy, FileBusy) as e:
            return fail(str(e), "busy")
        except (ActionError, eqfile.EquionFileError, FileNotFoundError, ValueError) as e:
            return fail(str(e.args[0]) if isinstance(e, KeyError) and e.args else str(e), "input")
        except KeyError as e:
            return fail(str(e.args[0]) if e.args else str(e), "input")
        except Exception as e:  # noqa: BLE001 — 프로세스는 살려 두고 무슨 일인지 알린다
            return fail(f"{type(e).__name__}: {e}", "internal", detail=traceback.format_exc())


def serve_stdio(root: str, inp=None, out=None, who: str = "lectern") -> int:
    """표준 입출력의 요청을 차례로. 입력이 닫히거나 `bye`면 0. 폴더가 없으면 ready: false와 3."""
    os.environ["EQUION_NO_PYTHON"] = "1"
    began = time.perf_counter()
    if out is None:
        out = os.fdopen(os.dup(sys.stdout.fileno()), "w", encoding="utf-8", newline="\n")
        sys.stdout = io.StringIO()                         # 엔진이 쓰는 글이 응답 줄에 섞이지 않게
    if inp is None:
        inp = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8", errors="replace")

    def send(obj: dict) -> None:
        out.write(json.dumps(plain(obj), ensure_ascii=False, allow_nan=False) + "\n")
        out.flush()

    root = os.path.abspath(root)
    if not os.path.isdir(root):
        send({"ready": False, "error": f"폴더가 없습니다: {root}", "kind": "input"})
        return 3
    try:
        import equion
        from ..workfile import actions  # noqa: F401 — 무거운 것을 여기서 한 번(첫 요청이 빠르게)
        from ..projects import analyses  # noqa: F401
        equion.verbose(0)
    except Exception as e:  # noqa: BLE001
        send({"ready": False, "error": f"equion을 불러오지 못했습니다: {e}", "kind": "internal"})
        return 1
    server = Server(root, who=who)
    send({"ready": True, "protocol": PROTOCOL, "equion": equion.__version__, "root": root, "pid": os.getpid(),
          "seconds": time.perf_counter() - began})
    for line in inp:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except ValueError:
            send({"id": None, "ok": False, "error": "요청이 JSON 한 줄이 아닙니다", "kind": "input", "seconds": 0.0, "said": ""})
            continue
        if isinstance(req, dict) and req.get("op") == "bye":
            send({"id": req.get("id"), "ok": True, "result": {"bye": True}, "seconds": 0.0, "said": ""})
            break
        send(server.handle(req))
    return 0
