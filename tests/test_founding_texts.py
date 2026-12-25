"""The founding texts: the US Constitution from the National Archives' pages (`nara_page`)
and the EU's treaties and Charter in Formex (`eu_treaty`), cited as lawyers cite them
(`docs/sources/SOURCE_US_CONSTITUTION.md`, `docs/sources/SOURCE_EU_TREATIES.md`)."""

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

PAGE = """<!DOCTYPE html><html><head><title>x</title></head><body>
<div id="main-menu"><section id="block-53">
<h2>Main menu</h2><p>Contact & help</p></section></div>
<div id="main-col" class="col-sm-7"><div class="region"><section id="block-system-main">
<h1>The Constitution of the United States: A Transcription</h1>
<p>We the People of the United States, in Order to form a more perfect Union.<br>
<h2 id="1">Article. I.</h2>
<h3 id="1-8">Section. 8.</h3><p>The Congress shall have Power To lay and collect Taxes.</p>
<h2>Article. VII.</h2><p>The Ratification of the Conventions of nine States.</p>
<h2><a id="xiv"></a>AMENDMENT XIV</h2><p>Ratified July 9, 1868.</p>
<h3><a id="xiv1"></a>Section 1.</h3><p>All persons born in the United States are citizens.</p>
</section></div></div><footer><section><p>Privacy Policy</p></section></footer></body></html>"""

BIB = """<BIB.INSTANCE><DATE ISO="20160607">20160607</DATE><NO.SEQ>{seq}</NO.SEQ>
</BIB.INSTANCE>"""


def _treaty(root: str, title: str, body: str, seq: str = "0001.0002") -> str:
    return f"""<?xml version="1.0" encoding="utf-8"?><{root}>{BIB.format(seq=seq)}
<TITLE><TI><P><HT TYPE="UC">{title}</HT></P></TI></TITLE>{body}</{root}>"""


ARTICLE = """<ENACTING.TERMS><DIVISION><TITLE><TI><P>TITLE VII</P></TI>
<STI><P>COMMON RULES ON COMPETITION</P></STI></TITLE><ARTICLE IDENTIFIER="101">
<TI.ART>Article 101</TI.ART><STI.ART>(ex Article 81 TEC)<NOTE><P>Merely indicative.</P></NOTE>
</STI.ART><PARAG><NO.PARAG>1.</NO.PARAG><ALINEA>The following shall be prohibited.</ALINEA>
</PARAG></ARTICLE></DIVISION></ENACTING.TERMS>"""


def _chunks(path: Path, text: str, ref: str) -> tuple[Any, list[Any]]:
    path.write_text(text, encoding="utf-8")
    profile = default_registry().get(ref)
    raw = XmlExtractor().extract(path, title="x", url="u", profile=profile)
    doc = Structurer(profile).apply(raw)
    e = get("markup")
    config = ChunkConfig(
        max_tokens=1024, min_tokens=0, params=profile.spec.pipeline.chunk.params
    )
    b = Builder(doc=doc, chunker=e.id, version=e.version, config=config, profile=profile)
    return raw, list(e.fn(doc, b))


def test_a_web_page_is_read_as_the_constitution(tmp_path: Path) -> None:
    raw, chunks = _chunks(tmp_path / "c.html", PAGE, "us_constitution@1.0")
    assert not raw.extraction.warnings
    assert [c.identifier for c in chunks] == [
        "U.S. Const.",
        "U.S. Const. art. I, § 8",
        "U.S. Const. art. VII",
        "U.S. Const. amend. XIV",
        "U.S. Const. amend. XIV, § 1",
    ]
    text = "\n".join(c.body for c in chunks)
    assert "Main menu" not in text and "Privacy" not in text and "Contact" not in text


@pytest.mark.parametrize(
    ("root", "title", "cited"),
    [
        (
            "ACT",
            "Consolidated version of the Treaty on the Functioning of the European Union",
            "TFEU, Article 101",
        ),
        ("ACT", "Consolidated version of the Treaty on European Union", "TEU, Article 101"),
        (
            "GENERAL",
            "Charter of Fundamental Rights of the European Union",
            "Charter, Article 101",
        ),
        ("GENERAL", "PROTOCOL (No 7)", "Protocol (No 7), Article 101"),
    ],
)
def test_a_treaty_is_cited_by_its_short_name(
    tmp_path: Path, root: str, title: str, cited: str
) -> None:
    _, chunks = _chunks(tmp_path / "t.xml", _treaty(root, title, ARTICLE), "eu_treaties@1.0")
    assert [c.identifier for c in chunks] == [cited]
    assert "indicative" not in (chunks[0].heading_path or "") + chunks[0].body


@pytest.mark.parametrize(
    ("title", "seq", "cited"),
    [
        ("ANNEX I", "0001.0003.0003.0001", "Protocol (No 3), Annex I, Article 101"),
        ("ANNEX", "0001.0003.0022.0001", "Protocol (No 22), Annex, Article 101"),
        ("ANNEX I", "0001.0004.0001", "TFEU, Annex I, Article 101"),
    ],
)
def test_an_annex_is_cited_with_the_text_it_belongs_to(
    tmp_path: Path, title: str, seq: str, cited: str
) -> None:
    text = _treaty("ANNEX", title, ARTICLE, seq)
    _, chunks = _chunks(tmp_path / "a.xml", text, "eu_treaties@1.0")
    assert [c.identifier for c in chunks] == [cited]


@pytest.mark.parametrize(
    "title",
    [
        "Protocols",
        "Tables of equivalences",
        "Draft Decision of the Council relating to Article 238(2) of the Treaty on the "
        "Functioning of the European Union",
    ],
)
def test_a_page_with_no_provision_and_a_draft_are_left_out(tmp_path: Path, title: str) -> None:
    with pytest.raises(ExtractionEmpty):
        _chunks(tmp_path / "t.xml", _treaty("GENERAL", title, ARTICLE), "eu_treaties@1.0")


def test_a_listed_page_is_saved_with_its_suffix_and_no_other_hash_moves() -> None:
    corpus = CorpusSpec.find("us_constitution")
    assert corpus.fetch is not None and corpus.fetch.suffix == ".html"
    other = CorpusSpec.find("de_gii")
    assert other.fetch is not None and "suffix" not in other.fetch.model_dump()
