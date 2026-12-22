#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Lectern에 등록하기 — `equion lectern install·uninstall·status` (D70 F5).

등록을 읽는 것은 Lectern 0.131~0.137 과, 소스로 띄운 Lectern Studio 다(설치본 Studio 는 함께 든 equion 을 쓴다). 설치 파일은 새로 등록하지
않지만(D77), 앞서 이 폴더의 equion 을 적어 둔 등록이 있으면 올릴 때 판을 맞춘다(`install --if-under` — D78): 옛 판 번호가 남으면 읽는 쪽이 새
equion 을 옛것으로 본다.

Lectern(설치된 리서치 앱)은 설정 폴더의 `addons\\equion.json` 하나를 읽어 사이드바에 Equion 탭을 보이고, 그 안의 실행 파일
(전체 경로)을 프로젝트마다 작업 프로세스(`equion serve --stdio 폴더`)로 띄운다. Lectern은 그 파일을 읽기만 하고, 쓰고 지우는 것은
이 명령이다. 설정 폴더는 Lectern과 같은 규칙 — `LECTERN_CONFIG_DIR`(시험) → `%APPDATA%\\Lectern` → `~/.config/lectern`.

등록하는 실행 파일은 지금 도는 equion의 것(같은 가상환경의 `equion.exe`)을 먼저 찾는다 — PATH의 다른 equion이 아니라.
equion.exe 가 없는 곳(설치 파일의 런타임 — `python.exe -I -m equion` 으로 돈다)에서는 그 `python.exe` 와 정해진 인자
`-I -m equion`(`MODULE_ARGS` — Lectern 이 받는 단 하나의 인자 꼴)을 등록한다. 등록 전에 `--version`으로 정말 equion인지 본다.

