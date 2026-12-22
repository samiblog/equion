#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""되돌리기 — 파일 동작이 `.equion` 파일을 고치기 앞의 내용을 이 PC의 사용자 폴더에 두었다가 되돌린다(0.13.0, D77 d).

두는 곳은 `folder()` — Windows `%LOCALAPPDATA%\\equion\\undo`, macOS `~/Library/Application Support/equion/undo`, 그 밖 `~/.local/state/equion/undo`.
파일마다 폴더 하나(파일의 전체 경로로 정한다)에 `index.json` 과 그때그때의 내용(`<차례>.gz` — 파일 글 그대로)이 든다.

상태 s0 → s1 → … → sn 이 있고 `at` 이 지금 상태다. steps[i] 는 s(i) 를 s(i+1) 로 만든 명령이다. 되돌리기는 `at` 을 하나 앞으로, 다시 하기는 하나
뒤로 옮기고 그 상태의 내용을 파일에 쓴다. 고친 차례(revision)는 뒤로 가지 않고 언제나 하나 올라간다 — 그 파일을 보고 있는 다른 쪽이 바뀐 것을 안다.

지키는 것
- 파일이 우리가 마지막으로 쓴 그대로일 때만(`tip` — 파일 글의 sha256) 되돌린다. 손 · git · 다른 프로그램이 고쳤으면 하지 않고 까닭을 알린다.
- 여기서 난 문제(디스크가 찼다, 권한이 없다)는 하던 일을 막지 않는다 — 그 일은 끝나고 되돌리기만 없다.
- 부르는 쪽이 그 파일의 자물쇠(eqfile.locked)를 쥐고 부른다. `state` 는 읽기만 하므로 자물쇠 없이 부른다.
"""

import gzip
import hashlib
import json
import os
import shutil
import sys
import time
from datetime import datetime, timezone
from typing import List, Optional

KEEP = 50                                                  # 파일마다 이만큼
DAYS = 30
SIZE = 200 * 1024 * 1024                                   # 파일마다(압축한 크기) — 큰 파일을 여러 번 고칠 때
FORMAT = "equion-undo"
OUTSIDE = "이 파일이 equion 의 명령 밖에서 바뀌었습니다(손으로 고침 · git · 다른 파일로 덮음) — 그 고친 것을 지우지 않도록 되돌리지 않습니다"


class NothingToUndo(ValueError):
    """되돌릴 것(다시 할 것)이 없다."""


def folder() -> str:
    """앞 내용을 두는 폴더. EQUION_UNDO_DIR 로 바꾼다. `EQUION_UNDO=0` 이면 두지 않는다."""
    explicit = os.environ.get("EQUION_UNDO_DIR")
    if explicit:
        return os.path.abspath(os.path.expanduser(explicit))
    home = os.path.expanduser("~")
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.path.join(home, "AppData", "Local")
    elif sys.platform == "darwin":
        base = os.path.join(home, "Library", "Application Support")
    else:
        base = os.environ.get("XDG_STATE_HOME") or os.path.join(home, ".local", "state")
    return os.path.join(base, "equion", "undo")


def _on() -> bool:
    return os.environ.get("EQUION_UNDO", "1").strip().lower() not in ("0", "off", "no", "false")


def _home(path: str) -> str:
    real = os.path.normcase(os.path.realpath(path))
    return os.path.join(folder(), hashlib.sha256(real.encode("utf-8", "surrogatepass")).hexdigest()[:24])


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _index(home: str) -> Optional[dict]:
    """그 파일의 목록 — 없거나 깨졌으면 None(되돌리기만 없다)."""
    try:
        with open(os.path.join(home, "index.json"), encoding="utf-8") as f:
            d = json.load(f)
        steps, at, first = d["steps"], d["at"], d["first"]
        if d["format"] == FORMAT and d["version"] == 1 and isinstance(steps, list) and 0 <= at <= len(steps) and isinstance(first, int) \
                and isinstance(d["tip"], str) and all(isinstance(s, dict) and isinstance(s.get("cmd"), str) for s in steps):
            return d
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def _snap(home: str, n: int) -> str:
    return os.path.join(home, f"{n:06d}.gz")


def _put(home: str, n: int, raw: bytes) -> None:
    from ..work.lock import write_bytes
    write_bytes(_snap(home, n), gzip.compress(raw, 1, mtime=0))


def _save(home: str, d: dict) -> None:
    from ..work.lock import write_bytes
    write_bytes(os.path.join(home, "index.json"), json.dumps(d, ensure_ascii=False, indent=1).encode("utf-8"))


def _public(step: dict) -> dict:
    return {k: step.get(k) for k in ("cmd", "who", "at", "summary")}


def _pairs(step: dict) -> list:
    """이름을 바꾼 일이면 [[옛 이름, 새 이름], …] — 되돌릴 때 화면이 열어 둔 창을 옮긴다(D79)."""
    xs = step.get("renamed")
    ok = isinstance(xs, list) and all(isinstance(x, (list, tuple)) and len(x) == 2 and all(isinstance(n, str) for n in x) for x in xs)
    return [list(x) for x in xs] if ok else []


def _age(step: dict) -> float:
    try:
        return (datetime.now(timezone.utc) - datetime.fromisoformat(step["at"])).total_seconds() / 86400
    except (KeyError, TypeError, ValueError):
        return 0.0


# ---------------------------------------------------------------------------
# 쓰기 — 파일 동작이 부른다
# ---------------------------------------------------------------------------
def record(path: str, before: bytes, step: dict) -> None:
    """동작 하나가 파일을 고친 뒤 — 앞의 글(before)과 그 동작(cmd · who · at · summary, 이름을 바꿨으면 renamed)을 남긴다. 되돌려 두었던 것들은 이제 다시 할 수 없으니 지운다.
    실패해도 오류를 내지 않는다."""
    if not _on():
        return
    try:
        home = _home(path)
        with open(path, "rb") as f:
            tip = _sha(f.read())
        d = _index(home)
        if d is None or d["tip"] != _sha(before):          # 처음이거나 밖에서 바뀌었다 — 앞의 것으로는 이어지지 않는다
            _drop(home)
            d = {"format": FORMAT, "version": 1, "path": os.path.realpath(path), "first": 0, "at": 0, "tip": "", "steps": []}
        os.makedirs(home, exist_ok=True)
        for n in range(d["at"] + 1, len(d["steps"]) + 1):
            _remove(_snap(home, d["first"] + n))
        _put(home, d["first"] + d["at"], before)
        d["steps"] = d["steps"][:d["at"]] + [{**_public(step), **({"renamed": _pairs(step)} if _pairs(step) else {})}]
        d["at"] += 1
        d["tip"] = tip
        _trim(home, d)
        _save(home, d)
        _sweep()
    except (OSError, ValueError) as e:                     # FileBusy 도 여기 — 다른 프로그램이 쥐고 있다
        from ..log import engine as log
        log.warning(f"[WARN] 되돌리기용 앞 내용을 쓰지 못했습니다({e}) — 파일은 고쳤고, 이 일은 되돌릴 수 없습니다")


def move(path: str, back: bool) -> dict:
    """되돌리기(back) · 다시 하기 — 파일을 앞(뒤) 상태의 내용으로 바꿔 쓴다. 돌려주는 것: 그 명령(cmd · who · at · summary)과
    이 일로 바뀐 이름 renamed([[방금까지의 이름, 지금 이름], …] — 이름을 바꾼 일이 아니면 빈 목록).

    오류
        ConflictError: 파일이 equion 밖에서 바뀌었다 · NothingToUndo: 되돌릴(다시 할) 것이 없다 — 어느 쪽도 파일을 건드리지 않는다."""
    from . import eqfile
    from ..work.lock import write_bytes
    name = os.path.basename(path)
    home = _home(path)
    d = _index(home) if _on() else None
    with open(path, "rb") as f:
        raw = f.read()
    to = (d["at"] - 1 if back else d["at"] + 1) if d else -1
    if d is None or not 0 <= to <= len(d["steps"]) or (back and _age(d["steps"][to]) > DAYS):
        raise NothingToUndo(f"{name}: {'되돌릴' if back else '다시 할'} 것이 없습니다"
                            + ("" if _on() else " — 환경 변수 EQUION_UNDO 로 꺼 두었습니다"))
    if d["tip"] != _sha(raw):
        raise eqfile.ConflictError(f"{name}: {OUTSIDE}")
    try:
        with gzip.open(_snap(home, d["first"] + to), "rb") as f:
            text = f.read().decode("utf-8")
    except (OSError, EOFError, ValueError) as e:
        raise NothingToUndo(f"{name}: 앞 내용을 읽지 못했습니다({e}) — 파일은 그대로입니다") from None
    doc = eqfile.loads(text, name)
    doc["revision"] = (eqfile.current_revision(path) or 0) + 1
    doc["modified"] = eqfile.now_iso()
    new = eqfile.dumps(doc).encode("utf-8")
    here = _snap(home, d["first"] + d["at"])
    if not os.path.exists(here):                           # 지금 내용 — 반대쪽으로 돌아올 때 쓴다. 두지 못하면 옮기지도 않는다
        _put(home, d["first"] + d["at"], raw)
    step = d["steps"][to if back else d["at"]]
    write_bytes(path, new)
    d["at"], d["tip"] = to, _sha(new)
    _save(home, d)
    return {**_public(step), "renamed": [x[::-1] if back else x for x in _pairs(step)]}


def forget(path: str) -> None:
    """그 파일의 앞 내용을 모두 지운다."""
    _drop(_home(path))


# ---------------------------------------------------------------------------
# 읽기 — 화면이 부른다
# ---------------------------------------------------------------------------
def state(path: str, raw: bytes = None) -> dict:
    """{"undo", "redo", "why", "undone"} — 되돌릴 일과 다시 할 일(cmd · who · at · summary, 없으면 None), 못 하는 까닭, 되돌려 둔 일들(새것 먼저)."""
    out = {"undo": None, "redo": None, "why": None, "undone": []}
    d = _index(_home(path)) if _on() else None
    if d is None or not d["steps"]:
        return out
    if raw is None:
        with open(path, "rb") as f:
            raw = f.read()
    if d["tip"] != _sha(raw):
        return {**out, "why": OUTSIDE}
    back, ahead = d["steps"][:d["at"]], d["steps"][d["at"]:]
    if back and _age(back[-1]) <= DAYS:
        out["undo"] = _public(back[-1])
    if ahead:
        out["redo"] = _public(ahead[0])
        out["undone"] = [_public(s) for s in reversed(ahead)]
    return out


# ---------------------------------------------------------------------------
# 한도
# ---------------------------------------------------------------------------
def _trim(home: str, d: dict) -> None:
    """오래된 것부터 — 개수 · 나이 · 크기. 지금 바로 앞의 것 하나는 크기와 상관없이 둔다."""
    def size(n):
        try:
            return os.path.getsize(_snap(home, d["first"] + n))
        except OSError:
            return 0
    sizes = [size(i) for i in range(len(d["steps"]))]
    while len(d["steps"]) > 1 and d["at"] > 1 and (len(d["steps"]) > KEEP or sum(sizes) > SIZE or _age(d["steps"][0]) > DAYS):
        _remove(_snap(home, d["first"]))
        d["steps"].pop(0)
        sizes.pop(0)
        d["first"] += 1
        d["at"] -= 1


def _sweep() -> None:
    """하루에 한 번 — 30일 넘게 고치지 않은 파일의 것을 지운다(옮기거나 지운 파일의 것이 남지 않게)."""
    base = folder()
    mark = os.path.join(base, "swept")
    now = time.time()
    try:
        if now - os.path.getmtime(mark) < 86400:
            return
    except OSError:
        pass
    with open(mark, "w", encoding="utf-8") as f:
        f.write("")
    for name in os.listdir(base):
        home = os.path.join(base, name)
        idx = os.path.join(home, "index.json")
        if len(name) == 24 and os.path.isdir(home):
            try:
                last = os.path.getmtime(idx if os.path.exists(idx) else home)
            except OSError:
                continue
            if now - last > DAYS * 86400:
                _drop(home)


def _remove(p: str) -> None:
    try:
        os.remove(p)
    except FileNotFoundError:
        pass


def _drop(home: str) -> None:
    shutil.rmtree(home, ignore_errors=True)
