"""Replace one loaded corpus's `doc_pages` from `doc_pages.parquet` (`PAGES.md`).

A table of its own, created here when absent: two columns per document, the publisher's page
for it. ! Refused unless every document named is a document of the corpus in the database. One
transaction; chunks and vectors are untouched.
"""

from __future__ import annotations

from pathlib import Path

import pyarrow.parquet as pq

from load.plan import quote_literal

__all__ = ["load_pages"]

_TABLE = """CREATE TABLE IF NOT EXISTS doc_pages (
    corpus_id TEXT NOT NULL,
    doc_id TEXT NOT NULL,
    page_url TEXT NOT NULL,
    PRIMARY KEY (corpus_id, doc_id)
);"""


def load_pages(path: Path | str, dsn: str, corpus_id: str) -> tuple[int, int]:
    """(rows removed, rows loaded)."""
    import psycopg

    rows = pq.read_table(str(path), columns=["doc_id", "page_url"]).to_pylist()
    c = quote_literal(corpus_id)
    with psycopg.connect(dsn) as conn, conn.transaction():
        conn.execute(_TABLE)
        conn.execute(
            "CREATE TEMP TABLE pages_stage (doc_id TEXT, page_url TEXT) ON COMMIT DROP"
        )
        with (
            conn.cursor() as cur,
            cur.copy("COPY pages_stage (doc_id, page_url) FROM STDIN") as cp,
        ):
            for r in rows:
                cp.write_row((r["doc_id"], r["page_url"]))
        missing = conn.execute(
            "SELECT count(*) FROM pages_stage s WHERE NOT EXISTS (SELECT 1 FROM chunks ch "
            f"WHERE ch.corpus_id = {c} AND ch.doc_id = s.doc_id)"
        ).fetchone()
        if missing and missing[0]:
            raise ValueError(
                f"{missing[0]:,} documents in doc_pages.parquet are not documents of "
                f"{corpus_id} in this database: refused, nothing changed"
            )
        removed = conn.execute(f"DELETE FROM doc_pages WHERE corpus_id = {c}").rowcount
        conn.execute(
            f"INSERT INTO doc_pages (corpus_id, doc_id, page_url) "
            f"SELECT {c}, doc_id, page_url FROM pages_stage"
        )
    return removed, len(rows)
