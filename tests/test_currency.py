"""`enrich/currency.py`: the publisher's record of what ended or changed each document."""

from __future__ import annotations

from pathlib import Path

import pytest

from enrich.currency import DocMeta, derive, fetch, publisher_ids, read_record
from load.plan import RELATION_COLUMNS
from spec.corpus import CorpusSpec, CurrencySpec

SPEC = CurrencySpec(
    url="https://x/id/{id}/analisis",
    id_pattern=r"BOE-A-\d{4}-\d+",
    edge="posterior",
    target="id_norma",
    relation="relacion",
    text="texto",
    revokes="^SE DEROGA$",
    amends="^SE MODIFICA$",
    whole=r"^\s*,?\s*por\b",
    delay_s=0,
)


def _record(*edges: tuple[str, str, str]) -> bytes:
    rows = "".join(
        f"<posterior><id_norma>{a}</id_norma><relacion>{r}</relacion>"
        f"<texto>{t}</texto></posterior>"
        for a, r, t in edges
    )
    return f"<response><posteriores>{rows}</posteriores></response>".encode()


# The 1995 Workers' Statute, as the BOE records it: repealed whole by RDL 2/2015, earlier
# repealed in part and amended by others.
ET_1995 = _record(
    (
        "BOE-A-2015-11430",
        "SE DEROGA",
        ", por Real Decreto Legislativo 2/2015, de 23 de octubre",
    ),
    ("BOE-A-2006-22949", "SE DEROGA", "el art. 15.1.d), por Ley 43/2006"),
    ("BOE-A-2012-9110", "SE MODIFICA", "el art. 51, por Ley 3/2012"),
    ("BOE-A-1999-1", "SE DICTA DE CONFORMIDAD", "por Real Decreto 1/1999"),
)


def test_a_record_reads_whole_and_partial_repeals_and_amendments() -> None:
    edges = read_record(SPEC, ET_1995)
    assert [(e.actor, e.kind, e.partial) for e in edges] == [
        ("BOE-A-2015-11430", "revokes", False),
        ("BOE-A-2006-22949", "revokes", True),
        ("BOE-A-2012-9110", "amends", False),
    ]


def test_status_names_only_repealers_in_the_corpus(tmp_path: Path) -> None:
    (tmp_path / "BOE-A-1995-7730.xml").write_bytes(ET_1995)
    (tmp_path / "BOE-A-2015-11430.xml").write_bytes(_record())
    (tmp_path / "BOE-A-2000-1.xml").write_bytes(
        _record(("BOE-A-2015-11430", "SE DEROGA", "los arts. 3 y 4, por RDL 2/2015"))
    )
    docs = {"et95": "BOE-A-1995-7730", "et15": "BOE-A-2015-11430", "p": "BOE-A-2000-1"}
    meta = {d: DocMeta("Ley", "1/2000", 2000, f"{d}-0") for d in docs}
    relations, status, report = derive(SPEC, docs, tmp_path, meta)
    # `doc_relations` holds every column but target_doc_id NOT NULL (load fails otherwise).
    required = set(RELATION_COLUMNS) - {"target_doc_id"}
    assert all(r[c] is not None for r in relations for c in required)
    by_doc = {s["doc_id"]: s for s in status}
    assert by_doc["et95"] == {
        "doc_id": "et95",
        "status": "revoked",
        "revoked_by": ["et15"],
        "amended_by": [],
    }
    # A partial repeal labels, never demotes: `partially_revoked`, its actor as an amender.
    assert by_doc["p"]["status"] == "partially_revoked" and by_doc["p"]["amended_by"] == [
        "et15"
    ]
    assert "et15" not in by_doc  # an empty record is no finding
    assert report.unresolved_actors == {"BOE-A-2006-22949", "BOE-A-2012-9110"}
    assert {(r["source_doc_id"], r["target_doc_id"], r["partial"]) for r in relations} == {
        ("et15", "et95", False),
        ("et15", "p", True),
    }


def test_ids_come_from_the_source_url() -> None:
    docs = [
        ("a", "https://x/id/BOE-A-1995-7730"),
        ("b", "https://x/id/DOGC-f-2019-1"),
        ("c", ""),
    ]
    assert publisher_ids(SPEC, docs) == {"a": "BOE-A-1995-7730"}


def test_fetch_caches_resumes_and_refuses_an_error_page(tmp_path: Path) -> None:
    calls: list[str] = []

    def get(spec: CurrencySpec, pid: str, agent: str) -> bytes:
        calls.append(pid)
        return b"not xml" if pid == "bad" else _record()

    got, failed = fetch(SPEC, ["a", "b", "bad"], tmp_path, get=get)
    assert (got, failed) == (2, ["bad"])
    assert not (tmp_path / "bad.xml").exists() and not list(tmp_path.glob("*.part"))
    calls.clear()
    fetch(SPEC, ["a", "b", "bad"], tmp_path, get=get)
    assert calls == ["bad"]


def test_a_url_without_an_id_is_refused() -> None:
    with pytest.raises(ValueError, match="needs \\{id\\}"):
        CurrencySpec(**{**SPEC.model_dump(), "url": "https://x/analisis"})


def test_currency_is_outside_the_config_hash() -> None:
    spec = CorpusSpec.find("es_boe")
    assert spec.currency is not None
    bare = spec.model_copy(update={"currency": None})
    assert spec.config_hash == bare.config_hash


def test_the_currency_load_checks_before_it_clears_and_touches_one_corpus(
    tmp_path: Path,
) -> None:
    from load.currency import currency_steps

    steps = currency_steps("es_boe", tmp_path)
    names = [s.name for s in steps]
    assert names.index("check documents") < names.index("clear doc_status")
    sql = "\n".join(s.sql for s in steps if s.name.startswith("clear"))
    assert sql.count("WHERE corpus_id = 'es_boe'") == 2 and "chunks" not in sql
    assert {s.name for s in steps if s.inputs} == {"copy relations", "copy doc_status"}
