#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""객체의 종류 이름 — 목록의 묶음 · 창의 머리 · 표의 '종류' 칸이 이 표 하나를 쓴다 (0.15.0, D81).

종류의 이름은 영어로 적는다(Series · Equation · Model …). 할 일과 설명은 우리말이고, 종류가 무엇인지는 `MEANING` 의 한 줄이 우리말로 풀어 준다.
"""

from typing import Dict, Tuple

# (종류, 묶음의 이름, 하나의 이름, 뜻) — 사이드바에 보이는 차례
TABLE: Tuple[Tuple[str, str, str, str], ...] = (
    ("series", "Series", "Series", "시리즈 — 기간마다 값이 하나씩 있는 자료"),
    ("result", "Results", "Result", "풀이 결과 — 모형을 풀어 얻은 시리즈(변수 이름 뒤에 _0 · _1 …)"),
    ("group", "Group", "Group", "그룹 — 함께 보는 시리즈 묶음"),
    ("equation", "Equation", "Equation", "식 — 추정한 방정식 하나"),
    ("system", "System", "System", "시스템 — 함께 추정한 식 여럿(SUR · 3SLS · FIML)"),
    ("var", "VAR", "VAR", "벡터자기회귀 — 변수 여럿을 서로의 시차로 함께 추정한 것"),
    ("vecm", "VECM", "VECM", "벡터오차수정모형 — 공적분 관계를 둔 VAR"),
    ("model", "Model", "Model", "모형 — 식과 항등식을 묶어 함께 푸는 것"),
    ("scenario", "Scenario", "Scenario", "시나리오 — 모형에 준 충격 · 고정 · 외생 경로"),
    ("graph", "Graph", "Graph", "그래프 — 모양을 정해 둔 차트"),
    ("table", "Table", "Table", "표 — 값을 옮겨 둔 표"),
    ("text", "Text", "Text", "메모 — 글과 남겨 둔 분석 결과"),
)
SECTION: Dict[str, str] = {k: many for k, many, _, _ in TABLE}
LABEL: Dict[str, str] = {k: one for k, _, one, _ in TABLE}
MEANING: Dict[str, str] = {k: tip for k, _, _, tip in TABLE}


def label(kind: str) -> str:
    """종류의 이름.

    예
        >>> from equion.workfile.kinds import label
        >>> label("equation"), label("text")
        ('Equation', 'Text')
    """
    return LABEL.get(kind, kind)


__all__ = ["TABLE", "SECTION", "LABEL", "MEANING", "label"]
