"""Rules and treaties on GOV.UK: the Immigration Rules (content API JSON, `govuk_rules`) and the
tax treaties (web pages, `govuk_page`): `docs/sources/SOURCE_UK_IMMIGRATION.md`,
`docs/sources/SOURCE_UK_TAX_TREATIES.md`."""

from __future__ import annotations

import io
import json
import re
from pathlib import Path
from typing import Any

import pytest

from chunk import Builder, ChunkConfig, get
from extract.base import ExtractionEmpty
from extract.structure import Structurer
from extract.xml import XmlExtractor
from sources.fetch import Fetcher, _newest
from spec import default_registry
from spec.corpus import CorpusSpec


def _chunks(path: Path, ref: str) -> tuple[Any, list[Any]]:
    profile = default_registry().get(ref)
    raw = XmlExtractor().extract(path, title="x", url="u", profile=profile)
    doc = Structurer(profile).apply(raw)
    e = get("markup")
    config = ChunkConfig(
        max_tokens=1024, min_tokens=0, params=profile.spec.pipeline.chunk.params
    )
    b = Builder(doc=doc, chunker=e.id, version=e.version, config=config, profile=profile)
    return raw, list(e.fn(doc, b))


def test_a_part_of_the_immigration_rules_is_cited_by_its_heading(tmp_path: Path) -> None:
    body = (
        '<h2 id="a">Family life with a partner</h2><h3>Financial requirements</h3>'
        '<div class="legislative-list-wrapper"><ol><li>E-ECP.3.1. The applicant must provide'
        "<ol><li>(a) a gross annual income</li></ol></li></ol></div>"
    )
    path = tmp_path / "fm.json"
    path.write_text(
        json.dumps(
            {
                "title": " Immigration Rules Appendix FM: family members",
                "public_updated_at": "2026-12-10T15:00:12+00:00",
                "details": {
                    "body": body,
                    "manual": {"base_path": "/guidance/immigration-rules"},
                },
            }
        ),
        encoding="utf-8",
    )
    raw, chunks = _chunks(path, "uk_immigration@1.0")
    assert not raw.extraction.warnings
    got = [c for c in chunks if "gross annual income" in c.body]
    assert got[0].identifier == (
        "Immigration Rules Appendix FM: family members, Financial requirements"
    )
    assert "Family life with a partner" in got[0].heading_path


def test_a_treaty_page_is_read_without_the_site_around_it(tmp_path: Path) -> None:
    path = tmp_path / "t.html"
    path.write_text(
        "<!DOCTYPE html><html><head><title>x - GOV.UK</title></head><body><nav>Menu</nav><main>"
        "<h1>2008 UK-Netherlands Double Taxation Convention — in force</h1>"
        "<div class='govspeak'>"
        "<h2>Article 10 — Dividends</h2><p>Dividends paid by a company.</p>"
        "<h2>Protocol</h2><p>Agreed as follows.</p></div></main><p>Is this page useful?</p>"
        "</body></html>",
        encoding="utf-8",
    )
    _, chunks = _chunks(path, "uk_tax_treaties@1.0")
    treaty = "2008 UK-Netherlands Double Taxation Convention — in force"
    assert [c.identifier for c in chunks] == [f"{treaty}, Article 10", f"{treaty}, Protocol"]
    assert not any("useful" in c.body or "Menu" in c.body for c in chunks)


def test_only_texts_titled_in_force_are_listed() -> None:
    links = CorpusSpec.load(Path("corpora/uk_tax_treaties.yaml")).fetch.links
    a = '<a class="x" href="/government/publications/{0}">{1}</a>'
    page = "".join(
        a.format(*x)
        for x in [
            ("andorra-tax-treaties/convention-not-in-force", "Andorra Convention — in force"),
            ("brazil-tax-treaties/convention", "Brazil Convention — not in force"),
            ("germany-tax-treaties/bank-levy", "Bank Levy Agreement — terminated"),
        ]
    )
    assert re.findall(links or "", page) == [
        "/government/publications/andorra-tax-treaties/convention-not-in-force"
    ]


def test_an_address_with_a_query_is_saved_under_a_safe_name(tmp_path: Path) -> None:
    corpus = CorpusSpec.load(Path("corpora/hcch.yaml"))
    corpus.sources.root = str(tmp_path)
    page = b'<a href="/en/instruments/conventions/full-text/?cid=24">Full text</a>'
    fetcher = Fetcher(corpus, opener=lambda *_a, **_k: io.BytesIO(page), sleep=lambda _: None)
    fetcher.run()
    saved = "20261226/en/instruments/conventions/full-text/_cid=24.html"
    assert (tmp_path / saved).is_file()
    cited = json.loads((tmp_path / "url_map.jsonl").read_text(encoding="utf-8"))
    assert cited["path"] == saved
    assert cited["url"] == "https://www.hcch.net/en/instruments/conventions/full-text/?cid=24"


