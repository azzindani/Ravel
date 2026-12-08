"""Sweden's Riksdag open data: a `<dokument>` whose `<html>` holds the text as escaped HTML,
read by `document.embedded_html` (`extract/html_tree.py`), with scans read by OCR left out
(`document.exclude`) (`docs/sources/SOURCE_SE_RIKSDAGEN.md`)."""

from __future__ import annotations

import html
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pytest

from chunk import Builder, ChunkConfig, get
from extract.base import ExtractionEmpty
from extract.html_tree import parse_html
from extract.structure import Structurer
from extract.xml import XmlExtractor
from spec import default_registry

PROFILE = "se_riksdagen@1.0"


def _dokument(
    body: str, *, fmt: str = "html-ec", typrubrik: str = "Proposition 2022/23:143"
) -> str:
    return f"""<dokument>
<hangar_id>5183210</hangar_id><dok_id>HA03143</dok_id><rm>2022/23</rm>
<beteckning>143</beteckning><typ>prop</typ><subtyp>prop</subtyp><doktyp>prop</doktyp>
<typrubrik>{typrubrik}</typrubrik><dokumentnamn>Proposition</dokumentnamn>
<tempbeteckning/><organ>Klimat- och näringslivsdepartementet</organ><mottagare>CU</mottagare>
<nummer>143</nummer><slutnummer>0</slutnummer><datum>2023-09-11 00:00:00</datum>
<systemdatum>2023-11-22 16:19:01</systemdatum><publicerad>2023-09-11 00:00:00</publicerad>
<titel>Näringsförbud till följd av förbud i en annan stat</titel><subtitel/>
<status>Klar</status><htmlformat>{fmt}</htmlformat><relaterat_id/><source>prop-RIM</source>
<sourceid>ab25</sourceid><metadata/>
<dokument_url_text>https://data.riksdagen.se/dokument/HA03143/text</dokument_url_text>
<dokument_url_html>https://data.riksdagen.se/dokument/HA03143</dokument_url_html>
<dokumentstatus_url_xml>https://data.riksdagen.se/dokumentstatus/HA03143</dokumentstatus_url_xml>
<html>{html.escape(body)}</html>
</dokument>"""


PDF_HTML = """<!DOCTYPE HTML><HTML><HEAD><STYLE>#page_1 {position:relative}</STYLE>
<TITLE>Näringsförbud</TITLE></HEAD><BODY><DIV id="page_1">
<P class="p0 ft0">Regeringens proposition 2022/23:143</P>
<P class="p1 ft1">Näringsförbud till följd av förbud i en annan stat</P>
<P class="p2 ft2">Regeringen överlämnar denna proposition till riksdagen.
<TABLE><TR><TD><P>Lag</P><TD><P>SFS</P>
<TR><TD><P>Lag om näringsförbud</P><TD><P>SFS 2014:836</P>
<TR><TD><P>Konkurslag</P><TD><P>SFS 1987:672</P></TABLE>
<P class="p3 ft2">Se även prop. 2013/14:1 och SOU 2021:12.</P>
<INGENBILD zsrc="x.jpg"></DIV></BODY></HTML>"""


def _chunks(tmp_path: Path, xml: str) -> tuple[Any, list[Any]]:
    path = tmp_path / "HA03143.xml"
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


def test_the_html_inside_is_read_and_cited_by_type_session_and_number(tmp_path: Path) -> None:
    raw, chunks = _chunks(tmp_path, _dokument(PDF_HTML))
    assert raw.extraction.warnings == []
    # The text, and the table as a chunk of its own: both cite the document.
    assert [c.attrs.get("kind") for c in chunks] == [None, "table"]
    assert {c.identifier for c in chunks} == {"prop 2022/23:143"}
    chunk, table = chunks
    assert chunk.identifier == "prop 2022/23:143"
    assert (chunk.regulation_type, chunk.regulation_number, chunk.year) == (
        "prop",
        "2022/23:143",
        2023,
    )
    assert chunk.about == "Näringsförbud till följd av förbud i en annan stat"
    assert chunk.enacting_body == "Klimat- och näringslivsdepartementet"
    # The style sheet and the title are dropped; the text and the table are read.
    assert "position:relative" not in chunk.body
    assert "Regeringen överlämnar denna proposition" in chunk.body
    assert "SFS 2014:836" in table.body


