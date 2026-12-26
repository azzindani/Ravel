"""`wto`: an agreement's articles, cited by it, and the pages its index is read for."""

from __future__ import annotations

import re
from pathlib import Path

from extract.trial import trial
from spec.corpus import CorpusSpec

PAGE = """<!DOCTYPE html><html><head><title>WTO</title></head><body><div id="page">
<div id="mainContainer"><noscript><p>francais</p></noscript>
<div id="breadcrumbsDiv"><ol><li>home</li></ol></div>
<div class="introDiv"><div class="introTextDiv">
<p class="kickertext">THE WTO AGREEMENTS: X</p><h1>Agreement on Safeguards</h1></div></div>
<div class="mainDiv"><div class="leftCol"><ul><li>Article 1: Contents list</li></ul></div>
<div class="centerCol"><h1>PART I</h1><h2>Article 1</h2><p class="center">General Provision</p>
<table><tr><td>1.</td><td>This Agreement establishes rules for the application of safeguard
measures.</td></tr><tr><td>2.</td><td>It applies to every Member of the organization named.</td>
</tr></table><h2>Article 2</h2><p>A Member may apply a measure only where imports increased.</p>
</div><div class="rightCol"><h2>Share</h2></div></div></div></div></body></html>"""


def test_an_article_is_a_chunk_in_reading_order_cited_by_its_agreement(tmp_path: Path) -> None:
    (tmp_path / "sg_e.htm.html").write_text(PAGE, encoding="utf-8")
    cited = '{"path": "sg_e.htm.html", "url": "https://www.wto.org/sg_e.htm"}'
    (tmp_path / "url_map.jsonl").write_text(cited, encoding="utf-8")
    corpus = CorpusSpec.load(Path("corpora/wto.yaml"))
    here = corpus.sources.model_copy(update={"root": tmp_path})
    corpus = corpus.model_copy(update={"sources": here})
    chunks = trial(corpus, ["sg_e.htm.html"], show=99).first
    articles = {
        c.identifier: c.body for c in chunks if c.identifier and "Article" in c.identifier
    }
    first = articles["Agreement on Safeguards, Article 1"]
    assert list(articles) == [f"Agreement on Safeguards, Article {n}" for n in (1, 2)]
    assert first.index("establishes") < first.index("It applies")
    assert not any(w in c.body for c in chunks for w in ("Share", "Contents list", "francais"))


def test_replaced_agreements_are_not_fetched() -> None:
    links = CorpusSpec.load(Path("corpora/wto.yaml")).fetch.links or ""
    page = "".join(
        f'<a href="/english/docs_e/legal_e/{n}_e.htm#x">'
        for n in ("sg", "16-tex", "27-trips_01", "gpr-94_01", "legal", "gpa")
    )
    found = [m["url"].rsplit("/", 1)[-1] for m in re.finditer(links, page)]
    assert found == ["sg_e.htm", "gpa_e.htm"]


def test_every_page_of_the_amended_trips_is_followed_to() -> None:
    # Part II is four pages, each linking only the next. Articles 22 to 40 were once lost.
    follow = CorpusSpec.load(Path("corpora/wto.yaml")).fetch.follow
    for page in ("01", "annex", "03", "04", "04b", "04c"):
        link = f'<a href="31bis_trips_{page}_e.htm">'
        assert any(re.search(pattern, link) for pattern in follow), page


def test_every_page_of_trips_is_cited_alike(tmp_path: Path) -> None:
    for name, kicker in (
        ("a", "AMENDED TRIPS AGREEMENT"),
        ("b", "URUGUAY ROUND AGREEMENT: TRIPS"),
    ):
        page = PAGE.replace("THE WTO AGREEMENTS: X", kicker)
        (tmp_path / f"{name}_e.htm.html").write_text(page, encoding="utf-8")
    cited = [
        f'{{"path": "{n}_e.htm.html", "url": "https://www.wto.org/{n}_e.htm"}}'
        for n in ("a", "b")
    ]
    (tmp_path / "url_map.jsonl").write_text("\n".join(cited), encoding="utf-8")
    corpus = CorpusSpec.load(Path("corpora/wto.yaml"))
    here = corpus.sources.model_copy(update={"root": tmp_path})
    corpus = corpus.model_copy(update={"sources": here})
    for page in ("a_e.htm.html", "b_e.htm.html"):
        found = [c.identifier for c in trial(corpus, [page], show=99).first]
        assert "TRIPS, Article 2" in found, page
