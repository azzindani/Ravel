"""Austria's RIS: `fetch.kind: json_api` paged by page number with a named page size, its
ids nested in each item, and the `ris` dialect, whose file is one provision with its own
metadata (`docs/sources/SOURCE_AT_RIS.md`)."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

from chunk import Builder, ChunkConfig, get
from enrich import signals
from extract.structure import Structurer
from extract.xml import XmlExtractor
from sources.fetch import Fetcher
from spec import CorpusSpec, default_registry

PROVISION = """<?xml version="1.0" encoding="utf-8"?><risdok xmlns="http://www.bka.gv.at">
<metadaten />
<nutzdaten>
<abschnitt nr="1" typ="ns"><kzinhalt typ="p"><absatz typ="kz" halign="j"><tab align="z" position="212,65" leader="o" />Bundesrecht</absatz></kzinhalt><fzinhalt typ="p"><absatz typ="fz" halign="j">www.ris.bka.gv.at Seite <feld code="+PAGE+">1</feld></absatz></fzinhalt>
<ueberschrift typ="titel" halign="j">Kurztitel</ueberschrift><absatz typ="erltext" ct="kurztitel" halign="j">Allgemeines bürgerliches Gesetzbuch</absatz>
<ueberschrift typ="titel" halign="j">Kundmachungsorgan</ueberschrift><absatz typ="erltext" ct="kundmachungsorgan" halign="j">JGS Nr. 946/1811 zuletzt geändert durch BGBl. I Nr. 59/2017</absatz>
<ueberschrift typ="titel" halign="j">Typ</ueberschrift><absatz typ="erltext" ct="typ" halign="j">BG</absatz>
<ueberschrift typ="titel" halign="j">§/Artikel/Anlage</ueberschrift><absatz typ="erltext" ct="artikel_anlage" halign="j">§ 20</absatz>
<ueberschrift typ="titel" halign="j">Inkrafttretensdatum</ueberschrift><absatz typ="erltext" ct="ikra" halign="j">01.01.2021</absatz>
<ueberschrift typ="titel" halign="j">Abkürzung</ueberschrift><absatz typ="erltext" ct="abkuerzung" halign="j">ABGB</absatz>
<ueberschrift typ="titel" halign="j">Text</ueberschrift>
<ueberschrift typ="para" ct="text" halign="c">Unterlassungs- und Beseitigungsanspruch</ueberschrift>
<absatz typ="abs" ct="text" halign="j"><gldsym>§ 20.</gldsym> (1) Wer verletzt worden ist, kann nach § 1330 ABGB und BGBl. I Nr. 148/2020 auf Unterlassung klagen:</absatz>
<liste><literaliste ebene="1"><listelem ct="text"><symbol stellen="2">a)</symbol>der Verletzer selbst;</listelem><listelem ct="text"><symbol stellen="2">b)</symbol>dessen Gehilfe.</listelem></literaliste><schluss typ="Ziff" ct="text">Die Richtlinie 2000/31/EG bleibt unberührt.</schluss></liste>
<abstand ct="text" halign="l" />
<table><tr><td><absatz typ="tabtext" ct="text" halign="l">Frist:</absatz></td><td><absatz typ="tabtext" ct="text" halign="l">drei Jahre</absatz></td></tr></table>
<ueberschrift typ="titel" halign="j">Schlagworte</ueberschrift><absatz typ="erltext" ct="schlagworte" halign="j">Persönlichkeitsschutz</absatz>
<ueberschrift typ="titel" halign="j">Dokumentnummer</ueberschrift><absatz typ="erltext" ct="doknr" halign="j">NOR40192976</absatz>
</abschnitt></nutzdaten><layoutdaten paperf="7" />
</risdok>"""  # noqa: E501 -- a RIS provision as the API serves it, trimmed


def _chunks(tmp_path: Path) -> tuple[Any, Any, list[Any]]:
    path = tmp_path / "NOR40192976.xml"
    path.write_text(PROVISION, encoding="utf-8")
    profile = default_registry().get("at_ris@1.0")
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
    return raw, doc, list(e.fn(doc, b))


def test_a_provision_cites_by_its_law_s_short_title(tmp_path: Path) -> None:
    raw, _, chunks = _chunks(tmp_path)
    assert raw.extraction.warnings == []
    one, table = chunks
    # A table is a chunk of its own, cited as the provision it is in.
    assert table.identifier == one.identifier and table.attrs["kind"] == "table"
    assert "| Frist: | drei Jahre |" in table.body
    assert one.identifier == "§ 20 Allgemeines bürgerliches Gesetzbuch"
    assert one.heading_path == "Allgemeines bürgerliches Gesetzbuch › § 20"
    # The gazette it was first promulgated in, ✗ the amendment after it.
    assert (one.regulation_type, one.regulation_number, one.year) == (
        "BG",
        "JGS Nr. 946/1811",
        1811,
    )


def test_the_metadata_is_not_text_and_the_text_reads_as_printed(tmp_path: Path) -> None:
    _, _, [one, _table] = _chunks(tmp_path)
    body = one.body
    assert body.startswith("Unterlassungs- und Beseitigungsanspruch\n\n§ 20. (1) Wer verletzt")
    # A list item's symbol opens it, with a space (`text.breaks`, `break_before_tail`).
    assert "a) der Verletzer selbst;" in body and "b) dessen Gehilfe." in body
    assert "Die Richtlinie 2000/31/EG bleibt unberührt." in body
    for furniture in ("Kurztitel", "JGS Nr.", "Persönlichkeitsschutz", "NOR40192976", "Seite"):
        assert furniture not in body


def test_signals(tmp_path: Path) -> None:
    _, doc, chunks = _chunks(tmp_path)
    profile = default_registry().get("at_ris@1.0")
    row, _ = signals.compute(chunks, [doc], profile.spec.signals)
    assert row["law_references"] == ["§ 1330 ABGB"]
    assert row["gazette_references"] == ["BGBl. I Nr. 148/2020"]
    assert row["eu_references"] == ["Richtlinie 2000/31/EG"]


# -- the fetch ------------------------------------------------------------------------------

API = "https://data.example/ris/api/v2.6/Bundesrecht?Applikation=BrKons&Fassung.FassungVom=2026-12-05"
FILES = "https://ogd.example/Dokumente/Bundesnormen/"


def _item(ident: str, changed: str) -> dict[str, Any]:
    return {
        "Data": {
            "Metadaten": {
                "Technisch": {"ID": ident},
                "Allgemein": {"Geaendert": changed},
            }
        }
    }


def _page(items: list[dict[str, Any]] | dict[str, Any]) -> bytes:
    hits = {"Hits": {"#text": "3"}, "OgdDocumentReference": items}
    return json.dumps({"OgdSearchResult": {"OgdDocumentResults": hits}}).encode()


PAGES = {
    f"{API}&DokumenteProSeite=Two&Seitennummer=1": _page(
        [_item("NOR1", "2025-10-28"), _item("NOR2", "2015-04-08")]
    ),
    # A page of one item holds it as an object, ✗ a list: the API's JSON is converted XML.
    f"{API}&DokumenteProSeite=Two&Seitennummer=2": _page(_item("NOR3", "2020-01-01")),
}


def _corpus(root: Path) -> CorpusSpec:
    return CorpusSpec.model_validate(
        {
            "id": "at_ris",
            "title": "t",
            "sources": {"root": str(root), "snapshot": "current.txt"},
            "fetch": {
                "kind": "json_api",
                "listing": API,
                "files": FILES,
                "items": "OgdSearchResult.OgdDocumentResults.OgdDocumentReference",
                "id_field": "Data.Metadaten.Technisch.ID",
                "edition_field": "Data.Metadaten.Allgemein.Geaendert",
                "item_url": FILES + "{id}/{id}.xml",
                "item_path": "{id}/{edition}.xml",
                "paging": "page",
                "limit_param": "DokumenteProSeite",
                "offset_param": "Seitennummer",
                "page_size": 2,
                "page_size_value": "Two",
                "edition": "20261205",
                "delay_s": 1.0,
            },
            "provenance": {"base_url": FILES, "url_map": "url_map.jsonl"},
        }
    )


def test_the_listing_is_paged_by_number_and_kept(tmp_path: Path) -> None:
    asked: list[str] = []
    slept: list[float] = []

    def opener(url: str, headers: dict[str, str], timeout: float) -> io.BytesIO:
        asked.append(url)
        return io.BytesIO(PAGES.get(url, b"<risdok/>"))

    Fetcher(_corpus(tmp_path), opener=opener, sleep=slept.append).run()
    assert asked[:2] == list(PAGES)
    lines = (tmp_path / "current.txt").read_text(encoding="utf-8").splitlines()
    assert [x for x in lines if not x.startswith("#")] == [
        "NOR1/2025-10-28.xml",
        "NOR2/2015-04-08.xml",
        "NOR3/2020-01-01.xml",
    ]
    # One pause between the two pages, one after each of the three files.
    assert slept == [1.0, 1.0, 1.0, 1.0]
    asked.clear()
    Fetcher(_corpus(tmp_path), opener=opener, sleep=lambda _: None).run()
    # A rerun reads its listing from disk and finds every file present.
    assert asked == []


def test_several_listings_file_each_item_under_a_field_it_states(tmp_path: Path) -> None:
    """! `fetch.listings` reads further listings like the first (RIS lists one court at a
    time), and `fetch.item_fields` puts a field the item states into its URL and path:
    a decision lives under its court, which only the item says."""
    courts = "https://data.bka.gv.at/ris/api/v2.6/Judikatur"
    docs = "https://ogd.ris.bka.gv.at/Dokumente/"

    def decision(ident: str, court: str) -> dict[str, Any]:
        row = _item(ident, "2026-11-09")
        row["Data"]["Metadaten"]["Technisch"]["Applikation"] = court
        return row

    pages = {
        f"{courts}?Applikation=Vfgh&DokumenteProSeite=Two&Seitennummer=1": _page(
            decision("JFR_1", "Vfgh")
        ),
        f"{courts}?Applikation=Vwgh&DokumenteProSeite=Two&Seitennummer=1": _page(
            decision("JWR_1", "Vwgh")
        ),
    }
    corpus = _corpus(tmp_path).model_dump()
    corpus["fetch"] |= {
        "listing": f"{courts}?Applikation=Vfgh",
        "listings": [f"{courts}?Applikation=Vwgh"],
        "files": docs,
        "item_url": docs + "{court}/{id}/{id}.xml",
        "item_path": "{court}/{id}/{edition}.xml",
        "item_fields": {"court": "Data.Metadaten.Technisch.Applikation"},
    }
    corpus["provenance"]["base_url"] = docs
    asked: list[str] = []

    def opener(url: str, headers: dict[str, str], timeout: float) -> io.BytesIO:
        asked.append(url)
        return io.BytesIO(pages.get(url, b"<risdok/>"))

    Fetcher(CorpusSpec.model_validate(corpus), opener=opener, sleep=lambda _: None).run()
    assert asked[:2] == list(pages)
    assert sorted(asked[2:]) == [
        docs + "Vfgh/JFR_1/JFR_1.xml",
        docs + "Vwgh/JWR_1/JWR_1.xml",
    ]
    lines = (tmp_path / "current.txt").read_text(encoding="utf-8").splitlines()
    assert [x for x in lines if not x.startswith("#")] == [
        "Vfgh/JFR_1/2026-11-09.xml",
        "Vwgh/JWR_1/2026-11-09.xml",
    ]


def test_the_corpus_loads() -> None:
    corpus = CorpusSpec.find("at_ris")
    assert corpus.extract.profile == "at_ris@1.0"
    assert corpus.fetch is not None and corpus.fetch.paging == "page"


def test_a_norm_with_metadata_only_is_empty_and_a_bare_text_fails(tmp_path: Path) -> None:
    import pytest

    from extract.base import ExtractionEmpty, ExtractionFailed

    # ! RIS serves older laws as a title, a gazette and a date with no `Text`.
    head, _, rest = PROVISION.partition(
        '<ueberschrift typ="titel" halign="j">Text</ueberschrift>'
    )
    tail = rest[rest.index('<ueberschrift typ="titel" halign="j">Schlagworte') :]
    path = tmp_path / "current.xml"
    path.write_text(head + tail, encoding="utf-8")
    profile = default_registry().get("at_ris@1.0")
    with pytest.raises(ExtractionEmpty, match="metadata only"):
        XmlExtractor().extract(path, title="x", url="u", profile=profile)
    # A text paragraph that reads as nothing is lost text, ✗ an empty norm.
    path.write_text(
        head + '<absatz typ="abs" ct="text" halign="j"> </absatz>' + tail, encoding="utf-8"
    )
    with pytest.raises(ExtractionFailed, match="produced no text"):
        XmlExtractor().extract(path, title="x", url="u", profile=profile)
