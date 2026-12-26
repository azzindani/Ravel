"""`ravel pull-dataset`: a published dataset back into the workspace, row for row."""

from __future__ import annotations

from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from bundle.dataset import export_dataset
from bundle.pull import PullError, generation_of, pull_dataset
from chunk.store import SCHEMA

GENERATION = "cb43d55a3201"


def _workspace(root: Path) -> Path:
    ids = ["a", "b", "c"]
    columns = {f.name: pa.array(ids if f.name == "id" else [None] * 3, f.type) for f in SCHEMA}
    rows = pa.table(columns)
    chunks = root / "chunks" / "c" / "default" / GENERATION
    chunks.mkdir(parents=True)
    pq.write_table(rows.slice(0, 2), chunks / "part-00000.parquet")
    pq.write_table(rows.slice(2), chunks / "part-00001.parquet")
    signals = root / "signals" / "c" / "default" / GENERATION
    signals.mkdir(parents=True)
    refs = pa.array([["BGBl. Nr. 1/2000"], [], None], pa.list_(pa.string()))
    pq.write_table(pa.table({"chunk_id": ids, "refs": refs}), signals / "part-00000.parquet")
    return root


def _read(root: Path, kind: str) -> pa.Table:
    parts = sorted((root / kind / "c" / "default" / GENERATION).glob("part-*.parquet"))
    return pa.concat_tables(pq.read_table(p) for p in parts)


def _published(tmp_path: Path) -> tuple[Path, Path]:
    first, dataset = _workspace(tmp_path / "first"), tmp_path / "dataset"
    export_dataset(first, "c", dataset)
    (dataset / "README.md").write_text(f"| build | chunks `{GENERATION}`; x |", "utf-8")
    return first, dataset


def test_what_was_published_comes_back_as_it_was(tmp_path: Path) -> None:
    first, dataset = _published(tmp_path)
    second = tmp_path / "second"
    report = pull_dataset(dataset, second, "c")
    assert (report.generation, report.rows, report.signals) == (GENERATION, 3, ["refs"])
    for kind in ("chunks", "signals"):
        assert _read(second, kind).equals(_read(first, kind))


def test_a_generation_that_stands_here_is_refused(tmp_path: Path) -> None:
    first, dataset = _published(tmp_path)
    with pytest.raises(PullError, match="already"):
        pull_dataset(dataset, first, "c")


def test_a_card_that_names_no_generation_asks_for_one(tmp_path: Path) -> None:
    _, dataset = _published(tmp_path)
    (dataset / "README.md").write_text("no build", "utf-8")
    with pytest.raises(PullError, match="--generation"):
        pull_dataset(dataset, tmp_path / "second", "c")


def test_the_published_cards_without_vectors_name_theirs() -> None:
    for name in ("AT_CASELAW_2612", "SE_PARLIAMENT_2612"):
        assert generation_of(Path(f"datasets/{name}.md").read_text(encoding="utf-8"))
