"""Replace one loaded corpus's `doc_status` and `doc_relations` from two sidecars.

`ravel currency` (`docs/pipeline/CURRENCY.md`) writes the same `relations.parquet` and
`doc_status.parquet` a bundle carries, for a corpus already in the database. Reloading the
corpus to add two small tables would copy every chunk and vector again; this replaces only
them, with the load plan's own staging and COPY, in one transaction.

! Refused unless every document named, on either side of an edge, is a document of the
corpus in the database: rows that point nowhere would be labels Vera cannot title.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from load.execute import _copy
from load.plan import (
    _RELATION_STAGE,
    RELATION_COLUMNS,
    STATUS_COLUMNS,
    Step,
    copy_from,
    quote_ident,
    quote_literal,
)

__all__ = ["CurrencyLoad", "currency_steps", "load_currency"]


@dataclass
class CurrencyLoad:
    corpus_id: str
    removed_status: int = 0
    removed_relations: int = 0
    status: int = 0
    relations: int = 0


def currency_steps(corpus_id: str, root: Path) -> list[Step]:
    c = quote_literal(corpus_id)

    def merge(table: str, stage: str, columns: tuple[str, ...]) -> str:
        return (
            f"INSERT INTO {table} (corpus_id, "
            + ", ".join(map(quote_ident, columns))
            + f")\nSELECT {c}, "
            + ", ".join(map(quote_ident, columns))
            + f"\nFROM {stage};"
        )

    return [
        Step(name="stage relations", sql=_RELATION_STAGE),
        Step(
            name="copy relations",
            sql=copy_from("relations_stage", RELATION_COLUMNS, str(root / "relations.parquet")),
            inputs=("relations.parquet",),
        ),
        Step(
            name="copy doc_status",
            sql=copy_from("status_stage", STATUS_COLUMNS, str(root / "doc_status.parquet")),
            inputs=("doc_status.parquet",),
        ),
        Step(
            name="check documents",
            sql=(
                "SELECT count(*) FROM (\n"
                "  SELECT doc_id AS d FROM status_stage\n"
                "  UNION SELECT unnest(revoked_by || amended_by) FROM status_stage\n"
                "  UNION SELECT source_doc_id FROM relations_stage\n"
                "  UNION SELECT target_doc_id FROM relations_stage\n"
                "    WHERE target_doc_id IS NOT NULL\n"
                f") n WHERE NOT EXISTS (SELECT 1 FROM chunks ch WHERE ch.corpus_id = {c}"
                " AND ch.doc_id = n.d);"
            ),
        ),
        Step(name="clear doc_status", sql=f"DELETE FROM doc_status WHERE corpus_id = {c};"),
        Step(
            name="clear doc_relations", sql=f"DELETE FROM doc_relations WHERE corpus_id = {c};"
        ),
        Step(
            name="merge relations",
            sql=merge("doc_relations", "relations_stage", RELATION_COLUMNS),
        ),
        Step(name="merge doc_status", sql=merge("doc_status", "status_stage", STATUS_COLUMNS)),
        Step(name="drop staging", sql="DROP TABLE relations_stage; DROP TABLE status_stage;"),
    ]


def load_currency(root: Path | str, dsn: str, corpus_id: str) -> CurrencyLoad:
    """All or nothing: the old rows are deleted only in the transaction that adds the new."""
    import psycopg

    root = Path(root)
    report = CurrencyLoad(corpus_id)
    with psycopg.connect(dsn) as conn, conn.transaction():
        for step in currency_steps(corpus_id, root):
            if step.inputs:
                rows = _copy(conn, root, step, None)
                if step.name == "copy relations":
                    report.relations = rows
                else:
                    report.status = rows
                continue
            cur = conn.execute(step.sql)
            if step.name == "check documents":
                (missing,) = cur.fetchone() or (0,)
                if missing:
                    raise ValueError(
                        f"{missing:,} documents named by the sidecars are not documents of "
                        f"{corpus_id} in this database: refused, nothing changed"
                    )
            elif step.name == "clear doc_status":
                report.removed_status = cur.rowcount
            elif step.name == "clear doc_relations":
                report.removed_relations = cur.rowcount
    return report
