"""`ravel bundle stats` and `ravel bundle recheck`: a card's numbers, a bundle's vectors."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from test_bundle_relabel import PROFILE, ROWS, fake_embed, make_bundle

from bundle.stats import REPRODUCE, bundle_stats, recheck_bundle


def test_stats_count_what_the_shards_hold(tmp_path: Path) -> None:
    make_bundle(tmp_path)
    s = bundle_stats(tmp_path)
    assert s.shards == 2
    assert s.chunks == len(ROWS)
    assert s.filled["regulation_type"] == 1.0
    assert s.regulation_type == [("PERDA", len(ROWS))]
    assert s.years == (2020, 2020)
    assert "identifier" not in s.filled


def test_stats_read_tokens_parts_and_units(tmp_path: Path) -> None:
    (tmp_path / "chunks").mkdir()
    pq.write_table(
        pa.Table.from_pylist(
            [
                {
                    "id": "a",
                    "doc_id": "d1",
                    "token_count": 100,
                    "part_of": 1,
                    "identifier": "X 1",
                    "attrs": '{"unit": "article"}',
                },
                {
                    "id": "b",
                    "doc_id": "d1",
                    "token_count": 5000,
                    "part_of": 2,
                    "identifier": "X 2",
                    "attrs": '{"unit": "article", "kind": "table"}',
                },
                {
                    "id": "c",
                    "doc_id": "d2",
                    "token_count": 9000,
                    "part_of": 2,
                    "identifier": "",
                    "attrs": "",
                },
            ]
        ),
        tmp_path / "chunks" / "part-00000.parquet",
    )
    s = bundle_stats(tmp_path)
    assert (s.chunks, s.docs, s.tokens, s.max) == (3, 2, 14100, 9000)
    assert (s.over_4096, s.over_8192, s.split_parts) == (2, 1, 2)
    assert s.identifiers == 2
    assert abs(s.filled["identifier"] - 2 / 3) < 1e-9
    assert ("article", 2) in s.units
    assert ("table", 1) in s.kinds


def test_the_embedder_that_wrote_the_bundle_reproduces_it(tmp_path: Path) -> None:
    make_bundle(tmp_path)
    found = recheck_bundle(tmp_path, PROFILE, fake_embed, rows=4)
    assert len(found.rows) == 4
    assert len({r[0] for r in found.rows}) == 4
    assert found.ok
    assert found.lowest >= REPRODUCE


def test_another_embedder_does_not(tmp_path: Path) -> None:
    make_bundle(tmp_path)
    found = recheck_bundle(tmp_path, PROFILE, lambda t: fake_embed([s + "!" for s in t]))
    assert len(found.rows) == len(ROWS)
    assert not found.ok


def test_a_bundle_without_vectors_checks_nothing(tmp_path: Path) -> None:
    make_bundle(tmp_path)
    for shard in (tmp_path / "vectors").glob("*.parquet"):
        shard.unlink()
    found = recheck_bundle(tmp_path, PROFILE, fake_embed)
    assert not found.rows
    assert not found.ok
    assert np.isfinite(found.lowest)
