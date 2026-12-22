#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""진행과 멈춤 — 오래 걸리는 계산이 어디까지 왔는지 알리고, 멈추라고 하면 멈춘다(0.13.0, D77 c).

계산하는 쪽은 `step`(되풀이의 한 번마다)·`check`(멈추라고 했는지만)·`task`(바깥 되풀이)만 부른다. 듣는 쪽이 없으면 아무 일도 하지 않는다.
듣는 쪽(작업 프로세스)은 `listen` 으로 감싼다. 되풀이가 겹치면(확률적 모의의 한 번마다 기간들) 바깥 것만 알린다.

멈춤은 `Cancelled` 를 내는 것이다. 계산 속의 `except Exception`(폴백·건너뛰기)이 삼키지 않게 BaseException 이다. 파일은 계산이 끝난 뒤
한꺼번에 바꿔 끼우므로 멈추면 그대로다.
"""

import time
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Callable, Optional

FIRST = 0.5                                                # 이보다 빨리 끝나는 일은 알리지 않는다(초)
EVERY = 0.25                                               # 1초에 네 번까지


class Cancelled(BaseException):
    """사람이 멈췄다."""


class _Listener:
    def __init__(self, report: Optional[Callable[[dict], None]], stopped: Optional[Callable[[], bool]]):
        self.report, self.stopped = report, stopped
        self.outer = 0
        self.next = time.monotonic() + FIRST

    def check(self) -> None:
        if self.stopped is not None and self.stopped():
            raise Cancelled()

    def tell(self, label: str, done: int, total: Optional[int], text) -> None:
        now = time.monotonic()
        if self.report is None or now < self.next:
            return
        self.next = now + EVERY
        more = str(text() if callable(text) else text or "")
        self.report({"text": f"{label} — {more}" if more else label, "done": int(done), "total": None if total is None else int(total)})


_NOW: ContextVar = ContextVar("equion_progress", default=None)


@contextmanager
def listen(report: Callable[[dict], None] = None, stopped: Callable[[], bool] = None):
    """이 안의 계산이 어디까지 왔는지 report({"text", "done", "total"})로 받고, stopped()가 참이면 Cancelled 로 멈춘다."""
    token = _NOW.set(_Listener(report, stopped))
    try:
        yield
    finally:
        _NOW.reset(token)


def check() -> None:
    """멈추라고 했으면 Cancelled."""
    at = _NOW.get()
    if at is not None:
        at.check()


def step(label: str, done: int, total: int = None, text="") -> None:
    """되풀이의 한 번을 시작할 때 — label 은 하는 일('모형 풀이'), done 은 끝낸 수, text 는 지금 하는 것의 글이나 글을 내는 함수(알릴 때만 부른다)."""
    at = _NOW.get()
    if at is None:
        return
    at.check()
    if not at.outer:
        at.tell(label, done, total, text)


@contextmanager
def task(label: str, total: int = None):
    """바깥 되풀이 — 이 안의 step 은 멈춤만 보고, 알리는 것은 돌려주는 함수 tell(done, text)가 한다."""
    at = _NOW.get()
    if at is None:
        yield lambda done, text="": None
        return
    top = not at.outer
    at.outer += 1

    def tell(done: int, text="") -> None:
        at.check()
        if top:
            at.tell(label, done, total, text)
    try:
        yield tell
    finally:
        at.outer -= 1
