"""`runtime.hashcache`: a file is read once until its size or time changes, and what a scan
reads is kept as it goes (2026-12-07: every resume re-read 1.28M fr_jorf files)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

import runtime.hashcache as hashcache
from runtime.hashcache import HashCache, Row, digest_of
from sources import scan
from sources.scan import sha256_file


def _reads(monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    seen: list[Path] = []

    def counted(path: Path) -> str:
        seen.append(path)
        return sha256_file(path)

    monkeypatch.setattr(hashcache, "sha256_file", counted)
    return seen


def test_a_file_is_read_again_only_when_its_size_or_time_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "a.xml"
    path.write_text("<a/>", encoding="utf-8")
    reads = _reads(monkeypatch)
    cache = HashCache(tmp_path / "hashes.db")
    fresh: list[Row] = []
    first, _ = digest_of(path, cache.lookup([str(path)]), fresh)
    cache.record(fresh)
    assert len(reads) == 1 and first == sha256_file(path)

    again: list[Row] = []
    assert digest_of(path, cache.lookup([str(path)]), again)[0] == first
    assert len(reads) == 1 and again == []

    stat = path.stat()
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000))
    path.write_text("<b/>", encoding="utf-8")
    changed, _ = digest_of(path, cache.lookup([str(path)]), again)
    assert len(reads) == 2 and changed == sha256_file(path) != first


def test_a_second_scan_reads_no_unchanged_file_and_gives_the_same_digests(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "src"
    root.mkdir()
    for i in range(5):
        (root / f"{i}.xml").write_text(f"<doc n='{i}'/>", encoding="utf-8")
    reads = _reads(monkeypatch)
    cache = tmp_path / "hashes.db"
    first, _ = scan(root, ["*.xml"], cache=cache)
    assert len(reads) == 5
    second, _ = scan(root, ["*.xml"], cache=cache)
    assert len(reads) == 5  # nothing read again
    assert [(f.path, f.sha256) for f in second] == [(f.path, f.sha256) for f in first]
    plain, _ = scan(root, ["*.xml"])
    assert [f.sha256 for f in plain] == [f.sha256 for f in first]