def test_of_two_editions_of_a_section_the_newest_is_kept() -> None:
    newest = CorpusSpec.load(Path("corpora/us_irm.yaml")).fetch.newest
    names = [
        "e/irm04-002-005/irm04-002-005--2025-07-25.xml",
        "e/irm04-002-005r/irm04-002-005--2017-06-15.xml",
        "e/irm04-020-001r/irm04-020-001--2025-04-04.xml",
    ]
    assert _newest(names, newest or "") == [names[0], names[2]]
    with pytest.raises(ValueError, match="no match"):
        _newest(["e/readme.xml"], newest or "")


def test_a_hague_article_may_carry_a_title_and_a_paragraph_is_none(tmp_path: Path) -> None:
    path = tmp_path / "h.html"
    path.write_text(
        "<html><body><div id='maincontent'><h2>39: Protocol of 23 November 2007</h2>"
        "<div class='downloads'><p>Text in PDF</p></div>"
        "<p align='center'>Article 1 Scope</p><p>This Protocol determines the law.</p>"
        "<p>Article 5 shall apply between spouses.</p>"
        "<p align='center'>Article 2</p><p>It applies to any State.</p></div></body></html>",
        encoding="utf-8",
    )
    _, chunks = _chunks(path, "hcch@1.0")
    named = "Protocol of 23 November 2007, Article"
    assert [c.identifier for c in chunks] == [f"{named} 1", f"{named} 2"]
    assert "Article 5 shall apply" in chunks[0].body
    assert not any("PDF" in c.body for c in chunks)


def test_a_basel_paragraph_is_cited_with_its_standards_letters(tmp_path: Path) -> None:
    path = tmp_path / "b.html"
    path.write_text(
        "<html><body><div class='card-summary__content'><div><div class='card-topic'><span>"
        " CRE20 </span></div></div><h3>Standardised approach</h3></div>"
        "<div class='chapters-content mt-5'><div><h4>Due diligence</h4></div><div><h5>20.4</h5>"
        "<p>Banks must perform due diligence.</p><details><summary>1 Footnote</summary>"
        "<p>See the guidance.</p></details></div></div></body></html>",
        encoding="utf-8",
    )
    raw, chunks = _chunks(path, "basel@1.0")
    assert not raw.extraction.warnings
    cited = next(c for c in chunks if "must perform" in c.body)
    assert cited.identifier == "CRE20.4"
    assert "See the guidance." in cited.body


def _irm(section: str) -> str:
    return (
        '<?xml version="1.0"?><manual xmlns="urn:us:gov:treasury:irs:irm-1.0"><mt>'
        "<mtdate>March 29, 2017</mtdate></mt><irm><part partno='4'><parttitle>Examining"
        "</parttitle><chapter chapno='8'><chaptertitle>Services</chaptertitle>"
        f"<section sectno='11'>{section}</section></chapter></part></irm></manual>"
    )


def test_a_table_inside_a_paragraph_of_the_irs_manual_stays_a_table(tmp_path: Path) -> None:
    path = tmp_path / "irm.xml"
    path.write_text(
        _irm(
            "<sectiontitle>Fraud Program</sectiontitle><subsection1><date>(03-29-2017)</date>"
            "<title>Terms</title><para>The table defines: <table><tgroup cols='2'><tbody><row>"
            "<entry>Record</entry><entry>Kept on ERCS</entry></row></tbody></tgroup></table>"
            "</para></subsection1>"
        ),
        encoding="utf-8",
    )
    raw, chunks = _chunks(path, "us_irm@1.0")
    assert not raw.extraction.warnings
    assert {c.identifier for c in chunks} == {"IRM 4.8.11, Terms"}
    text = "\n".join(c.body for c in chunks)
    assert "RecordKept" not in text and "Record Kept" not in text
    assert "The table defines:" in text


def test_a_withdrawn_section_of_the_irs_manual_is_left_out(tmp_path: Path) -> None:
    path = tmp_path / "irm.xml"
    path.write_text(
        _irm(
            "<sectiontitle>Pre-contact Procedures</sectiontitle><subsection1>"
            "<date>(01-31-2024)</date><title>OBSOLETE</title><para> </para></subsection1>"
        ),
        encoding="utf-8",
    )
    with pytest.raises(ExtractionEmpty):
        _chunks(path, "us_irm@1.0")


def test_only_the_standing_text_of_a_data_protection_guideline_is_listed() -> None:
    links = CorpusSpec.load(Path("corpora/edpb.yaml")).fetch.links or ""
    page = (
        '<main><div class="document-full__files">'
        '<a href="/system/files/2026-11/edpb_guidelines-at-a-glance_consent-regulation_en.pdf">'
        '<a href="/system/files/documents/files/file1/edpb_guidelines_202005_consent_en.pdf">'
        '<a href="/system/files/consultation/edpb_guidelines_202005_draft_en.pdf"></div></main>'
    )
    found = [m.group("url") for m in re.finditer(links, page)]
    assert found == [
        "/system/files/documents/files/file1/edpb_guidelines_202005_consent_en.pdf"
    ]