등록 파일의 `skill` 은 그 equion 의 스킬 폴더(SKILL.md 가 든 곳)다 — Lectern 의 설정 › AI 도구가 이 폴더를 AI 도구의 스킬 폴더와
견주고 맞춘다(D75). 스킬의 내용은 equion 이 정하고 Lectern 은 옮기기만 하므로, 스킬이 바뀌어도 Lectern 은 고치지 않는다.
"""

from __future__ import annotations

import datetime as _dt
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from .errors import fail
from .runner import EXIT_INPUT, EXIT_OK

NAME = "equion"
FILE = "equion.json"
MODULE_ARGS = ["-I", "-m", "equion"]     # Lectern 이 등록의 args 로 받는 단 하나 (python.exe 로 띄울 때)


def config_dir() -> Path:
    """Lectern의 설정 폴더 (lectern/paths.py 의 config_dir 와 같은 규칙)."""
    override = os.environ.get("LECTERN_CONFIG_DIR")
    if override:
        return Path(override)
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "Lectern"
    return Path.home() / ".config" / "lectern"


def addon_file() -> Path:
    return config_dir() / "addons" / FILE


def _exe_name() -> str:
    return "equion.exe" if os.name == "nt" else "equion"


def _python_name() -> str:
    return "python.exe" if os.name == "nt" else "python"


def _running_as_module() -> Path | None:
    """`python -m equion` 으로 돌고 있으면 그 python — equion.exe 가 없는 런타임(설치 파일)에서."""
    a0 = Path(sys.argv[0]) if sys.argv and sys.argv[0] else None
    exe = Path(sys.executable) if sys.executable else None
    if a0 is None or exe is None or a0.name != "__main__.py" or a0.parent.name != NAME:
        return None
    exe = exe.with_name(_python_name())     # pythonw.exe 로 돌았어도 python.exe 를 (Lectern 이 받는 이름)
    return exe if exe.is_file() else None


def find_exe(explicit: str | None = None) -> Path:
    """등록할 실행 파일 — 준 경로 → 지금 도는 equion의 것(같은 가상환경) → PATH. 없으면 FileNotFoundError.

    `python -m equion` 으로 돌 때 이 셋에 없으면 FileNotFoundError 대신 `find_target` 이 그 python 을 쓴다."""
    if explicit:
        p = Path(explicit).expanduser()
        if not p.is_absolute():
            p = Path.cwd() / p
        if not p.is_file():
            raise FileNotFoundError(f"실행 파일이 없습니다: {p}")
        return p.resolve()
    cands = []
    a0 = Path(sys.argv[0]) if sys.argv and sys.argv[0] else None
    if a0 is not None and a0.stem.lower() == "equion":
        cands += [a0, a0.with_suffix(".exe")]
    cands.append(Path(sys.executable).with_name(_exe_name()))
    w = shutil.which("equion")
    if w:
        cands.append(Path(w))
    for c in cands:
        try:
            if c.is_file() and (os.name != "nt" or c.suffix.lower() == ".exe"):
                return c.resolve()
        except OSError:
            continue
    raise FileNotFoundError("equion 실행 파일을 찾지 못했습니다 — --exe 로 전체 경로를 주세요 (예: uv tool install 로 설치한 equion.exe)")


def find_target(explicit: str | None = None) -> tuple[Path, list[str]]:
    """등록할 (실행 파일, 인자) — equion.exe 면 인자 없음, 없고 `python -m equion` 으로 돌면 (python.exe, MODULE_ARGS)."""
    try:
        return find_exe(explicit), []
    except FileNotFoundError:
        if explicit:
            raise
        py = _running_as_module()
        if py is None:
            raise
        return py.resolve(), list(MODULE_ARGS)


def _version_of(exe: Path, args: list[str] | None = None) -> str:
    """`실행 파일 [인자] --version` → 'equion 0.10.0' 의 판. equion이 아니면 ValueError."""
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV")}
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        r = subprocess.run([str(exe), *(args or []), "--version"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env=env, timeout=120, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ValueError(f"{exe} 를 실행하지 못했습니다: {e}") from e
    words = (r.stdout or "").split()
    if r.returncode != 0 or len(words) < 2 or words[0] != NAME:
        raise ValueError(f"{exe} 는 equion 이 아닙니다 (--version: {(r.stdout or r.stderr).strip()[:80]!r})")
    return words[1]


def _skill_of(exe: Path, args: list[str] | None = None) -> str | None:
    """`실행 파일 [인자] guide skill --path` → 그 equion 의 스킬 폴더. 얻지 못하면 None (등록은 스킬 없이)."""
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV")}
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        r = subprocess.run([str(exe), *(args or []), "guide", "skill", "--path"], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=env, timeout=120, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired):
        return None
    path = (r.stdout or "").strip()
    if r.returncode != 0 or not path or not os.path.isfile(path):
        return None
    return str(Path(path).resolve().parent)


def read() -> dict | None:
    """지금 등록 — 없으면 None, 읽지 못하면 {'problem': …}."""
    path = addon_file()
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        return {"problem": f"등록 파일을 읽지 못했습니다: {e}"}
    return data if isinstance(data, dict) else {"problem": "등록 파일의 모양이 맞지 않습니다"}


def install(exe: str | None = None, tab: str = "Equion", check: bool = True) -> dict:
    """등록 파일을 쓴다(있으면 바꾼다). 돌려주는 것: 쓴 내용과 경로."""
    from .. import __version__
    from .serve import PROTOCOL
    path, args = find_target(exe)
    if os.name == "nt" and path.suffix.lower() != ".exe":
        raise ValueError(f"Lectern 은 .exe 만 띄웁니다: {path}")
    if str(path).startswith("\\\\"):
        raise ValueError(f"네트워크 경로(\\\\서버)의 실행 파일은 등록하지 않습니다: {path}")
    tab = (tab or "Equion").strip()
    if not 0 < len(tab) <= 20:
        raise ValueError("탭 이름은 1~20자")
    version = _version_of(path, args) if check else __version__
    if check:
        skill = _skill_of(path, args)
    else:
        from .. import help as guide
        skill = guide.skill_dir()
    data = {"name": NAME, "tab": tab, "extension": ".equion", "exe": str(path), **({"args": args} if args else {}),
            "version": version, "protocol": PROTOCOL, **({"skill": skill} if skill else {}),
            "installed": _dt.datetime.now().astimezone().isoformat(timespec="seconds")}
    dst = addon_file()
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(f".{FILE}.tmp-{os.getpid()}")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, dst)
    return {"file": str(dst), **data}


def refresh(if_under: str) -> bool:
    """이미 있는 등록이 그 폴더 안의 실행 파일의 것이면 판 · 규약 · 스킬을 지금 것으로 맞춘다(탭 이름은 그대로) — 설치 파일이 올릴 때.

    등록이 없거나 다른 equion 의 것이면 아무것도 하지 않는다(새로 등록하지 않는다)."""
    reg = read()
    if not reg or "problem" in reg or not _inside(str(reg.get("exe", "")), if_under):
        return False
    exe = str(reg["exe"])
    if not os.path.isfile(exe):
        return False
    module = Path(exe).stem.lower() != NAME                 # python.exe -I -m equion 으로 등록한 것
    install(None if module else exe, tab=str(reg.get("tab") or "Equion"))
    return True


def _inside(path: str, folder: str) -> bool:
    try:
        return Path(os.path.normcase(os.path.abspath(path))).is_relative_to(os.path.normcase(os.path.abspath(folder)))
    except (TypeError, ValueError):
        return False


def uninstall(if_under: str | None = None) -> bool:
    """등록 파일을 지운다. `if_under` 면 등록한 실행 파일이 그 폴더 안의 것일 때만 (다른 equion 의 등록은 그대로)."""
    if if_under:
        reg = read()
        if not reg or "problem" in reg or not _inside(str(reg.get("exe", "")), if_under):
            return False
    try:
        addon_file().unlink()
        return True
    except FileNotFoundError:
        return False


def status() -> dict:
    """등록 상태와 지금 도는 equion 과 맞는지."""
    from .. import __version__
    from .serve import PROTOCOL
    reg = read()
    out = {"file": str(addon_file()), "registered": reg is not None, "equion": __version__, "protocol": PROTOCOL,
           "lectern_config": str(config_dir()), "lectern_config_exists": config_dir().is_dir()}
    if reg is None:
        return out
    if "problem" in reg:
        return {**out, "ok": False, "problem": reg["problem"]}
    exe = reg.get("exe")
    problems = []
    if not isinstance(exe, str) or not os.path.isabs(exe) or not os.path.isfile(exe):
        problems.append(f"실행 파일이 없습니다: {exe}")
    if reg.get("args") is not None and reg.get("args") != MODULE_ARGS:
        problems.append(f"인자가 맞지 않습니다: {reg.get('args')} — Lectern 은 {' '.join(MODULE_ARGS)} 만 받습니다")
    if reg.get("protocol") != PROTOCOL:
        problems.append(f"규약 판이 다릅니다 (등록 {reg.get('protocol')} · 이 equion {PROTOCOL})")
    if reg.get("version") and reg.get("version") != __version__:
        problems.append(f"등록한 equion 판({reg.get('version')})과 이 equion 판({__version__})이 다릅니다 — 다시 등록하면 맞춰집니다")
    skill = reg.get("skill")
    if skill is not None and not (isinstance(skill, str) and os.path.isfile(os.path.join(skill, "SKILL.md"))):
        problems.append(f"스킬 폴더가 없습니다: {skill}")
    return {**out, "ok": not problems, "problems": problems, "registration": reg, "claude_skill": claude_skill()}


def claude_skill() -> str:
    """Claude Code 의 개인 스킬(~/.claude/skills/equion/SKILL.md)이 이 equion 의 스킬과 맞나 — 없음 · 같음 · 다름 · 고친 것."""
    from .. import help as guide
    dst = Path.home() / ".claude" / "skills" / "equion" / "SKILL.md"
    try:
        have = dst.read_text(encoding="utf-8")
    except (FileNotFoundError, OSError, UnicodeDecodeError):
        return "없음"
    if have == guide.skill_text():
        return "같음"
    return "다름" if guide.skill_by_equion(have) else "고친 것"


def _md_table(rows) -> str:
    return "\n".join(["| 항목 | 값 |", "|---|---|", *[f"| {k} | {v} |" for k, v in rows]])


def cmd_lectern(args) -> int:
    act = args.lectern_action
    try:
        if act == "install" and getattr(args, "if_under", None):
            done = refresh(args.if_under)
            if args.json:
                print(json.dumps({"ok": True, "refreshed": done, "file": str(addon_file())}, ensure_ascii=False))
            else:
                print(f"# Lectern 등록의 판을 맞췄습니다\n\n{addon_file()} 의 판이 이제 {read().get('version')} 입니다." if done else
                      f"# 맞출 등록이 없습니다\n\n{args.if_under} 안의 equion 을 적은 등록이 없어 아무것도 하지 않았습니다.")
            return EXIT_OK
        if act == "install":
            r = install(args.exe, tab=args.tab, check=not args.no_check)
            if args.json:
                print(json.dumps({"ok": True, **r}, ensure_ascii=False))
                return EXIT_OK
            note = "" if config_dir().joinpath("config.json").exists() else \
                "\n\nLectern 의 설정이 아직 없습니다 — Lectern 을 설치해 한 번 켜면 Equion 탭이 보입니다."
            print("# Lectern 에 등록했습니다\n\nLectern(0.131~0.137)을 다시 켜면 사이드바 탭 줄 끝에 Equion 탭이 보입니다. "
                  "프로젝트의 .equion 파일을 누르면 그 화면에서 기능을 고르고, 터미널의 Claude 는 같은 파일로 일합니다.\n\nLectern 0.138 부터는 이 탭이 Lectern Studio 의 분석 공간으로 옮겨 갔고, Studio 에는 equion 이 함께 들어 있어 등록하지 않습니다." + note +
                  "\n\n표 1. 등록\n\n" + _md_table([("등록 파일", r["file"]), ("실행 파일", " ".join([r["exe"], *r.get("args", [])])), ("판", r["version"]),
                                                     ("규약 판", r["protocol"]), ("탭 이름", r["tab"]),
                                                     ("스킬 폴더", r.get("skill") or "(없음)")]) +
                  "\n\nAI 도구(Claude 등)에도 알리려면: Lectern 설정 › AI 도구 의 'Equion 스킬', 또는 `equion guide skill --install user`")
            return EXIT_OK
        if act == "uninstall":
            gone = uninstall(getattr(args, "if_under", None))
            if args.json:
                print(json.dumps({"ok": True, "removed": gone, "file": str(addon_file())}, ensure_ascii=False))
            else:
                print("# Lectern 등록을 지웠습니다\n\nLectern 을 다시 켜면 Equion 탭이 없어집니다. 파일(.equion)은 그대로입니다."
                      if gone else f"# 등록이 없습니다\n\n{addon_file()} 이 없습니다 — 지울 것이 없습니다." if read() is None else
                      f"# 다른 equion 의 등록이라 두었습니다\n\n등록한 실행 파일이 {args.if_under} 안의 것이 아닙니다.")
            return EXIT_OK
        st = status()
        if args.json:
            print(json.dumps(st, ensure_ascii=False))
            return EXIT_OK
        if not st["registered"]:
            print(f"# Lectern 에 등록되어 있지 않습니다\n\nLectern Studio 를 쓰면 등록할 것이 없습니다 — equion 이 함께 들어 있습니다. Lectern 0.131~0.137 의 Equion 탭을 쓰려면 `equion lectern install` — 등록 파일 {st['file']}.")
            return EXIT_OK
        if "problem" in st:
            print(f"# 등록 파일에 문제가 있습니다\n\n{st['problem']} — `equion lectern install` 로 다시 쓰면 고쳐집니다.")
            return EXIT_OK
        reg = st["registration"]
        head = "등록되어 있고 이 equion 과 맞습니다." if st["ok"] else \
            "등록되어 있지만 고칠 것이 있습니다 — `equion lectern install` 로 다시 등록하면 맞춰집니다."
        exe_shown = " ".join([str(reg.get("exe"))] + list(reg.get("args") or []))
        rows = [("등록 파일", st["file"]), ("실행 파일", exe_shown), ("등록한 판", reg.get("version")),
                ("이 equion 판", st["equion"]), ("규약 판", reg.get("protocol")), ("탭 이름", reg.get("tab")),
                ("스킬 폴더", reg.get("skill") or "(없음 — 0.11.0 이하가 등록)"),
                ("Claude Code 스킬", {"없음": "없음 — Lectern 설정 › AI 도구 의 Equion 스킬, 또는 equion guide skill --install user",
                                     "같음": "이 판과 같음", "다름": "옛 판 — 맞추면 새 판으로",
                                     "고친 것": "손으로 고친 스킬 — 그대로 둡니다"}[st["claude_skill"]])]
        print(f"# Lectern 등록\n\n{head}\n\n표 1. 등록\n\n{_md_table(rows)}" +
              ("\n\n## 고칠 것\n\n" + "\n".join(f"- {p}" for p in st["problems"]) if st["problems"] else ""))
        return EXIT_OK
    except (FileNotFoundError, ValueError, OSError) as e:
        fail(str(e))
        return EXIT_INPUT
