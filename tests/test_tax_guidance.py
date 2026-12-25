"""Official tax guidance read from JSON: France's BOFiP (one export of every publication,
`bofip`) and HMRC's manuals (GOV.UK's content API, `hmrc_manual`), with the generic rules
they brought: a JSON document as elements, JSON records, `item_page`, `#element`,
`doubled_quotes` (`docs/sources/SOURCE_FR_BOFIP.md`, `docs/sources/SOURCE_UK_HMRC.md`)."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import pytest

from chunk import Builder, ChunkConfig, get
from extract.base import ExtractionEmpty, ExtractionFailed
from extract.html_tree import graft_html
from extract.json_tree import json_element
from extract.structure import Structurer
from extract.xml import XmlExtractor
from sources.fetch import Fetcher
from spec import default_registry
from spec.corpus import CorpusSpec

HTML = (
    '<p class=""paragraphe-western"">Avant tout numéro.</p>'
    '<p class=""numero-de-paragraphe-western"" id=""1_00"">1</p><p>Le bénéfice net.</p>'
    '<h1 id=""I"">I. Documents à produire</h1><h2>A. Déclaration</h2>'
    '<p class=""numero-de-paragraphe-western"">10</p><p>Les entreprises déclarent.</p>'
    '<table><tr><td colspan=""2"">Taux</td></tr><tr><td>25 %</td><td>2026</td></tr></table>'
    "<h1>II. Délais</h1><p>(20)</p><p>Sans objet.</p>"
)


def _publication(number: str = "BOI-IS-BASE-35", **over: Any) -> dict[str, Any]:
    return {
        "type": "Contenu",
        "titre": "IS - Base d'imposition",
        "debut_de_validite": "2026-07-15",
        "serie": "IS",
        "division": None,
        "identifiant_juridique": number,
        "permalien": f"https://bofip.example/bofip/8421-PGP.html/identifiant={number}",
        "contenu": "Le bénéfice net.",
        "contenu_html": HTML,
        **over,
    }


def _section(body: str, title: str = "Introduction") -> dict[str, Any]:
    return {
        "title": title,
        "public_updated_at": "2021-05-19T10:12:13+01:00",
        "withdrawn_notice": {},
        "details": {
            "body": body,
            "section_id": "CG64200",
            "breadcrumbs": [{"section_id": "CG60201C"}],
            "manual": {"base_path": "/hmrc-internal-manuals/capital-gains-manual"},
        },
    }


def _chunks(path: Path, value: Any, ref: str) -> tuple[Any, list[Any]]:
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    profile = default_registry().get(ref)
    raw = XmlExtractor().extract(path, title="x", url="u", profile=profile)
    doc = Structurer(profile).apply(raw)
    e = get("markup")
    config = ChunkConfig(
        max_tokens=1024, min_tokens=0, params=profile.spec.pipeline.chunk.params
    )
    b = Builder(doc=doc, chunker=e.id, version=e.version, config=config, profile=profile)
    return raw, list(e.fn(doc, b))


def test_a_json_document_is_read_as_elements() -> None:
    root = json_element({"a": {"b": ["x", 2, True, None]}, "c": None})
    assert root.tag == "json"
    assert [e.text for e in root.findall("a/b/item")] == ["x", "2", "true", None]
    assert root.find("c") is not None


def test_what_is_not_json_fails_by_name(tmp_path: Path) -> None:
    path = tmp_path / "x.json"
    path.write_text("<html>", encoding="utf-8")
    with pytest.raises(ExtractionFailed, match="x.json: not JSON"):
        XmlExtractor().extract(path, title="x", profile=default_registry().get("uk_hmrc@1.0"))


def test_a_doubled_quote_is_read_as_one() -> None:
    element = json_element('<td colspan=""2"" class="""">Taux</td>', "cell")
    graft_html(element, doubled_quotes=True)
    cell = element.find("div/td")
    assert cell is not None and cell.attrib == {"colspan": "2", "class": ""}


def test_each_numbered_paragraph_is_cited(tmp_path: Path) -> None:
    raw, chunks = _chunks(tmp_path / "p.json", _publication(), "fr_bofip@1.0")
    assert not raw.extraction.warnings
    assert [c.identifier for c in chunks] == [
        "BOI-IS-BASE-35",
        "BOI-IS-BASE-35, § 1",
        "BOI-IS-BASE-35, § 10",
        "BOI-IS-BASE-35, § 10",  # its table, a chunk of its own
        "BOI-IS-BASE-35, § 20",
    ]
    assert chunks[2].heading_path == (
        "IS - Base d'imposition › I. Documents à produire › A. Déclaration › 10"
    )
    assert "25 %" in chunks[3].body
    assert "II. Délais" in (chunks[4].heading_path or "")


def test_commentary_withdrawn_whole_is_left_out_and_in_part_stays(tmp_path: Path) -> None:
    whole = (
        "1\nLes commentaires contenus dans le présent BOI sont\u00a0retirés à compter de 2024."
    )
    with pytest.raises(ExtractionEmpty, match="left out"):
        _chunks(tmp_path / "w.json", _publication(contenu=whole), "fr_bofip@1.0")
    part = (
        "Les commentaires contenus dans le présent I § 30 à 70 sont retirés à compter de 2024."
    )
    assert _chunks(tmp_path / "p.json", _publication(contenu=part), "fr_bofip@1.0")[1]


