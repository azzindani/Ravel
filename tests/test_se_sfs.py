"""Sweden's statutes: the `sfs` dialect reads the Riksdag's flat HTML as chapters and
sections (`SFS 1998:808 2 kap. 3 §`) and leaves a repealed statute out
(`docs/sources/SOURCE_SE_SFS.md`)."""

from __future__ import annotations

import html
from pathlib import Path
from typing import Any

import pytest

from chunk import Builder, ChunkConfig, get
from extract.base import ExtractionEmpty
from extract.html_tree import parse_html
from extract.structure import Structurer
from extract.xml import XmlExtractor
from spec import default_registry

TEXT = """<style>.document div {}</style><b>SFS nr</b>: 1998:808<br />
<b>Departement/myndighet</b>: Klimatdepartementet <br /><hr />
<div class="sfstoc"><h3>Innehåll:</h3><ul><li>1 kap. Mål</li></ul></div>
<div><p><a name="S1"></a></p><br /><h2>FÖRSTA  AVDELNINGEN</h2>
<br /><h3 name="K1"><a name="K1">1 kap. Mål
</a></h3><p><a name="S2"></a></p><a class="paragraf" name="K1P1"><b>1 §</b></a>
Balken syftar till att främja en hållbar utveckling.<p><a name="K1P1S2"></a></p>
Den ska tillämpas enligt lagen (1966:314).<br /><i>Lag (2026:507)</i>.
<br /><br /><h3 name="K2"><a name="K2">2 kap. Hänsyn</a></h3><br /><br />
<i>/Rubriken träder i kraft I:2027-01-01/</i>
<h4 name="Bevis"><a name="Bevis">Bevisbörda</a></h4>
<a class="paragraf" name="K2P3"><b>3 a §</b></a> Alla ska visa hänsyn.
<br /><h3 name="overgang"><a name="overgang">Övergångsbestämmelser</a></h3>
1999:385<br />Denna lag träder i kraft den 1 juli 1999.</div>"""


def _statute(repealed: str | None = None, text: str = TEXT) -> str:
    gone = (
        f"<uppgift><kod>upphavd</kod><namn>upphavd</namn><text>{repealed}</text></uppgift>"
        if repealed
        else ""
    )
    return f"""<dokumentstatus><dokument><dok_id>sfs-1998-808</dok_id><rm>1998</rm>
<beteckning>1998:808</beteckning><typ>sfs</typ><organ>Klimatdepartementet</organ>
<datum>1998-06-11 00:00:00</datum><titel>Miljöbalk (1998:808)</titel>
<text>FÖRSTA AVDELNINGEN</text><html>{html.escape(text)}</html></dokument>
<dokuppgift><uppgift><kod>artal</kod><namn>artal</namn><text>1998</text></uppgift>{gone}
</dokuppgift></dokumentstatus>"""


def _chunks(tmp_path: Path, xml: str) -> tuple[Any, list[Any]]:
    path = tmp_path / "sfs-1998-808.xml"
    path.write_text(xml, encoding="utf-8")
    profile = default_registry().get("se_sfs@1.0")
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


def test_a_section_is_cited_with_its_chapter(tmp_path: Path) -> None:
    raw, chunks = _chunks(tmp_path, _statute())
    assert not raw.extraction.warnings
    ids = [c.identifier for c in chunks]
    assert "SFS 1998:808 1 kap. 1 §" in ids
    assert "SFS 1998:808 2 kap. 3 a §" in ids
    assert "SFS 1998:808 övergångsbestämmelser" in ids
    section = next(c for c in chunks if c.identifier.endswith("3 a §"))
    assert section.heading_path == (
        "Miljöbalk (1998:808) › FÖRSTA AVDELNINGEN › 2 kap. Hänsyn › Bevisbörda › 3 a §"
    )
    assert (section.enacting_body, str(section.year)) == ("Klimatdepartementet", "1998")


def test_the_registers_lines_and_contents_are_not_the_law(tmp_path: Path) -> None:
    _, chunks = _chunks(tmp_path, _statute())
    text = "\n".join(c.body for c in chunks)
    for gone in ("SFS nr", "Departement/myndighet", "Innehåll"):
        assert gone not in text


def test_a_repealed_statute_is_left_out_until_its_day_comes(tmp_path: Path) -> None:
    with pytest.raises(ExtractionEmpty):
        _chunks(tmp_path, _statute("2007-09-01 00:00:00"))
    _, chunks = _chunks(tmp_path, _statute("2030-01-01 00:00:00"))
    assert chunks


def test_blank_lines_divide_paragraphs_unless_told_not_to() -> None:
    text = "one<br/><br/>two"
    assert [e.tag for e in parse_html(text, "div")] == ["p", "p"]
    assert [e.tag for e in parse_html(text, "div", blank_lines=False)] == ["br", "br"]


def test_a_whole_future_wording_is_cited_as_that(tmp_path: Path) -> None:
    future = """
/Omtryck träder i kraft I:2027-04-01<p><a name="S9"></a></p>
<h3><a name="K1">1 kap. Mål</a></h3><a class="paragraf"><b>1 §</b></a> Ny lydelse.
<h3><a>Övergångsbestämmelser</a></h3>2026:1<br />Denna lag träder i kraft 2027.</div>"""
    text = TEXT.removesuffix("</div>") + future
    raw, chunks = _chunks(tmp_path, _statute(text=text))
    assert not raw.extraction.warnings
    by_id = {c.identifier: c for c in chunks}
    assert "Balken syftar" in by_id["SFS 1998:808 1 kap. 1 §"].body
    assert "Ny lydelse." in by_id["SFS 1998:808 1 kap. 1 § (lydelse från 2027-04-01)"].body
    assert "SFS 1998:808 övergångsbestämmelser" in by_id
    assert "SFS 1998:808 övergångsbestämmelser (lydelse från 2027-04-01)" in by_id


def test_a_chapter_in_capitals_is_a_chapter(tmp_path: Path) -> None:
    text = TEXT.replace("2 kap. Hänsyn", "2 KAP. HÄNSYN")
    _, chunks = _chunks(tmp_path, _statute(text=text))
    assert "SFS 1998:808 2 kap. 3 a §" in [c.identifier for c in chunks]
