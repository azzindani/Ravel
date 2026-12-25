"""The United States Code: the `usc_uslm` dialect reads a section as American practice cites
it (`17 U.S.C. § 107`), a court's rule by its rules, and leaves out what is no longer law and
the Office's notes (`docs/sources/SOURCE_US_CODE.md`)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from chunk import Builder, ChunkConfig, get
from extract.base import ExtractionEmpty
from extract.structure import Structurer
from extract.xml import XmlExtractor
from spec import default_registry

NS = (
    'xmlns="http://xml.house.gov/schemas/uslm/1.0" xmlns:dc="http://purl.org/dc/elements/1.1/" '
    'xmlns:dcterms="http://purl.org/dc/terms/"'
)


def _file(number: str, body: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?><uscDoc {NS}><meta>
<dc:title>Title {number}</dc:title><dc:type>USCTitle</dc:type><docNumber>{number}</docNumber>
<dcterms:created>2026-03-26T12:25:48</dcterms:created></meta>{body}</uscDoc>"""


TITLE = _file(
    "17",
    """<main><title><num value="17">Title 17—</num><heading>COPYRIGHTS</heading>
<note topic="enacting"><p>This title was enacted by act July 30, 1947.</p></note>
<toc><layout><tocItem><column>107.</column></tocItem></layout></toc>
<chapter><num value="1">CHAPTER 1—</num><heading>SUBJECT MATTER</heading>
<section><num value="107">§ 107.</num><heading> Fair use<ref class="footnoteRef">1</ref><note
type="footnote"><num>1</num> So in original.</note></heading>
<chapeau>The fair use of a work, under <ref href="/us/usc/t17/s106">sections 106</ref> and
106A, is not an infringement. The factors include—</chapeau>
<paragraph><num value="1">(1)</num><content> the purpose of the use; and</content></paragraph>
<ref class="footnoteRef">2</ref>
<paragraph><num value="2">(2)</num><content> the nature of the work.</content></paragraph>
<continuation>Section 105 of title 5 applies.</continuation>
<sourceCredit>(Pub. L. 94–553, title I, Oct. 19, 1976, 90 Stat. 2546.)</sourceCredit>
<notes type="uscNote"><note><heading>Amendments</heading><p>1992</p></note></notes>
</section>
<section status="repealed"><num value="108">[§ 108.</num>
<heading> Repealed.]</heading></section>
<subchapter><num value="I">SUBCHAPTER I—</num><heading>GENERAL</heading>
<part><num value="A">Part A—</num><heading>Royalties</heading>
<section><num value="112a">§ 112a.</num><heading> Statements</heading>
<content>A statement is filed.</content></section></part></subchapter></chapter>
</title></main>""",
)

APPENDIX = _file(
    "28a",
    """<appendix><num value="28a">Title 28—APPENDIX</num><heading>JUDICIAL RULES</heading>
<courtRules><heading>FEDERAL RULES OF EVIDENCE</heading>
<article><num value="IV">ARTICLE IV.</num><heading>RELEVANCE</heading>
<courtRule><num value="401">Rule 401.</num><heading> Test for Relevant Evidence</heading>
<chapeau>Evidence is relevant if it has any tendency to make a fact more probable.</chapeau>
</courtRule></article></courtRules>
<level><heading>CLASSIFIED INFORMATION PROCEDURES ACT</heading>
<section><num value="1">§ 1.</num><heading> Definitions</heading>
<content>Classified information means information so determined.</content></section></level>
</appendix>""",
)


def _chunks(tmp_path: Path, xml: str) -> tuple[Any, list[Any]]:
    path = tmp_path / "usc.xml"
    path.write_text(xml, encoding="utf-8")
    profile = default_registry().get("us_code@1.0")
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


def test_a_section_is_cited_by_its_title_and_number(tmp_path: Path) -> None:
    raw, chunks = _chunks(tmp_path, TITLE)
    assert not raw.extraction.warnings
    by_id = {c.identifier: c for c in chunks}
    assert set(by_id) == {"17 U.S.C. § 107", "17 U.S.C. § 112a"}
    section = by_id["17 U.S.C. § 107"]
    assert section.heading_path == (
        "Title 17— COPYRIGHTS › CHAPTER 1— SUBJECT MATTER › § 107. Fair use"
    )
    assert "(1) the purpose of the use; and" in section.body
    assert "Section 105 of title 5 applies." in section.body
    assert (section.about, str(section.year)) == ("COPYRIGHTS", "2026")


def test_notes_credits_footnotes_and_repealed_sections_are_left_out(tmp_path: Path) -> None:
    _, chunks = _chunks(tmp_path, TITLE)
    text = "\n".join((c.heading_path or "") + c.body for c in chunks)
    for gone in ("Amendments", "90 Stat.", "So in original", "Repealed", "enacted by"):
        assert gone not in text


def test_a_part_inside_a_subchapter_stays_under_its_chapter(tmp_path: Path) -> None:
    _, chunks = _chunks(tmp_path, TITLE)
    path = next(c.heading_path for c in chunks if c.identifier.endswith("112a"))
    assert path.index("CHAPTER 1") < path.index("SUBCHAPTER I") < path.index("Part A")


def test_an_appendix_cites_a_courts_rules_and_its_acts(tmp_path: Path) -> None:
    _, chunks = _chunks(tmp_path, APPENDIX)
    assert [c.identifier for c in chunks] == [
        "FEDERAL RULES OF EVIDENCE Rule 401",
        "28 U.S.C. App., CLASSIFIED INFORMATION PROCEDURES ACT, § 1",
    ]


def test_the_eliminated_appendix_is_empty_and_no_failure(tmp_path: Path) -> None:
    gone = _file(
        "50a",
        """<appendix><num value="50a">Title 50—APPENDIX</num>
<heading>WAR AND NATIONAL DEFENSE [ELIMINATED] Current through 114–86u1</heading>
<notes><note><p>Title 50, Appendix, has been eliminated.</p></note></notes></appendix>""",
    )
    with pytest.raises(ExtractionEmpty):
        _chunks(tmp_path, gone)
