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
    profile = default_registry().get("fi_finlex@1.1")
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


@pytest.mark.parametrize(
    ("number", "cited"),
    [("39-001", "39/2018 1 §"), ("39-101", "39-101/2018 1 §"), ("39", "39/2018 1 §")],
)
def test_the_first_statute_of_a_shared_number_is_the_one_it_names(
    tmp_path: Path, number: str, cited: str
) -> None:
    # The Criminal Code is Finlex's 39-001 of 1889; its enforcement decree is 39-101.
    xml = WITH_TEXT.replace('<FRBRnumber value="729"/>', f'<FRBRnumber value="{number}"/>')
    assert cited in _chunks(tmp_path, xml)[1]


def test_a_lettered_annex_is_told_from_the_annex_it_follows(tmp_path: Path) -> None:
    def annex(heading: str) -> str:
        return (
            f'<hcontainer name="attachment"><heading>{heading}</heading><content>'
            f"<p>Teksti liitteessä {heading} on tässä.</p></content></hcontainer>"
        )

    annexes = "".join(
        annex(h) for h in ("Liite 2 <ref>(18.12.2025/1269)</ref>", "Liite 2 a", "Liite 3 Raja")
    )
    end = "</hcontainer></body>"
    xml = WITH_TEXT.replace(
        end, f'</hcontainer><hcontainer name="attachments">{annexes}</hcontainer></body>'
    )
    chunks = _chunks(tmp_path, xml)[1]
    assert {"729/2018 Liite 2", "729/2018 Liite 2 a", "729/2018 Liite 3"} <= set(chunks)


def _section(text: str, note: str = "") -> str:
    said = f'<hcontainer name="noteAuthorial"><content><p>{note}</p></content></hcontainer>'
    return (
        f"<section><num>6 §</num><heading>Tiedot</heading><subsection><content><p>{text}</p>"
        f"</content></subsection></section>{said if note else ''}"
    )


@pytest.mark.parametrize(
    ("verb", "first", "second"),
    [
        ("tulee", "729/2018 6 § (voimaan 1.1.2027)", "729/2018 6 §"),
        ("tuli", "729/2018 6 §", "729/2018 6 § (ennen 1.1.2027)"),
    ],
)
def test_two_wordings_of_a_section_say_which_is_the_law(
    tmp_path: Path, verb: str, first: str, second: str
) -> None:
    note = f"L:lla 1165/2026 muutettu 6 § {verb} voimaan 1.1.2027. Aiempi sanamuoto kuuluu:"
    both = _section("Uusi teksti työnantajalle.", note) + _section(
        "Vanha teksti työnantajalle."
    )
    chunks = _chunks(tmp_path, WITH_TEXT.replace('<section eId="sec_1">', both + "<section>"))[
        1
    ]
    assert "Uusi teksti" in chunks[first].body and "Vanha teksti" in chunks[second].body
    # The note is read with the wording it dates, and with no other.
    dated = first if verb == "tulee" else second
    other = second if verb == "tulee" else first
    assert "Aiempi sanamuoto" in chunks[dated].body
    assert "Aiempi sanamuoto" not in chunks[other].body


def test_a_repeal_to_come_is_dated_and_the_section_still_the_law(tmp_path: Path) -> None:
    repeal = (
        "<section><num>6 §</num><content><p><i>6 § on kumottu L:lla <ref>6.11.2026/1002</ref>, "
        "joka tulee\nvoimaan 1.1.2027. Aiempi sanamuoto kuuluu:</i></p></content></section>"
    )
    both = repeal + _section("Teksti on voimassa.")
    chunks = _chunks(tmp_path, WITH_TEXT.replace('<section eId="sec_1">', both + "<section>"))[
        1
    ]
    assert "on kumottu" in chunks["729/2018 6 § (voimaan 1.1.2027)"].body
    assert "Teksti on voimassa" in chunks["729/2018 6 §"].body


def test_a_note_on_a_subsection_dates_no_section(tmp_path: Path) -> None:
    note = (
        "L:lla 1165/2026 muutettu 2 momentti tulee voimaan 1.1.2027. Aiempi sanamuoto kuuluu:"
    )
    xml = WITH_TEXT.replace('<section eId="sec_1">', _section("Teksti.", note) + "<section>")
    assert "729/2018 6 §" in _chunks(tmp_path, xml)[1]
