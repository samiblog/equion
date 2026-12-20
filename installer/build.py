"""equion 설치 파일을 만든다 (Windows) — Python 런타임 묶기 → Inno Setup (D70 F5).

    uv run python installer/build.py            # installer/dist/equion-<판>-setup.exe
    uv run python installer/build.py --keep     # 이미 만든 런타임(installer/dist/equion/runtime)을 그대로 쓴다
    uv run python installer/build.py --no-setup # 런타임만

하는 일
1. uv 로 python-build-standalone CPython 3.13 을 받아 `<out>/runtime/` 에 복사한다 (PC 의 레지스트리에 등록하지 않는다).
2. `uv.lock` 의 필수 의존성(개발용·선택 기능 제외)을 해시 검사와 함께 그 런타임에 설치하고, 이 저장소의 equion 을 휠로 만들어 넣는다
   (편집 가능 설치가 아니다 — 설치본은 저장소와 무관하게 돈다).
3. 필요 없는 것(tcl/tk·IDLE·시험 폴더·pip)을 빼고, `bin\\equion.exe` 하나를 둔다 — 터미널의 PATH 에는 이 bin 만 들어간다
   (런타임의 python.exe 가 PATH 의 다른 python 을 가리지 않게). equion.exe 는 런타임의 pip 에 든 distlib 실행기(t64.exe)에
   `#!"<launcher_dir>\\..\\runtime\\python.exe" -I` 와 진입점을 붙인 것이라 설치 폴더를 어디로 옮겨도 돌고(격리 모드),
   PowerShell·cmd·Git Bash(Claude Code) 어디서나 `equion` 으로 찾힌다 (.cmd 는 Git Bash 가 찾지 못하고 공백 있는 경로에서 따옴표가 깨진다).
4. 격리 모드로 불러 보고(`--version`·작업 프로세스 뜨기) 크기를 잰다.
5. Inno Setup 6 으로 사용자별 설치 파일(관리자 권한 없음)을 만든다 — 설치하며 PATH 에 bin 을 넣고 Lectern 에 등록한다
   (`bin\\equion.exe lectern install` — Lectern 은 그 전체 경로를 띄운다).

Inno Setup 6 이 있어야 한다(`winget install JRSoftware.InnoSetup`). 만들 때만 인터넷이 필요하다. 설치 파일은 커밋하지 않는다.
틀은 그만둔 Equion Desk 의 설치본 만들기(D39 — 태그 desk-v0.2.0rc3 의 desk/build)를 옮겨 왔다.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DIST = HERE / "dist"

# 설치본에 필요 없는 것 — 런타임 폴더 기준. 명령줄·작업 프로세스가 쓰지 않는다
TRIM = ["tcl", "Lib/tkinter", "Lib/idlelib", "Lib/turtledemo", "Lib/test", "Lib/ensurepip", "Lib/lib2to3", "Lib/pydoc_data",
        "DLLs/tcl86t.dll", "DLLs/tk86t.dll", "DLLs/_tkinter.pyd", "DLLs/tcl90t.dll", "DLLs/tk90t.dll",
        "include", "libs", "share"]
TRIM_PACKAGES = ("pip", "setuptools", "wheel")
SHEBANG = '#!"<launcher_dir>\\..\\runtime\\python.exe" -I\r\n'     # distlib 실행기가 <launcher_dir> 를 자기 폴더로 바꾼다
ENTRY = "import sys\nfrom equion.cli import main\nsys.exit(main())\n"


def make_launcher(runtime: Path, out: Path) -> None:
    """bin\\equion.exe — distlib 실행기 + 상대 shebang + 진입점(zip). 실행기와 그 사용 허가 글은 런타임의 pip 에서."""
    import io
    import zipfile
    distlib = runtime / "Lib" / "site-packages" / "pip" / "_vendor" / "distlib"
    launcher = distlib / "t64.exe"
    if not launcher.is_file():
        raise SystemExit(f"distlib 실행기가 없습니다: {launcher}")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("__main__.py", ENTRY)
    bin_ = out / "bin"
    bin_.mkdir()
    (bin_ / "equion.exe").write_bytes(launcher.read_bytes() + SHEBANG.encode("ascii") + buf.getvalue())
    shutil.copyfile(distlib / "LICENSE.txt", out / "LICENSE-launcher.txt")


def run(*cmd, **kw) -> subprocess.CompletedProcess:
    print("  $", " ".join(str(c) for c in cmd), flush=True)
    return subprocess.run([str(c) for c in cmd], check=True, **kw)


def size_of(path: Path) -> int:
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())


def mb(n: int) -> str:
    return f"{n / 1024 / 1024:.0f}MB"


def clean_env() -> dict:
    """PC 의 Python 설정이 끼지 않게 — 확인 단계에서 쓴다."""
    return {k: v for k, v in os.environ.items() if not k.upper().startswith(("PYTHON", "VIRTUAL_ENV", "UV_"))}


def fetch_python(version: str, work: Path) -> Path:
    """python-build-standalone CPython 을 받아 그 폴더를 돌려준다."""
    store = work / "py"
    run("uv", "python", "install", version, "--install-dir", store, "--no-bin", "--color", "never",
        env=dict(os.environ, UV_PYTHON_INSTALL_REGISTRY="0"))
    # 판 폴더(cpython-3.13.x-…)와 그것을 가리키는 연결(cpython-3.13-…)이 함께 생긴다 — 연결이 아닌 진짜 폴더를 쓴다
    found = [d for d in store.iterdir() if d.is_dir() and d.name.startswith("cpython-") and (d / "python.exe").is_file()
             and not d.is_symlink() and not d.is_junction()]
    if len(found) != 1:
        raise SystemExit(f"받은 Python 을 찾지 못했습니다: {[d.name for d in store.iterdir()]}")
    return found[0]


def build_runtime(out: Path, version: str) -> dict:
    runtime = out / "runtime"
    for old in (runtime, out / "bin", out / "LICENSE-launcher.txt"):
        if old.is_dir():
            shutil.rmtree(old)
        elif old.exists():
            old.unlink()
    out.mkdir(parents=True, exist_ok=True)
    began = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        print("1. Python 받기")
        shutil.copytree(fetch_python(version, work), runtime)
        py = runtime / "python.exe"
        base = size_of(runtime)

        print("2. 잠긴 의존성 설치(해시 검사)와 equion 휠")
        req = work / "requirements.txt"
        run("uv", "export", "--locked", "--no-dev", "--no-emit-project", "--format", "requirements-txt",
            "--output-file", req, "--color", "never", cwd=ROOT, stdout=subprocess.DEVNULL)
        pip = ["uv", "pip", "install", "--python", py, "--break-system-packages", "--link-mode", "copy", "--compile-bytecode",
               "--color", "never"]
        env = dict(os.environ, UV_PYTHON_PLATFORM="", VIRTUAL_ENV="")
        run(*pip, "--require-hashes", "--no-deps", "-r", req, env=env)
        wheels = work / "wheels"
        run("uv", "build", "--wheel", "--out-dir", wheels, "--color", "never", cwd=ROOT)
        run(*pip, "--no-deps", *sorted(wheels.glob("equion-*.whl")), env=env)

    print("3. bin\\equion.exe · 필요 없는 것 빼기")
    make_launcher(runtime, out)
    full = size_of(runtime)
    for rel in TRIM:
        target = runtime / rel
        if target.is_dir():
            shutil.rmtree(target)
        elif target.is_file():
            target.unlink()
    site = runtime / "Lib" / "site-packages"
    for pkg in TRIM_PACKAGES:
        for hit in list(site.glob(pkg)) + list(site.glob(f"{pkg}-*.dist-info")):
            shutil.rmtree(hit, ignore_errors=True)
    for pkg in ("numpy", "pandas", "scipy"):
        for sub in list((site / pkg).rglob("tests")) if (site / pkg).is_dir() else []:
            if sub.is_dir():
                shutil.rmtree(sub, ignore_errors=True)
    # 설치 도구가 만든 Scripts\*.exe 는 만든 곳의 python.exe 절대 경로를 품어 설치 폴더로 옮기면 돌지 않는다 — 지우고 bin 의 .cmd 로
    for exe in (runtime / "Scripts").glob("*.exe"):
        exe.unlink()

    print("4. 확인 — 격리 모드로")
    probe = ("import sys, json, equion, numpy, pandas, scipy, openpyxl, tomlkit;"
             "print(json.dumps({'python': sys.version.split()[0], 'equion': equion.__version__, 'numpy': numpy.__version__,"
             "'pandas': pandas.__version__, 'scipy': scipy.__version__}))")
    r = subprocess.run([str(py), "-I", "-c", probe], capture_output=True, text=True, env=clean_env(), cwd=str(out))
    if r.returncode != 0:
        raise SystemExit("런타임이 패키지를 불러오지 못했습니다:\n" + r.stderr)
    info = json.loads(r.stdout)
    r = subprocess.run([str(out / "bin" / "equion.exe"), "--version"], capture_output=True, text=True,
                       env=clean_env(), cwd=str(out))
    if r.returncode != 0 or info["equion"] not in r.stdout:
        raise SystemExit("equion 명령이 돌지 않습니다:\n" + r.stdout + r.stderr)
    info.update(base_bytes=base, full_bytes=full, bytes=size_of(out), seconds=round(time.perf_counter() - began, 1),
                files=sum(1 for f in out.rglob("*") if f.is_file()))
    (out / "runtime.json").write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n런타임: {runtime}\n  Python {info['python']} · equion {info['equion']} · numpy {info['numpy']} · "
          f"pandas {info['pandas']} · scipy {info['scipy']}\n  크기: Python 만 {mb(base)} → 패키지 설치 뒤 {mb(full)} → 뺀 뒤 {mb(info['bytes'])}"
          f" (파일 {info['files']}개) · {info['seconds']}초")
    return info


def find_iscc() -> Path | None:
    for base in (os.environ.get("LOCALAPPDATA", ""), os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", "")):
        for sub in ("Programs/Inno Setup 6/ISCC.exe", "Inno Setup 6/ISCC.exe"):
            exe = Path(base) / sub if base else None
            if exe and exe.is_file():
                return exe
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description="equion 설치 파일 만들기 (Windows)")
    ap.add_argument("--keep", action="store_true", help="런타임을 다시 만들지 않는다")
    ap.add_argument("--no-setup", action="store_true", help="런타임만 만들고 설치 파일은 만들지 않는다")
    ap.add_argument("--python", default="3.13", help="CPython 판(기본 3.13)")
    args = ap.parse_args()
    if sys.platform != "win32":
        print("설치 파일은 Windows 에서 만듭니다.", file=sys.stderr)
        return 3
    with open(ROOT / "pyproject.toml", "rb") as f:
        version = tomllib.load(f)["project"]["version"]
    out = DIST / "equion"
    if not (args.keep and (out / "runtime" / "python.exe").is_file()):
        build_runtime(out, args.python)
    if args.no_setup:
        return 0
    iscc = find_iscc()
    if iscc is None:
        print("Inno Setup 6 이 없습니다 — winget install JRSoftware.InnoSetup", file=sys.stderr)
        return 3
    run(iscc, "/Q", f"/DAppVersion={version}", f"/DSourceDir={out}", HERE / "equion.iss")
    setup = DIST / f"equion-{version}-setup.exe"
    print(f"설치 파일: {setup} ({mb(setup.stat().st_size)})")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
