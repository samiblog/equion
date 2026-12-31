#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_eqfile.py — .equion 파일(D69) 테스트.

실행: uv run python tests/test_eqfile.py   (종료코드 = 실패 수)

  A. 왕복: 자료·식(OLS·2SLS·NLS)·모형·시나리오·풀이 결과·그래프·표·메모·메타데이터·페이지·표본이 저장·열기를 거쳐 그대로(비트까지)
  B. 한 모양: 같은 내용이면 같은 글자 · 구역 차례 · 시리즈 한 줄 · UTF-8·LF·BOM 없음
  C. 숫자: 가장 짧은 표기로 되읽으면 같은 값 · 결측 null · ±무한 · 객체 안의 NaN
  D. 지문과 낡음: 자료·식이 바뀐 식 결과, 계수·자료가 바뀐 풀이 결과 — 관계없는 시리즈는 낡음이 아니다 · 손으로 고친 파일
  E. 함께 쓰기: revision · 읽은 뒤 다른 쪽이 고치면 ConflictError · force · 다른 워크파일로 덮지 않음 · 숨은 자물쇠 · 임시 파일 없음
  F. 형식 검사: 틀린 머리·값 길이·이름 겹침·모르는 객체·새 판·NaN 토큰
  G. 옛 형식과 명령줄: .eqw 그대로 · 기본 확장자 .equion · wfopen · convert · check(--strict·--json)
  H. 스키마 파일과 크기
  I. 그룹과 형식 판 2(D76): 그룹 왕복 · 그룹이 있을 때만 판 2(없으면 판 1 — 옛 equion 도 연다) · 판 1 파일 그대로 읽기 · 틀린 구성원 · 지우면 판 1로
  J. 모양을 정한 그래프와 형식 판 3(D77): 왕복 · 정한 것만 · 필요할 때만 판 3 · 모르는 칸 · 그릴 수 없는 모양
