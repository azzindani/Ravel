"""Replace one loaded corpus's `chunk_refs` from `chunk_refs.parquet` (`REFERENCES.md`).

A table of its own, created here when absent. ! Refused unless every chunk named, on either
side, is a chunk of the corpus in the database. One transaction; nothing else is touched.
"""

from __future__ import annotations

from pathlib import Path

import pyarrow.parquet as pq

from load.plan import quote_literal

__all__ = ["load_references"]

_TABLE = """CREATE TABLE IF NOT EXISTS chunk_refs (
    corpus_id TEXT NOT NULL,
    chunk_id TEXT NOT NULL,
    target_id TEXT NOT NULL,
    ord SMALLINT NOT NULL,
    PRIMARY KEY (corpus_id, chunk_id, target_id)
);
CREATE INDEX IF NOT EXISTS chunk_refs_chunk_idx ON chunk_refs (chunk_id);"""
# ! Vera reads by `chunk_id` alone (one corpus per schema): the key leads with `corpus_id`.


def load_references(path: Path | str, dsn: str, corpus_id: str) -> tuple[int, int]:
    """(rows removed, rows loaded)."""
    import psycopg

    table = pq.read_table(str(path), columns=["chunk_id", "target_id", "ord"])
    c = quote_literal(corpus_id)
    with psycopg.connect(dsn) as conn, conn.transaction():
        conn.execute(_TABLE)
        conn.execute(
            "CREATE TEMP TABLE refs_stage (chunk_id TEXT, target_id TEXT, ord SMALLINT) "
            "ON COMMIT DROP"
        )
        with (
            conn.cursor() as cur,
            cur.copy("COPY refs_stage (chunk_id, target_id, ord) FROM STDIN") as cp,
        ):
            for batch in table.to_batches(100_000):
                for r in zip(*(batch.column(i).to_pylist() for i in range(3)), strict=True):
                    cp.write_row(r)
        missing = conn.execute(
            "SELECT count(*) FROM refs_stage s WHERE NOT EXISTS (SELECT 1 FROM chunks ch "
            f"WHERE ch.corpus_id = {c} AND ch.id = s.chunk_id) OR NOT EXISTS (SELECT 1 "
            f"FROM chunks ch WHERE ch.corpus_id = {c} AND ch.id = s.target_id)"
        ).fetchone()
        if missing and missing[0]:
            raise ValueError(
                f"{missing[0]:,} rows of chunk_refs.parquet name a chunk that is not "
                f"{corpus_id}'s in this database: refused, nothing changed"
            )
        removed = conn.execute(f"DELETE FROM chunk_refs WHERE corpus_id = {c}").rowcount
        conn.execute(
            f"INSERT INTO chunk_refs (corpus_id, chunk_id, target_id, ord) "
            f"SELECT {c}, chunk_id, target_id, ord FROM refs_stage"
        )
    return removed, table.num_rows
