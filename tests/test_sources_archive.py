"""`sources.archive`: raw sources to zstd tar shards on a remote and back.

On fsspec's in-memory filesystem, as `runtime.sync` is tested: the same calls a `hf://`
remote takes, with no network.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import fsspec
import pytest

import sources.archive as archive_module
from sources.archive import Archiver, Entry, plan, shard_name
from sources.scan import sha256_file


@pytest.fixture
def remote():
    fs = fsspec.filesystem("memory")
    fs.store.clear()
    fs.pseudo_dirs.clear()
    fs.pseudo_dirs.append("")
    return fs


def _write(root: Path, rel: str, body: bytes) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)


def _archiver(root: Path, fs, tmp_path: Path) -> Archiver:
    return Archiver(root, "memory:///RAW_X", fs=fs, staging=tmp_path / "staging")


def test_plan_cuts_in_path_order_and_never_splits_a_file() -> None:
    entries = [Entry("b", 6, "x"), Entry("a", 5, "x"), Entry("c", 20, "x"), Entry("d", 1, "x")]
    shards = plan(entries, 10)
    assert [[e.path for e in s] for s in shards] == [["a"], ["b"], ["c"], ["d"]]
    assert [[e.path for e in s] for s in plan(entries, 11)] == [["a", "b"], ["c"], ["d"]]


def test_a_shard_is_named_by_its_number_and_its_files() -> None:
    files = [Entry("a", 1, "s1")]
    assert shard_name(3, files).startswith("00003-")
    assert shard_name(3, files) == shard_name(3, list(files))
    assert shard_name(3, files) != shard_name(3, [Entry("a", 1, "s2")])


def test_archive_then_restore_gives_back_every_file(tmp_path: Path, remote) -> None:
    root = tmp_path / "SRC"
    _write(root, "a/1.xml", b"<one/>")
    _write(root, "a/2.xml", b"<two/>" * 100)
    _write(root, "b/3.xml", b"three")
    report = _archiver(root, remote, tmp_path).archive(shard_bytes=200)
    assert (report.files, report.shards) == (3, 3), "the 600-byte file is a shard alone"

    fresh = tmp_path / "FRESH"
    back = _archiver(fresh, remote, tmp_path).restore()
    assert back.files == 3 and not back.conflicts
    for rel in ("a/1.xml", "a/2.xml", "b/3.xml"):
        assert (fresh / rel).read_bytes() == (root / rel).read_bytes()
    assert not list((tmp_path / "staging").glob("*")), "no shard is left in staging"


def test_prove_reads_the_shards_and_believes_no_index(tmp_path: Path, remote) -> None:
    root = tmp_path / "SRC"
    _write(root, "a.xml", b"a")
    _write(root, "b.xml", b"b")
    archiver = _archiver(root, remote, tmp_path)
    archiver.archive()
    proof = archiver.prove()
    assert (proof.files, proof.shards, proof.conflicts) == (2, 1, [])

    # Same size, same time, another content: the digest cache cannot tell, the proof does.
    stat = (root / "a.xml").stat()
    (root / "a.xml").write_bytes(b"A")
    os.utime(root / "a.xml", ns=(stat.st_atime_ns, stat.st_mtime_ns))
    _write(root, "c.xml", b"c")
    proof = archiver.prove()
    assert proof.files == 1
    assert sorted(proof.conflicts) == [
        "a.xml: not in a shard at this content",
        "c.xml: in no shard",
    ]


def test_a_second_archive_packs_only_what_is_new_or_changed(tmp_path: Path, remote) -> None:
    root = tmp_path / "SRC"
    _write(root, "a.xml", b"a")
    _write(root, "b.xml", b"b")
    archiver = _archiver(root, remote, tmp_path)
    archiver.archive()
    _write(root, "c.xml", b"c")
    _write(root, "a.xml", b"a, amended")
    report = archiver.archive()
    assert (report.files, report.skipped) == (2, 1)
    names = [name for name, _, _ in archiver.stored()]
    assert [n.split("-")[0] for n in names] == ["00001", "00002"]

    fresh = tmp_path / "FRESH"
    _archiver(fresh, remote, tmp_path).restore()
    assert (fresh / "a.xml").read_bytes() == b"a, amended", "the later shard wins"


def test_restore_never_overwrites_a_source_file(tmp_path: Path, remote) -> None:
    root = tmp_path / "SRC"
    _write(root, "a.xml", b"stored")
    _write(root, "b.xml", b"b")
    _archiver(root, remote, tmp_path).archive()

    fresh = tmp_path / "FRESH"
    _write(fresh, "a.xml", b"edited here")
    _write(fresh, "b.xml", b"b")
    report = _archiver(fresh, remote, tmp_path).restore()
    assert report.skipped == 1 and len(report.conflicts) == 1
    assert (fresh / "a.xml").read_bytes() == b"edited here"


def test_the_fetch_manifest_digest_is_reused_and_the_manifest_is_archived(
    tmp_path: Path, remote
) -> None:
    root = tmp_path / "SRC"
    _write(root, "a.xml", b"a")
    row = {"path": "a.xml", "bytes": 1, "sha256": "f" * 64}
    _write(root, "fetch.jsonl", (json.dumps(row) + "\n").encode())
    entries = {e.path: e for e in _archiver(root, remote, tmp_path).local()}
    assert entries["a.xml"].sha256 == "f" * 64, "same size: the recorded digest is trusted"
    assert entries["fetch.jsonl"].sha256 == sha256_file(root / "fetch.jsonl")


def test_a_second_run_reads_digests_from_the_cache_and_hashes_only_what_changed(
    tmp_path: Path, remote, monkeypatch
) -> None:
    root = tmp_path / "SRC"
    _write(root, "a.xml", b"a")
    _write(root, "d/b.xml", b"bb")
    first = {e.path: e for e in _archiver(root, remote, tmp_path).local()}
    cache = root.with_name("SRC.digests.jsonl")
    assert cache.is_file(), "beside the root, never inside it"
    assert not (root / "SRC.digests.jsonl").exists()

    hashed: list[str] = []
    real = archive_module.sha256_file
    monkeypatch.setattr(
        archive_module, "sha256_file", lambda path: hashed.append(Path(path).name) or real(path)
    )
    again = {e.path: e for e in _archiver(root, remote, tmp_path).local()}
    assert hashed == [], "nothing changed: every digest from the cache"
    assert again == first

    (root / "d/b.xml").write_bytes(b"cc")  # same size, new content and mtime
    os.utime(root / "d/b.xml", ns=(1, 1))
    changed = {e.path: e for e in _archiver(root, remote, tmp_path).local()}
    assert hashed == ["b.xml"]
    assert changed["d/b.xml"].sha256 == real(root / "d/b.xml")


def test_a_cache_line_cut_off_by_a_stopped_run_is_skipped(tmp_path: Path, remote) -> None:
    root = tmp_path / "SRC"
    _write(root, "a.xml", b"a")
    cache = root.with_name("SRC.digests.jsonl")
    cache.write_text('{"path": "a.xml", "bytes": 1, "mtime', encoding="utf-8")
    entries = {e.path: e for e in _archiver(root, remote, tmp_path).local()}
    assert entries["a.xml"].sha256 == sha256_file(root / "a.xml")


def test_a_shard_whose_index_is_missing_is_not_counted_stored(tmp_path: Path, remote) -> None:
    root = tmp_path / "SRC"
    _write(root, "a.xml", b"a")
    archiver = _archiver(root, remote, tmp_path)
    archiver.archive()
    (name, _, _) = archiver.stored()[0]
    remote.rm(f"/RAW_X/shards/{name}.jsonl")
    assert archiver.stored() == []
    report = archiver.archive()
    assert report.files == 1, "a cut-off upload is planned again"
    assert [n for n, _, _ in archiver.stored()] == [name], "and overwrites the same shard"


def test_a_corrupt_shard_fails_the_restore_and_writes_nothing(tmp_path: Path, remote) -> None:
    root = tmp_path / "SRC"
    _write(root, "a.xml", b"a")
    archiver = _archiver(root, remote, tmp_path)
    archiver.archive()
    (name, _, _) = archiver.stored()[0]
    with remote.open(f"/RAW_X/shards/{name}.tar.zst", "wb") as handle:
        handle.write(b"not a shard")
    fresh = tmp_path / "FRESH"
    with pytest.raises(OSError, match="not the shard stored"):
        _archiver(fresh, remote, tmp_path).restore()
    assert not (fresh / "a.xml").exists()


def test_a_card_gives_the_licence_and_source_a_public_backup_must_state(tmp_path: Path) -> None:
    from sources.archive import card_attribution, readme

    card = tmp_path / "NO_LAWS.md"
    card.write_text(
        "---\nlicense: other\nlicense_name: nlod-2.0\nlicense_link: https://x/nlod\n---\n"
        "| **licence** | NLOD 2.0 |\n| **source** | Stiftelsen Lovdata, public data API |\n",
        encoding="utf-8",
    )
    who = card_attribution(card, "https://fallback")
    assert (who.licence, who.licence_link, who.source) == (
        "nlod-2.0",
        "https://x/nlod",
        "Stiftelsen Lovdata, public data API",
    )
    text = readme("RAW_NO", "no_lovdata", "Norwegian laws", who, 3, 2_000_000_000, 1, "hf://x")
    assert text.startswith("---\nlicense: other\nlicense_name: nlod-2.0\n")
    assert "unmodified copies" in text and "Stiftelsen Lovdata" in text
    assert "NLOD 2.0 (https://x/nlod)" in text and "2.00 GB" in text


def test_a_card_without_a_licence_is_refused(tmp_path: Path) -> None:
    from sources.archive import card_attribution

    card = tmp_path / "X.md"
    card.write_text("---\npretty_name: x\n---\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no license_name"):
        card_attribution(card, "https://fallback")


def test_the_readme_goes_to_the_remote_root_with_the_stored_totals(
    tmp_path: Path, remote
) -> None:
    root = tmp_path / "SRC"
    _write(root, "a.xml", b"aa")
    _write(root, "b.xml", b"bbb")
    archiver = _archiver(root, remote, tmp_path)
    archiver.archive(shard_bytes=2)
    assert archiver.totals() == (2, 5, 2)
    archiver.write_readme("card")
    with remote.open("/RAW_X/README.md", "r", encoding="utf-8") as handle:
        assert handle.read() == "card"


class _Hangs:
    """The in-memory remote, with its first `hangs` uploads never returning: a connection
    the server closed (fr_legi, 2026-12-12)."""

    def __init__(self, fs, hangs: int) -> None:
        import threading

        self._fs, self.hangs, self.calls = fs, hangs, 0
        self.release = threading.Event()

    def __getattr__(self, name: str):
        return getattr(self._fs, name)

    def put_file(self, lpath, rpath, **kw):  # noqa: ANN001, ANN003, ANN201
        self.calls += 1
        if self.calls <= self.hangs:
            self.release.wait(30)
            return None
        return self._fs.put_file(lpath, rpath, **kw)


def test_an_upload_past_its_deadline_is_sent_again(tmp_path: Path, remote) -> None:
    root = tmp_path / "SRC"
    _write(root, "a.xml", b"a" * 100)
    fs = _Hangs(remote, hangs=1)
    seen: list[str] = []
    archiver = Archiver(
        root,
        "memory:///RAW_X",
        fs=fs,
        staging=tmp_path / "staging",
        upload_timeout=0.2,
        min_bytes_s=1 << 30,
        retries=1,
        on_progress=lambda stage, n: seen.append(stage),
    )
    try:
        report = archiver.archive()
    finally:
        fs.release.set()
    assert report.files == 1 and fs.calls == 2
    assert len(archiver.stored()) == 1, "the second attempt is stored and checked"
    assert any(s.startswith("upload retry") for s in seen), "the retry is reported"


def test_an_upload_that_never_answers_fails_and_nothing_counts_stored(
    tmp_path: Path, remote
) -> None:
    root = tmp_path / "SRC"
    _write(root, "a.xml", b"a")
    fs = _Hangs(remote, hangs=99)
    archiver = Archiver(
        root,
        "memory:///RAW_X",
        fs=fs,
        staging=tmp_path / "staging",
        upload_timeout=0.1,
        min_bytes_s=1 << 30,
        retries=1,
    )
    try:
        with pytest.raises(TimeoutError, match="attempt 2 of 2"):
            archiver.archive()
    finally:
        fs.release.set()
    assert fs.calls == 2 and archiver.stored() == []


def test_hashing_and_packing_report_progress(tmp_path: Path, remote, monkeypatch) -> None:
    import sources.archive as mod

    monkeypatch.setattr(mod, "PROGRESS_FILES", 2)
    root = tmp_path / "SRC"
    for n in range(4):
        _write(root, f"{n}.xml", b"x")
    seen: list[tuple[str, int]] = []
    archiver = Archiver(
        root,
        "memory:///RAW_X",
        fs=remote,
        staging=tmp_path / "staging",
        on_progress=lambda stage, n: seen.append((stage, n)),
    )
    archiver.archive()
    assert [n for s, n in seen if s == "listing"] == [2, 4]
    assert [n for s, n in seen if s == "hashing"] == [2, 4]
    assert [n for s, n in seen if s.startswith("packing ")] == [2, 4]


@pytest.mark.parametrize("kw", [{"upload_timeout": 0}, {"min_bytes_s": 0}, {"retries": -1}])
def test_settings_that_cannot_work_are_refused(tmp_path: Path, remote, kw) -> None:
    with pytest.raises(ValueError, match="must be"):
        Archiver(tmp_path, "memory:///RAW_X", fs=remote, **kw)


def test_the_card_licence_id_is_one_the_hub_accepts() -> None:
    from sources.archive import Attribution, licence_id, readme

    assert (
        licence_id("Licence Ouverte / Open Licence 2.0") == "licence-ouverte-open-licence-2.0"
    )
    assert licence_id("nlod-2.0") == "nlod-2.0"
    assert re.fullmatch(r"[a-z0-9-.]+", licence_id("  Ünïcode — Terms (v1)  "))
    who = Attribution("Licence Ouverte / Open Licence 2.0", "https://x", "Légifrance")
    text = readme("RAW_FR_JURI", "fr_juri", "French case law", who, 1, 10, 1, "hf://x")
    assert "license_name: licence-ouverte-open-licence-2.0\n" in text
    assert "Licence Ouverte / Open Licence 2.0" in text
