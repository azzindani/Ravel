"""An archive saved under a name of its own is cited as the URL it was read from.

`fetch.archives` files each archive under the day (`cap_1_300_<edition>.zip`) or in a folder
per collection (`CASS/Freemium_cass_global_<edition>.tar.gz`). `base_url` + that path is no
address the publisher serves, so each member's URL is kept in `provenance.url_map` as
`<archive url>#<member>`, the same URL `fetch.jsonl` records.
"""

from __future__ import annotations

import io
import json
import tarfile
import zipfile
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from sources.fetch import Fetcher
from spec import CorpusSpec

BASE = "https://echanges.example/OPENDATA/"


def _tar(members: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def _zip(members: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zipped:
        for name, data in members.items():
            zipped.writestr(name, data)
    return buffer.getvalue()


def _juri(root: Path, **provenance: Any) -> CorpusSpec:
    return CorpusSpec.model_validate(
        {
            "id": "fr_juri",
            "title": "t",
            "sources": {"root": str(root), "snapshot": "current.txt"},
            "fetch": {
                "kind": "archive_index",
                "listing": f"{BASE}JADE/",
                "files": BASE,
                "archive": r"^Freemium_(?:jade|cass)_global_(?P<edition>\d{8}-\d{6})\.tar\.gz$",
                "archives": {"CASS": f"{BASE}CASS/"},
                "paths": ["*/TEXT/*.xml"],
                "documents": ["*.xml"],
            },
            "provenance": {"base_url": BASE, "archive_suffix": ".tar.gz", **provenance},
        }
    )


def _hk(root: Path, **provenance: Any) -> CorpusSpec:
    return CorpusSpec.model_validate(
        {
            "id": "hk",
            "title": "t",
            "sources": {"root": str(root), "snapshot": "current.txt"},
            "fetch": {
                "kind": "archive_url",
                "listing": "https://data.example/doj/data/cap_1_300_en.zip",
                "files": "https://data.example/",
                "archive": "cap_1_300",
                "archives": {"instruments": "https://data.example/doj/data/instruments_en.zip"},
                "paths": ["*/*.xml"],
                "edition": "20261205",
            },
            "provenance": {
                "base_url": "https://data.example/",
                "archive_suffix": ".zip",
                **provenance,
            },
        }
    )


def test_archive_index_collections_are_cited_as_their_dumps(tmp_path: Path) -> None:
    jade = _tar({"jade/global/CETA/TEXT/a/CETATEXT1.xml": b"<TEXTE_JURI_ADMIN/>"})
    cass = _tar({"cass/global/JURI/TEXT/b/JURITEXT2.xml": b"<TEXTE_JURI_JUDI/>"})

    def opener(url: str, headers: dict[str, str], timeout: float) -> io.BytesIO:
        if url.endswith("JADE/"):
            return io.BytesIO(b'<a href="Freemium_jade_global_20261108-140000.tar.gz">j</a>')
        if url.endswith("CASS/"):
            return io.BytesIO(b'<a href="Freemium_cass_global_20261108-140000.tar.gz">c</a>')
        return io.BytesIO(jade if "jade" in url else cass)

    corpus = _juri(tmp_path, url_map="url_map.jsonl")
    Fetcher(corpus, opener=opener, sleep=lambda _: None).run()
    rows = map(json.loads, (tmp_path / "fetch.jsonl").read_text(encoding="utf-8").splitlines())
    members = {r["path"]: r["url"] for r in rows if r["path"].endswith(".xml")}
    assert len(members) == 2
    for path, url in members.items():
        # The citation the extractor writes is the manifest's: the dump's own URL.
        assert corpus.provenance.url_for(path, root=tmp_path) == url
    # The main index's archive is fetched from that index, one below `files`.
    jade_member = next(p for p in members if "CETATEXT1" in p)
    assert members[jade_member] == (
        f"{BASE}JADE/Freemium_jade_global_20261108-140000.tar.gz"
        "#jade/global/CETA/TEXT/a/CETATEXT1.xml"
    )
    cass_member = next(p for p in members if "JURITEXT2" in p)
    assert members[cass_member] == (
        f"{BASE}CASS/Freemium_cass_global_20261108-140000.tar.gz"
        "#cass/global/JURI/TEXT/b/JURITEXT2.xml"
    )


def test_archive_url_archives_are_cited_as_the_publishers_urls(tmp_path: Path) -> None:
    def opener(url: str, headers: dict[str, str], timeout: float) -> io.BytesIO:
        return io.BytesIO(_zip({"cap_1_en_c/cap_1_en_c.xml": b"<ordinance/>"}))

    corpus = _hk(tmp_path, url_map="url_map.jsonl")
    Fetcher(corpus, opener=opener, sleep=lambda _: None).run()
    path = "cap_1_300_20261205/cap_1_en_c/cap_1_en_c.xml"
    assert corpus.provenance.url_for(path, root=tmp_path) == (
        "https://data.example/doj/data/cap_1_300_en.zip#cap_1_en_c/cap_1_en_c.xml"
    )
    other = "instruments_20261205/cap_1_en_c/cap_1_en_c.xml"
    assert corpus.provenance.url_for(other, root=tmp_path).startswith(
        "https://data.example/doj/data/instruments_en.zip#"
    )


@pytest.mark.parametrize("make", [_juri, _hk])
def test_archives_without_a_url_map_are_refused(tmp_path: Path, make: Any) -> None:
    # `base_url` + `cap_1_300_20261205.zip` or `CASS/…` would be a citation made up.
    with pytest.raises(ValidationError, match="url_map"):
        make(tmp_path)


def test_a_listing_page_is_asked_for_gzipped(tmp_path: Path) -> None:
    # ! rechtsprechung-im-internet.de cuts its plain 28 MB index off mid-stream every time;
    # gzipped (1.1 MB) it arrives whole. Any listing page is text and asked for gzip.
    corpus = CorpusSpec.model_validate(
        {
            "id": "de_rii",
            "title": "t",
            "sources": {"root": str(tmp_path), "snapshot": "current.txt"},
            "fetch": {
                "kind": "listing",
                "listing": f"{BASE}rii-toc.xml",
                "files": BASE,
                "links": "<link>(?P<url>[^<]+)</link>",
                "paths": ["*.xml"],
                "documents": ["*.xml"],
            },
            "provenance": {"base_url": BASE, "url_map": "url_map.jsonl"},
        }
    )
    asked: dict[str, dict[str, str]] = {}

    def opener(url: str, headers: dict[str, str], timeout: float) -> io.BytesIO:
        asked[url] = headers
        if url.endswith("rii-toc.xml"):
            return io.BytesIO(f"<item><link>{BASE}a.xml</link></item>".encode())
        return io.BytesIO(b"<doc/>")

    Fetcher(corpus, opener=opener, sleep=lambda _: None).run()
    assert asked[f"{BASE}rii-toc.xml"].get("Accept-Encoding") == "gzip"
    assert f"{BASE}a.xml" in asked
