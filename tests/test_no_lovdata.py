"""Norway's Lovdata public data: `fetch.kind: listing` over a JSON list of tar.bz2 archives
named relative to the API, and the `lovdata` dialect, whose XHTML states its meaning in
`class` attributes (`docs/sources/SOURCE_NO_LOVDATA.md`)."""

from __future__ import annotations

import io
import json
import tarfile
from pathlib import Path
from typing import Any

import pytest

from chunk import Builder, ChunkConfig, get
from extract.base import ExtractionEmpty
from extract.structure import Structurer
from extract.xml import XmlExtractor
from sources.fetch import Fetcher
from spec import default_registry
from spec.corpus import CorpusSpec

API = "https://api.lovdata.example/v1/publicData/"

HEADER = """<header class="documentHeader" id="hode"><dl class="data-document-key-info">
<dt class="legacyID">Datokode</dt><dd class="legacyID">{legacy}</dd>
<dt class="ministry">Departement</dt><dd class="ministry"><ul><li>Justis- og beredskapsdepartementet</li></ul></dd>
<dt class="dateInForce">Ikrafttredelse</dt><dd class="dateInForce">2015-10-01, 2008-03-07</dd>
<dt class="titleShort">Korttittel</dt><dd class="titleShort">Straffeloven – strl.</dd>
<dt class="title">Tittel</dt><dd class="title">{title}</dd>
<dt class="refid">RefID</dt><dd class="refid">{refid}</dd>
<dt class="table-of-contents">Innhold</dt><dd class="table-of-contents"><ul class="tocTopUl"><li><a href="#x">§ 4. Ikke tekst</a></li></ul></dd>
</dl></header>"""  # noqa: E501 -- the publisher's markup, one element per line

HEAD = """<!DOCTYPE html><html lang="nb"><head><title>Straffeloven</title>
<base href="https://lovdata.no/" /></head><body>"""

BODY = """<main class="documentBody" id="dokument"><h1>Lov om straff (straffeloven)</h1>
<section class="section" data-name="del1"><h2>Første del. Alminnelige bestemmelser</h2>
<section class="section" data-name="kap1"><h3>Kapittel 1. Straffelovgivningens virkeområde</h3>
<article class="legalArticle" data-name="§4"><h4 class="legalArticleHeader"><span class="legalArticleValue">§ 4</span>. <span class="legalArticleTitle">Handlinger i Norge</span><sup class="footnotereference">1</sup></h4>
<article class="legalP">Straffelovgivningen gjelder i Norge, jf. <a href="lov/1930-02-27-3">lov 27. februar 1930 nr. 3</a>.</article>
<article class="legalP">Den gjelder også for handlinger foretatt<ol class="defaultList"><li data-name="a."><article class="listArticle"><article class="legalP">på norsk kontinentalsokkel, og</article></article></li><li data-name="b."><article class="listArticle"><article class="legalP">på norsk fartøy.</article></article></li></ol></article>
<article class="changesToParent">Endret ved lover <a href="lov/2005-06-17-90">17 juni 2005 nr. 90</a>.</article>
<footer class="footnotes"><article class="footnote"><span class="footnoteLabel">1</span>Jf. direktiv 2005/60/EF.</article></footer>
</article>
<article class="legalArticle" data-name="§5"><h4 class="legalArticleHeader"><span class="legalArticleValue">§ 5</span>. <span class="legalArticleTitle">(Opphevet)</span></h4></article>
<article class="legalArticle" data-name="§7"><h4 class="legalArticleHeader"><span class="legalArticleValue">§ 7</span>. <span class="legalArticleTitle">(Opphevet)</span></h4><article class="changesToParent">Opphevet ved lov 25 juni 1965 nr. 1.</article></article>
<article class="legalArticle" data-name="§6"><h4 class="legalArticleHeader"><span class="legalArticleValue">§ 6</span>. <span class="legalArticleTitle">Ny ordlyd</span></h4>
<article class="legalP">Gjelder i dag.</article>
<article class="futureLegalArticle"><span class="futureLegalArticleHeader">§ 6 skal lyde:</span><article class="legalP">Gjelder fra 2027.</article></article>
</article>
</section></section>
<section class="section" data-name="vedlegg1"><h2>Vedlegg 1. Konvensjoner</h2>
<section class="section"><h3>EUROPAPARLAMENTS- OG RÅDSFORORDNING (EU) 2016/679</h3>
<article class="legalArticle" data-name="a1"><h4 class="legalArticleHeader"><span class="legalArticleValue">Artikkel 1</span>. <span class="legalArticleTitle">Formål</span></h4><article class="legalP">Forordningen fastsetter regler.</article></article>
</section>
<section class="section"><h3>Protokoll nr. 4</h3>
<article class="legalArticle" data-name="emkn/a1"><h4 class="legalArticleHeader"><span class="legalArticleValue">Artikkel 1</span>. <span class="legalArticleTitle">Forbud</span></h4><article class="legalP">Ingen skal fratas friheten.</article></article>
<section class="section"><div role="heading" aria-level="7">VEDLEGG III<br />Sammenligningstabell</div>
<article class="defaultP"><table><tbody><tr class="startGroup"><td>Artikkel 1</td><td>§ 4<br />første ledd</td></tr></tbody></table></article>
</section></section></section>
</main></body></html>"""  # noqa: E501 -- the publisher's markup

