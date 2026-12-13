"""Running a load plan against a database: the executor `plan.py` was written for.

`plan.py` produces the procedure as data and nothing here changes it. This module walks it:
one transaction from the schema to the count check, `COMMIT` as an actual commit, then the
indexes outside the transaction (`plan.py`, module docstring).

What the executor adds, beyond running statements, is everything the statements cannot say
about themselves:

* **A `COPY` is fed from parquet, not from a file.** Postgres has no parquet reader, so each
  shard is streamed through `cursor.copy()` and converted row by row. A dense vector is
  written as the `halfvec` text form, five significant digits, which round-trips every
  half-precision value exactly: the shard stores fp16, so more digits would only be noise
  that makes the `COPY` payload larger.
* **It never overwrites a corpus quietly.** A `corpus_meta` row with this id means this
  corpus is already loaded; that is an error unless `replace` says to remove it, and removal
  happens inside the same transaction, so a load that fails leaves the old corpus as it was.
* **A failure is the step's name.** The database error says which constraint broke, not which
  part of an hour-long procedure was running; the executor attaches that.
* **Nothing of another corpus is touched.** Every delete is `WHERE corpus_id = ...`.

`psycopg` is the optional `load` extra and is imported when a load runs, never when this
module is imported.
"""

from __future__ import annotations

import re
import struct
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.parquet as pq

from bundle.writer import read_bundle
from load.plan import COPIED_SETTING, DeltaSpec, Placement, Step, load_plan, quote_ident

__all__ = ["ExecReport", "LoadError", "execute", "halfvec_text"]

#: Rows converted per `write_row` burst, and the grain progress is reported at.
BATCH_ROWS = 4096

#: Tables a replace clears, children before the `corpus_meta` row they reference. A table
#: the schema did not create (signals, entities) is skipped rather than assumed.
_CORPUS_TABLES = (
    "clusters",
    "corpus_canary",
    "chunk_signals",
    "chunk_entities",
    "doc_relations",
    "doc_status",
    "doc_quality",
    "chunks",
)


class LoadError(RuntimeError):
    """The load failed, and nothing was committed. `step` says where."""

    def __init__(self, step: str, cause: BaseException) -> None:
        super().__init__(f"load failed at step {step!r}: {cause}")
        self.step = step
        self.cause = cause


@dataclass
class ExecReport:
    corpus_id: str
    committed: bool = False
    replaced: bool = False
    steps: list[tuple[str, float]] = field(default_factory=list)
    rows: dict[str, int] = field(default_factory=dict)
    seconds: float = 0.0

    def slowest(self) -> tuple[str, float] | None:
        return max(self.steps, key=lambda s: s[1], default=None)


def halfvec_text(vector: np.ndarray[Any, Any]) -> str:
    """`[0.1,0.2,...]`: what pgvector parses a `halfvec` from.

    `%.5g`: a half-precision float carries about three and a half digits, so five identify
    every representable value uniquely and nothing is lost.
    """
    return (
        "[" + ",".join(f"{x:.5g}" for x in np.asarray(vector, dtype=np.float32).tolist()) + "]"
    )


_COPY_TARGET = re.compile(r"COPY\s+(\"[^\"]+\")\s*\((.*?)\)\s+FROM STDIN", re.S)


def _statements(step: Step) -> list[tuple[str, str]]:
    """`(file, COPY statement)` pairs of a `copy` step, in the order the plan lists them."""
    statements = [
        line for line in step.sql.splitlines() if line.strip() and not line.startswith("--")
    ]
    if len(statements) != len(step.inputs):
        raise ValueError(
            f"{step.name}: {len(step.inputs)} input files and {len(statements)} COPY "
            "statements; the plan and its inputs disagree"
        )
    return list(zip(step.inputs, statements, strict=True))


def _columns(statement: str) -> tuple[str, ...]:
    found = _COPY_TARGET.search(statement)
    if found is None:
        raise ValueError(f"not a COPY ... FROM STDIN statement: {statement[:80]!r}")
    return tuple(c.strip().strip('"') for c in found.group(2).split(","))


def _rows(path: Path, columns: tuple[str, ...]) -> Iterator[list[tuple[Any, ...]]]:
    """Batches of row tuples in the COPY's column order. Vectors become `halfvec` text."""
    file = pq.ParquetFile(str(path))
    for batch in file.iter_batches(batch_size=BATCH_ROWS, columns=list(columns)):
        data = {name: batch.column(name).to_pylist() for name in columns}
        if "embedding" in data:
            data["embedding"] = [halfvec_text(np.asarray(v)) for v in data["embedding"]]
        yield list(zip(*(data[name] for name in columns), strict=True))


#: PostgreSQL's binary COPY framing: signature, flags, header extension; a row is a field
#: count then length-prefixed fields; the stream ends with a field count of -1.
_BINARY_HEADER = b"PGCOPY\n\xff\r\n\x00" + struct.pack(">ii", 0, 0)
_BINARY_TRAILER = struct.pack(">h", -1)


