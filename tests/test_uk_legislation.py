"""The UK's legislation.gov.uk: `fetch.kind: listing` with `follow`, an index served as
Atom pages, one feed per year, each paged by `rel="next"`
(`docs/sources/SOURCE_UK_LEGISLATION.md`)."""

from __future__ import annotations

import io
from pathlib import Path

import pytest

from sources.fetch import Fetcher
from spec.corpus import CorpusSpec

SITE = "http://www.legislation.gov.uk/"


def _entry(year: int, number: int, version: str, title: str = "An Act") -> str:
    base = f"{SITE}ukpga/{year}/{number}"
    return (
        f"<entry>\n<id>{SITE}id/ukpga/{year}/{number}</id>\n<title>{title}</title>"
        f'<link rel="alternate" type="application/xml" href="{base}/{version}/data.xml"/>'
        f'<link rel="alternate" type="application/pdf" href="{base}/{version}/data.pdf"/>'
        "</entry>"
    )


def _feed(*, years: list[int] = (), entries: list[str] = (), more: str | None = None) -> bytes:
    facets = "".join(
        f'<leg:facetYear year="{y}" href="{SITE}ukpga/{y}/data.feed" total="1"/>' for y in years
    )
    nxt = f'<link rel="next" type="application/atom+xml" href="{more}"/>' if more else ""
    return f"<feed>{facets}{nxt}{''.join(entries)}</feed>".encode()


PAGES = {
    # The root feed: every year, and a `next` of its own that is not followed.
    f"{SITE}ukpga/data.feed": _feed(
        years=[2010, 2026],
        entries=[_entry(2026, 28, "2026-11-02")],
        more=f"{SITE}ukpga/data.feed?page=2",
    ),
    f"{SITE}ukpga/2026/data.feed": _feed(
        entries=[
            _entry(2026, 28, "2026-11-02"),
            # Wholly repealed, and repealed before the revised text began: neither in force.
            _entry(1973, 57, "1992-10-16", "Badgers Act 1973 (repealed 16.10.1992)"),
            _entry(1971, 78, "enacted"),
        ]
    ),
    f"{SITE}ukpga/2010/data.feed": _feed(
        entries=[_entry(2010, 15, "2026-10-30")],
        more=f"{SITE}ukpga/2010/data.feed?page=2&amp;sort=title",
    ),
    f"{SITE}ukpga/2010/data.feed?page=2&sort=title": _feed(
        entries=[_entry(2010, 1, "2010-01-25")],
        # A page links back: each page is read once.
        more=f"{SITE}ukpga/2010/data.feed",
    ),
}


#: As `corpora/uk_legislation.yaml` states it.
LINKS = (
    r"(?s)<entry>\s*<id>[^<]*</id>\s*<title>(?![^<]*\(repealed)[^<]*</title>"
    r'(?:(?!</entry>).)*?type="application/xml" href="(?P<url>http://www\.legislation'
    r'\.gov\.uk/ukpga/[^"]+/\d{4}-\d{2}-\d{2}/data\.xml)"'
)


def test_the_corpus_states_the_same_links() -> None:
    assert CorpusSpec.find("uk_legislation").fetch.links == LINKS  # type: ignore[union-attr]


def _corpus(root: Path, edition: str = "20261204") -> CorpusSpec:
    return CorpusSpec.model_validate(
        {
            "id": "uk_legislation",
            "title": "t",
            "sources": {"root": str(root), "snapshot": "current.txt"},
            "fetch": {
                "kind": "listing",
                "listing": f"{SITE}ukpga/data.feed",
                "files": SITE,
                "links": LINKS,
                "follow": [
                    r'href="(?P<url>http://www\.legislation\.gov\.uk/ukpga/\d{4}/data\.feed)"',
                    r'rel="next" type="application/atom\+xml" '
                    r'href="(?P<url>[^"]+/\d{4}/data\.feed\?[^"]*)"',
                ],
                "edition": edition,
                "delay_s": 5,
            },
            "provenance": {"base_url": SITE, "url_map": "url_map.jsonl"},
        }
    )


def test_follow_reads_every_page_of_the_index_once(tmp_path: Path) -> None:
    asked: list[str] = []
    slept: list[float] = []

    def opener(url: str, headers: dict[str, str], timeout: float) -> io.BytesIO:
        asked.append(url)
        if url in PAGES:
            return io.BytesIO(PAGES[url])
        return io.BytesIO(b"<Legislation/>")

    corpus = _corpus(tmp_path)
    Fetcher(corpus, opener=opener, sleep=slept.append).run()

    pages = [u for u in asked if u.endswith("data.feed") or "data.feed?" in u]
    # Root, the two years, 2010's second page with its `&amp;` read as `&`; not the root's
    # own page 2, and no page twice.
    assert pages == [
        f"{SITE}ukpga/data.feed",
        f"{SITE}ukpga/2010/data.feed",
        f"{SITE}ukpga/2026/data.feed",
        f"{SITE}ukpga/2010/data.feed?page=2&sort=title",
    ]
    lines = (tmp_path / "current.txt").read_text(encoding="utf-8").splitlines()
    assert [x for x in lines if not x.startswith("#")] == [
        "20261204/ukpga/2010/1/2010-01-25/data.xml",
        "20261204/ukpga/2010/15/2026-10-30/data.xml",
        "20261204/ukpga/2026/28/2026-11-02/data.xml",
    ]
    # `Crawl-delay: 5` holds between pages as between files: 3 pages after the first,
    # 3 files.
    assert slept == [5, 5, 5, 5, 5, 5]
    assert corpus.url_for("20261204/ukpga/2010/15/2026-10-30/data.xml") == (
        f"{SITE}ukpga/2010/15/2026-10-30/data.xml"
    )


def test_a_dated_edition_reads_its_index_from_disk_on_a_rerun(tmp_path: Path) -> None:
    asked: list[str] = []

    def opener(url: str, headers: dict[str, str], timeout: float) -> io.BytesIO:
        asked.append(url)
        return io.BytesIO(PAGES.get(url, b"<Legislation/>"))

    Fetcher(_corpus(tmp_path), opener=opener, sleep=lambda _: None).run()
    asked.clear()
    report = Fetcher(_corpus(tmp_path), opener=opener, sleep=lambda _: None).run()
    # Nothing asked of the publisher: the pages are kept, the files present.
    assert asked == [] and report.present == 3 and report.downloaded == 0


def test_an_undated_edition_reads_its_index_again(tmp_path: Path) -> None:
    asked: list[str] = []

    def opener(url: str, headers: dict[str, str], timeout: float) -> io.BytesIO:
        asked.append(url)
        return io.BytesIO(PAGES.get(url, b"<Legislation/>"))

    Fetcher(_corpus(tmp_path, "latest"), opener=opener, sleep=lambda _: None).plan()
    assert not (tmp_path / "listing").exists() and len(asked) == 4


def test_follow_needs_a_url_group_and_a_listing() -> None:
    with pytest.raises(ValueError, match=r"fetch.follow needs \(\?P<url>\)"):
        CorpusSpec.model_validate(
            {
                **_corpus(Path(".")).model_dump(exclude_none=True),
                "fetch": {**_corpus(Path(".")).fetch.model_dump(), "follow": ["next"]},  # type: ignore[union-attr]
            }
        )
