"""Hong Kong e-Legislation: the `hklm` dialect reads a chapter as Hong Kong cites it
(`Cap. 622 s. 27`), leaves out what is not in operation, and `document.in_force` counts a
repealed chapter as empty (`SOURCE_HK_ELEGISLATION.md`)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from chunk import Builder, ChunkConfig, get
from extract.base import ExtractionEmpty
from extract.structure import Structurer
from extract.xml import XmlExtractor
from spec import default_registry
from spec.xml_dialect import Document

NS = (
    'xmlns="http://www.xml.gov.hk/schemas/hklm/1.0" '
    'xmlns:dc="http://purl.org/dc/elements/1.1/" xml:lang="en"'
)


def _chapter(status: str = "In effect", root: str = "ordinance", name: str = "Cap. 999") -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?><{root} {NS}><meta>
<docName>{name}</docName><docType>cap</docType>
<docNumber>{name[5:].replace(" sub. leg. ", "")}</docNumber>
<docStatus>{status}</docStatus><dc:identifier>/hk/cap999!en</dc:identifier>
<dc:date>2023-04-20</dc:date></meta><main>
<longTitle status="operational">To provide for testing.</longTitle>
<commencementNote>[1 July 1997]</commencementNote>
<part status="operational"><num value="1">Part 1</num><heading>Preliminary</heading>
<section status="operational"><num value="1">1.</num><heading>Short title</heading>
<content>This Ordinance may be cited as the <shortTitle>Testing Ordinance</shortTitle>.
</content>
</section>
<section status="repealed"><num value="2">2.</num>
<sourceNote>(Repealed 31 of 2025 s. 238)</sourceNote></section>
</part>
<part status="operational"><num value="2">Part 2</num><heading>Duties</heading>
<division status="operational"><num value="1">Division 1</num><heading>Records</heading>
<section status="operational"><num value="27">27.</num>
<heading>Registrar must keep records</heading>
<subsection><num value="1">(1)</num><leadIn>The Registrar must keep&#8212;</leadIn>
<paragraph><num value="a">(a)</num><content>the register; and</content></paragraph>
<paragraph><num value="b">(b)</num>
<content>the index, under section 3 of the Companies Ordinance (Cap. 622).
</content></paragraph>
</subsection>
<sourceNote>(Amended 32 of 1999 s. 3)</sourceNote>
</section>
<section status="pending"><num value="28">28.</num><heading>Not yet in operation</heading>
<content>This wording is not in force.</content></section>
</division></part>
<schedule status="operational"><num value="1">Schedule 1</num><heading>Fees</heading>
<section><num value="1">1.</num><content>The fee is $100.</content></section>
</schedule>
</main></{root}>
"""


def _read(tmp_path: Path, text: str) -> Any:
    path = tmp_path / "cap_999_en_c.xml"
    path.write_text(text, encoding="utf-8")
    profile = default_registry().get("hk_elegislation@1.0")
    return XmlExtractor().extract(path, title="x", url="u", profile=profile), profile


def _chunks(tmp_path: Path, text: str) -> dict[str, Any]:
    raw, profile = _read(tmp_path, text)
    assert raw.extraction.warnings == []
    doc = Structurer(profile).apply(raw)
    e = get("markup")
    b = Builder(
        doc=doc,
        chunker=e.id,
        version=e.version,
        config=ChunkConfig(max_tokens=1024, min_tokens=0),
        profile=profile,
    )
    return {c.identifier: c for c in e.fn(doc, b)}


def test_sections_cite_as_hong_kong_does(tmp_path: Path) -> None:
    chunks = _chunks(tmp_path, _chapter())
    first = chunks["Cap. 999 s. 1"]
    assert (first.regulation_type, first.regulation_number, first.about) == (
        "cap",
        "999",
        "Testing Ordinance",
    )
    assert first.effective_date == "2023-04-20" and first.year == 2023
    assert first.chapter == "Part 1 Preliminary"
    records = chunks["Cap. 999 s. 27"]
    assert records.heading_path == (
        "Cap. 999 Testing Ordinance › Part 2 Duties › Division 1 Records"
        " › 27. Registrar must keep records"
    )
    assert "(a) the register; and" in records.body
    assert "Cap. 999 Sch. 1 s. 1" in chunks


def test_what_is_not_in_operation_is_not_text(tmp_path: Path) -> None:
    chunks = _chunks(tmp_path, _chapter())
    # A repealed section is counted, ✗ emitted; a pending one is not read at all.
    assert "Cap. 999 s. 2" not in chunks and "Cap. 999 s. 28" not in chunks
    assert not any("not in force" in c.body for c in chunks.values())


def test_subsidiary_legislation_is_its_own_chapter(tmp_path: Path) -> None:
    text = _chapter(root="subLeg", name="Cap. 999 sub. leg. A")
    text = text.replace("<docNumber>999A</docNumber>", "<docNumber>999A</docNumber>")
    chunks = _chunks(tmp_path, text)
    assert chunks["Cap. 999A s. 1"].regulation_type == "sub. leg."


@pytest.mark.parametrize("status", ["Repealed", "Not yet in operation"])
def test_a_chapter_not_in_effect_is_empty_not_failed(tmp_path: Path, status: str) -> None:
    with pytest.raises(ExtractionEmpty, match="not in force"):
        _read(tmp_path, _chapter(status=status))


def test_in_force_changes_no_other_dialect_hash() -> None:
    document = Document.model_validate({"detect": {"root": "^x$"}})
    assert "in_force" not in document.model_dump()
    with pytest.raises(ValueError):
        Document.model_validate({"detect": {"root": "^x$"}, "in_force": {"a": "("}})
