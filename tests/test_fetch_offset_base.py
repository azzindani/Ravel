"""`json_api` with `offset_base: 1`: the Diet record's API numbers its items from 1
(`startRecord=1`) and refuses 0."""

from __future__ import annotations

import io
import json
import urllib.parse
from pathlib import Path
from typing import Any

from sources.fetch import Fetcher
from spec.corpus import CorpusSpec

API = "https://api.example.jp/api"
IDS = [f"1{n:04d}X00120260101" for n in range(1, 24)]


def _corpus(root: Path) -> CorpusSpec:
    return CorpusSpec.model_validate(
        {
            "id": "jp_test",
            "title": "t",
            "sources": {"root": str(root), "snapshot": "current.txt"},
            "fetch": {
                "kind": "json_api",
                "listing": f"{API}/meeting_list?from=1947-01-01&recordPacking=json",
                "files": f"{API}/",
                "items": "meetingRecord",
                "id_field": "issueID",
                "item_url": f"{API}/meeting?issueID={{id}}&recordPacking=xml",
                "item_path": "{id}.xml",
                "limit_param": "maximumRecords",
                "offset_param": "startRecord",
                "offset_base": 1,
                "page_size": 10,
                "edition": "20261210",
            },
            "provenance": {"base_url": f"{API}/", "url_map": "url_map.jsonl"},
        }
    )


def _serve(asked: list[str]) -> Any:
    def opener(url: str, headers: dict[str, str], timeout: float) -> io.BytesIO:
        asked.append(url)
        if "/meeting_list?" not in url:
            return io.BytesIO(b"<data/>")
        start = int(urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["startRecord"][0])
        assert start >= 1, "the API refuses startRecord=0"
        rows = [{"issueID": i} for i in IDS[start - 1 : start - 1 + 10]]
        return io.BytesIO(json.dumps({"meetingRecord": rows}).encode())

    return opener


def test_an_api_that_numbers_items_from_one_is_paged_from_one(tmp_path: Path) -> None:
    asked: list[str] = []
    Fetcher(_corpus(tmp_path), opener=_serve(asked), sleep=lambda _: None).run()
    pages = [u for u in asked if "/meeting_list?" in u]
    assert ["startRecord=1" in pages[0], "startRecord=11" in pages[1]] == [True, True]
    lines = (tmp_path / "current.txt").read_text("utf-8").splitlines()
    assert [x for x in lines if not x.startswith("#")] == sorted(f"{i}.xml" for i in IDS)
