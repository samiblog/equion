"""lectern_check.py — 이 equion 이 Lectern 의 Equion 탭과 맞는지 본다 (D74 — Lectern 을 고치지 않고 equion 만 올릴 때).

옆 저장소(../lectern)의 Equion 화면 점검을 그 저장소 그대로, equion 만 이것으로 바꿔 돌린다 — 점검 묶음은 Lectern 의 것이고
여기서는 실행 파일만 알려 준다(EQUION_EXE). Lectern 저장소의 .venv(Playwright 포함)가 있어야 한다.
Lectern 0.138 부터 Equion 화면은 Lectern Studio 의 분석 공간이다(그 저장소의 studio/edges — Lectern D256). 그 폴더가 있으면
Studio 의 묶음 모두(`ui_edges.py --studio`)를, 없으면(0.137 까지) Equion 탭의 묶음을 돌린다.

    uv run python installer/lectern_check.py                 # 이 저장소의 .venv equion 으로
    uv run python installer/lectern_check.py --exe "C:/…/equion.exe"   # 설치본으로
    uv run python installer/lectern_check.py --lectern D:/Works/lectern --suites cmdline

종료 코드: 0 모두 통과 · 1 실패가 있음 · 3 Lectern 저장소나 equion 을 찾지 못함.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
SUITES = ["equion", "scen_131", "scen_132", "scen_133", "scen_134", "scen_135",
          "equionobj", "equionline", "scen_137"]   # Lectern 의 Equion 점검 (판 1 화면 · 원격 · 설명서 · 판 2 화면 · 사용설명서의 Equion 장과 스킬 — D75 · 객체 · 명령 줄 — D76, Lectern 0.137 부터)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Lectern 의 Equion 화면 점검을 이 equion 으로 돌린다")
    ap.add_argument("--exe", help="equion 실행 파일 (기본: 이 저장소의 .venv)")
    ap.add_argument("--lectern", default=str(REPO.parent / "lectern"), help="Lectern 저장소 (기본: 옆 폴더)")
    ap.add_argument("--suites", help="돌릴 점검 (쉼표로, 기본: Equion 화면의 점검 모두)")
    a = ap.parse_args(argv)
    exe = Path(a.exe) if a.exe else REPO / ".venv" / "Scripts" / ("equion.exe" if os.name == "nt" else "equion")
    lec = Path(a.lectern)
    py = lec / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    runner = lec / "tools" / "ui_edges.py"
    for what, path in (("equion", exe), ("Lectern 저장소의 Python", py), ("Lectern 의 점검 실행기", runner)):
        if not path.is_file():
            print(f"{what}을(를) 찾지 못했습니다: {path}", file=sys.stderr)
            return 3
    ver = subprocess.run([str(exe), "--version"], capture_output=True, text=True, encoding="utf-8", timeout=120).stdout.strip()
    studio = (lec / "studio" / "edges").is_dir()
    suites = [s.strip() for s in a.suites.split(",") if s.strip()] if a.suites else ["--studio"] if studio else SUITES
    print(f"{ver} · {'Lectern Studio' if studio else 'Lectern'} {lec} · 점검 {', '.join(suites)}", flush=True)
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "VIRTUAL_ENV")}
    env.update({"EQUION_EXE": str(exe.resolve()), "PYTHONIOENCODING": "utf-8"})
    r = subprocess.run([str(py), str(runner), *suites], cwd=str(lec), env=env)
    return 0 if r.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
