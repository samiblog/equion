#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""`equion convert` — 옛 저장 형식을 .equion 파일로 바꾼다(D69).

받는 것: 워크파일 폴더(.eqw/ · 옛 .mmw/), Work Table 번들(.wt/), 레거시 Work Table pickle(파일 — --allow-pickle 필요),
데이터 파일(xlsx/csv), .equion 파일. 결과는 .equion 파일(새이름에 확장자가 없으면 .equion을 붙인다 — `.eqw`로 끝나면 옛 폴더).
있는 파일·폴더는 덮지 않는다.
"""

import os

_DATA_EXTS = (".xlsx", ".xls", ".csv")


def convert(src: str, dst: str, allow_pickle: bool = False, name: str = None) -> str:
    from ..workfile import eqfile
    from ..workfile import output as _output
    from ..workfile.workfile import EXT, LEGACY_EXTS, _from_worktable, wfopen
    p = src.rstrip("/\\")
    if not os.path.exists(p) and not any(os.path.exists(p + ext) for ext in (eqfile.EXT, EXT, *LEGACY_EXTS, ".wt")):
        raise FileNotFoundError(f"없는 경로: {src}")
    out = dst.rstrip("/\\")
    if not out.lower().endswith((eqfile.EXT, EXT, *LEGACY_EXTS)):
        out += eqfile.EXT
    if os.path.exists(out):
        raise FileExistsError(f"{out}이(가) 이미 있습니다 — 덮지 않습니다. 다른 이름을 주거나 지운 뒤 다시 하세요")
    old = _output.verbose()
    _output.verbose(0)
    try:
        if os.path.isfile(p) and not p.lower().endswith((*_DATA_EXTS, eqfile.EXT)):
            wf = _from_worktable(p, name, allow_pickle=allow_pickle)     # 레거시 pickle
        else:
            wf = wfopen(p, name=name)
        wf._source = None                                                 # 새 파일 — 원본의 판 번호를 잇지 않는다
        out = wf.save(out)
    finally:
        _output.verbose(old)
    return out
