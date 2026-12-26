"""A published dataset back into the workspace: its chunks and signals, ready to embed.

The reverse of `bundle.dataset.export_dataset`. A corpus published without embeddings can be
dropped from this disk and embedded later from the dataset alone: `ravel pull-dataset`, then
`ravel sparse` (recomputed, the dataset does not hold it) and `ravel queue add`.

! The rows are written as they are, into the chunk generation the dataset was exported from,
so vectors made from them carry the ids and the generation the first build had. A generation
that already stands here is refused, ✗ added to: two copies of one chunk would be embedded.

! Whatever is not a chunk column is a signal column (or `embedding`, which is left out: the
dense vectors are made again, or loaded from a bundle).
"""

from __future__ import annotations

import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from chunk.store import SCHEMA

GENERATION = re.compile(r"chunks `(?P<generation>[0-9a-f]{12})`")


class PullError(RuntimeError):
    pass


@dataclass
class PullReport:
    generation: str
    rows: int = 0
    shards: int = 0
    signals: list[str] = field(default_factory=list)


def generation_of(card: str) -> str | None:
    """The chunk generation a dataset card states (`Technical details`, `build`)."""
    found = GENERATION.search(card)
    return found["generation"] if found else None


def pull_dataset(
    dataset: Path | str,
    workspace: Path | str,
    corpus_id: str,
    *,
    generation: str | None = None,
    variant: str = "default",
) -> PullReport:
    """Write `dataset` (a downloaded copy) into the workspace's chunks and signals."""
    dataset, workspace = Path(dataset), Path(workspace)
    card = dataset / "README.md"
    if generation is None and card.is_file():
        generation = generation_of(card.read_text(encoding="utf-8"))
    if generation is None:
        raise PullError("the card names no chunk generation · give --generation")
    shards = sorted((dataset / "data").glob("*.parquet"))
    if not shards:
        raise PullError(f"no data/*.parquet in {dataset}")

    names = [f.name for f in SCHEMA]
    held = pq.ParquetFile(shards[0]).schema_arrow.names
    absent = [n for n in names if n not in held]
    if absent:
        raise PullError(f"{shards[0].name}: no column {', '.join(absent)}")
    signals = [n for n in held if n not in names and n != "embedding"]

    chunk_dir = workspace / "chunks" / corpus_id / variant / generation
    signal_dir = workspace / "signals" / corpus_id / variant / generation
    if chunk_dir.exists() or signal_dir.exists():
        raise PullError(f"{corpus_id} {generation} is already in {workspace}")
    report = PullReport(generation, signals=signals)
    # ! Written aside and moved when whole: half a generation would be embedded as all of it.
    aside = [(d.with_name(f"{d.name}.pulling"), d) for d in (chunk_dir, signal_dir)]
    for part, _ in aside:
        shutil.rmtree(part, ignore_errors=True)
        part.mkdir(parents=True)
    for index, shard in enumerate(shards):
        source = pq.ParquetFile(shard)
        name = f"part-{index:05d}.parquet"
        chunk_schema = pa.schema([source.schema_arrow.field(n) for n in names])
        with pq.ParquetWriter(aside[0][0] / name, chunk_schema, compression="zstd") as out:
            for group in range(source.num_row_groups):
                out.write_table(source.read_row_group(group, columns=names).select(names))
        if signals:
            table = pq.read_table(shard, columns=["id", *signals]).select(["id", *signals])
            pq.write_table(
                table.rename_columns(["chunk_id", *signals]),
                aside[1][0] / name,
                compression="zstd",
            )
        report.rows += source.metadata.num_rows
        report.shards += 1
    for part, final in aside:
        if any(part.iterdir()):
            part.rename(final)
        else:
            part.rmdir()
    return report
