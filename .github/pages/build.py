#!/usr/bin/env python3
"""samiblog.cloud/equion/ 소개·내려받기 페이지를 만든다 (lectern 저장소의 .github/pages 와 같은 짜임).

.github/workflows/pages.yml 이 부른다: python3 build.py <작업 폴더> <출력 폴더>
작업 폴더에는 release.json(최신 릴리스), releases.json(최근 릴리스 목록),
notes.html(릴리스 노트를 GitHub Markdown API 로 그린 것)이 있고,
출력 폴더의 download/ 에는 설치 파일과 휠이 이미 내려받아져 있다.
"""
import hashlib
import html
import json
import os
import re
import shutil
import sys
from datetime import datetime, timedelta, timezone
from string import Template

KST = timezone(timedelta(hours=9))
SITE = "https://samiblog.cloud/equion"
REPO = "https://github.com/samiblog/equion"
LATEST_NAME = "equion-setup.exe"

# 페이지에 싣는 그림: (저장소 안의 원본, 사이트의 img/ 아래 이름).
# 원본을 더하거나 바꾸면 pages.yml 의 sparse-checkout 목록도 같이 고친다.
IMAGES = [
    ("docs/images/studio-analysis.png", "studio-analysis.png"),
]


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def kst(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(KST)


def clean_notes(notes):
    # GitHub 이 제목 옆에 붙이는 고리 아이콘(링크)을 빼고, 제목을 한 단계씩 낮춘다
    # (페이지의 '이 판에서 바뀐 것' 이 h2 라서 노트의 ## 는 h3 로).
    notes = re.sub(r'<a [^>]*class="anchor"[^>]*>.*?</a>', "", notes, flags=re.S)
    return re.sub(r"<(/?)h([1-5])\b", lambda m: f"<{m[1]}h{int(m[2]) + 1}", notes)


def sha256_of(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def is_package_release(r):
    """패키지 릴리스(v…)만 — 그만둔 데스크톱 앱의 릴리스(desk-v…)·사전 릴리스·초안은 빼고"""
    return r["tagName"].startswith("v") and not r.get("isDraft") and not r.get("isPrerelease")


def main(work, out):
    here = os.path.dirname(os.path.abspath(__file__))
    repo_root = os.path.dirname(os.path.dirname(here))

    rel = read_json(os.path.join(work, "release.json"))
    releases = read_json(os.path.join(work, "releases.json"))
    with open(os.path.join(work, "notes.html"), encoding="utf-8") as f:
        notes = clean_notes(f.read())

    setup = next(a for a in rel["assets"] if a["name"].endswith("-setup.exe"))
    wheel = next(a for a in rel["assets"] if a["name"].endswith(".whl"))
    exe = os.path.join(out, "download", setup["name"])
    whl = os.path.join(out, "download", wheel["name"])
    sha256 = sha256_of(exe)
    size = os.path.getsize(exe)

    tag = rel["tagName"]
    version = tag.lstrip("v")
    published = kst(rel["publishedAt"])
    title = rel.get("name") or f"Equion {version}"
    summary = title.split("—", 1)[1].strip() if "—" in title else ""

    os.makedirs(os.path.join(out, "img"), exist_ok=True)
    for src, name in IMAGES:
        path = os.path.join(repo_root, *src.split("/"))
        if not os.path.exists(path):
            sys.exit(f"그림이 없습니다: {src} — pages.yml 의 sparse-checkout 목록을 보세요")
        shutil.copyfile(path, os.path.join(out, "img", name))

    items = []
    for r in releases:
        if not is_package_release(r) or r["tagName"] == tag:
            continue
        name = r.get("name") or r["tagName"]
        name = name.split("—", 1)[1].strip() if "—" in name else ""
        items.append(
            "<li>"
            f'<span class="hist-ver">{html.escape(r["tagName"])}</span>'
            f'<span class="hist-title">{html.escape(name)}</span>'
            f'<time datetime="{html.escape(r["publishedAt"])}">{kst(r["publishedAt"]):%Y-%m-%d}</time>'
            "</li>"
        )
        if len(items) == 10:
            break
    history_html = ""
    if items:
        history_html = (
            '<h2 class="section-title">지난 판</h2>\n'
            '<p class="release-title">내려받기는 최신 판만 둡니다. 지난 판의 파일과 노트는 '
            f'<a href="{REPO}/releases">GitHub 릴리스</a>에 있습니다.</p>\n'
            '<ul class="history">' + "".join(items) + "</ul>"
        )

    with open(os.path.join(here, "index.html"), encoding="utf-8") as f:
        page = Template(f.read()).substitute(
            version=html.escape(version),
            published=f"{published:%Y-%m-%d}",
            summary_html=f'<p class="what">{html.escape(summary)}</p>' if summary else "",
            file=html.escape(setup["name"]),
            wheel=html.escape(wheel["name"]),
            latest_name=LATEST_NAME,
            site=SITE,
            release_url=html.escape(rel.get("url") or f"{REPO}/releases/tag/{tag}"),
            size_mb=f"{size / 1048576:.0f}",
            sha256=sha256,
            title=html.escape(title),
            notes_html=notes,
            history_html=history_html,
            year=datetime.now(KST).year,
        )
    with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)

    latest = {
        "version": version,
        "tag": tag,
        "name": title,
        "published_at": rel["publishedAt"],
        "file": setup["name"],
        "url": f"{SITE}/download/{setup['name']}",
        "latest_url": f"{SITE}/download/{LATEST_NAME}",
        "size": size,
        "sha256": sha256,
        "wheel": wheel["name"],
        "wheel_url": f"{SITE}/download/{wheel['name']}",
        "wheel_sha256": sha256_of(whl),
    }
    with open(os.path.join(out, "latest.json"), "w", encoding="utf-8") as f:
        json.dump(latest, f, ensure_ascii=False, indent=2)
    print(json.dumps(latest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