def test_a_manual_section_is_cited_and_names_its_manual(tmp_path: Path) -> None:
    body = '<p class="call-to-action">May be archived.</p><h2>Relief</h2><p>Given by s222.</p>'
    raw, chunks = _chunks(tmp_path / "s.json", _section(body), "uk_hmrc@1.0")
    assert not raw.extraction.warnings
    assert [(c.identifier, c.heading_path) for c in chunks] == [
        ("HMRC CG64200", "capital-gains—Introduction")
    ]
    assert "Given by s222." in chunks[0].body and "archived" not in chunks[0].body


@pytest.mark.parametrize(
    "body",
    [
        "\n",
        "<p>Page archived as content is out of date</p>\n",
        "<p>This page has been archived.</p>",
        "<p>(This\xa0content has been withheld because of exemptions in the Freedom of "
        "Information Act 2000)</p>\n\n<p>\xa0</p>\n",
        "<p>This guidance has been removed following a review of its content revealed it is "
        "now obsolete.</p>",
        "<p>Archived 22/11/2017 as obsolete</p>",
        '<p class="call-to-action">Some content of this manual is being considered for '
        "archiving. Please email us to let us know as soon as possible.</p>"
        "<p>This page is now obsolete</p>",
        "<p>Text to be added later.</p>",
        '<p class="call-to-action">Some content of this manual is being considered for '
        "archiving.</p>",
        "<p>Page archived. Guidance now in the Investment Funds Manual.</p>",
        "<p>This content has been moved to VATSC02110.</p>",
        "<p>This manual has been withdrawn temporarily to enable a major update.</p>",
        "<p>(This content has been withheld because of exemptions in the Freedom of "
        "Information Act 2000)</p>\n",
    ],
)
def test_a_section_with_no_text_of_its_own_is_left_out(tmp_path: Path, body: str) -> None:
    with pytest.raises(ExtractionEmpty):
        _chunks(tmp_path / "s.json", _section(body), "uk_hmrc@1.0")


def test_a_section_withheld_in_part_stays(tmp_path: Path) -> None:
    body = (
        "<p>Check the return.</p><p>(This content has been withheld because of exemptions "
        "in the Freedom of Information Act 2000)</p>"
    )
    assert len(_chunks(tmp_path / "s.json", _section(body), "uk_hmrc@1.0")[1]) == 1


@pytest.mark.parametrize(
    "body",
    [
        '<p class="call-to-action">Some content of this manual is being considered for '
        "archiving.</p><p>Keep a record of all penalties collected.</p>",
        "<p>Archived accounts are records for six years.</p>",
    ],
)
def test_short_guidance_that_speaks_of_archives_stays(tmp_path: Path, body: str) -> None:
    assert len(_chunks(tmp_path / "s.json", _section(body), "uk_hmrc@1.0")[1]) == 1


def test_guidance_standing_under_a_notice_stays(tmp_path: Path) -> None:
    text = "The return is due by 31 January. " * 12
    body = _section(f"<p>Page archived.</p><p>{text}</p>")
    chunks = _chunks(tmp_path / "s.json", body, "uk_hmrc@1.0")[1]
    assert len(chunks) == 1 and "31 January" in chunks[0].body


def test_a_json_export_is_cut_into_a_file_per_record(tmp_path: Path) -> None:
    spec = CorpusSpec.find("fr_bofip").model_dump(mode="json")
    spec["sources"]["root"] = str(tmp_path)
    corpus = CorpusSpec.model_validate(spec)
    news = _publication("ACTU-2016-1", type="Actualité")
    served = json.dumps([_publication(), news], ensure_ascii=False).encode()
    asked: list[str] = []

    def opener(url: str, headers: dict[str, str], timeout: float) -> io.BytesIO:
        asked.append(url)
        return io.BytesIO(served)

    for _ in range(2):  # a rerun of the same day asks for nothing
        assert Fetcher(corpus, opener=opener, sleep=lambda _: None).run().complete
    assert len(asked) == 1
    listed = (tmp_path / "current.txt").read_text(encoding="utf-8").splitlines()
    (kept,) = [x for x in listed if not x.startswith("#")]
    assert kept.endswith("/8421-PGP.json")
    assert json.loads((tmp_path / kept).read_text(encoding="utf-8")) == _publication()
    assert corpus.url_for(kept) == _publication()["permalien"]


def test_an_item_is_cited_at_its_page_and_recorded_at_its_address(tmp_path: Path) -> None:
    spec = CorpusSpec.find("uk_hmrc").model_dump(mode="json")
    spec["sources"]["root"] = str(tmp_path)
    corpus = CorpusSpec.model_validate(spec)
    links = ["capital-gains-manual/cg1", "sharepoint-tax-manuals-test-site/stmts1"]
    page = {"results": [{"link": f"/hmrc-internal-manuals/{x}"} for x in links]}

    def opener(url: str, headers: dict[str, str], timeout: float) -> io.BytesIO:
        return io.BytesIO(json.dumps(page if "search.json" in url else {}).encode())

    assert Fetcher(corpus, opener=opener, sleep=lambda _: None).run().wanted == 1
    path = "20261225/capital-gains-manual/cg1.json"
    base = "https://www.gov.uk/"
    assert corpus.url_for(path) == f"{base}hmrc-internal-manuals/capital-gains-manual/cg1"
    (entry,) = map(json.loads, (tmp_path / "fetch.jsonl").read_text("utf-8").splitlines())
    assert entry["url"] == f"{base}api/content/hmrc-internal-manuals/capital-gains-manual/cg1"


def test_the_new_rules_change_no_other_hash() -> None:
    other = CorpusSpec.find("fi_finlex")
    assert other.fetch is not None and "item_page" not in other.fetch.model_dump()
    dumped = default_registry().get("se_sfs@1.0").spec.model_dump_json()
    assert '"blank_lines"' in dumped and "doubled_quotes" not in dumped