def vector_copy_rows(ids: list[str], flat: np.ndarray[Any, Any], dim: int) -> bytes:
    """Binary `COPY` rows for a `(text, halfvec)` table: `ids[i]` with `flat[i*dim:(i+1)*dim]`.

    A `halfvec` on the wire is `int16 dim, int16 0` then `dim` half-precision floats in
    network order, which is exactly what the bundle already stores. Nothing is formatted to
    text and parsed back, and that is the whole point: at 1.7M x 1,024 floats the text route
    spent 1,350 s of a 1,770 s load turning numbers into strings and `pgvector` turning them
    back, for the same bytes.
    """
    rows = np.ascontiguousarray(flat.reshape(-1, dim).astype(">f2", copy=False))
    if rows.shape[0] != len(ids):
        raise ValueError(f"{len(ids)} ids but {rows.shape[0]} vectors")
    head = struct.pack(">h", 2)
    vector_head = struct.pack(">ihh", 4 + 2 * dim, dim, 0)
    out = bytearray()
    for i, chunk_id in enumerate(ids):
        key = chunk_id.encode("utf-8")
        out += head + struct.pack(">i", len(key)) + key + vector_head + rows[i].tobytes()
    return bytes(out)


def _copy_vectors(
    cur: Any,
    statement: str,
    path: Path,
    on_rows: Callable[[str, int], None] | None,
    step_name: str,
    total: int,
) -> int:
    file = pq.ParquetFile(str(path))
    dim = file.schema_arrow.field("embedding").type.list_size
    binary = statement.replace("FORMAT text", "FORMAT binary")
    if binary == statement:
        raise ValueError(f"expected a text-format COPY to convert, got {statement[:80]!r}")
    with cur.copy(binary) as copy:
        copy.write(_BINARY_HEADER)
        for batch in file.iter_batches(
            batch_size=BATCH_ROWS, columns=["chunk_id", "embedding"]
        ):
            flat = batch.column("embedding").values.to_numpy(zero_copy_only=False)
            copy.write(vector_copy_rows(batch.column("chunk_id").to_pylist(), flat, dim))
            total += batch.num_rows
            if on_rows is not None:
                on_rows(step_name, total)
        copy.write(_BINARY_TRAILER)
    return total


def _copy(
    conn: Any,
    root: Path,
    step: Step,
    on_rows: Callable[[str, int], None] | None,
) -> int:
    total = 0
    for name, statement in _statements(step):
        columns = _columns(statement)
        if columns == ("chunk_id", "embedding"):
            with conn.cursor() as cur:
                total = _copy_vectors(cur, statement, root / name, on_rows, step.name, total)
            continue
        with conn.cursor() as cur, cur.copy(statement) as copy:
            for rows in _rows(root / name, columns):
                for row in rows:
                    copy.write_row(row)
                total += len(rows)
                if on_rows is not None:
                    on_rows(step.name, total)
    return total


_SEARCH_PATH = re.compile(r"search_path\s*=\s*([^,\s]+)")


def schema_of(dsn: str) -> str | None:
    """The schema a connection string loads into: the first entry of the `search_path` its
    `options` set, or None for the default (`public`).

    ! A domain is `(database, schema)` (Vera `SCALING.md` §4a): one database can hold
    several corpora, each in its own schema, named by the DSN that reaches it
    (`...?options=-csearch_path%3Did_reg,public`). Nothing else in a load names a schema;
    every statement is unqualified and resolves through the path.
    """
    import psycopg.conninfo

    options = psycopg.conninfo.conninfo_to_dict(dsn).get("options") or ""
    found = _SEARCH_PATH.search(str(options))
    name = found.group(1).strip("\"'") if found else None
    return None if name in (None, "public", "$user") else name


def ensure_schema(conn: Any, dsn: str) -> str | None:
    """Create the schema the DSN loads into, when it names one. Returns it."""
    name = schema_of(dsn)
    if name is not None:
        if not re.fullmatch(r"[a-z_][a-z0-9_]{0,62}", name):
            raise ValueError(f"schema {name!r}: lower-case letters, digits and _ only")
        conn.execute(f"CREATE SCHEMA IF NOT EXISTS {quote_ident(name)}")
    return name


def width_mismatch(existing: int | None, wanted: int) -> str | None:
    """Why a bundle cannot go into the `chunks` table that is already there, or None."""
    if existing is None or existing == wanted:
        return None
    return (
        f"the target database already has a chunks.dense column of {existing} dimensions and "
        f"this bundle is {wanted}-dimensional. Load into an empty database: tables from an "
        "earlier load are kept as they are, and a different width cannot be merged into them."
    )


def _existing_width(conn: Any) -> int | None:
    """Width of `chunks.dense` as the database has it (`halfvec(N)` stores N as typmod)."""
    row = conn.execute(
        "SELECT atttypmod FROM pg_attribute "
        "WHERE attrelid = to_regclass('chunks') AND attname = 'dense' AND NOT attisdropped"
    ).fetchone()
    if row is None or row[0] is None or int(row[0]) <= 0:
        return None
    return int(row[0])


