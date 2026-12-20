#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Claude(AI)에게 주는 안내 — 모형 작업 안내 `help/guide.md`(기획의 help/claude.md)와 Claude Code 스킬 초안 `help/skill/SKILL.md` (DESK §7, E6).

    equion guide                       안내를 보인다(등록부의 분석·명령 표는 지금 코드에서)
    equion guide --path                안내 파일의 경로 — "이 파일을 읽어"라고 Claude에게
    equion guide skill                 스킬 초안을 보인다
    equion guide skill --install user  ~/.claude/skills/equion/SKILL.md에 쓴다(project면 <프로젝트>/.claude/skills/equion/)
    equion guide docs [이름]            함께 설치된 사람용 문서(사용설명서·따라하기) — 목록, 이름을 주면 그 문서

안내의 표 몇 개(`<!-- equion:auto 이름 -->` … `<!-- /equion:auto -->`)는 등록부·명령줄에서 만든다. 파일에 든 표가 코드와 같은지는
`python docs/make_api.py --check`가 본다(CI).
"""

import os
import re
from typing import Dict, List

HERE = os.path.dirname(os.path.abspath(__file__))
GUIDE = os.path.join(HERE, "guide.md")        # claude.md가 아니다 — 대소문자를 가리지 않는 OS에서 CLAUDE.md(지시 파일)로 읽힌다
SKILL = os.path.join(HERE, "skill", "SKILL.md")
AUTO = re.compile(r"(<!-- equion:auto ([\w-]+) -->\n)(.*?)(<!-- /equion:auto -->)", re.S)


def _cell(s) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def _commands() -> str:
    """명령줄의 명령 표(이름 — 도움말) — 하위 동작이 있으면 함께."""
    import argparse
    from ..cli.commands import build_parser
    p = build_parser()
    sub = next(a for a in p._actions if isinstance(a, argparse._SubParsersAction))
    helps = {a.dest: a.help for a in sub._choices_actions}
    rows = ["| 명령 | 하는 일 | 동작 |", "|---|---|---|"]
    for name, sp in sub.choices.items():
        acts = ""
        inner = [a for a in sp._actions if isinstance(a, argparse._SubParsersAction)]
        if inner and name != "an":
            acts = " · ".join(inner[0].choices)
        elif name == "an":
            acts = "list · keep · <분석>(아래 표)"
        rows.append(f"| `{name}` | {_cell(helps.get(name, ''))} | {acts} |")
    return "\n".join(rows)


def _analyses() -> str:
    from .. import registry as reg
    rows = ["| 분석 | 이름 | 대상 | 만드는 것 | 결과 |", "|---|---|---|---|---|"]
    for r in reg.table():
        rows.append(f"| `{r['분석']}` | {_cell(r['이름'])} | {_cell(r['대상'])} | {_cell(r['만드는 것'])} | {_cell(r['결과'])} |")
    return "\n".join(rows)


def _allowed() -> str:
    from .. import registry as reg
    note = sorted({" ".join(x for x in k if x) for k in reg.COMMANDS})
    script = sorted({" ".join(x for x in k if x) for k in (*reg.COMMANDS, *reg.SCRIPT_COMMANDS)} - set(note))
    return ("| 어디서 | 부를 수 있는 명령 |\n|---|---|\n"
            f"| 노트의 ```` ```equion ```` 블록 | {' · '.join(f'`{x}`' for x in note)} — 정의 파일을 바꾸는 줄(`est --adopt`·`an keep`)은 안 된다 |\n"
            f"| 스크립트 `.eqs` | 노트의 것 + {' · '.join(f'`{x}`' for x in script)} |")


def _file_actions() -> str:
    """파일 동작 표(`equion 파일.equion 동작`) — 동작 등록(equion.workfile.actions)에서."""
    from ..workfile import actions as A
    rows = ["| 동작 | 하는 일 | 파일을 | 예 |", "|---|---|---|---|"]
    for a in A.actions():
        what = a.help
        if a.name == "an":
            what += " — 파일에서 도는 분석: " + " · ".join(f"`{n}`" for n in A.file_analyses())
        changes = "고친다" if a.changes else ("보기(--keep이면 고친다)" if a.changes_if else "보기")
        rows.append(f"| `{a.name}` | {_cell(what)} | {changes} | `{_cell(a.example)}` |")
    return "\n".join(rows)


def auto_sections() -> Dict[str, str]:
    """안내에 끼우는 표 {이름: md} — 등록부·명령줄·파일 동작에서."""
    return {"commands": _commands(), "analyses": _analyses(), "allowed": _allowed(), "file-actions": _file_actions()}


def fill(text: str) -> str:
    """`<!-- equion:auto 이름 -->` 구역을 지금 코드의 표로 바꾼다(모르는 이름은 그대로)."""
    secs = auto_sections()
    return AUTO.sub(lambda m: m[1] + secs[m[2]] + "\n" + m[4] if m[2] in secs else m[0], text)


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def guide_text() -> str:
    """AI용 모형 작업 안내(표는 지금 코드에서).

    예
        >>> t = eqn.help.guide_text()
        >>> t.splitlines()[0]
        '# Equion — Claude를 위한 모형 작업 안내'
    """
    return fill(_read(GUIDE))


def skill_text() -> str:
    """Claude Code 스킬 초안(SKILL.md — 앞머리 name: equion).

    예
        >>> eqn.help.skill_text().splitlines()[1]
        'name: equion'
    """
    return fill(_read(SKILL))


def install_skill(where: str = "user", project: str = ".", force: bool = False) -> str:
    """스킬을 Claude Code의 스킬 폴더에 쓴다 → 쓴 경로. where: 'user'(~/.claude/skills/equion/) · 'project'(<프로젝트>/.claude/skills/equion/ —
    프로젝트는 project 폴더에서 위로 올라가며 equion.toml이 있는 곳, 없으면 project 폴더 그대로).
    이미 다른 내용이 있으면 force일 때만 덮는다(FileExistsError). 사람이 시킬 때만 쓴다."""
    if where == "user":
        base = os.path.join(os.path.expanduser("~"), ".claude", "skills", "equion")
    elif where == "project":
        from ..projects.config import ProjectError, find_config
        try:
            top = os.path.dirname(find_config(project))   # 프로젝트의 하위 폴더(EQUATIONS/ 등)에서 쳐도 프로젝트 폴더에
        except ProjectError:
            top = os.path.abspath(project)
        base = os.path.join(top, ".claude", "skills", "equion")
    else:
        raise ValueError(f"where는 user · project입니다: {where!r}")
    dst = os.path.join(base, "SKILL.md")
    text = skill_text()
    if os.path.isfile(dst) and _read(dst) != text and not force:
        raise FileExistsError(f"이미 다른 스킬이 있습니다: {dst} — 덮으려면 --force")
    os.makedirs(base, exist_ok=True)
    with open(dst, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return dst


# ---- 함께 설치하는 사람용 문서 (사용설명서·따라하기) -----------------------------------------------
# 원본은 저장소의 docs/ 하나 — 휠을 만들 때 pyproject.toml 의 force-include 가 equion/help/docs/ 로 넣는다.
# 개발 설치(편집 가능)에는 그 폴더가 없으므로 저장소의 docs/ 를 읽는다. Lectern 의 Equion 탭이 '설명서' 창에 그린다(D73).
# (보이는 파일 이름, docs/ 아래의 원본) — 차례대로. 문서 사이의 링크는 보이는 이름으로, 묶음 밖의 문서는 GitHub 의 같은 판으로 바꾼다.
DOCS = [
    ("manual.md", "manual/README.md"),
    ("follow.md", "follow/README.md"),
    ("follow-01-quarterly.md", "follow/01-quarterly.md"),
    ("follow-02-monthly.md", "follow/02-monthly.md"),
    ("follow-03-annual.md", "follow/03-annual.md"),
    ("follow-04-with-claude.md", "follow/04-with-claude.md"),
]
DOCS_WEB = "https://github.com/samiblog/equion/blob/v{version}/docs/"
_LINK = re.compile(r"\]\(([^()\s]+)\)")


def docs_dir() -> str:
    """사람용 문서가 든 폴더 — 설치본은 패키지 안의 help/docs, 개발 설치는 저장소의 docs."""
    inside = os.path.join(HERE, "docs")
    if os.path.isdir(inside):
        return inside
    return os.path.join(os.path.dirname(os.path.dirname(HERE)), "docs")


def _relink(text: str, src: str, version: str) -> str:
    """문서의 상대 링크를 묶음 안의 이름으로, 묶음 밖이면 GitHub 의 같은 판 주소로."""
    import posixpath
    names = {path: name for name, path in DOCS}
    here = posixpath.dirname(src)

    def one(m: "re.Match") -> str:
        target = m.group(1)
        if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith("#"):
            return m.group(0)                                    # http(s):· mailto: · 같은 문서의 절
        path, _, anchor = target.partition("#")
        full = posixpath.normpath(posixpath.join(here, path))
        if full.startswith("../"):
            return m.group(0)                                    # docs/ 밖 — 그대로 둔다
        hit = names.get(full)
        new = hit if hit else DOCS_WEB.format(version=version) + full
        return f"]({new}{'#' + anchor if anchor else ''})"
    return _LINK.sub(one, text)


def docs() -> List[Dict[str, str]]:
    """함께 설치된 사람용 문서 — 사용설명서와 따라하기(목차·네 장)를 차례대로 → [{file, title, text}].

    file 은 보이는 이름(`manual.md` 처럼), title 은 첫 줄의 `# 제목`, text 는 본문(Markdown). 문서 사이의 링크는 file 이름으로,
    묶음에 없는 문서(명령줄 참조 등)는 GitHub 의 같은 판 주소로 바꿔 둔다. 인터넷 없이 읽는다.

    오류
        FileNotFoundError — 문서가 없다(설치가 깨졌을 때 — 다시 설치하면 고쳐진다)

    예
        >>> [d["file"] for d in eqn.help.docs()][:2]
        ['manual.md', 'follow.md']
        >>> eqn.help.docs()[0]["title"]
        'Equion 사용설명서 — .equion 파일과 명령줄'

    관련: `doc_text` · Lectern 의 Equion 탭 '설명서'
    """
    from ..version import project_version
    base, version, out = docs_dir(), project_version(), []
    for name, path in DOCS:
        full = os.path.join(base, *path.split("/"))
        if not os.path.isfile(full):
            raise FileNotFoundError(f"문서가 없습니다: {path} — equion 을 다시 설치하면 고쳐집니다")
        text = _read(full)
        first = next((ln for ln in text.splitlines() if ln.startswith("# ")), f"# {name}")
        out.append({"file": name, "title": first[2:].strip(), "text": _relink(text, path, version)})
    return out


def doc_text(name: str) -> str:
    """함께 설치된 사람용 문서 하나의 본문 — name 은 `manual` · `follow-01-quarterly` 처럼(.md 는 붙여도 된다).

    오류
        KeyError — 모르는 이름(알리는 글에 있는 이름들)

    예
        >>> eqn.help.doc_text("follow").splitlines()[0]
        '# 따라하기 — .equion 파일로 분석 한 바퀴'

    관련: `docs`
    """
    want = name if name.endswith(".md") else name + ".md"
    for d in docs():
        if d["file"] == want:
            return d["text"]
    raise KeyError(f"모르는 문서입니다: {name} — 있는 것: {', '.join(n[:-3] for n, _ in DOCS)}")


def sync(check: bool = False) -> List[str]:
    """패키지의 안내 파일들의 자동 표를 지금 코드로 — 바뀐(check면 바뀔) 파일 목록."""
    out = []
    for path in (GUIDE, SKILL):
        old = _read(path)
        new = fill(old)
        if new != old:
            out.append(path)
            if not check:
                with open(path, "w", encoding="utf-8", newline="\n") as f:
                    f.write(new)
    return out


__all__ = ["guide_text", "skill_text", "install_skill", "fill", "auto_sections", "sync", "docs", "doc_text", "docs_dir", "DOCS",
           "GUIDE", "SKILL"]