@pytest.mark.parametrize(
    ("fmt", "body"),
    [
        ("skanning2007", "<p>Riksdagens protokoll 1977/78:72</p>"),
        (
            "html",
            '<div class="brask">Observera att dokumentet är inskannat och fel kan '
            "förekomma.</div><p>Mot. 1974:607</p>",
        ),
        (
            "html-ec",
            '<div class="dok"><div class="sida"><div class="block"><p>KU 1972: 32'
            "</p></div></div></div>",
        ),
        # Never converted: a title and a placeholder, no text.
        (
            "base64",
            "<h1>Förordning om fiskemöjligheter i Östersjön 2019</h1>\n[konvertering pågår]",
        ),
    ],
)
def test_a_scan_or_a_placeholder_is_left_out(tmp_path: Path, fmt: str, body: str) -> None:
    with pytest.raises(ExtractionEmpty, match="left out"):
        _chunks(tmp_path, _dokument(body, fmt=fmt))


def test_plain_text_is_split_at_its_blank_lines(tmp_path: Path) -> None:
    text = "Regeringens skrivelse\n2001/02:148\n\n" + "\n\n".join(
        f"Stycke {n}. " + "ord " * 300 for n in range(8)
    )
    _raw, chunks = _chunks(tmp_path, _dokument(text, fmt="text/tml", typrubrik=""))
    assert len(chunks) > 1  # paragraphs give the chunker boundaries to split at
    assert all(c.identifier == "prop 2022/23:143" for c in chunks)


def test_the_builder_closes_what_html_leaves_open() -> None:
    root = parse_html(
        "<HEAD><STYLE>x{}</STYLE></HEAD><P>one<P>two<br>three<TABLE><TR><TD>a<TD>b<TR><TD>c"
        "</TABLE><IMG src=x></p></i>",
        "div",
    )
    assert ET.tostring(root, encoding="unicode") == (
        "<div><p>one</p><p>two<br />three</p><table><tr><td>a</td><td>b</td></tr><tr><td>c"
        '</td></tr></table><img src="x" /></div>'
    )


def test_a_blank_line_of_breaks_ends_a_paragraph() -> None:
    root = parse_html(
        "Regeringens proposition<br> 1997/98:71<br> <br> Förstärkt<br>tillsyn", "div"
    )
    assert [p.tag for p in root] == ["p", "p"]
    assert "".join(root[0].itertext()) == "Regeringens proposition 1997/98:71"
    assert [c.tag for c in root[1]] == ["br"]  # a single break stays inside its paragraph


def test_a_record_with_no_html_states_no_text(tmp_path: Path) -> None:
    """272 records are metadata alone, every field empty and no `<html>` (`GD01SkU31`)."""
    stub = "<dokument><dok_id>GD01SkU31</dok_id><rm/><beteckning/><doktyp/><titel/></dokument>"
    with pytest.raises(ExtractionEmpty, match="states no text"):
        _chunks(tmp_path, stub)


def test_a_scan_served_as_page_images_only_is_left_out(tmp_path: Path) -> None:
    """A Ds of 1990 filed as `html-ec`: a style sheet and one image per page (`GEB429`)."""
    pages = (
        '<div style="margin-left:-50px;"><!-- APA-123 --><STYLE>#page_1 {position:relative}'
        '</STYLE><DIV id="page_1"><DIV id="dimg1"><IMG src="http://data.riksdagen.se/fil/'
        'GEB429/GEB4291x1.jpg" id="img1"></DIV></DIV></div>'
    )
    with pytest.raises(ExtractionEmpty, match="left out"):
        _chunks(tmp_path, _dokument(pages))


