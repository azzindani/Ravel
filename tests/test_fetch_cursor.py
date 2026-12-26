"""`json_api` with `paging: cursor`: Finlex pages its listing 10 at a time, each page after
the first asked for by the last item's address (`lastSeen`), and names an item by a URL
whose id is two segments (`1920/100`)."""

from __future__ import annotations

import io
import json
import urllib.error
import urllib.parse
from email.message import Message
from pathlib import Path
from typing import Any

import pytest

from sources.fetch import _SAFE_ID, Fetcher
from spec.corpus import CorpusSpec

API = "https://api.example.fi/v1/akn/fi/act/statute-consolidated"
IDS = [f"19{n:02d}/{n}" for n in range(1, 24)]


def _item(ident: str) -> dict[str, str]:
    return {"akn_uri": f"{API}/{ident}/fin@", "status": "MODIFIED"}


def _corpus(root: Path, **fetch: Any) -> CorpusSpec:
    return CorpusSpec.model_validate(
        {
            "id": "fi_test",
            "title": "t",
            "sources": {"root": str(root), "snapshot": "current.txt"},
            "fetch": {
                "kind": "json_api",
                "listing": f"{API}/list?format=json&isInForce=true",
                "files": f"{API}/",
                "items": ".",
                "id_field": "akn_uri",
                "id_pattern": "statute-consolidated/(?P<id>\\d{4}/\\d+)/",
                "item_url": f"{API}/{{id}}/fin@",
                "item_path": "{id}.xml",
                "paging": "cursor",
                "cursor_param": "lastSeen",
                "cursor_pattern": "(?P<cursor>/akn/.*)$",
                "page_size": 10,
                "edition": "20261205",
                **fetch,
            },
            "provenance": {"base_url": f"{API}/", "url_map": "url_map.jsonl"},
        }
    )


def _serve(asked: list[str]) -> Any:
    def opener(url: str, headers: dict[str, str], timeout: float) -> io.BytesIO:
        asked.append(url)
        if "/list?" not in url:
            return io.BytesIO(b"<akomaNtoso/>")
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        start = 0
        if "lastSeen" in query:
            last = query["lastSeen"][0].split("statute-consolidated/")[1].rsplit("/", 1)[0]
            start = IDS.index(last) + 1
        return io.BytesIO(json.dumps([_item(i) for i in IDS[start : start + 10]]).encode())

    return opener


def test_each_page_after_the_first_is_asked_for_by_the_last_items_cursor(
    tmp_path: Path,
) -> None:
    asked: list[str] = []
    Fetcher(_corpus(tmp_path), opener=_serve(asked), sleep=lambda _: None).run()
    pages = [u for u in asked if "/list?" in u]
    assert len(pages) == 3 and "lastSeen" not in pages[0]
    assert "lastSeen=/akn/fi/act/statute-consolidated/1910/10/fin@" in pages[1]
    lines = (tmp_path / "current.txt").read_text("utf-8").splitlines()
    assert [x for x in lines if not x.startswith("#")] == sorted(f"{i}.xml" for i in IDS)
    assert (tmp_path / "1901" / "1.xml").read_bytes() == b"<akomaNtoso/>"


def test_cursor_paging_needs_its_parameter_and_groups(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="cursor_param"):
        _corpus(tmp_path, cursor_param=None)
    with pytest.raises(ValueError, match="id_pattern"):
        _corpus(tmp_path, id_pattern="statute-consolidated/(\\d+)")


def test_an_id_with_an_unsafe_segment_stops_the_fetch(tmp_path: Path) -> None:
    asked: list[str] = []
    corpus = _corpus(tmp_path, id_pattern="statute-consolidated/(?P<id>.*)$")
    with pytest.raises(ValueError, match="not a file name"):
        Fetcher(corpus, opener=_serve(asked), sleep=lambda _: None).run()


def test_the_new_fields_change_no_other_corpus_hash(tmp_path: Path) -> None:
    spec = _corpus(tmp_path).model_dump(mode="json")
    spec["fetch"]["item_skip"] = None
    for name in ("cursor_param", "cursor_pattern", "id_pattern"):
        del spec["fetch"][name]
    spec["fetch"]["paging"] = "offset"
    dumped = CorpusSpec.model_validate(spec).model_dump(mode="json")["fetch"]
    assert not {"cursor_param", "cursor_pattern", "id_pattern", "item_skip"} & set(dumped)


