"""Austrian court decisions from RIS: a decision or a headnote per file, cited by court,
date and case number (`registry/dialects/ris_judikatur@1.0.yaml`,
`registry/profiles/at_judikatur@1.0.yaml`)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from chunk import Builder, ChunkConfig, get
from extract.base import ExtractionEmpty
from extract.structure import Structurer
from extract.xml import XmlExtractor
from spec import default_registry
from spec.corpus import CorpusSpec

PROFILE = "at_judikatur@1.0"

FURNITURE = """<kzinhalt typ="p"><absatz typ="kz" halign="j">
<tab align="z" position="226.8" leader="o" />
<feld code="+DOCPROPERTY++-ORGAN-++">Bundesverwaltungsgericht</feld></absatz></kzinhalt>
<fzinhalt typ="p"><absatz typ="fz" halign="j">www.ris.bka.gv.at Seite
<feld code="+PAGE+">1</feld>
</absatz></fzinhalt>"""


def _risdok(fields: str) -> str:
    return f"""<?xml version="1.0" encoding="utf-8"?><risdok xmlns="http://www.bka.gv.at">
<metadaten /><nutzdaten><abschnitt nr="1" typ="ns">{FURNITURE}
<ueberschrift typ="titel">Gericht</ueberschrift>
<absatz typ="erltext" ct="gericht">BVwG</absatz>
<ueberschrift typ="titel">Entscheidungsdatum</ueberschrift>
<absatz typ="erltext" ct="entscheidungsdatum">17.09.2015</absatz>
<ueberschrift typ="titel">Geschäftszahl</ueberschrift>
<absatz typ="erltext" ct="gz">W158 2104177-1</absatz>
{fields}</abschnitt></nutzdaten><layoutdaten /></risdok>"""


DECISION = _risdok(
    """<ueberschrift typ="titel">European Case Law Identifier</ueberschrift>
<absatz typ="erltext" ct="ecli">ECLI:AT:BVWG:2015:W158.2104177.1.00</absatz>
<ueberschrift typ="titel">Norm</ueberschrift>
<absatz typ="erltext" ct="norm">AsylG 2005 §3 Abs1</absatz>
<ueberschrift typ="titel">Spruch</ueberschrift>
<absatz typ="erltext" ct="spruch">IM NAMEN DER REPUBLIK!</absatz>
<abstand ct="spruch" />
<absatz typ="erltext" ct="spruch">Die Beschwerde wird als unbegründet abgewiesen.</absatz>
<ueberschrift typ="titel">Text</ueberschrift>
<absatz typ="erltext" ct="text">Der Beschwerdeführer stellte am 1.1.2015 einen Antrag.</absatz>
<schluss ct="text">Es war daher spruchgemäß zu entscheiden.</schluss>"""
)

# A headnote that only points to the headnote it repeats: its text is the other's.
REFERENCE_ONLY = _risdok(
    """<ueberschrift typ="titel">Hinweis auf Stammrechtssatz</ueberschrift>
<absatz typ="erltext" ct="hinweisstrs">GRS wie 2001/15/0159 E 24. Februar 2005 RS 1</absatz>
<ueberschrift typ="titel">Stammrechtssatz</ueberschrift>
<absatz typ="erltext" ct="strs">Die Abgabenbehörde hat den Sachverhalt zu ermitteln.</absatz>"""
)


def _chunks(tmp_path: Path, xml: str) -> tuple[Any, list[Any]]:
    path = tmp_path / "2015-10-01.xml"
    path.write_text(xml, encoding="utf-8")
    profile = default_registry().get(PROFILE)
    raw = XmlExtractor().extract(path, title="x", url="u", profile=profile)
    doc = Structurer(profile).apply(raw)
    e = get("markup")
    b = Builder(
        doc=doc,
        chunker=e.id,
        version=e.version,
        config=ChunkConfig(
            max_tokens=1024, min_tokens=0, params=profile.spec.pipeline.chunk.params
        ),
        profile=profile,
    )
    return raw, list(e.fn(doc, b))


def test_a_decision_is_cited_by_court_date_and_case_number(tmp_path: Path) -> None:
    raw, chunks = _chunks(tmp_path, DECISION)
    assert raw.extraction.warnings == []
    assert len(chunks) == 1
    (chunk,) = chunks
    assert chunk.identifier == "BVwG 17.09.2015, W158 2104177-1"
    assert (chunk.regulation_type, chunk.regulation_number) == ("BVwG", "W158 2104177-1")
    assert chunk.enacting_body == "BVwG"
    assert chunk.year == 2015
    # The operative part, the reasons and the statutes applied are read; the field labels,
    # the metadata values and the page furniture are not.
    for text in (
        "AsylG 2005 §3 Abs1",
        "als unbegründet abgewiesen",
        "einen Antrag",
        "spruchgemäß",
    ):
        assert text in chunk.body
    for text in ("Entscheidungsdatum", "ECLI:AT", "www.ris.bka.gv.at", "Geschäftszahl"):
        assert text not in chunk.body


def test_a_headnote_that_only_repeats_another_is_left_out(tmp_path: Path) -> None:
    with pytest.raises(ExtractionEmpty):
        _chunks(tmp_path, REFERENCE_ONLY)


def test_the_corpus_reads_the_profile() -> None:
    corpus = CorpusSpec.load(Path(__file__).parents[1] / "corpora" / "at_judikatur.yaml")
    assert corpus.extract.profile == PROFILE