LAW = (
    HEAD
    + HEADER.format(
        legacy="LOV-2005-05-20-28",
        title="Lov om straff (straffeloven)",
        refid="lov/2005-05-20-28",
    )
    + BODY
)


def _chunks(tmp_path: Path, xml: str = LAW) -> tuple[Any, dict[str, Any]]:
    path = tmp_path / "nl-20050520-028.xml"
    path.write_text(xml, encoding="utf-8")
    profile = default_registry().get("no_lovdata@1.0")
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


def test_provisions_cite_by_lovdata_id_and_designation(tmp_path: Path) -> None:
    raw, chunks = _chunks(tmp_path)
    # Every element is named by tag and class, and every name is declared: no warnings.
    assert raw.extraction.warnings == []
    four = chunks["LOV-2005-05-20-28 § 4"]
    assert (four.regulation_type, four.regulation_number, four.about, four.year) == (
        "lov",
        "LOV-2005-05-20-28",
        "Lov om straff (straffeloven)",
        2005,
    )
    assert four.enacting_body == "Justis- og beredskapsdepartementet"
    # An act in force in stages states each date: the first is read.
    assert str(four.effective_date) == "2015-10-01"
    assert four.heading_path == (
        "Lov om straff (straffeloven) › Første del. Alminnelige bestemmelser"
        " › Kapittel 1. Straffelovgivningens virkeområde › § 4. Handlinger i Norge"
    )


def test_text_runs_and_list_markers_read_as_printed(tmp_path: Path) -> None:
    _, chunks = _chunks(tmp_path)
    body = chunks["LOV-2005-05-20-28 § 4"].body
    # `Text.mixed`: the link stays in its sentence, ✗ a paragraph of its own.
    assert "Straffelovgivningen gjelder i Norge, jf. lov 27. februar 1930 nr. 3." in body
    # `Text.markers`: the stylesheet's `a.` opens the item.
    assert "a. på norsk kontinentalsokkel, og" in body and "b. på norsk fartøy." in body
    # The amendment note and the footnote are read with the provision; the footnote's
    # reference number is not.
    assert "Endret ved lover 17 juni 2005 nr. 90." in body and "Jf. direktiv 2005/60/EF" in body
    assert "Handlinger i Norge^1" not in chunks["LOV-2005-05-20-28 § 4"].heading_path


def test_repealed_and_future_wording_are_not_read(tmp_path: Path) -> None:
    raw, chunks = _chunks(tmp_path)
    assert "LOV-2005-05-20-28 § 5" not in chunks
    assert raw.extraction.params["reserved"] == {"article": 1}
    # One that prints its repeal note is kept: the note says when, and by what.
    assert chunks["LOV-2005-05-20-28 § 7"].body == "Opphevet ved lov 25 juni 1965 nr. 1."
    six = chunks["LOV-2005-05-20-28 § 6"].body
    assert "Gjelder i dag." in six and "2027" not in six


