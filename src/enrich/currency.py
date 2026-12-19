"""What ended or changed each document, read from the publisher's own record.

Why not the verb parser
-----------------------
`enrich/relations.py` reads a revocation from the sentence that makes it, because Indonesia's
regulations have no other record. Spain's BOE keeps one: per consolidated law, every later act
that repealed (`SE DEROGA`) or amended (`SE MODIFICA`) it, by id, with the part it touched
(`los arts. 8 y 9`) or none (`, por Real Decreto Legislativo 2/2015`). Reading that is exact
where a parser guesses, so a corpus that has it declares `currency:` and this module only
follows the declaration (`docs/pipeline/CURRENCY.md`).

What it writes is what `relations.py` writes, so the bundle, the load plan and Vera's
`currency.rs` take it unchanged: `relations.parquet` (one row per repealing or amending act
found in the corpus) and `doc_status.parquet` (`revoked`, `partially_revoked`, `amended`).

Honest limits
-------------
* **A repealer outside the corpus is counted, ✗ linked.** The status still says `revoked`;
  `revoked_by` names only documents the engine can title.
* **Absence is not validity.** A document with no record, or an empty one, gets no row:
  `none_known` is the engine's default, never written as a finding.
* **The record is the publisher's at fetch time**, cached per document; a re-fetch is a
  deliberate step (`--refetch`).
"""

from __future__ import annotations

import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from spec.corpus import CurrencySpec

__all__ = [
    "CurrencyReport",
    "DocMeta",
    "Edge",
    "derive",
    "fetch",
    "publisher_ids",
    "read_record",
]


@dataclass(frozen=True)
class Edge:
    """One later act's effect on a document, as the publisher records it."""

    actor: str
    """The later act's publisher id."""
    kind: str
    """`revokes` or `amends`."""
    partial: bool
    quote: str


@dataclass
class CurrencyReport:
    documents: int = 0
    with_id: int = 0
    records: int = 0
    revoked: int = 0
    partially_revoked: int = 0
    amended: int = 0
    edges: int = 0
    resolved: int = 0
    unresolved_actors: set[str] = field(default_factory=set)


def publisher_ids(spec: CurrencySpec, docs: Iterable[tuple[str, str]]) -> dict[str, str]:
    """`doc_id → publisher id`, read from each document's `source_url`."""
    pattern = re.compile(spec.id_pattern)
    out: dict[str, str] = {}
    for doc_id, url in docs:
        if m := pattern.search(url or ""):
            out[doc_id] = m[0]
    return out


def _get(spec: CurrencySpec, pid: str, user_agent: str) -> bytes:
    req = urllib.request.Request(
        spec.url.format(id=pid), headers={"Accept": spec.accept, "User-Agent": user_agent}
    )
    with urllib.request.urlopen(req, timeout=60) as response:
        body: bytes = response.read()
        return body


def fetch(
    spec: CurrencySpec,
    ids: Iterable[str],
    cache: Path,
    *,
    refetch: bool = False,
    user_agent: str = "ravel-fetch/1.0",
    get: Callable[[CurrencySpec, str, str], bytes] = _get,
    on_progress: Callable[[int, int], None] | None = None,
) -> tuple[int, list[str]]:
    """Each document's record into `cache/<id>.xml`. Returns (fetched, failed ids).

    ! Written to a temporary name and renamed, so a stopped run leaves no half record that
    a later run would take as fetched. Resumable: a cached record is not fetched again.
    """
    cache.mkdir(parents=True, exist_ok=True)
    todo = sorted({i for i in ids if refetch or not (cache / f"{i}.xml").is_file()})
    failed: list[str] = []
    done = 0

    def one(pid: str) -> bool:
        try:
            body = get(spec, pid, user_agent)
            ET.fromstring(body)  # an error page under HTTP 200 is refused here
        except Exception:  # noqa: BLE001 - reported per id, the run goes on
            return False
        finally:
            time.sleep(spec.delay_s)
        tmp = cache / f"{pid}.xml.part"
        tmp.write_bytes(body)
        tmp.replace(cache / f"{pid}.xml")
        return True

    with ThreadPoolExecutor(spec.concurrency) as pool:
        for pid, ok in zip(todo, pool.map(one, todo), strict=True):
            done += ok
            if not ok:
                failed.append(pid)
            if on_progress and (done + len(failed)) % 500 == 0:
                on_progress(done + len(failed), len(todo))
    return done, failed


