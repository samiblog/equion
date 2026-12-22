"""만든 설치 파일을 이 PC 에서 시험한다 — 조용히 설치 → 쓰기 → 제거 (D70 F5).

    uv run python installer/smoke.py [installer/dist/equion-<판>-setup.exe]

- 설치 폴더는 임시 폴더, Lectern 설정 폴더도 임시 폴더(`LECTERN_CONFIG_DIR` — 설치 파일이 띄우는 등록 명령이 물려받는다)라
  이 PC 의 Lectern 등록은 건드리지 않는다.
- PATH 넣기도 시험한다: 사용자 PATH(HKCU\\Environment)를 먼저 적어 두고, 제거한 뒤 처음과 같은지 보고, 다르면 처음 값으로 되돌린다.
- 앱 ID 가 같아 Windows '설치된 앱'의 제거 항목이 이 PC 에 깔린 equion 의 것과 겹친다: 먼저 적어 두고 끝나면 되돌린다.
- 설치한 equion 은 저장소·가상환경 없이(격리 모드) 돈다 — 새 파일·추정·검사·작업 프로세스(Lectern 이 띄우는 그대로).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import tomllib
import winreg
from pathlib import Path

HERE = Path(__file__).resolve().parent
PASS: list[str] = []
FAIL: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    (PASS if ok else FAIL).append(name)
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + ("" if ok else f"\n         {detail[:600]}"), flush=True)


def user_path() -> tuple[str | None, int | None]:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
        try:
            v, t = winreg.QueryValueEx(k, "Path")
            return v, t
        except FileNotFoundError:
            return None, None


def set_user_path(value: str | None, kind: int | None) -> None:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE) as k:
        if value is None:
            try:
                winreg.DeleteValue(k, "Path")
            except FileNotFoundError:
                pass
        else:
            winreg.SetValueEx(k, "Path", 0, kind or winreg.REG_EXPAND_SZ, value)


def uninstall_key() -> str:
    """제거 항목의 자리 — equion.iss 의 AppId 에 Inno Setup 이 붙이는 꼬리(_is1)."""
    line = next(x for x in (HERE / "equion.iss").read_text(encoding="utf-8-sig").splitlines() if x.startswith("AppId="))
    return "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\" + line[len("AppId="):].strip().replace("{{", "{") + "_is1"


def read_key(path: str) -> list | None:
    """레지스트리 키(HKCU)의 값들 [(이름, 값, 종류)] — 키가 없으면 None."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k:
            return [winreg.EnumValue(k, i) for i in range(winreg.QueryInfoKey(k)[1])]
    except FileNotFoundError:
        return None


def restore_key(path: str, values: list | None) -> bool:
    """키를 적어 둔 값으로 — 처음과 달랐으면 True. 처음에 없던 키는 지운다."""
    if read_key(path) == values:
        return False
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
    except FileNotFoundError:
        pass
    if values is not None:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, path) as k:
            for name, value, kind in values:
                winreg.SetValueEx(k, name, 0, kind, value)
    return True


def clean_env(**extra) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("PYTHON", "VIRTUAL_ENV", "UV_"))}
    env.update(extra)
    return env


def run(cmd, cwd, env, inp=None, timeout=300):
    return subprocess.run(cmd, cwd=cwd, env=env, input=inp, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout)