def _clear(conn: Any, corpus_id: str) -> None:
    """Remove one corpus from the tables that hold it, and nothing of any other."""
    for table in _CORPUS_TABLES:
        exists = conn.execute("SELECT to_regclass(%s)", (table,)).fetchone()[0]
        if exists is not None:
            conn.execute(f"DELETE FROM {quote_ident(table)} WHERE corpus_id = %s", (corpus_id,))
    conn.execute("DELETE FROM corpus_meta WHERE id = %s", (corpus_id,))


def execute(
    root: Path | str,
    dsn: str,
    *,
    replace: bool = False,
    include_indexes: bool = True,
    placement: Placement | None = None,
    delta: DeltaSpec | None = None,
    on_step: Callable[[str, str], None] | None = None,
    on_rows: Callable[[str, int], None] | None = None,
) -> ExecReport:
    """Load one sealed bundle. All or nothing up to the commit; indexes after.

    `on_step(name, "start" | "done")` and `on_rows(step, rows_so_far)` are how a caller shows
    progress through a procedure that is hours long at corpus scale.
    """
    import psycopg

    root = Path(root)
    document = read_bundle(root)
    corpus_id = str(document["corpus_id"])
    plan = load_plan(
        document, root, include_indexes=include_indexes, placement=placement, delta=delta
    )
    report = ExecReport(corpus_id=corpus_id)
    started = time.time()
    current = "connect"
    merged: int | None = None

    with psycopg.connect(dsn) as conn:
        try:
            current = "schema"
            ensure_schema(conn, dsn)
            current = "extension"
            # ! Into `public`, ✗ the first schema on the path: on a fresh database whose
            # first domain loads into `id_reg`, the type would land there, and the next
            # domain's schema could not see `vector`.
            conn.execute("CREATE EXTENSION IF NOT EXISTS vector SCHEMA public")

            for step in plan:
                current = step.name
                if on_step:
                    on_step(step.name, "start")
                t0 = time.time()

                if step.name == "schema":
                    conn.execute(step.sql)
                    # ! Before a single row is staged. `CREATE TABLE IF NOT EXISTS` leaves a
                    # table from an earlier load exactly as it was, and a bundle of another
                    # width then fails at the final merge: 22 minutes of copying in, with
                    # nothing committed. The width is known the moment the schema ran.
                    mismatch = width_mismatch(
                        _existing_width(conn), int(document["dense"]["dim"])
                    )
                    if mismatch:
                        raise RuntimeError(mismatch)
                    # ! A schema from before `tsv` was written by the load keeps it GENERATED,
                    # and the merge's INSERT of it would be refused. DROP EXPRESSION keeps
                    # every stored value and changes only the catalog.
                    generated = conn.execute(
                        "SELECT attgenerated = 's' FROM pg_attribute"
                        " WHERE attrelid = 'chunks'::regclass AND attname = 'tsv'"
                    ).fetchone()
                    if generated and generated[0]:
                        conn.execute("ALTER TABLE chunks ALTER COLUMN tsv DROP EXPRESSION")
                    present = conn.execute(
                        "SELECT 1 FROM corpus_meta WHERE id = %s", (corpus_id,)
                    ).fetchone()
                    if present is not None:
                        if not replace:
                            raise RuntimeError(
                                f"corpus {corpus_id!r} is already loaded; pass replace to "
                                "remove it and load this bundle in its place"
                            )
                        _clear(conn, corpus_id)
                        report.replaced = True
                elif step.name == "commit":
                    conn.commit()
                    report.committed = True
                elif step.name == "build chunks":
                    # ! The rows it must build: every chunk copied, each joined to one vector.
                    conn.execute(
                        "SELECT set_config(%s, %s, true)",
                        (COPIED_SETTING, str(report.rows.get("copy chunks", -1))),
                    )
                    conn.execute(step.sql)
                elif step.name == "merge":
                    cur = conn.execute(step.sql)
                    merged = cur.rowcount
                    while cur.nextset():
                        merged = cur.rowcount
                elif (
                    step.name == "verify join"
                    and merged is not None
                    and merged == report.rows.get("copy chunks")
                ):
                    # ! Settled by the merge's own count, ✗ a second scan of both staging
                    # tables (55 s of fr_legi's load, 2026-12-12). The inner join inserted
                    # as many rows as were copied, and `id` is the primary key: a chunk
                    # with two vectors would have been refused, so none can have none.
                    pass
                elif step.name.startswith("copy ") and step.inputs:
                    report.rows[step.name] = _copy(conn, root, step, on_rows)
                elif not step.transactional:
                    conn.commit()
                    conn.autocommit = True
                    conn.execute(step.sql)
                else:
                    conn.execute(step.sql)

                report.steps.append((step.name, time.time() - t0))
                if on_step:
                    on_step(step.name, "done")
        except BaseException as exc:
            if not conn.autocommit:
                conn.rollback()
            raise LoadError(current, exc) from exc

    report.seconds = time.time() - started
    return report