"""

import contextlib
import io
import json
import math
import os
import shutil
import sys
import tempfile
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("EQUION_UNDO", "0")                  # 사용자 폴더에 되돌리기용 내용을 남기지 않게
os.chdir(ROOT)

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import equion as eqn  # noqa: E402
from equion.cli import main as cli  # noqa: E402
from equion.workfile import eqfile  # noqa: E402

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f"  — {detail}" if detail else ""))


def run(args, where=None):
    out, err = io.StringIO(), io.StringIO()
    old = os.getcwd()
    os.chdir(where or old)
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli(list(args))
    finally:
        os.chdir(old)
    return code, out.getvalue(), err.getvalue()


def raises(fn, exc, text=""):
    try:
        fn()
    except exc as e:
        return text in str(e)
    except Exception:  # noqa: BLE001
        return False
    return False


def same_frame(a: pd.DataFrame, b: pd.DataFrame) -> bool:
    if list(a.columns) != list(b.columns) or len(a) != len(b) or not (a.index == b.index).all():
        return False
    x, y = a.to_numpy(dtype=float), b.to_numpy(dtype=float)
    return bool(np.array_equal(x, y, equal_nan=True))


def build_workfile():
    wf = eqn.datasets.load("toy_q")
    wf.smpl("1971Q1", "2019Q4")
    wf.meta("CN", unit="조원", desc="민간소비")
    wf.genr("YD = Y - G")
    eq_i = wf.equation("eq_i").ls("I c Y(-1) R")
    eq_cn = wf.equation("eq_cn").tsls("CN c Y CN(-1) @inst G R CN(-1) Y(-1)")
    wf.equation("eq_nl").nls("CN = c(1) + c(2)*YD^c(3)", start=[1, 0.5, 1])
    m = wf.model("m_toy").merge(eq_i, eq_cn).append("Y = CN + I + G")
    hi = m.scenario("high_g", alias="_1")
    hi.override("G", wf["G"] * 1.1)
    m.solve("2010Q1", "2019Q4", scenario="baseline")
    m.solve("2010Q1", "2019Q4", scenario="high_g")
    wf.graph("g_y", ["Y", "Y_0"], title="국민소득")
    wf.table("t_small", pd.DataFrame({"a": [1.0, 2.5], "b": [float("nan"), 3.0]}), title="작은 표")
    wf.text("memo", "# 메모\n\n소비함수는 2SLS로 추정했다.")
    wf.page("annual", "A")
    wf.title = "소비함수와 작은 모형"
    wf.note = "toy_q 예제 자료로 추정하고 푼다"
    return wf


def main():
    t0 = time.time()
    tmp = tempfile.mkdtemp(prefix="eqn-eqfile-")
    old_verbose = eqn.verbose()
    eqn.verbose(0)
    try:
        return _main(tmp, t0)
    finally:
        eqn.verbose(old_verbose)
        shutil.rmtree(tmp, ignore_errors=True)


def _main(tmp, t0):
    wf = build_workfile()
    path = os.path.join(tmp, "toy.equion")

    print("\n== A. 왕복 ==")
    out = wf.save(path)
    check("A1 저장하면 .equion 파일 하나(폴더가 아니다)", os.path.abspath(out) == os.path.abspath(path) and os.path.isfile(path))
    w2 = eqn.wfopen(path)
    check("A2 시리즈가 비트까지 같다(결측 포함)", same_frame(wf.data, w2.data), f"{list(w2.data.columns)}")
    check("A3 주기·표본·이름·제목·메모", (w2.freq, w2.smpl(), w2.name, w2.title, w2.note) ==
          ("Q", ("1971Q1", "2019Q4"), "toy_q", "소비함수와 작은 모형", "toy_q 예제 자료로 추정하고 푼다"))
    ok = all(np.array_equal(wf.obj(n).coefs.to_numpy(), w2.obj(n).coefs.to_numpy()) for n in ("eq_i", "eq_cn", "eq_nl"))
    check("A4 식 셋(OLS·2SLS·NLS)의 계수가 같다 — 재추정 없이", ok)
    r1, r2 = wf.obj("eq_cn").eq.residuals, w2.obj("eq_cn").eq.residuals
    check("A5 잔차가 같다", np.array_equal(r1.to_numpy(), r2.to_numpy()) and (r1.index == r2.index).all())
    s1, s2 = wf.obj("eq_cn").stats, w2.obj("eq_cn").stats
    check("A6 통계가 같다(NaN 값도)", all((a == b) or (isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b))
                                         for a, b in ((s1[k], s2.get(k)) for k in s1 if isinstance(s1[k], (int, float)))))
    m2 = w2.obj("m_toy")
    check("A7 모형·시나리오(override)·결과 시리즈 표시", sorted(m2._scenarios) == ["baseline", "high_g"]
          and set(w2._results) == set(wf._results) and "y_1" in w2._results)
    r = m2.solve("2010Q1", "2019Q4", scenario="high_g")
    check("A8 연 파일에서 다시 풀어도 같은 해", np.allclose(w2["Y_1"].dropna().to_numpy(), wf["Y_1"].dropna().to_numpy(), rtol=0, atol=1e-12)
          and r.counts()["ok"] == 40)
    check("A9 그래프·표·메모", w2.obj("g_y").series == ["Y", "Y_0"] and w2.obj("t_small").frame.shape == (2, 2)
          and w2.obj("memo").md.startswith("# 메모"))
    check("A10 메타데이터·페이지", w2.meta("CN").get("unit") == "조원" and list(w2._pages) == ["annual"]
          and w2._pages["annual"].freq == "A")

    print("\n== B. 한 모양 ==")
    t = "2026-12-20T10:00:00+09:00"
    a = eqfile.dumps(eqfile.to_document(wf, revision=3, created=t, modified=t))
    b = eqfile.dumps(eqfile.to_document(w2, revision=3, created=t, modified=t))
    check("B1 같은 내용이면 같은 글자(저장·열기를 거친 것과 견줘도)", a == b, f"{len(a)} vs {len(b)}")
    raw = open(path, "rb").read()
    check("B2 UTF-8 · LF · BOM 없음 · 끝에 줄바꿈", not raw.startswith(b"\xef\xbb\xbf") and b"\r\n" not in raw and raw.endswith(b"\n"))
    doc = json.loads(raw)
    keys = list(doc)
    check("B3 구역 차례: 머리 → workfile → objects → log → series → residuals → pages",
          keys == ["format", "format_version", "revision", "written_by", "created", "modified", "title", "note",
                   "workfile", "objects", "log", "series", "residuals", "pages"], f"{keys}")
    lines = raw.decode("utf-8").splitlines()
    vline = [ln for ln in lines if ln.strip().startswith('"values": [')]
    check("B4 시리즈 하나의 값은 한 줄", len(vline) >= len(wf.data.columns) and all(ln.rstrip().endswith(("]", "],")) for ln in vline))
    head = raw[:2000].decode("utf-8", errors="replace")
    check("B5 앞부분만 읽어도 무엇인지 — 머리와 워크파일이 처음 2000바이트 안", '"workfile"' in head and '"title"' in head)

    print("\n== C. 숫자 ==")
    tricky = [0.1 + 0.2, 1e-300, 5e-324, 1 / 3, -2.5e17, 123456789.123456789, 0.0, -0.0, float("nan"), float("inf"), float("-inf")]
    enc = eqfile.encode_values(tricky)
    dec = eqfile.decode_values(json.loads(json.dumps(enc)), len(tricky))
    check("C1 되읽으면 같은 값(비트) · 결측 null · ±무한 글", np.array_equal(np.asarray(tricky), dec, equal_nan=True)
          and enc[8] is None and enc[9] == "Infinity" and enc[10] == "-Infinity", f"{enc}")
    check("C2 가장 짧은 표기(repr)", json.dumps(enc[0]) == repr(0.1 + 0.2) and json.dumps(enc[3]) == repr(1 / 3))
    p = eqfile._plain({"x": float("nan"), "y": [1.0, float("-inf")], "z": np.float64(2.0), "n": np.int64(3)})
    check("C3 객체 안의 NaN·무한은 {\"$float\": …}, numpy 값은 파이썬 값 — 되돌리면 같다",
          p == {"x": {"$float": "NaN"}, "y": [1.0, {"$float": "-Infinity"}], "z": 2.0, "n": 3}
          and math.isnan(eqfile._unplain(p)["x"]) and eqfile._unplain(p)["y"][1] == float("-inf"))
    check("C4 표준 JSON — NaN·Infinity 토큰이 없다", "NaN" not in raw.decode("utf-8").replace('"NaN"', "")
          and "Infinity" not in raw.decode("utf-8").replace('"Infinity"', "").replace('"-Infinity"', ""))

    print("\n== D. 지문과 낡음 ==")
    w3 = eqn.wfopen(path)
    check("D1 연 그대로는 낡은 결과가 없다", eqfile.stale(w3) == [], f"{eqfile.stale(w3)}")
    w3["G"] = w3["G"] * 1.0001
    st = {(x["object"], x["kind"]) for x in eqfile.stale(w3)}
    check("D2 G가 바뀌면 G를 쓰는 식(eq_cn의 도구변수)과 풀이가 낡음 — G를 쓰지 않는 eq_i는 아니다",
          ("eq_cn", "equation") in st and ("m_toy", "solution") in st and ("eq_i", "equation") not in st, f"{st}")
    w4 = eqn.wfopen(path)
    w4["T_OTHER"] = 1.0
    check("D3 관계없는 새 시리즈는 낡음이 아니다", eqfile.stale(w4) == [])
    w4.equation("eq_i").ls("I c Y(-1) R YD")
    st = {(x["object"], x["kind"], x.get("scenario")) for x in eqfile.stale(w4)}
    check("D4 식을 다시 추정하면 그 식은 새 지문, 그 식을 쓰는 풀이는 낡음(시나리오마다)",
          ("eq_i", "equation", None) not in st and ("m_toy", "solution", "baseline") in st and ("m_toy", "solution", "high_g") in st, f"{st}")
    w4.obj("m_toy").solve("2010Q1", "2019Q4", scenario="baseline")
    st = {(x["object"], x.get("scenario")) for x in eqfile.stale(w4)}
    check("D5 다시 풀면 그 시나리오는 맞다(다른 시나리오는 낡은 채)", ("m_toy", "baseline") not in st and ("m_toy", "high_g") in st, f"{st}")
    hand = json.loads(open(path, encoding="utf-8").read())
    for o in hand["objects"]:
        if o["name"] == "eq_i":
            o["spec"] = "I c Y(-1)"
    for s in hand["series"]:
        if s["name"] == "R":
            s["values"][-1] = (s["values"][-1] or 0) + 1
    hp = os.path.join(tmp, "hand.equion")
    with open(hp, "w", encoding="utf-8") as f:
        f.write(json.dumps(hand, ensure_ascii=False))
    w5 = eqn.wfopen(hp)
    st = {x["object"] for x in eqfile.stale(w5)}
    check("D6 손으로 고친 파일(식 글·자료 값) — 열 수 있고, 고친 것에 닿는 결과가 낡음", "eq_i" in st and "m_toy" in st, f"{st}")

    print("\n== E. 함께 쓰기 ==")
    ep = os.path.join(tmp, "share.equion")
    wf.save(ep, force=True)
    created = json.loads(open(ep, encoding="utf-8").read())["created"]
    check("E1 처음 쓰면 revision 1 · 숨은 자물쇠 파일", eqfile.current_revision(ep) == 1
          and os.path.basename(eqfile.lock_path(ep)) == ".share.equion.lock" and os.path.isfile(eqfile.lock_path(ep)))
    A, B = eqn.wfopen(ep), eqn.wfopen(ep)
    A["NEW_A"] = 1.0
    time.sleep(1.1)
    A.save(ep)
    doc2 = json.loads(open(ep, encoding="utf-8").read())
    check("E2 같은 파일을 다시 쓰면 revision이 오른다(만든 때는 그대로, 고친 때는 새로)", eqfile.current_revision(ep) == 2
          and doc2["created"] == created and doc2["modified"] != created)
    B["NEW_B"] = 2.0
    check("E3 읽은 뒤 다른 쪽이 고쳤으면 덮지 않는다(ConflictError — 판 번호와 함께)",
          raises(lambda: B.save(ep), eqfile.ConflictError, "다른 쪽이 고쳤습니다") and "NEW_A" in eqn.wfopen(ep).data.columns)
    B.save(ep, force=True)
    check("E4 force면 덮는다", "NEW_B" in eqn.wfopen(ep).data.columns and eqfile.current_revision(ep) == 3)
    C = eqn.wfopen(ep)
    other = eqn.datasets.load("toy_a")
    other.save(ep)
    doc5 = json.loads(open(ep, encoding="utf-8").read())
    check("E5 다른 워크파일로 저장하면 덮어쓰고 revision·만든 때는 이어진다 — 그 파일을 열어 둔 쪽은 ConflictError",
          doc5["revision"] == 4 and doc5["created"] == created and doc5["workfile"]["freq"] == "A"
          and raises(lambda: C.save(ep), eqfile.ConflictError, "다른 쪽이 고쳤습니다"), f"{doc5['revision']}")
    left = [n for n in os.listdir(tmp) if n.endswith(".tmp-equion")]
    check("E6 임시 파일이 남지 않는다", not left, f"{left}")
    # 다른 프로세스가 쥔 자물쇠는 잠깐 기다린 뒤 알린다
    import subprocess
    code = ("import sys,time; sys.path.insert(0, %r); from equion.workfile import eqfile\n"
            "with eqfile.locked(%r):\n    print('held', flush=True); time.sleep(4)\n") % (ROOT, ep)
    proc = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)
    proc.stdout.readline()
    before = eqfile.current_revision(ep)
    t1 = time.time()
    got = raises(lambda: _write_wait(ep, 0.5), Exception, "고치는 중")
    waited = time.time() - t1
    proc.wait()
    check("E7 다른 프로세스가 쥐고 있으면 기다린 뒤 '고치는 중'(아무것도 바꾸지 않음)",
          got and waited < 3 and eqfile.current_revision(ep) == before, f"{got} {waited:.1f}초")

    print("\n== F. 형식 검사 ==")
    good = json.loads(open(path, encoding="utf-8").read())
    check("F1 저장한 파일은 문제가 없다", eqfile.check_document(good) == [], f"{eqfile.check_document(good)[:3]}")
    bad = json.loads(json.dumps(good))
    bad["series"][0]["values"] = bad["series"][0]["values"][:-1]
    check("F2 값 길이가 기간 수와 다르면", any("기간 수" in x for x in eqfile.check_document(bad)))
    bad = json.loads(json.dumps(good))
    bad["series"].append(dict(bad["series"][0], name=bad["series"][0]["name"].lower()))
    check("F3 대소문자만 다른 시리즈 이름", any("두 번" in x for x in eqfile.check_document(bad)))
    bad = json.loads(json.dumps(good))
    bad["objects"].append({"type": "equation", "name": "CN", "spec": "CN c Y"})
    bad["objects"].append({"type": "spaceship", "name": "x"})
    probs = eqfile.check_document(bad)
    check("F4 시리즈와 같은 객체 이름 · 모르는 객체 종류", any("시리즈 이름과 같습니다" in x for x in probs) and any("type이" in x for x in probs))
    check("F5 머리가 틀리면 열지 않는다(.equion이 아님·새 판·JSON 아님·NaN 토큰)",
          raises(lambda: eqfile.loads('{"format": "other"}'), eqfile.EquionFileError, ".equion 파일이 아닙니다")
          and raises(lambda: eqfile.loads('{"format": "equion", "format_version": 99}'), eqfile.EquionFileError, "새것")
          and raises(lambda: eqfile.loads("{not json"), eqfile.EquionFileError, "JSON이 아닙니다")
          and raises(lambda: eqfile.loads('{"format": "equion", "format_version": 1, "x": NaN}'), eqfile.EquionFileError, "JSON"))
    bp = os.path.join(tmp, "bad.equion")
    bad = json.loads(json.dumps(good))
    bad["series"][0]["values"][3] = "abc"
    with open(bp, "w", encoding="utf-8") as f:
        json.dump(bad, f)
    check("F6 숫자가 아닌 값이 든 파일은 열 때 어디가 틀렸는지 알린다", raises(lambda: eqn.wfopen(bp), eqfile.EquionFileError, "4번째 값"))
    obj_bad = json.loads(json.dumps(good))
    for o in obj_bad["objects"]:
        if o["name"] == "eq_nl":
            o["saved"]["regression_results"]["coefficients"] = {}
    op = os.path.join(tmp, "objbad.equion")
    with open(op, "w", encoding="utf-8") as f:
        json.dump(obj_bad, f)
    w6 = eqn.wfopen(op)
    check("F7 망가진 객체 하나는 건너뛰고 나머지는 연다", "eq_nl" not in w6._objects and "eq_cn" in w6._objects)

    print("\n== G. 옛 형식과 명령줄 ==")
    old = wf.save(os.path.join(tmp, "old.eqw"))
    check("G1 .eqw로 끝나면 옛 폴더 형식 그대로", os.path.isdir(old) and os.path.isfile(os.path.join(old, "workfile.json"))
          and same_frame(eqn.wfopen(old).data, wf.data))
    cwd = os.getcwd()
    os.chdir(tmp)
    try:
        small = eqn.datasets.load("toy_a")
        p1 = small.save()
    finally:
        os.chdir(cwd)
    check("G2 확장자를 주지 않으면 .equion", p1.endswith("toy_a.equion") and os.path.isfile(os.path.join(tmp, "toy_a.equion")))
    code, outp, err = run(["convert", old, os.path.join(tmp, "conv")])
    check("G3 equion convert 옛.eqw 새이름 → 새이름.equion", code == 0 and os.path.isfile(os.path.join(tmp, "conv.equion"))
          and same_frame(eqn.wfopen(os.path.join(tmp, "conv.equion")).data, wf.data), outp + err)
    code, outp, err = run(["convert", old, os.path.join(tmp, "conv.equion")])
    check("G4 convert는 있는 파일을 덮지 않는다(3)", code == 3 and "이미 있습니다" in err, err)
    code, outp, _ = run(["check", path])
    check("G5 equion check 파일.equion — 문제 없음(0)", code == 0 and "문제 없음" in outp, outp)
    code, outp, _ = run(["check", hp, "--json"])
    res = json.loads(outp)
    check("G6 check --json: 낡은 결과는 알리되 0 · --strict면 3", code == 0 and res["ok"] and res["stale"]
          and run(["check", hp, "--strict"])[0] == 3, outp[:300])
    code, outp, err = run(["check", bp])
    check("G7 check: 형식이 틀리면 3", code == 3 and "4번째 값" in (outp + err), outp + err)

    print("\n== H. 스키마 파일과 크기 ==")
    schema = json.loads(open(eqfile.SCHEMA_FILE, encoding="utf-8").read())
    types = schema["$defs"]["object"]["properties"]["type"]["enum"]
    check("H1 스키마는 JSON이고 객체 종류가 코드와 같다", tuple(types) == eqfile.OBJECT_TYPES
          and schema["properties"]["format"]["const"] == eqfile.FORMAT)
    from equion.workfile.workfile import _from_frame
    rng = np.random.default_rng(0)
    idx = eqn.wfcreate("big", "Q", "1970Q1", "2019Q4").data.index
    vals = rng.standard_normal((len(idx), 2000)).cumsum(axis=0)
    big = _from_frame(pd.DataFrame(vals, index=idx, columns=[f"S{k:04d}" for k in range(2000)]), "Q", "big", check=False)
    bpath = os.path.join(tmp, "big.equion")
    t1 = time.time()
    big.save(bpath)
    t_w = time.time() - t1
    t1 = time.time()
    back = eqn.wfopen(bpath)
    t_r = time.time() - t1
    mb = os.path.getsize(bpath) / 1e6
    check("H2 시리즈 2,000 × 200기 — 쓰기·읽기 각 10초 안, 비트까지 같다", t_w < 10 and t_r < 10 and same_frame(big.data, back.data),
          f"쓰기 {t_w:.1f}초 · 읽기 {t_r:.1f}초 · {mb:.1f}MB")

    print("\n== I. 그룹과 형식 판 2 (D76) ==")
    gw = eqn.datasets.load("toy_q")
    gp = os.path.join(tmp, "grp.equion")
    gw.save(gp)
    d1 = json.load(open(gp, encoding="utf-8"))
    g = gw.group("g_dem", "CN", ["I", "dlog(Y)"])
    gw.save(gp)
    d2 = json.load(open(gp, encoding="utf-8"))
    back = eqn.wfopen(gp)
    bg = back._objects.get("g_dem")
    check("I1 그룹 — 구성원(식 포함·목록 펴기)이 저장·열기를 거쳐 그대로 · 값은 그때 계산",
          g.members == ["CN", "I", "dlog(Y)"] and bg is not None and bg.kind == "group" and bg.members == g.members
          and same_frame(bg.frame(), g.frame()), f"{getattr(bg, 'members', None)}")
    check("I2 형식 판 — 그룹이 없으면 1(옛 equion 도 연다) · 그룹이 있으면 2", d1["format_version"] == 1 and d2["format_version"] == 2
          and eqfile.FORMAT_VERSION == 4 and {"type": "group", "name": "g_dem", "members": ["CN", "I", "dlog(Y)"]} in d2["objects"],
          f"{d1['format_version']} {d2['format_version']}")
    check("I3 판 1 파일은 그대로 읽는다 · 모르는 판은 '새것'", eqn.wfopen(os.path.join(tmp, "toy_a.equion")) is not None
          and raises(lambda: eqfile.loads(json.dumps(dict(d2, format_version=eqfile.FORMAT_VERSION + 1))), eqfile.EquionFileError, "새것"))
    bad = json.loads(json.dumps(d2))
    for o in bad["objects"]:
        if o["type"] == "group":
            o["members"] = []
    check("I4 형식 검사 — 구성원이 빈 그룹", any("members" in x for x in eqfile.check_document(bad)), f"{eqfile.check_document(bad)}")
    check("I5 같은 구성원이 두 번 · 없는 시리즈 · 다른 객체 이름 — 오류",
          raises(lambda: gw.group("g2", "CN", "cn"), ValueError) and raises(lambda: gw.group("g3", "CN", "NOPE"), ValueError)
          and raises(lambda: gw.group("g4"), ValueError))
    gw.delete("g_dem")
    gw.save(gp)
    check("I6 그룹을 지우면 다시 판 1", json.load(open(gp, encoding="utf-8"))["format_version"] == 1)
    schema = json.loads(open(eqfile.SCHEMA_FILE, encoding="utf-8").read())
    check("I7 스키마 — 판 1~4 · group 객체의 members", schema["properties"]["format_version"]["maximum"] == eqfile.FORMAT_VERSION
          and "members" in schema["$defs"]["object"]["properties"])

    print("\n== J. 모양을 정한 그래프와 형식 판 3 (D77) ==")
    jw = eqn.datasets.load("toy_q")
    jp = os.path.join(tmp, "look.equion")

    def saved():
        jw.save(jp)
        return json.load(open(jp, encoding="utf-8"))
    jw.graph("g_old", "Y CN")
    jw.graph("g_bar", "I G", kind="bar")
    j1 = saved()
    look = {"transform": "yoy", "set": {"r": {"axis": "right", "transform": "level"}}, "left": {"title": "%", "range": [None, 10]},
            "lines": [{"at": "2008q4", "text": "위기"}, {"value": 0}], "forecast": "2015Q1", "legend": "top"}
    g = jw.graph("g_y", "Y CN R", look=look)
    j2 = saved()
    back = eqn.wfopen(jp)._objects["g_y"]
    check("J1 모양이 저장·열기를 거쳐 그대로 — 이름·기간은 파일의 표기로", back.look == g.look and list(g.look["set"]) == ["R"]
          and g.look["lines"] == [{"at": "2008Q4", "text": "위기"}, {"value": 0.0, "axis": "left"}] and back.plot() == g.plot(), f"{back.look}")
    check("J2 형식 판 — 예전 그래프(선·막대)만 있으면 1, 모양을 정한 그래프가 있으면 3 · 문서에는 정한 것만",
          j1["format_version"] == 1 and all("look" not in o for o in j1["objects"]) and j2["format_version"] == 3
          and next(o for o in j2["objects"] if o["name"] == "g_y")["look"] == g.look, f"{j1['format_version']} {j2['format_version']}")
    jw.delete("g_y")
    v0 = saved()["format_version"]
    jw.graph("g_a", "Y", kind="area")
    check("J3 지우면 다시 1 · 새 종류(영역·점)도 3", v0 == 1 and saved()["format_version"] == 3)
    page = json.loads(json.dumps(j2))
    for o in page["objects"]:
        if o["name"] == "g_y":
            o["look"]["색"] = "빨강"
    with open(jp, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(page, ensure_ascii=False))
    odd = {"글": "yoy", "꼴": {"set": ["R"]}, "안쪽": {"set": {"R": "right"}}, "범위": {"left": {"range": [0]}}, "선": {"lines": ["2008Q4"]}}
    check("J4 손으로 고쳐 모르는 모양 칸이 든 파일 — 어느 그래프의 무엇인지 짚고 열지 않는다(말없이 버리고 다시 쓰지 않게)",
          raises(lambda: eqn.wfopen(jp), eqfile.EquionFileError, "g_y") and any("색" in x for x in eqfile.check_document(page))
          and all(raises(lambda v=v: jw.graph("g_odd", "Y R", look=v), ValueError) for v in odd.values()), f"{eqfile.check_document(page)}")
    bads = [({"transform": "sqrt"}, "sqrt"), ({"set": {"NOPE": {"axis": "right"}}}, "NOPE"), ({"left": {"scale": "log"}, "transform": "diff"}, "로그"),
            ({"left": {"range": [5, 1]}}, "작아야"), ({"lines": [{"value": 1, "axis": "right"}]}, "오른쪽"), ({"forecast": "2050Q1"}, "전망"),
            ({"transform": "index", "base": "1900Q1"}, "기준"), ({"legend": "안쪽"}, "범례"), ({"colour": 1}, "colour")]
    check("J5 그릴 수 없는 모양은 만들 때 까닭과 함께 — 그래프는 생기지 않는다",
          all(raises(lambda k=k: jw.graph("g_bad", "Y", look=k), ValueError, m) for k, m in bads) and "g_bad" not in jw._objects)

    _joint_section(tmp)
    print(f"\n결과: {len(PASS)}/{len(PASS) + len(FAIL)} 통과 ({time.time() - t0:.1f}초)")
    if FAIL:
        print("실패:\n  " + "\n  ".join(FAIL))
    return len(FAIL)


def _joint_section(tmp):
    """K — 함께 추정한 것(시스템 · VAR · VECM)과 그것에서 나온 식, 형식 판 4 (0.15.0, D81)"""
    kp, k2 = os.path.join(tmp, "joint.equion"), os.path.join(tmp, "joint2.equion")
    kw = eqn.datasets.load("toy_q")
    kw.smpl("1980Q1", "2015Q4")
    v = kw.var("v1", ["dlog(Y)", "R"], lags=2, trend="ct")
    k = kw.vecm("k1", ["RL", "R"], lags_diff=2, rank=1)
    s = kw.system("s1")
    s.append("I c Y(-1) R", "CN c Y CN(-1)")
    s.sur()
    e = kw.ecm("e1", "log(CN)", ["log(Y)"], lags=1)
    kw.model("mod_a").merge("v1", e.shortrun)
    kw.model("mod_b").merge("k1", "s1")
    kw.save(kp)
    d = json.load(open(kp, encoding="utf-8"))
    by = {o["name"]: o for o in d["objects"]}
    check("K1 형식 판 4 — 표본 · 지문 · 추정에 쓴 자료, 나온 식에는 어디서 나왔는지", d["format_version"] == 4 and by["v1"]["smpl"] == ["1980Q1", "2015Q4"] and by["v1"]["inputs"]
          and by["v1_eq1"]["origin"] == {"object": "v1", "series": "dlog(Y)"} and by["e1"]["origin"]["object"] == "e1_lr" and by["e1"]["origin"]["ecm"]["lags"] == 1
          and eqfile.check_document(d) == [], f"{eqfile.check_document(d)}")
    b = eqn.wfopen(kp)
    b.smpl("@all")
    b["R"] = b["R"] * 1.1
    b.save(k2)
    c = eqn.wfopen(k2)
    st = {x["object"]: x["kind"] for x in eqfile.stale(c)}
    check("K2 자료와 파일의 표본을 바꾸고 다시 열어도 결과는 그대로 — 말없이 다시 추정하지 않는다", c.obj("v1").coefs.equals(v.coefs) and c.obj("k1").beta.equals(k.beta)
          and np.array_equal(c.obj("s1").coefs.to_numpy(), s.coefs.to_numpy()) and np.array_equal(c.obj("s1").stderrs.to_numpy(), s.stderrs.to_numpy())
          and c.obj("v1").sample == v.sample)
    check("K3 그리고 낡은 것으로 보인다 — 함께 추정한 것과 거기서 나온 식", st.get("v1") == "var" and st.get("k1") == "vecm" and st.get("s1") == "system" and st.get("v1_eq2") == "equation"
          and st.get("s1_i") == "equation" and "e1" not in st, f"{st}")
    r = c.refresh()
    w = eqn.datasets.load("toy_q")
    w["R"] = w["R"] * 1.1
    w.smpl("1980Q1", "2015Q4")
    v9 = w.var("v9", ["dlog(Y)", "R"], lags=2, trend="ct")
    k9 = w.vecm("k9", ["RL", "R"], lags_diff=2, rank=1)
    res = c.obj("v1_eq2").resid.dropna()
    check("K4 다시 계산은 처음의 표본으로 — 새로 추정한 것과 같고, 나온 식의 잔차가 VAR 의 잔차", np.array_equal(c.obj("v1").coefs.to_numpy(), v9.coefs.to_numpy())
          and np.array_equal(c.obj("k1").alpha.to_numpy(), k9.alpha.to_numpy()) and not eqfile.stale(c) and not r.failed
          and np.allclose(res.loc[v9.resid.index], v9.resid["R"], atol=1e-10) and {x["object"]: x["equations"] for x in r.done}["v1"] == ["v1_eq1", "v1_eq2"], f"{r.failed} {eqfile.stale(c)}")
    c["Y"] = c["Y"] * (1 + 0.01 * np.sin(np.arange(len(c.index))))
    spec0 = c.obj("e1").spec
    c.refresh()
    lr = c.obj("e1_lr").coefs
    check("K5 두 단계 오차수정모형 — 장기식을 다시 추정하면 단기식 속의 장기 계수도 새 값으로", c.obj("e1").spec != spec0 and repr(float(lr["log(Y)"])) in c.obj("e1").spec
          and abs(c.ecm("e2", "log(CN)", ["log(Y)"], lags=1).adjustment["계수"]) > 0 and not eqfile.stale(c))
    hand = eqn.wfopen(kp)
    hand.obj("e1_lr").ls("log(CN) c log(Y) R")
    check("K6 장기식을 손으로 고치면 단기식이 낡은 것으로", any(x["object"] == "e1" for x in eqfile.stale(hand)), f"{eqfile.stale(hand)}")
    hand.obj("v1_eq1").ls("dlog(Y) c R")
    hand.delete("v1")
    check("K7 나온 식을 손으로 다시 추정하면 보통 식이 되고, 원래 것을 지우면 모형이 쓰는 식은 남는다", hand.obj("v1_eq1").origin is None and hand.obj("v1_eq1").method == "ols"
          and hand.obj("v1_eq2").origin is None and not any(x["object"].startswith("v1") for x in eqfile.stale(hand)))

    old = json.loads(json.dumps(d))                      # 0.14 까지의 파일 — 어디서 나왔는지도 자료도 적지 않았다
    old["format_version"] = 1
    for o in old["objects"]:
        o.pop("origin", None)
        if o["type"] in ("system", "var", "vecm"):
            for x in ("smpl", "inputs", "sample", "data", "fit"):
                o.pop(x, None)
    op = os.path.join(tmp, "joint_old.equion")
    json.dump(old, open(op, "w", encoding="utf-8"), ensure_ascii=False)
    z = eqn.wfopen(op)
    check("K8 0.14 까지의 파일 — 그때처럼 지금 표본으로 추정하고, 이름과 꼴이 맞는 식을 이어 준다", z.obj("v1").coefs.equals(v.coefs) and z.obj("v1_eq1").origin == {"object": "v1", "series": "dlog(Y)"}
          and z.obj("k1_eq2").origin["object"] == "k1" and z.obj("e1").origin["ecm"]["lags"] == 1 and not eqfile.stale(z), f"{eqfile.stale(z)}")
    z["R"] = z["R"] * 1.1
    z.refresh()
    check("K9 옛 파일도 다시 계산하면 모형 속의 식까지", np.array_equal(z.obj("v1").coefs.to_numpy(), v9.coefs.to_numpy()) and not eqfile.stale(z)
          and abs(z.obj("v1_eq2").coefs["(R).t(-1)"] - v9.coefs.loc["R(-1)", "R"]) < 1e-12)

    def broken(fn):
        x = json.loads(json.dumps(d))
        fn({o["name"]: o for o in x["objects"]})
        return eqfile.check_document(x)

    odd = {"자료의 길이": lambda o: o["v1"]["data"][0].pop(), "표본": lambda o: o["v1"].update(sample={"start": "엉뚱"}), "나온 곳": lambda o: o["v1_eq1"].update(origin="v1")}
    check("K10 손으로 고쳐 앞뒤가 맞지 않는 파일은 어디가 틀렸는지 짚는다", all(broken(fn) for fn in odd.values()), str({k: broken(fn)[:1] for k, fn in odd.items()}))
    m = kw.model("mod_c").merge("v1")
    m.drop("v1")
    check("K11 모형에서 이름 하나로 빼기 — VAR 의 식 모두", m._eq_names == [] and kw.obj("v1").equations and raises(lambda: m.drop("v1"), KeyError))
    kw.model("mod_a").solve(start="2000Q1", end="2002Q4")
    kw.save(kp)
    eqn.wfopen(kp).save(k2)
    x1, x2 = (json.load(open(p, encoding="utf-8")) for p in (kp, k2))
    check("K12 열고 다시 저장해도 객체는 글자까지 같다", x1["objects"] == x2["objects"] and x1["format_version"] == 4)


def _write_wait(path, wait):
    """자물쇠를 짧게 기다리며 쓴다 — 다른 프로세스가 쥐고 있으면 '고치는 중'."""
    from equion.work import lock
    old = os.environ.get(lock.TIMEOUT_ENV)
    os.environ[lock.TIMEOUT_ENV] = str(wait)
    try:
        eqfile.write(eqn.wfopen(path), path)
    finally:
        if old is None:
            os.environ.pop(lock.TIMEOUT_ENV, None)
        else:
            os.environ[lock.TIMEOUT_ENV] = old


def test_suite():
    """pytest 진입점 — 이 파일의 검사 묶음 전체(하나라도 실패하면 실패). `python tests/test_eqfile.py`와 같은 검사."""
    assert main() == 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        sys.exit(99)
