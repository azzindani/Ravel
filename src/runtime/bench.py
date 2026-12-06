"""`ravel bench-workers`: how fast a CPU stage runs at each number of workers.

The numbers in `CLAUDE.md` §5.21 come from here. Each count runs the stage as a build runs
it, workers reading and writing their own shards, into a scratch workspace beside the real
one that is deleted afterwards: extraction reads a sample of the corpus's sources,
chunking the first documents of its newest canonical generation. Worker start-up is inside
the time, as it is in a build. Nothing in the real workspace changes.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import tempfile
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from runtime.ledger import Status
from spec.corpus import CorpusSpec


@dataclass(frozen=True)
class Timing:
    workers: int
    items: int
    outputs: int
    seconds: float

    @property
    def rate(self) -> float:
        return self.items / self.seconds if self.seconds else 0.0


def _scratch(workspace: Path) -> Path:
    """A workspace beside the real one: same drive, so a shard is linked, ✗ copied."""
    (workspace / "bench").mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(dir=workspace / "bench"))


def _link(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def bench_chunk(
    corpus: CorpusSpec, workspace: Path, n: int, workers: list[int]
) -> list[Timing]:
    """Chunk the first `n` documents of the newest canonical generation at each count."""
    import pyarrow.parquet as pq

    from chunk.run import Chunking

    generation = Chunking(corpus, workspace=workspace).generation
    if generation is None:
        raise ValueError(f"{corpus.id}: no canonical generation in {workspace}")
    shards = sorted((workspace / "canon" / corpus.id / generation).glob("part-*.parquet"))
    out = []
    for count in workers:
        scratch = _scratch(workspace)
        try:
            held = 0
            for shard in shards:
                if held >= n:
                    break
                _link(shard, scratch / "canon" / corpus.id / generation / shard.name)
                held += pq.ParquetFile(shard).metadata.num_rows
            sized = corpus.model_copy(deep=True)
            sized.chunk.workers = count
            started = time.time()
            report = Chunking(sized, workspace=scratch).run(limit=n)
            out.append(Timing(count, report.chunked, report.chunks, time.time() - started))
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
    return out


def bench_extract(
    corpus: CorpusSpec, workspace: Path, n: int, workers: list[int], seed: int = 3
) -> list[Timing]:
    """Extract `n` source files drawn at random from the snapshot at each count."""
    from extract.run import (
        Extraction,
        RunReport,
        _extract_batch_in_worker,
        _start_extract_worker,
    )
    from extract.trial import sample_paths
    from runtime.parallel import ordered
    from sources import SourceFile, guess_mime

    root = Path(corpus.sources.root)
    now = datetime.now(UTC)
    files = []
    for relative in sample_paths(corpus, n, seed=seed):
        path = root / relative
        files.append(
            SourceFile(
                path=relative,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                bytes=path.stat().st_size,
                mime=guess_mime(path),
                mtime=now,
                discovered_at=now,
            )
        )
    out = []
    for count in workers:
        scratch = _scratch(workspace)
        try:
            run = Extraction(corpus, workspace=scratch)
            done: dict[str, Status] = {}
            state = (corpus, scratch, run.registry, root, corpus.extraction_hash, done)
            report = RunReport(corpus=corpus.id)
            started = time.time()
            for part in ordered(
                _extract_batch_in_worker,
                run._batches(files),
                workers=count,
                initializer=_start_extract_worker,
                initargs=state,
            ):
                report.add(part)
            out.append(Timing(count, len(files), report.extracted, time.time() - started))
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
    return out