PAGES_HTML = """<HTML><BODY><DIV id="page_2">
<TABLE><TR><TD><P>SOU 2004:12</P><TD><P>Bilaga 3</P><TR><TD><TD></TABLE>
<P>Utredningen föreslår en ny lag om näringsförbud.</P>
<TABLE><TR><TD><P>2013/14:KU20</P><TD><P>BILAGA B</P><TD><P>UTFRÅGNINGAR</P></TABLE>
<TABLE><TR><TD><P>Nuvarande lydelse</P><TD><P>Föreslagen lydelse</P></TABLE>
<P>38 § Den som har ålagts näringsförbud får inte driva näring.</P>
<TABLE><TR><TD><P>Stockholm den 27 september 2013</P><TD><P>Krister Hammarbergh (M)</P></TABLE>
</DIV></BODY></HTML>"""


def test_running_headers_are_dropped_and_small_grids_read_as_text(tmp_path: Path) -> None:
    raw, chunks = _chunks(tmp_path, _dokument(PAGES_HTML))
    # Two running headers, counted; no table is left, so one chunk holds the text.
    assert raw.extraction.params["skipped"]["running header: table"] == 2
    assert raw.tables == []
    assert [c.attrs.get("kind") for c in chunks] == [None]
    body = chunks[0].body
    assert "SOU 2004:12" not in body and "UTFRÅGNINGAR" not in body
    assert "Nuvarande lydelse Föreslagen lydelse" in body
    assert "Stockholm den 27 september 2013 Krister Hammarbergh (M)" in body


def test_preformatted_text_is_split_at_its_blank_lines(tmp_path: Path) -> None:
    """The old committee reports hold their text in `<pre>`, hard-wrapped, a blank line
    between paragraphs: `bet 2001/02:FiU1` read as one block of 236,193 tokens."""
    paragraphs = [f"Stycke {n}.\n" + "ord ord ord\n" * 120 for n in range(8)]
    pre = "<pre>Utskottets överväganden\n\n\n" + "\n\n".join(paragraphs) + "</pre>"
    raw, chunks = _chunks(tmp_path, _dokument(pre, fmt="html"))
    texts = [b.text for b in raw.blocks if b.text]
    assert "Utskottets överväganden" in texts  # a paragraph of its own, after the title
    assert sum(t.startswith("Stycke ") for t in texts) == 8
    assert "\n" not in "".join(texts)  # a hard-wrapped line is a space, ✗ a break
    assert len(chunks) > 1
    assert max(c.token_count for c in chunks) <= 1024


def test_preformatted_text_with_no_blank_line_stays_one_paragraph() -> None:
    root = parse_html("<pre>one\ntwo</pre>", "div", preformatted=frozenset({"pre"}))
    assert [c.tag for c in root] == ["pre"]
    assert root[0].text == "one\ntwo" and len(root[0]) == 0


def test_a_paragraph_over_the_budget_is_cut_after_a_sentence(tmp_path: Path) -> None:
    """A justified `<pre>` report prints no blank line between its paragraphs."""
    sentences = [f"Mening {n} anförs bl.a. av utskottet om budgeten." for n in range(400)]
    lines = (" ".join(sentences[i : i + 3]) for i in range(0, 400, 3))
    pre = "<pre>" + "\n".join(lines) + "</pre>"
    _raw, chunks = _chunks(tmp_path, _dokument(pre, fmt="html"))
    assert len(chunks) > 1
    assert max(c.token_count for c in chunks) <= 1024
    bodies = [c.body for c in chunks]
    assert all(b.rstrip().endswith("budgeten.") for b in bodies)  # whole sentences
    assert " ".join(bodies) == " ".join(sentences)  # verbatim, nothing lost