def main() -> int:
    with open(HERE.parent / "pyproject.toml", "rb") as f:
        version = tomllib.load(f)["project"]["version"]
    setup = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "dist" / f"equion-{version}-setup.exe"
    if not setup.is_file():
        print(f"설치 파일이 없습니다: {setup} — 먼저 installer/build.py", file=sys.stderr)
        return 3
    print(f"설치 파일: {setup} ({setup.stat().st_size / 1024 / 1024:.0f}MB)")
    path0, kind0 = user_path()
    ukey = uninstall_key()
    uninst0 = read_key(ukey)
    with tempfile.TemporaryDirectory(prefix="equion-smoke-") as tmp:
        tmp = Path(tmp)
        app, cfg, work = tmp / "설치 폴더", tmp / "lectern-config", tmp / "작업"
        work.mkdir()
        env = clean_env(LECTERN_CONFIG_DIR=str(cfg))
        try:
            began = time.perf_counter()
            r = run([str(setup), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", f"/DIR={app}", "/TASKS=path,lectern",
                     f"/LOG={tmp / 'setup.log'}"], tmp, env, timeout=900)
            secs = time.perf_counter() - began
            check(f"S1 조용히 설치 ({secs:.0f}초)", r.returncode == 0 and (app / "runtime" / "python.exe").is_file()
                  and (app / "bin" / "equion.exe").is_file(), f"{r.returncode} {r.stdout} {r.stderr}")
            reg_file = cfg / "addons" / "equion.json"
            reg = json.loads(reg_file.read_text(encoding="utf-8")) if reg_file.is_file() else {}
            if not reg:
                log = tmp / "setup.log"
                print(log.read_text(encoding="utf-8", errors="replace")[-3000:] if log.is_file() else "(설치 기록 없음)")
            check("S2 Lectern 에 등록 — bin\\equion.exe 의 전체 경로와 판", Path(reg.get("exe", "")) == app / "bin" / "equion.exe"
                  and "args" not in reg and reg.get("version") == version, str(reg))
            p1, _ = user_path()
            check("S3 사용자 PATH 에 bin 하나", p1 is not None and sum(1 for x in p1.split(";") if x.rstrip("\\").lower() == str(app / "bin").lower()) == 1, str(p1)[-300:])

            eq = [str(app / "bin" / "equion.exe")]
            r = run([*eq, "--version"], work, env)
            check("S4 equion --version (bin\\equion.exe — 공백·한글이 든 설치 경로)", r.returncode == 0 and r.stdout.split()[:2] == ["equion", version], r.stdout + r.stderr)
            r = run([*eq, "new", "나라.equion", "--example", "macro_q"], work, env)
            check("S5 새 파일 — 예제 자료(패키지에 든 자료)", r.returncode == 0 and (work / "나라.equion").is_file(), r.stdout[-300:] + r.stderr[-300:])
            r = run([*eq, "나라.equion", "est", "eq_cp", "dlog(CP) c dlog(Y) dlog(CP(-1)) @inst dlog(G) dlog(X) dlog(CP(-1)) dlog(Y(-1))"], work, env)
            check("S6 추정(2SLS — numpy·scipy·pandas)", r.returncode == 0 and "eq_cp" in r.stdout, r.stdout[-300:] + r.stderr[-300:])
            r = run([*eq, "check", "나라.equion"], work, env)
            check("S7 검사", r.returncode == 0, r.stdout[-300:] + r.stderr[-300:])
            reqs = [{"id": 1, "op": "hello", "args": {"protocol": 1, "client": "smoke"}}, {"id": 2, "op": "outline", "args": {"path": "나라.equion"}},
                    {"id": 3, "op": "docs", "args": {}}, {"id": 4, "op": "bye"}]
            r = run([reg.get("exe", "python.exe"), *reg.get("args", []), "serve", "--stdio", str(work)], work, env,
                    inp="".join(json.dumps(q, ensure_ascii=False) + "\n" for q in reqs))
            lines = [json.loads(x) for x in r.stdout.splitlines() if x.strip()]
            ok = len(lines) >= 3 and lines[0].get("ready") and lines[1].get("ok") and lines[2].get("ok")
            check("S8 Lectern 이 띄우는 그대로 작업 프로세스 — 뜨기·hello·outline", bool(ok), r.stdout[:400] + r.stderr[-300:])
            got = lines[3].get("result", {}).get("docs", []) if len(lines) >= 4 and lines[3].get("ok") else []
            groups = [d.get("group") for d in got]
            check("S8b 설명서가 함께 설치됐다 — 작업 프로세스의 docs, 묶음 차례 화면 설명 10 · 따라하기 5 · 사용설명서 1 (휠의 help/docs, D73·D75)",
                  len(got) == 16 and groups == ["chapter"] * 10 + ["guide"] * 5 + ["manual"] and got[0].get("file") == "lectern-01-screen.md",
                  r.stdout[-300:] + r.stderr[-300:])
            check("S8c 등록의 스킬 자리 — 설치본의 SKILL.md (Lectern 설정 'AI 도구'의 Equion 스킬, D75)",
                  Path(reg.get("skill", "")).is_absolute() and (Path(reg.get("skill", "")) / "SKILL.md").is_file()
                  and str(Path(reg.get("skill", ""))).lower().startswith(str(app).lower()), str(reg.get("skill")))
            r = run([*eq, "lectern", "status", "--json"], work, env)
            st = json.loads(r.stdout) if r.returncode == 0 else {}
            check("S9 lectern status — 맞음", st.get("ok") is True, r.stdout[:300] + r.stderr[-300:])
            if reg:                                     # 옛 판의 등록이 남은 PC 에 등록 없이(기본) 다시 깔기 — 판만 맞춘다(D78)
                reg_file.write_text(json.dumps(dict(reg, version="0.12.0", protocol=2, tab="분석"), ensure_ascii=False), encoding="utf-8")
                r = run([str(setup), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", f"/DIR={app}", "/TASKS=path"], tmp, env, timeout=900)
                now = json.loads(reg_file.read_text(encoding="utf-8")) if reg_file.is_file() else {}
                check("S9c 등록을 고르지 않고 올려도 앞서의 등록은 새 판으로 — 탭 이름은 그대로", r.returncode == 0 and now.get("version") == version
                      and now.get("protocol") == reg.get("protocol") and now.get("tab") == "분석", str(now))
            bash = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Git" / "bin" / "bash.exe"
            if bash.is_file():
                r = run([str(bash), "-c", "equion --version"], work, dict(env, PATH=str(app / "bin") + os.pathsep + env.get("PATH", "")))
                check("S9b Git Bash(Claude Code 의 터미널)에서도 equion 으로 찾힌다", r.returncode == 0 and version in r.stdout, r.stdout + r.stderr)
            size = sum(f.stat().st_size for f in app.rglob("*") if f.is_file())
            print(f"  설치 크기 {size / 1024 / 1024:.0f}MB")

            unins = app / "unins000.exe"
            r = run([str(unins), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], tmp, env, timeout=300)
            deadline = time.time() + 180          # 제거 프로그램은 임시 폴더의 사본으로 다시 떠서 끝난다 — 끝날 때까지
            while time.time() < deadline and (unins.exists() or (app / "runtime").exists()):
                time.sleep(1)
            check("S10 조용히 제거 — 런타임·bin·제거 프로그램이 없다", not unins.exists() and not (app / "runtime").exists()
                  and not (app / "bin").exists(), str(list(app.rglob("*"))[:10]) if app.exists() else "")
            check("S11 제거하며 Lectern 등록도 지운다(이 설치의 것이라)", not reg_file.exists())
            p2, k2 = user_path()
            check("S12 사용자 PATH 가 설치 전과 같다", p2 == path0 or (p2 or "") == (path0 or ""), f"전 {str(path0)[-200:]} · 뒤 {str(p2)[-200:]}")
        finally:
            p, _ = user_path()
            if p != path0:
                set_user_path(path0, kind0)
                print("  (사용자 PATH 를 설치 전 값으로 되돌렸습니다)")
            if restore_key(ukey, uninst0):
                print("  (이 PC 에 깔린 equion 의 제거 항목을 되돌렸습니다)")
    print(f"\n{len(PASS)}/{len(PASS) + len(FAIL)} 통과")
    if FAIL:
        print("실패:", FAIL)
    return 1 if FAIL else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if sys.platform != "win32":
        print("설치 파일 시험은 Windows 에서.", file=sys.stderr)
        sys.exit(3)
    sys.exit(main())