def test_the_newest_version_in_the_corpus_language_is_fetched(tmp_path: Path) -> None:
    """Finlex lists every version of a statute in Finnish and Swedish; a never-amended one
    has no version (`fin@`). Filtering the listing by `langAndVersion=fin@` kept only those,
    and left out every amended act."""
    asked: list[str] = []
    listed = [
        f"{API}/2001/55/fin@20150418",
        f"{API}/2001/55/swe@20160448",
        f"{API}/2001/55/fin@20160448",
        f"{API}/2001/55/fin@20160102",
        f"{API}/1920/100/fin@",
        f"{API}/1920/100/swe@",
    ]

    def opener(url: str, headers: dict[str, str], timeout: float) -> io.BytesIO:
        asked.append(url)
        if "/list?" in url:
            return io.BytesIO(json.dumps([{"akn_uri": u} for u in listed]).encode())
        return io.BytesIO(b"<akomaNtoso/>")

    corpus = _corpus(
        tmp_path,
        id_pattern="statute-consolidated/(?P<id>\\d{4}/\\d+)/fin@(?P<edition>\\d*)$",
        item_skip="/swe@",
        item_url=f"{API}/{{id}}/fin@{{edition}}",
        item_path="{id}/{edition}.xml",
    )
    Fetcher(corpus, opener=opener, sleep=lambda _: None).run()
    fetched = sorted(u for u in asked if "/list?" not in u)
    assert fetched == [f"{API}/1920/100/fin@", f"{API}/2001/55/fin@20160448"]
    assert (tmp_path / "2001" / "55" / "20160448.xml").is_file()
    assert (tmp_path / "1920" / "100" / "current.xml").is_file()


def test_an_item_is_dated_by_one_field_or_its_id_not_both(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="not both"):
        _corpus(
            tmp_path, id_pattern="/(?P<id>\\d{4}/\\d+)/fin@(?P<edition>\\d*)", edition_field="x"
        )


def test_an_id_with_a_letter_outside_ascii_is_fetched_with_its_url_encoded(
    tmp_path: Path,
) -> None:
    """RIS names an OGH decision `JJR_19290115_OGH0002_000RÄS00547_2800000_001`."""
    asked: list[str] = []

    def opener(url: str, headers: dict[str, str], timeout: float) -> io.BytesIO:
        asked.append(url)
        if "/list?" in url:
            return io.BytesIO(json.dumps([_item("1929/RÄS547")]).encode())
        return io.BytesIO(b"<akomaNtoso/>")

    corpus = _corpus(tmp_path, id_pattern="statute-consolidated/(?P<id>[^/]+/[^/]+)/")
    Fetcher(corpus, opener=opener, sleep=lambda _: None).run()
    assert f"{API}/1929/R%C3%84S547/fin@" in asked
    assert (tmp_path / "1929" / "RÄS547.xml").is_file()


def test_an_id_may_hold_one_space_inside_and_nothing_a_path_forbids() -> None:
    # The Riksdag files `sfs-1905-38 s.1`: a page of the printed volume, ✗ a mistake.
    for good in ("sfs-1905-38 s.1", "sfs-1998-808", "BOE-A-2020-1"):
        assert _SAFE_ID.fullmatch(good)
    for bad in (" a", "a ", "a  b", "../a", "a/b", "a:b"):
        assert not _SAFE_ID.fullmatch(bad)


@pytest.mark.parametrize(("stated", "waited"), [("90", 90.0), ("86400", 600.0), (None, 2.0)])
def test_a_refusal_is_waited_out_as_long_as_it_asks(
    tmp_path: Path, stated: str | None, waited: float
) -> None:
    left = [1]
    slept: list[float] = []

    def opener(url: str, headers: dict[str, str], timeout: float) -> io.BytesIO:
        if left.pop() if left else 0:
            told = Message()
            if stated:
                told["Retry-After"] = stated
            raise urllib.error.HTTPError(url, 429, "", told, None)
        return io.BytesIO(b"{}")

    fetcher = Fetcher(_corpus(tmp_path / "src", delay_s=1.0), opener=opener, sleep=slept.append)
    assert fetcher.get_json(f"{API}/list") == {}
    assert slept == [waited]


def test_an_id_may_begin_with_a_dash_but_never_climbs() -> None:
    # GOV.UK serves `/guidance/immigration-rules/-immigration-rules-appendix-ecaa-settlement`.
    from sources.fetch import _SAFE_ID

    assert _SAFE_ID.fullmatch("-immigration-rules-appendix")
    for bad in ("-", "--x", "..", "-../x", ".x", "_x"):
        assert not _SAFE_ID.fullmatch(bad)
