"""`ravel bench-workers`: how fast a CPU stage runs at each number of workers.

The numbers in `CLAUDE.md` §5.21 come from here. A run reads real documents of a built
workspace and writes nothing: extraction re-reads a sample of the corpus's sources, chunking
re-chunks a sample of its newest canonical generation, each through `runtime.parallel` as
the stage itself does. Worker start-up is inside the time, as it is in a build.
"""

from __future__ import annotations

import hashlib
import itertools
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from runtime.parallel import ordered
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


def bench_chunk(
    corpus: CorpusSpec, workspace: Path, n: int, workers: list[int]
) -> list[Timing]:
    """Chunk the first `n` documents of the newest canonical generation at each count."""
    from canon import iter_shard
    from chunk.run import Chunking, _chunk_in_worker, _start_chunk_worker

    run = Chunking(corpus, workspace=workspace)
    if run.generation is None:
        raise ValueError(f"{corpus.id}: no canonical generation in {workspace}")
    shards = sorted((workspace / "canon" / corpus.id / run.generation).glob("part-*.parquet"))
    docs = list(itertools.islice((d for s in shards for d in iter_shard(str(s))), n))
    state = (corpus, workspace, None, run.entry.id, run.variant, run.generation, run.registry)
    out = []
    for count in workers:
        started = time.time()
        chunks = sum(
            len(result[2])
            for result in ordered(
                _chunk_in_worker,
                ((str(i), doc) for i, doc in enumerate(docs)),
                workers=count,
                initializer=_start_chunk_worker,
                initargs=state,
            )
        )
        out.append(Timing(count, len(docs), chunks, time.time() - started))
    return out


def bench_extract(
    corpus: CorpusSpec, workspace: Path, n: int, workers: list[int], seed: int = 3
) -> list[Timing]:
    """Extract `n` source files drawn at random from the snapshot at each count."""
    from extract.run import Extraction, _extract_in_worker, _start_extract_worker
    from extract.trial import sample_paths
    from sources import SourceFile, guess_mime

    run = Extraction(corpus, workspace=workspace)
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
    done: set[str] = set()
    state = (corpus, workspace, run.registry, root, corpus.extraction_hash, done)
    out = []
    for count in workers:
        started = time.time()
        docs = sum(
            result.doc is not None
            for result in ordered(
                _extract_in_worker,
                files,
                workers=count,
                initializer=_start_extract_worker,
                initargs=state,
            )
        )
        out.append(Timing(count, len(files), docs, time.time() - started))
    return out
