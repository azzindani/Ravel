"""CPU stages on every core the machine offers, in input order (`CLAUDE.md` §5.21).

A stage that reads one document at a time in one Python process uses one core: on the
20-core build machine, fr_juri's 1.19M decisions chunked at ~70 a second while 19 cores
waited (2026-12-06). Threads do not help work that is Python: one runs at a time.

`ordered` runs a function over items in worker processes and yields the results in the
order of the items, so a parallel run writes what a sequential one does, byte for byte.
The window is bounded, so results finished behind a slow item cost a few items of memory,
✗ the corpus. A worker starts by `spawn` on every platform: it inherits nothing, and what
it needs is handed to its initializer once, ✗ with every item.
"""

from __future__ import annotations

import multiprocessing
import os
from collections import deque
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import Future, ProcessPoolExecutor
from typing import Any

ENV = "RAVEL_WORKERS"


def workers_for(stated: int = 0) -> int:
    """Worker processes for a stage: as the corpus states, else `RAVEL_WORKERS`, else half
    the machine's cores.

    ! Half, ✗ all: several corpora build side by side (`build --queue`), and each worker
    holds its own copy of the profiles and the tokenizer. Raised by `RAVEL_WORKERS` on a
    machine that builds one corpus at a time, never hardcoded.
    """
    if stated > 0:
        return stated
    raw = os.environ.get(ENV, "").strip()
    if raw:
        try:
            value = int(raw)
        except ValueError:
            raise ValueError(f"{ENV}={raw!r} is not a whole number of workers") from None
        if value < 1:
            raise ValueError(f"{ENV}={value}: a stage needs at least one worker")
        return value
    return max(1, (os.cpu_count() or 2) // 2)


def ordered[T, R](
    fn: Callable[[T], R],
    items: Iterable[T],
    *,
    workers: int,
    initializer: Callable[..., None] | None = None,
    initargs: tuple[Any, ...] = (),
    window: int = 0,
) -> Iterator[R]:
    """`fn` over `items` in `workers` processes, results in the order of `items`.

    `fn` and `initializer` must be module-level functions: a spawned worker imports them.
    Items are drawn from `items` only as the window frees, so a generator that counts or
    skips as it yields runs ahead of the results by at most the window.
    """
    if workers <= 1:
        if initializer is not None:
            initializer(*initargs)
        for item in items:
            yield fn(item)
        return
    ahead = window or 4 * workers
    context = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(
        max_workers=workers, mp_context=context, initializer=initializer, initargs=initargs
    ) as pool:
        pending: deque[Future[R]] = deque()
        source = iter(items)

        def submit() -> bool:
            for item in source:
                pending.append(pool.submit(fn, item))
                return True
            return False

        for _ in range(ahead):
            if not submit():
                break
        while pending:
            result = pending.popleft().result()
            submit()
            yield result
