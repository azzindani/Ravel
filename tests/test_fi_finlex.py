"""Finland's Finlex consolidated statutes: Akoma Ntoso in the `akn_finlex` dialect
(`docs/sources/SOURCE_FI_FINLEX.md`). The fetch is in `test_fetch_cursor.py`."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from chunk import Builder, ChunkConfig, get
from extract.base import ExtractionEmpty
from extract.structure import Structurer
from extract.xml import XmlExtractor
from spec import default_registry

HEAD = """<akomaNtoso xmlns="http://docs.oasis-open.org/legaldocml/ns/akn/3.0"
 xmlns:finlex="http://data.finlex.fi/schema/finlex"><act contains="multipleVersions" name="main">
<meta><identification source="#f"><FRBRWork><FRBRthis value="/akn/fi/act/statute-consolidated/2018/729/!main"/>
<FRBRdate date="2018-08-10" name="dateIssued"/><FRBRnumber value="729"/></FRBRWork></identification>
<proprietary source="#f"><finlex:documentYear>2018</finlex:documentYear>
<finlex:typeStatute refersTo="#act"/><finlex:isInForce value="true"/>
<finlex:administrativeBranch refersTo="#fi.ministry-of-justice"/></proprietary></meta>
<preface><p><docNumber>729/2018</docNumber><docTitle>Laki esimerkistä</docTitle></p></preface>"""  # noqa: E501 -- the publisher's markup

WITH_TEXT = (
    HEAD
    + """<body><hcontainer name="statuteProvisionsWrapper">
<section eId="sec_1"><num>1 §</num><heading>Soveltamisala</heading>
<subsection><content><p>Tätä lakia sovelletaan esimerkkeihin.</p></content></subsection></section>
<hcontainer name="entryIntoForceStart"/>
<hcontainer eId="entryIntoForce" name="entryIntoForce"><heading>Voimaantulo</heading>
<content><p>Tämä laki tulee voimaan 1 päivänä syyskuuta 2018.</p></content></hcontainer>
</hcontainer></body></act></akomaNtoso>"""  # noqa: E501
)
NO_TEXT = HEAD + '<body><hcontainer name="contentAbsent"/></body></act></akomaNtoso>'


def _chunks(tmp_path: Path, xml: str) -> tuple[Any, dict[str, Any]]:
    path = tmp_path / "729.xml"
    path.write_text(xml, encoding="utf-8")
    profile = default_registry().get("fi_finlex@1.0")
    raw = XmlExtractor().extract(path, title="x", url="u", profile=profile)
    doc = Structurer(profile).apply(raw)
    e = get("markup")
    b = Builder(
        doc=doc,
        chunker=e.id,
        version=e.version,
        config=ChunkConfig(max_tokens=1024, min_tokens=0),
        profile=profile,
    )
    return raw, {c.identifier: c for c in e.fn(doc, b)}


def test_a_section_cites_as_finnish_practice_does(tmp_path: Path) -> None:
    raw, chunks = _chunks(tmp_path, WITH_TEXT)
    assert raw.extraction.warnings == []
    one = chunks["729/2018 1 §"]
    assert "sovelletaan esimerkkeihin" in one.body
    assert one.about == "Laki esimerkistä"
    # Finlex's type and branch, as `refersTo="#act"`, `"#fi.ministry-of-justice"` state them.
    assert (one.regulation_type, one.enacting_body) == ("act", "ministry-of-justice")
    # The statute's own entry into force is its text.
    assert any("tulee voimaan" in c.body for c in chunks.values())


def test_a_statute_listed_in_force_with_no_consolidated_text_is_empty(tmp_path: Path) -> None:
    with pytest.raises(ExtractionEmpty, match="states no text"):
        _chunks(tmp_path, NO_TEXT)
