"""`runtime.parallel`: CPU stages in worker processes, results in input order
(`CLAUDE.md` §5.21)."""

from __future__ import annotations

import os
import time

import pytest

from runtime.parallel import ordered, workers_for

_OFFSET = 0


def _start(offset: int) -> None:
    global _OFFSET
    _OFFSET = offset


def _slow_first(n: int) -> tuple[int, int]:
    # The first items finish last: order must come from the input, ✗ from completion.
    # ! Every item takes some time: at 0 s, one worker could drain all 17 fast items before
    # another started, and "several processes" failed on a CI runner (2026-12-12).
    time.sleep(0.05 if n < 3 else 0.01)
    return n + _OFFSET, os.getpid()


def test_results_come_back_in_input_order_from_several_processes() -> None:
    out = list(ordered(_slow_first, range(20), workers=3, initializer=_start, initargs=(100,)))
    assert [n for n, _ in out] == list(range(100, 120))
    assert len({pid for _, pid in out}) > 1
    assert os.getpid() not in {pid for _, pid in out}


def test_one_worker_runs_in_this_process() -> None:
    out = list(ordered(_slow_first, range(4), workers=1, initializer=_start, initargs=(7,)))
    assert [n for n, _ in out] == [7, 8, 9, 10]
    assert {pid for _, pid in out} == {os.getpid()}


def test_items_are_drawn_only_as_the_window_frees() -> None:
    drawn: list[int] = []

    def items():  # noqa: ANN202
        for n in range(50):
            drawn.append(n)
            yield n

    results = ordered(_slow_first, items(), workers=2, window=4)
    next(results)
    assert len(drawn) <= 5
    assert len(list(results)) == 49


def test_workers_are_stated_else_from_the_environment_else_half_the_cores(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert workers_for(6) == 6
    monkeypatch.setenv("RAVEL_WORKERS", "3")
    assert workers_for(0) == 3
    monkeypatch.delenv("RAVEL_WORKERS")
    assert workers_for(0) == max(1, (os.cpu_count() or 2) // 2)
    for bad in ("0", "many"):
        monkeypatch.setenv("RAVEL_WORKERS", bad)
        with pytest.raises(ValueError, match="RAVEL_WORKERS"):
            workers_for(0)


def test_bench_times_each_stage_at_each_worker_count(tmp_path) -> None:  # noqa: ANN001
    """`ravel bench-workers` reads real documents and writes nothing (`CLAUDE.md` §5.21)."""
    from extract import Extraction
    from runtime.bench import bench_chunk, bench_extract
    from spec import CorpusSpec

    sources = tmp_path / "src"
    sources.mkdir()
    for n in range(1, 5):
        (sources / f"perbup_{n}.md").write_text(
            f"PERATURAN BUPATI BOYOLALI NOMOR {n} TAHUN 2011 TENTANG PAJAK DAERAH\n\n"
            "## BAB II\n\nPasal 1\n\n(1) Wajib Pajak wajib menyelenggarakan pembukuan.\n",
            encoding="utf-8",
        )
    corpus = CorpusSpec.model_validate(
        {
            "id": "fixture",
            "title": "Fixture corpus",
            "sources": {"root": str(sources), "include": ["**/*.md"]},
            "provenance": {"base_url": "hf://datasets/example/fixture/"},
            "extract": {"profile": "id_regulation", "extractors": ["text"]},
            "chunk": {"chunker": "unit", "max_tokens": 256, "min_tokens": 8},
        }
    )
    ws = tmp_path / "ws"
    Extraction(corpus, workspace=ws).run()
    chunked = bench_chunk(corpus, ws, 10, [1, 2])
    extracted = bench_extract(corpus, ws, 10, [1, 2])
    assert [t.workers for t in chunked] == [1, 2]
    assert chunked[0].outputs == chunked[1].outputs > 0
    assert [t.items for t in extracted] == [4, 4]
    assert extracted[0].outputs == extracted[1].outputs == 4
    assert not (ws / "chunks").exists() and not any((ws / "bench").iterdir())
