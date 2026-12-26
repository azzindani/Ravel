"""One embed at a time on a machine, and the queue that feeds it (`runtime.embed_queue`).

! 2026-11-29: five `ravel build`s side by side reached the embed together and stalled the
one vLLM engine. What is worth failing on: a second holder is refused across processes, a
dead holder leaves nothing behind, and the queue runs one corpus at a time, in order."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from runtime.embed_queue import (
    HELD_ENV,
    YIELD_WHEN,
    Busy,
    Entry,
    Queue,
    Yielded,
    embed_lock,
    is_held,
)

PROBE = (
    "import sys; from runtime.embed_queue import Busy, embed_lock\n"
    "try:\n"
    "    with embed_lock('probe'):\n"
    "        sys.exit(0)\n"
    "except Busy:\n"
    "    sys.exit(3)\n"
)


def _probe(env: dict[str, str] | None = None) -> int:
    run_env = {**os.environ, **(env or {})}
    return subprocess.run([sys.executable, "-c", PROBE], env=run_env, check=False).returncode


def test_a_second_process_is_refused_while_an_embed_holds_the_lock() -> None:
    with embed_lock("embed a"):
        assert _probe() == 3
    assert _probe() == 0


def test_the_lock_is_reentrant_within_a_process_and_shows_its_holder() -> None:
    lock = Path(os.environ["RAVEL_EMBED_LOCK"])
    with embed_lock("build a"), embed_lock("embed a"):
        assert is_held(lock)
    assert not is_held(lock)


def test_a_child_of_the_holder_passes_through() -> None:
    with embed_lock("build a"):
        assert _probe({HELD_ENV: "1"}) == 0


def test_a_dead_holder_releases_the_lock() -> None:
    hold = (
        "import os\nfrom runtime.embed_queue import embed_lock\n"
        "with embed_lock('x'):\n    os._exit(9)\n"
    )
    assert subprocess.run([sys.executable, "-c", hold], check=False).returncode == 9
    with embed_lock("after"):
        pass


def test_a_prepared_corpus_joins_the_queue_and_a_failed_one_does_not(tmp_path: Path) -> None:
    q = Queue(tmp_path)
    with q.prepare("ca_laws", {"bundle_dir": "b"}):
        assert q.preparing() == {"ca_laws": True}
    with pytest.raises(RuntimeError, match="boom"), q.prepare("de_gii", {}):
        raise RuntimeError("boom")
    assert [e.corpus for e in q.ready()] == ["ca_laws"]
    assert q.ready()[0].args == {"bundle_dir": "b"}
    assert q.preparing() == {}


def test_a_corpus_is_queued_once(tmp_path: Path) -> None:
    q = Queue(tmp_path)
    with q.prepare("ca_laws", {}):
        pass
    with pytest.raises(Busy), q.prepare("ca_laws", {}):
        pass


def test_the_queue_runs_oldest_first_and_a_failure_does_not_stop_it(tmp_path: Path) -> None:
    q = Queue(tmp_path)
    for corpus in ("es_boe", "eu_lex", "fr_legi"):
        with q.prepare(corpus, {}):
            pass
    ran: list[str] = []

    def run(entry: Entry) -> None:
        ran.append(entry.corpus)
        if entry.corpus == "eu_lex":
            raise RuntimeError("endpoint down")

    assert q.drain(run) == (2, 1)
    assert ran == ["es_boe", "eu_lex", "fr_legi"]
    assert q.ready() == []
    assert [r["corpus"] for r in q.finished("done")] == ["es_boe", "fr_legi"]
    assert "endpoint down" in q.finished("failed")[0]["note"]


def test_follow_does_not_wait_on_a_preparer_that_died(tmp_path: Path) -> None:
    q = Queue(tmp_path)
    q.preparing_dir.mkdir(parents=True)
    (q.preparing_dir / "us_fr.lock").write_text("")
    assert q.preparing() == {"us_fr": False}
    assert q.drain(lambda _e: None, follow=True, poll=0.01) == (0, 0)


def test_queue_drain_keeps_an_interrupted_corpus_ready(tmp_path: Path) -> None:
    q = Queue(tmp_path)
    with q.prepare("es_boe", {}):
        pass

    def run(_entry: Entry) -> Any:
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        q.drain(run)
    assert [e.corpus for e in q.ready()] == ["es_boe"]


def test_a_side_corpus_runs_only_while_nothing_is_ready(tmp_path: Path) -> None:
    q = Queue(tmp_path)
    for corpus in ("fr_juri", "es_boe"):
        with q.prepare(corpus, {}):
            pass
    q.to_side("fr_juri")
    assert [e.corpus for e in q.ready()] == ["es_boe"]
    assert [e.corpus for e in q.side()] == ["fr_juri"]
    ran: list[tuple[str, bool]] = []

    def run(entry: Entry) -> None:
        ran.append((entry.corpus, YIELD_WHEN.get() is not None))

    assert q.drain(run) == (2, 0)
    # The ready corpus first, with no yield; the side corpus after, asked to yield.
    assert ran == [("es_boe", False), ("fr_juri", True)]
    assert q.side() == [] and q.ready() == []


def test_a_side_corpus_yields_to_one_that_becomes_ready_and_resumes(tmp_path: Path) -> None:
    q = Queue(tmp_path)
    with q.prepare("fr_juri", {}):
        pass
    q.to_side("fr_juri")
    ran: list[str] = []

    def run(entry: Entry) -> None:
        ran.append(entry.corpus)
        if entry.corpus == "fr_juri" and ran.count("fr_juri") == 1:
            with q.prepare("se_riksdagen", {}):  # became ready mid-embed
                pass
            ask = YIELD_WHEN.get()
            assert ask is not None and ask()
            raise Yielded("fr_juri: sealed windows kept")

    assert q.drain(run) == (2, 0)
    assert ran == ["fr_juri", "se_riksdagen", "fr_juri"]
    assert [r["corpus"] for r in q.finished("done")] == ["se_riksdagen", "fr_juri"]
    assert q.finished("failed") == []


def test_a_side_corpus_is_queued_once(tmp_path: Path) -> None:
    q = Queue(tmp_path)
    with q.prepare("fr_juri", {}):
        pass
    q.to_side("fr_juri")
    with pytest.raises(Busy), q.prepare("fr_juri", {}):
        pass


def test_each_corpus_is_run_with_the_registry_as_it_stands_then(tmp_path: Path) -> None:
    from spec.loader import default_registry

    q = Queue(tmp_path)
    for corpus in ("es_boe", "eu_lex"):
        with q.prepare(corpus, {}):
            pass
    seen: list[int] = []
    q.drain(lambda _e: seen.append(id(default_registry())) or None)
    assert default_registry.cache_info().misses == 1
    assert len(seen) == 2