def test_an_incorporated_act_cites_its_articles_within_it(tmp_path: Path) -> None:
    _, chunks = _chunks(tmp_path)
    # A section naming an EEA act: its articles number from 1 again.
    assert "LOV-2005-05-20-28 RÅDSFORORDNING (EU) 2016/679 Artikkel 1" in chunks
    # Lovdata's own prefix (`emkn/a1`) and the protocol's section, together.
    assert "LOV-2005-05-20-28 emkn Protokoll nr. 4 Artikkel 1" in chunks


def test_a_heading_past_h6_and_its_break_read_with_a_space(tmp_path: Path) -> None:
    _, chunks = _chunks(tmp_path)
    table = next(c for i, c in chunks.items() if "Sammenligningstabell" in c.heading_path)
    # `Text.break_before_tail`: `VEDLEGG III<br/>Sammenligningstabell`, ✗ `IIISammen…`.
    assert table.heading_path.endswith("› VEDLEGG III Sammenligningstabell")
    assert table.identifier == "LOV-2005-05-20-28 VEDLEGG III"
    # A `<tr class="startGroup">` is still a row (`names.keep`), its cell's break a space.
    assert "§ 4 første ledd" in table.body


def test_a_text_that_states_only_its_title_is_empty_not_failed(tmp_path: Path) -> None:
    bare = LAW[: LAW.index("<section")] + "</main></body></html>"
    with pytest.raises(ExtractionEmpty, match="states no text"):
        _chunks(tmp_path, bare)


# -- the fetch ------------------------------------------------------------------------------


def _tar_bz2(members: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:bz2") as archive:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def test_the_json_list_names_archives_relative_to_the_api(tmp_path: Path) -> None:
    listing = json.dumps(
        [
            {"filename": "gjeldende-lover.tar.bz2", "sizeBytes": "1"},
            {"filename": "lovtidend-avd1-2026.tar.bz2", "sizeBytes": "1"},
            {"filename": "gjeldende-sentrale-forskrifter.tar.bz2", "sizeBytes": "1"},
        ]
    ).encode()
    files = {
        f"{API}list": listing,
        f"{API}get/gjeldende-lover.tar.bz2": _tar_bz2({"nl/nl-20050520-028.xml": LAW.encode()}),
        f"{API}get/gjeldende-sentrale-forskrifter.tar.bz2": _tar_bz2(
            {"sf/sf-20130408-0391.xml": LAW.encode(), "del/sf-19570607-3391.xml": LAW.encode()}
        ),
    }

    def opener(url: str, headers: dict[str, str], timeout: float) -> io.BytesIO:
        return io.BytesIO(files[url])

    corpus = CorpusSpec.model_validate(
        {
            "id": "no_lovdata",
            "title": "t",
            "sources": {"root": str(tmp_path), "snapshot": "current.txt"},
            "fetch": {
                "kind": "listing",
                "listing": f"{API}list",
                "files": f"{API}get/",
                "links": (
                    r'"filename"\s*:\s*'
                    r'"(?P<url>gjeldende-(?:lover|sentrale-forskrifter)\.tar\.bz2)"'
                ),
                "edition": "20261204",
                "paths": ["*/*.xml"],
                "documents": ["*/*.xml"],
            },
            "provenance": {
                "base_url": f"{API}get/",
                "archive_suffix": ".tar.bz2",
                "url_map": "url_map.jsonl",
            },
        }
    )
    Fetcher(corpus, opener=opener, sleep=lambda _: None).run()

    lines = (tmp_path / "current.txt").read_text(encoding="utf-8").splitlines()
    member = "20261204/gjeldende-lover/nl/nl-20050520-028.xml"
    # The gazette archive is not wanted: only the two consolidated sets.
    assert [x for x in lines if not x.startswith("#")] == [
        member,
        "20261204/gjeldende-sentrale-forskrifter/del/sf-19570607-3391.xml",
        "20261204/gjeldende-sentrale-forskrifter/sf/sf-20130408-0391.xml",
    ]
    assert corpus.url_for(member) == f"{API}get/gjeldende-lover.tar.bz2#nl/nl-20050520-028.xml"


def test_the_corpus_loads() -> None:
    corpus = CorpusSpec.load(Path(__file__).parents[1] / "corpora" / "no_lovdata.yaml")
    assert corpus.extract.profile == "no_lovdata@1.0"
    assert corpus.fetch is not None and corpus.fetch.kind == "listing"