def read_record(spec: CurrencySpec, body: bytes) -> list[Edge]:
    """The repealing and amending acts one record names. Other relations are ignored."""
    revokes, amends = re.compile(spec.revokes), re.compile(spec.amends) if spec.amends else None
    whole = re.compile(spec.whole)
    edges: list[Edge] = []
    for el in ET.fromstring(body).iter(spec.edge):
        actor = (el.findtext(spec.target) or "").strip()
        relation = (el.findtext(spec.relation) or "").strip()
        text = (el.findtext(spec.text) or "").strip() if spec.text else ""
        if not actor:
            continue
        if revokes.search(relation):
            kind = "revokes"
        elif amends and amends.search(relation):
            kind = "amends"
        else:
            continue
        partial = kind == "revokes" and not whole.search(text)
        edges.append(Edge(actor, kind, partial, f"{relation} {text}".strip()))
    return edges


@dataclass(frozen=True)
class DocMeta:
    """What `doc_relations` requires of an edge's target: the document's own citation and
    the chunk the edge is anchored to (its first: the record is about the whole law)."""

    type: str
    number: str
    year: int
    chunk_id: str


def derive(
    spec: CurrencySpec,
    docs: dict[str, str],
    cache: Path,
    meta: dict[str, DocMeta] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], CurrencyReport]:
    """`relations.parquet` and `doc_status.parquet` rows from the cached records.

    `docs` is `doc_id → publisher id`; `meta` the target's citation and anchor chunk, which
    `doc_relations` holds NOT NULL (a document without one gets status but no edge row).
    A later act is resolved to a document when exactly one document carries its id; the
    status counts every edge, resolved or not.
    """
    by_pid: dict[str, list[str]] = {}
    for doc_id, pid in docs.items():
        by_pid.setdefault(pid, []).append(doc_id)
    report = CurrencyReport(with_id=len(docs))
    relations: list[dict[str, Any]] = []
    status: list[dict[str, Any]] = []
    for doc_id, pid in sorted(docs.items()):
        path = cache / f"{pid}.xml"
        if not path.is_file():
            continue
        report.records += 1
        edges = read_record(spec, path.read_bytes())
        revoked_by: list[str] = []
        amended_by: list[str] = []
        whole = partial = amended = False
        for e in edges:
            report.edges += 1
            actors = by_pid.get(e.actor, [])
            actor_doc = actors[0] if len(actors) == 1 and actors[0] != doc_id else None
            if e.kind == "revokes":
                whole |= not e.partial
                partial |= e.partial
            else:
                amended = True
            if actor_doc is None:
                report.unresolved_actors.add(e.actor)
                continue
            report.resolved += 1
            target = (meta or {}).get(doc_id)
            # A whole repeal names a revoker; a partial one or an amendment, an amender.
            named = revoked_by if e.kind == "revokes" and not e.partial else amended_by
            if actor_doc not in named:
                named.append(actor_doc)
            if target is None:
                continue
            relations.append(
                {
                    "source_doc_id": actor_doc,
                    "relation": e.kind,
                    "target_text": pid,
                    "target_type": target.type,
                    "target_number": target.number,
                    "target_year": target.year,
                    "target_doc_id": doc_id,
                    "resolution": "resolved",
                    "confidence": 1.0,
                    "partial": e.partial,
                    "mentions": 1,
                    "evidence_chunk_id": target.chunk_id,
                    "quote": e.quote,
                }
            )
        state = (
            "revoked"
            if whole
            else "partially_revoked"
            if partial
            else "amended"
            if amended
            else None
        )
        if state is None:
            continue
        setattr(report, state, getattr(report, state) + 1)
        status.append(
            {
                "doc_id": doc_id,
                "status": state,
                "revoked_by": revoked_by,
                "amended_by": amended_by,
            }
        )
    return relations, status, report
