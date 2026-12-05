"""The UK's legislation.gov.uk: `fetch.kind: listing` with `follow`, an index served as
Atom pages, one feed per year, each paged by `rel="next"`, and the `uk_clml` dialect: CLML
in four namespaces, sections that are a `P1group` or a bare `P1`, subsection numbers the
stylesheet prints as `(1)` (`docs/sources/SOURCE_UK_LEGISLATION.md`)."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import pytest

from chunk import Builder, ChunkConfig, get
from enrich import signals
from extract.structure import Structurer
from extract.xml import XmlExtractor
from sources.fetch import Fetcher
from spec import default_registry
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


# -- the extract ------------------------------------------------------------------------------

ACT = """<?xml version="1.0" encoding="UTF-8"?>
<Legislation xmlns="http://www.legislation.gov.uk/namespaces/legislation" IdURI="http://www.legislation.gov.uk/id/ukpga/1978/47">
<ukm:Metadata xmlns:ukm="http://www.legislation.gov.uk/namespaces/metadata" xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:title>Civil Liability (Contribution) Act 1978</dc:title>
<ukm:PrimaryMetadata><ukm:Year Value="1978"/><ukm:Number Value="47"/><ukm:EnactmentDate Date="1978-07-31"/></ukm:PrimaryMetadata>
</ukm:Metadata>
<Primary><PrimaryPrelims><Title>Civil Liability (Contribution) Act 1978</Title><Number>1978 c.47</Number>
<LongTitle>An Act to make new provision for contribution between persons liable for the same damage.</LongTitle></PrimaryPrelims>
<Body>
<Part id="part-1"><Number>PART 1</Number><Title>Contribution</Title>
<Pblock><Title>Proceedings for contribution</Title>
<P1group><Title>Entitlement to contribution.<CommentaryRef Ref="c1"/></Title>
<P1 id="section-1"><Pnumber><CommentaryRef Ref="c2"/>1</Pnumber><P1para>
<P2 id="section-1-1"><Pnumber>1</Pnumber><P2para><Text>Any person liable may recover contribution from any other person liable under the <Citation>Fatal Accidents Act 1976</Citation> or <Addition>S.I. 2010/2128</Addition>.</Text>
<P3><Pnumber>a</Pnumber><P3para><Text>within section 2 of this Act; or</Text></P3para></P3></P2para></P2>
<P2 id="section-1-2"><Pnumber>2</Pnumber><P2para><Text>Subsection (1) applies with the following amendment.</Text>
<BlockAmendment><P1group><Title>Quoted heading</Title><P1><Pnumber>9</Pnumber><P1para><Text>Quoted text.</Text></P1para></P1></P1group></BlockAmendment></P2para></P2>
</P1para></P1></P1group>
<P1group Status="Repealed"><Title>Repealed section</Title><P1 id="section-1A"><Pnumber>1A</Pnumber><P1para><Text>. . .<CommentaryRef Ref="c3"/></Text></P1para></P1></P1group>
</Pblock>
<P1 id="section-2"><Pnumber>2</Pnumber><P1para><Text>This section has no heading of its own.</Text></P1para></P1>
</Part>
</Body>
<Schedules><Title>SCHEDULES</Title>
<Schedule id="schedule-1"><Number>SCHEDULE 1</Number><TitleBlock><Title>Consequential Amendments</Title></TitleBlock><Reference>Section 9(1).</Reference>
<ScheduleBody><P1 id="schedule-1-paragraph-3"><Pnumber>3</Pnumber><P1para><Text>In the <Citation>Limitation Act 1980</Citation> omit section 10.</Text></P1para></P1></ScheduleBody></Schedule>
</Schedules>
</Primary>
<Commentaries><Commentary id="c1"><Para><Text>F1 Words substituted by an annotation.</Text></Para></Commentary></Commentaries>
</Legislation>"""  # noqa: E501 -- CLML as legislation.gov.uk serves it, trimmed


def _chunks(tmp_path: Path) -> tuple[Any, Any, list[Any]]:
    path = tmp_path / "data.xml"
    path.write_text(ACT, encoding="utf-8")
    profile = default_registry().get("uk_legislation@1.0")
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
    return raw, profile, list(e.fn(doc, b))


def test_sections_cite_by_short_title_and_number(tmp_path: Path) -> None:
    raw, _, chunks = _chunks(tmp_path)
    by = {c.identifier: c for c in chunks}
    # Namespaces named, every element declared: no warnings.
    assert raw.extraction.warnings == []
    one = by["Civil Liability (Contribution) Act 1978 s. 1"]
    assert (one.regulation_number, one.year, one.about) == (
        "1978 c. 47",
        1978,
        "Civil Liability (Contribution) Act 1978",
    )
    assert one.heading_path == (
        "Civil Liability (Contribution) Act 1978 › PART 1 Contribution"
        " › Proceedings for contribution › 1 Entitlement to contribution."
    )
    # A `P1` with no `P1group` is a section too, with only its number for a heading.
    assert by["Civil Liability (Contribution) Act 1978 s. 2"].body == (
        "This section has no heading of its own."
    )
    sched = by["Civil Liability (Contribution) Act 1978 Sch. 1 para. 3"]
    assert sched.heading_path.endswith("› SCHEDULE 1 Consequential Amendments › 3")
    assert "Civil Liability (Contribution) Act 1978 Sch. 1" in by


def test_subsection_numbers_read_as_printed(tmp_path: Path) -> None:
    _, _, chunks = _chunks(tmp_path)
    body = next(c.body for c in chunks if c.identifier.endswith(" s. 1"))
    assert body.startswith("(1) Any person liable may recover contribution")
    assert "(a) within section 2 of this Act; or" in body
    assert "(2) Subsection (1) applies" in body
    # The section's own number is its heading, ✗ a `(1)` in its text.
    assert "(1) (1)" not in body and not body.startswith("1 ")
    # Quoted text is read as text: no section 9 of this Act.
    assert "Quoted heading" in body and "Quoted text." in body
    assert not any(c.identifier.endswith(" s. 9") for c in chunks)


def test_annotations_and_repealed_sections_are_not_read(tmp_path: Path) -> None:
    raw, _, chunks = _chunks(tmp_path)
    assert raw.extraction.params["reserved"] == {"section": 1}
    assert not any(c.identifier.endswith(" s. 1A") for c in chunks)
    assert not any("F1 Words" in c.body or c.body == "SCHEDULES" for c in chunks)
    law = next(c for c in chunks if c.identifier == "Civil Liability (Contribution) Act 1978")
    assert law.body == (
        "An Act to make new provision for contribution between persons liable for the same "
        "damage."
    )


def test_signals(tmp_path: Path) -> None:
    raw, profile, chunks = _chunks(tmp_path)
    doc = Structurer(profile).apply(raw)
    rows = dict(
        zip(
            (c.identifier for c in chunks),
            signals.compute(chunks, [doc], profile.spec.signals),
            strict=True,
        )
    )
    row = rows["Civil Liability (Contribution) Act 1978 s. 1"]
    assert row["act_references"] == ["Fatal Accidents Act 1976"]
    assert row["si_references"] == ["S.I. 2010/2128"]
    assert row["section_references"] == ["s. 2"]
    assert rows["Civil Liability (Contribution) Act 1978 Sch. 1 para. 3"]["act_references"] == [
        "Limitation Act 1980"
    ]


# An older Act, as CLML prints what earlier rules misread: a number continued in `PuncAfter`,
# `FIRST SCHEDULE`, a bare `SCHEDULE` and its title, and text a schedule's cross-heading holds.
OLD = """<?xml version="1.0" encoding="UTF-8"?>
<Legislation xmlns="http://www.legislation.gov.uk/namespaces/legislation" IdURI="http://www.legislation.gov.uk/id/ukpga/Edw7/7/51">
<ukm:Metadata xmlns:ukm="http://www.legislation.gov.uk/namespaces/metadata" xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:title>Sheriff Courts (Scotland) Act 1907</dc:title>
<ukm:PrimaryMetadata><ukm:Year Value="1907"/><ukm:Number Value="51"/><ukm:EnactmentDate Date="1907-08-28"/></ukm:PrimaryMetadata>
</ukm:Metadata>
<Primary><PrimaryPrelims><Title>Sheriff Courts (Scotland) Act 1907</Title><Number>1907 c.51</Number>
<LongTitle>An Act to regulate the sheriff courts.</LongTitle><PrimaryPreamble><EnactingTextOmitted/></PrimaryPreamble></PrimaryPrelims>
<Body>
<P1group><Title>Repealed sections.</Title><P1><Pnumber PuncAfter="—12.">1</Pnumber><P1para><Text>Sections one to twelve are repealed.</Text></P1para></P1></P1group>
<P1group><Title>Instalments.</Title><P1><Pnumber>13</Pnumber><P1para><Text>The amount is A × B,</Text><Where><Para><Text>where A is the instalment.</Text></Para></Where>
<P2group><Title>Grouped subsection</Title><P2><Pnumber>1</Pnumber><P2para><Text>Grouped text.</Text></P2para></P2></P2group></P1para></P1></P1group>
</Body>
<Schedules>
<Schedule><Number>FIRST SCHEDULE</Number><TitleBlock><Title>ORDINARY CAUSE RULES 1993</Title><Subtitle>Note: subject to alteration.</Subtitle></TitleBlock>
<ScheduleBody><Pblock><Title>Interpretation</Title><P><Text>Text the cross-heading holds itself.</Text></P></Pblock>
<P1group><Title>Interpretation of this Chapter</Title><P1><Pnumber PuncAfter=".1.">33</Pnumber><P1para><Text>In this Chapter, family action means an action of divorce.</Text></P1para></P1></P1group>
<P1group><Title>Averments</Title><P1><Pnumber PuncAfter=".2.">33</Pnumber><P1para><Text>This rule applies to an action of divorce.</Text></P1para></P1></P1group>
<P1><Pnumber PuncAfter=". 1A—">Work No</Pnumber><P1para><Text>A railway commencing by a junction.</Text></P1para></P1>
<TableText><Para><Text>TABLE</Text></Para></TableText>
</ScheduleBody></Schedule>
<Abstract><AbstractBody><P><Text>Schedules</Text></P></AbstractBody></Abstract>
<Schedule><Number>SCHEDULE</Number><TitleBlock><Title>Enactments repealed</Title></TitleBlock>
<ScheduleBody><P><Text>The Sheriff Courts Act 1838.</Text></P></ScheduleBody></Schedule>
</Schedules>
</Primary>
</Legislation>"""  # noqa: E501 -- CLML as legislation.gov.uk serves it, trimmed


def _old(tmp_path: Path) -> tuple[Any, list[Any]]:
    path = tmp_path / "old.xml"
    path.write_text(OLD, encoding="utf-8")
    profile = default_registry().get("uk_legislation@1.0")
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
    return raw, list(e.fn(doc, b))


ACT_1907 = "Sheriff Courts (Scotland) Act 1907"


def _bodies(chunks: list[Any], identifier: str) -> list[str]:
    return [c.body for c in chunks if c.identifier == f"{ACT_1907}{identifier}"]


def test_a_number_continued_in_punc_after_is_read_whole(tmp_path: Path) -> None:
    raw, chunks = _old(tmp_path)
    assert raw.extraction.warnings == []
    # `<Pnumber PuncAfter="—12.">1</Pnumber>`: sections 1 to 12, ✗ section 1.
    assert _bodies(chunks, " s. 1—12") == ["Sections one to twelve are repealed."]
    assert _bodies(chunks, " s. 1") == []
    # Rules 33.1 and 33.2, ✗ two paragraphs 33, though the heading the `P1group` took its
    # `Pnumber` for reads `33`; `Work No` + `. 1A—` is Work No. 1A.
    [rule1] = _bodies(chunks, " Sch. FIRST para. 33.1")
    [rule2] = _bodies(chunks, " Sch. FIRST para. 33.2")
    assert rule1.startswith("In this Chapter") and rule2.startswith("This rule applies")
    assert _bodies(chunks, " Sch. FIRST para. Work No. 1A") == [
        "A railway commencing by a junction."
    ]
    # A number with nothing after it is the label's, as before; `Where`, `P2group` are text.
    [s13] = _bodies(chunks, " s. 13")
    assert "where A is the instalment." in s13 and "(1) Grouped text." in s13


def test_schedules_numbered_as_printed_and_cross_headings_cite_them(tmp_path: Path) -> None:
    _, chunks = _old(tmp_path)
    # Text the schedule holds, its cross-heading's text, and the line over a table are cited
    # as the schedule, ✗ the Act.
    first = " ".join(_bodies(chunks, " Sch. FIRST"))
    for text in ("Note: subject to alteration.", "Text the cross-heading holds", "TABLE"):
        assert text in first
    assert _bodies(chunks, "") == ["An Act to regulate the sheriff courts."]
    # `SCHEDULE` and its title: no number, ✗ `E` of `Enactments`.
    assert _bodies(chunks, " Sch.") == ["The Sheriff Courts Act 1838."]
    # An editor's `Schedules` stand-in is not text.
    assert not any(c.body == "Schedules" for c in chunks)


def test_the_act_s_year_is_its_own_not_a_mistyped_enactment_date(tmp_path: Path) -> None:
    # The Tattooing of Minors Act 1969 states `<ukm:EnactmentDate Date="0196-05-16"/>`.
    path = tmp_path / "data.xml"
    path.write_text(ACT.replace('Date="1978-07-31"', 'Date="0197-07-31"'), encoding="utf-8")
    profile = default_registry().get("uk_legislation@1.0")
    doc = Structurer(profile).apply(
        XmlExtractor().extract(path, title="x", url="u", profile=profile)
    )
    e = get("markup")
    b = Builder(doc=doc, chunker=e.id, version=e.version, config=ChunkConfig(), profile=profile)
    one = next(c for c in e.fn(doc, b) if c.identifier.endswith(" s. 1"))
    assert (one.regulation_number, one.year) == ("1978 c. 47", 1978)
