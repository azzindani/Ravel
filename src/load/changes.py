"""Replace one loaded corpus's `later_changes` from `later_changes.parquet` (`CHANGES.md`).

A table of its own, created here when absent. ! Refused unless every part named is one of the
corpus's own `regulation_number`s in the database. One transaction; nothing else is touched.
"""

from __future__ import annotations

from pathlib import Path

import pyarrow.parquet as pq

from load.plan import quote_literal

__all__ = ["load_changes"]

_COLUMNS = ["key", "date", "citation", "title", "action", "source_id"]
_TABLE = """CREATE TABLE IF NOT EXISTS later_changes (
    corpus_id TEXT NOT NULL,
    key TEXT NOT NULL,
    date TEXT NOT NULL,
    citation TEXT NOT NULL,
    title TEXT NOT NULL,
    action TEXT NOT NULL,
    source_id TEXT NOT NULL,
    PRIMARY KEY (corpus_id, key, citation, source_id)
);
CREATE INDEX IF NOT EXISTS later_changes_key_idx ON later_changes (key);"""
# ! Vera reads by `key` = `chunks.regulation_number` (one corpus per schema).


def load_changes(path: Path | str, dsn: str, corpus_id: str) -> tuple[int, int]:
    """(rows removed, rows loaded)."""
    import psycopg

    table = pq.read_table(str(path), columns=_COLUMNS)
    c = quote_literal(corpus_id)
    with psycopg.connect(dsn) as conn, conn.transaction():
        conn.execute(_TABLE)
        conn.execute(
            "CREATE TEMP TABLE changes_stage (key TEXT, date TEXT, citation TEXT, title TEXT, "
            "action TEXT, source_id TEXT) ON COMMIT DROP"
        )
        cols = ", ".join(_COLUMNS)
        with conn.cursor() as cur, cur.copy(f"COPY changes_stage ({cols}) FROM STDIN") as cp:
            for batch in table.to_batches(100_000):
                for r in zip(*(batch.column(i).to_pylist() for i in range(6)), strict=True):
                    cp.write_row(r)
        missing = conn.execute(
            "SELECT count(DISTINCT key) FROM changes_stage s WHERE NOT EXISTS (SELECT 1 FROM "
            f"chunks ch WHERE ch.corpus_id = {c} AND ch.regulation_number = s.key)"
        ).fetchone()
        if missing and missing[0]:
            raise ValueError(
                f"{missing[0]:,} parts in later_changes.parquet are not {corpus_id}'s in this "
                "database: refused, nothing changed"
            )
        removed = conn.execute(f"DELETE FROM later_changes WHERE corpus_id = {c}").rowcount
        conn.execute(
            f"INSERT INTO later_changes (corpus_id, {cols}) SELECT DISTINCT {c}, {cols} "
            "FROM changes_stage"
        )
    return removed, table.num_rows
