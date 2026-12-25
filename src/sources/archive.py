"""A corpus's raw sources as zstd tar shards on a remote, and back (`ravel sources archive`,
`prove`, `restore`).

Why: the raw files are the one input a rebuild cannot always fetch again. A dump rotates, a
site starts refusing, and a crawl of 900,000 decisions takes days. A shard on a remote
(`hf://datasets/<owner>/RAW_<CORPUS>`) is the copy that lets a workspace drop its raw files
(`prove` says whether it may), and lets an update start from the backup and fetch only the
gap: `restore` puts every file back where `sources fetch` looks for it, so fetch counts it
present and downloads only what is newer.

Layout on the remote: `shards/NNNNN-<digest>.tar.zst` and beside each
`shards/NNNNN-<digest>.jsonl`. The `.jsonl` opens with the shard's own size and sha256, then
one line per file (`path`, `bytes`, `sha256`). It is written only after the shard has been
read back at its size (and, where the remote states one, its sha256), so a `.jsonl` on the
remote means its shard is whole.

! Sources are read-only inputs (`CLAUDE.md` §5.8): `archive` only reads them, and `restore`
only creates files that are missing. A file present at another content is reported as a
conflict and left as it is. Neither ever deletes a source file; dropping the local copy is
the operator's step, after `archive` has reported every file stored and `prove` has read each
one back out of the shards identical.

! Slow is not hung. Hashing two million small files and packing them reads the disk file by
file, and on a saturated disk a shard takes hours (fr_legi, 2026-12-12: one shard's 2 GB at
79 MB packed after 40 minutes, while a database rewrite held the disk). `on_progress` reports
every `PROGRESS_FILES` files hashed or packed, so a run that is starved still moves, and
`upload_timeout` bounds the one call that can wait forever: an upload whose connection the
server has closed. It is retried `retries` times, then the run fails with the shard named.

! Hashed once. Every file's digest, with the size and modification time it was taken at, is
kept beside the sources root (`<root>.digests.jsonl`, ✗ inside it: sources are read-only),
appended as it is computed. A run cut off and started again hashes only what is new or
changed: fr_jorf's 6.36M files took about two hours to list and hash on every restart, with
the whole list held in memory (~9 GB, 2026-12-14). Listing is `os.scandir`, whose entries
carry size and mtime on Windows without a second call per file.

! Incremental. Files already in a remote shard (same path, same sha256) are not packed
again; whatever is new or changed goes into new shards numbered after the last. A shard's
name carries a digest of its file list, so a run cut off mid-upload plans the same shard
again and overwrites the partial one.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import shutil
import tarfile
import tempfile
import threading
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sources.scan import sha256_file
from uris import resolve

__all__ = ["Archiver", "Attribution", "Entry", "plan", "readme", "shard_name"]

SHARDS = "shards"
#: Beside the sources root, ✗ in it: `<root name>` + this.
#: One line per hashed file: `path, bytes, mtime_ns, sha256`.
DIGESTS_SUFFIX = ".digests.jsonl"
#: Digests appended before the file is flushed, so a cut-off run loses at most these.
DIGESTS_FLUSH = 1_000
#: The fetch manifest (`sources.fetch.MANIFEST`): its digests are reused, not recomputed.
FETCH_MANIFEST = "fetch.jsonl"
#: Never archived: a download in flight, or a file being replaced.
_SKIP_SUFFIXES = (".part", ".tmp")
#: The default raw bytes a shard packs before it is closed.
SHARD_BYTES = 2 << 30
#: Files hashed or packed between two progress reports.
PROGRESS_FILES = 10_000
#: An upload's deadline: this many seconds, plus its bytes at `UPLOAD_MIN_BYTES_S`.
UPLOAD_TIMEOUT_S = 600.0
UPLOAD_MIN_BYTES_S = 1 << 20


@dataclass(frozen=True)
class Attribution:
    """What a public backup must say of its files: whose they are, under which licence.

    ! Every open licence the sources carry (CC BY, OGL, Licence Ouverte, NLOD, OGDL) asks the
    same of a copy: name the source, give the licence, say whether it was changed. A public
    shard repository without this card would be a copy that breaks the licence it is under.
    """

    licence: str
    licence_link: str
    source: str
    licence_text: str = ""


def card_attribution(card: Path, source: str) -> Attribution:
    """The licence a published dataset card states (`datasets/<NAME>.md`): its front
    matter's `license_name` and `license_link`, its `| **licence** |` row, and its
    `| **source** |` row (`source` when the card has none)."""
    import yaml

    text = card.read_text(encoding="utf-8")
    front = yaml.safe_load(text.split("---", 2)[1]) if text.startswith("---") else {}

    def row(label: str) -> str:
        return next(
            (
                line.split("|")[2].strip()
                for line in text.splitlines()
                if line.startswith(f"| **{label}** |")
            ),
            "",
        )

    name = str(front.get("license_name") or front.get("license") or "")
    link = str(front.get("license_link") or "")
    if not name:
        raise ValueError(f"{card}: no license_name in the front matter")
    return Attribution(name, link, row("source") or source, row("licence"))


def licence_id(name: str) -> str:
    """The licence as the Hub's `license_name` accepts it: lowercase, `[a-z0-9-.]` only.

    ! The Hub refuses the whole card otherwise (2026-12-19: `Licence Ouverte / Open Licence
    2.0` failed fr_juri's after its 9 shards were stored). The name as written stays in the
    card's text."""
    slug = re.sub(r"[^a-z0-9.]+", "-", name.lower()).strip("-.")
    return re.sub(r"-{2,}", "-", slug) or "other"


def readme(
    repo_name: str,
    corpus_id: str,
    title: str,
    who: Attribution,
    files: int,
    size: int,
    shards: int,
    restore_from: str,
) -> str:
    """The card of a raw-source backup: the attribution its licence asks for, then how to
    read it back."""
    licence = who.licence_text or who.licence
    link = f" ({who.licence_link})" if who.licence_link else ""
    front = [
        "---",
        "license: other",
        f"license_name: {licence_id(who.licence)}",
        *([f"license_link: {who.licence_link}"] if who.licence_link else []),
        f"pretty_name: {repo_name}",
        "tags:",
        "  - legal",
        "  - raw-sources",
        "---",
    ]
    body = f"""
# {repo_name}

The raw source files of the Ravel corpus `{corpus_id}`: {title}.

They are **unmodified copies** of what the publisher serves, as Ravel fetched them, packed
in zstd tar shards. Nothing was parsed, cleaned or edited.

| | |
|---|---|
| **source** | {who.source} |
| **licence** | {licence}{link} |
| **files** | {files:,} ({size / 1e9:,.2f} GB raw), in {shards:,} shards |

**Attribution.** The files are the publisher's, at the source above, under the licence above.
This repository changes none of them.

**Reading it back.** `shards/NNNNN-<digest>.tar.zst` holds the files under their paths;
`shards/NNNNN-<digest>.jsonl` beside it opens with the shard's own sha256, then gives each
file's path, size and sha256. With Ravel, `ravel sources restore {corpus_id} --from
{restore_from}` writes back every missing file, checked by sha256; any tar that reads zstd
(`tar --zstd -xf`) opens a shard too.
"""
    return "\n".join(front) + "\n" + body.lstrip("\n")


@dataclass(frozen=True)
class Entry:
    """One raw file: its path below the sources root (POSIX), size and content hash."""

    path: str
    bytes: int
    sha256: str


@dataclass
class Report:
    """What one `archive` or `restore` run did."""

    files: int = 0
    bytes: int = 0
    shards: int = 0
    skipped: int = 0
    conflicts: list[str] = field(default_factory=list)


def plan(entries: Iterable[Entry], shard_bytes: int) -> list[list[Entry]]:
    """`entries` in path order, cut into shards of at most `shard_bytes` raw bytes each.

    A file larger than `shard_bytes` is a shard alone. The order is the path order, so the
    same files always plan the same shards.
    """
    shards: list[list[Entry]] = []
    current: list[Entry] = []
    size = 0
    for entry in sorted(entries, key=lambda e: e.path):
        if current and size + entry.bytes > shard_bytes:
            shards.append(current)
            current, size = [], 0
        current.append(entry)
        size += entry.bytes
    if current:
        shards.append(current)
    return shards


def shard_name(number: int, files: list[Entry]) -> str:
    """`NNNNN-<12 hex>`: the number orders shards, the digest names their content."""
    digest = hashlib.sha256()
    for f in files:
        digest.update(f"{f.path}\t{f.bytes}\t{f.sha256}\n".encode())
    return f"{number:05d}-{digest.hexdigest()[:12]}"


class Archiver:
    """One corpus's sources root and the remote that backs it up."""

    def __init__(
        self,
        root: Path | str,
        remote: str,
        *,
        fs: Any = None,
        staging: Path | str | None = None,
        upload_timeout: float = UPLOAD_TIMEOUT_S,
        min_bytes_s: int = UPLOAD_MIN_BYTES_S,
        retries: int = 2,
        on_progress: Callable[[str, int], None] | None = None,
        digests: Path | str | None = None,
    ) -> None:
        if upload_timeout <= 0 or min_bytes_s <= 0 or retries < 0:
            raise ValueError(
                f"upload_timeout {upload_timeout} and min_bytes_s {min_bytes_s} must be "
                f"positive, retries {retries} at least 0"
            )
        self.upload_timeout = upload_timeout
        self.min_bytes_s = min_bytes_s
        self.retries = retries
        #: `(stage, files)`: `hashing` or `packing <shard>`, every `PROGRESS_FILES` files.
        self.on_progress = on_progress
        self.root = Path(root)
        #: The digest cache (`DIGESTS_SUFFIX`); `None` keeps the default beside the root.
        self.digests = (
            Path(digests) if digests else self.root.with_name(self.root.name + DIGESTS_SUFFIX)
        )
        if fs is not None:  # the seam tests use: an in-memory filesystem
            self.fs, base = fs, remote
        else:
            self.fs, base = resolve(remote)
        self.base = str(self.fs._strip_protocol(base)).replace("\\", "/").rstrip("/")
        self.staging = Path(staging) if staging else Path(tempfile.gettempdir())

    # -- the remote's view --------------------------------------------------------
    def _remote(self, rel: str) -> str:
        return f"{self.base}/{rel}"

    def stored(self) -> list[tuple[str, dict[str, Any], list[Entry]]]:
        """Every whole shard on the remote: (name, header, files), in shard order."""
        folder = self._remote(SHARDS)
        if not self.fs.exists(folder):
            return []
        out = []
        for path in sorted(self.fs.glob(f"{folder}/*.jsonl")):
            name = str(path).replace("\\", "/").rsplit("/", 1)[-1][: -len(".jsonl")]
            with self.fs.open(path, "r", encoding="utf-8") as handle:
                lines = [json.loads(line) for line in handle if line.strip()]
            if not lines:
                continue
            out.append((name, lines[0], [Entry(**row) for row in lines[1:]]))
        return out

    # -- the local view -----------------------------------------------------------
    def _known_digests(self) -> dict[str, tuple[int, str]]:
        """The fetch manifest's `path -> (bytes, sha256)`, the latest line for a path."""
        manifest = self.root / FETCH_MANIFEST
        known: dict[str, tuple[int, str]] = {}
        if manifest.is_file():
            with open(manifest, encoding="utf-8") as handle:
                for line in handle:
                    if line.strip():
                        row = json.loads(line)
                        known[row["path"]] = (int(row["bytes"]), row["sha256"])
        return known

    def _cached_digests(self) -> dict[str, tuple[int, int, str]]:
        """The digest cache's `path -> (bytes, mtime_ns, sha256)`, the latest line for a path.
        A line cut off by a stopped run is skipped."""
        cached: dict[str, tuple[int, int, str]] = {}
        if self.digests.is_file():
            with open(self.digests, encoding="utf-8") as handle:
                for line in handle:
                    try:
                        row = json.loads(line)
                        cached[row["path"]] = (
                            int(row["bytes"]),
                            int(row["mtime_ns"]),
                            row["sha256"],
                        )
                    except ValueError, KeyError, TypeError:
                        continue
        return cached

    def _walk(self) -> Iterator[tuple[str, int, int]]:
        """`(relative posix path, bytes, mtime_ns)` of every file below the root."""
        prefix = len(os.fspath(self.root)) + 1
        stack = [os.fspath(self.root)]
        while stack:
            with os.scandir(stack.pop()) as entries:
                for entry in entries:
                    if entry.is_dir(follow_symlinks=False):
                        stack.append(entry.path)
                    elif entry.is_file(follow_symlinks=False):
                        st = entry.stat(follow_symlinks=False)
                        rel = entry.path[prefix:].replace(os.sep, "/")
                        yield rel, st.st_size, st.st_mtime_ns

    def local(self) -> list[Entry]:
        """Every file below the root, hashed. A digest the cache holds for a file of the same
        size and modification time is reused, and one the fetch manifest holds for a file of
        the same size; the rest are hashed and appended to the cache. The manifest itself is
        hashed like any file."""
        known = self._known_digests()
        cached = self._cached_digests()
        # ! Listed with progress before the sort: walking fr_legi's ~2M files took longer than
        # the 15-minute stall dump on a busy disk (2026-12-12), with nothing to show for it.
        listed: list[tuple[str, int, int]] = []
        for item in self._walk():
            if not item[0].endswith(_SKIP_SUFFIXES):
                listed.append(item)
            self._progress("listing", len(listed))
        listed.sort()
        out = []
        self.digests.parent.mkdir(parents=True, exist_ok=True)
        with open(self.digests, "a", encoding="utf-8") as cache:
            pending = 0
            for rel, size, mtime in listed:
                hit = cached.get(rel)
                seen = known.get(rel)
                if hit and hit[0] == size and hit[1] == mtime:
                    digest = hit[2]
                elif seen and seen[0] == size:
                    digest = seen[1]
                else:
                    digest = sha256_file(self.root / rel)
                    row = {"path": rel, "bytes": size, "mtime_ns": mtime, "sha256": digest}
                    cache.write(json.dumps(row) + "\n")
                    pending += 1
                    if pending >= DIGESTS_FLUSH:
                        cache.flush()
                        pending = 0
                out.append(Entry(rel, size, digest))
                self._progress("hashing", len(out))
        return out

    def _progress(self, stage: str, done: int) -> None:
        if self.on_progress and done % PROGRESS_FILES == 0:
            self.on_progress(stage, done)

    # -- archive ------------------------------------------------------------------
    def archive(
        self,
        *,
        shard_bytes: int = SHARD_BYTES,
        dry_run: bool = False,
        on_shard: Callable[[str, int, int], None] | None = None,
    ) -> Report:
        """Pack and upload every local file no remote shard holds at this content."""
        report = Report()
        stored = self.stored()
        held = {(e.path, e.sha256) for _, _, files in stored for e in files}
        last = max((int(name.split("-", 1)[0]) for name, _, _ in stored), default=0)
        todo = []
        for entry in self.local():
            if (entry.path, entry.sha256) in held:
                report.skipped += 1
            else:
                todo.append(entry)
        for offset, files in enumerate(plan(todo, shard_bytes), start=1):
            name = shard_name(last + offset, files)
            size = sum(f.bytes for f in files)
            if not dry_run:
                self._upload(name, files)
            report.shards += 1
            report.files += len(files)
            report.bytes += size
            if on_shard:
                on_shard(name, len(files), size)
        return report

    def _upload(self, name: str, files: list[Entry]) -> None:
        self.staging.mkdir(parents=True, exist_ok=True)
        tar_path = self.staging / f"{name}.tar.zst"
        try:
            with tarfile.open(tar_path, "w:zst") as tar:
                for n, f in enumerate(files, start=1):
                    tar.add(self.root / f.path, arcname=f.path, recursive=False)
                    self._progress(f"packing {name}", n)
            digest = sha256_file(tar_path)
            size = tar_path.stat().st_size
            remote_tar = self._remote(f"{SHARDS}/{name}.tar.zst")
            self.fs.makedirs(self._remote(SHARDS), exist_ok=True)
            self._put(tar_path, remote_tar, size)
            self._check(remote_tar, size, digest)
            header = {"shard": f"{name}.tar.zst", "bytes": size, "sha256": digest}
            lines = [
                header,
                *({"path": f.path, "bytes": f.bytes, "sha256": f.sha256} for f in files),
            ]
            body = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines)
            with self.fs.open(
                self._remote(f"{SHARDS}/{name}.jsonl"), "w", encoding="utf-8"
            ) as h:
                h.write(body)
        finally:
            # An abandoned upload may still hold it open (Windows).
            with contextlib.suppress(OSError):
                tar_path.unlink(missing_ok=True)

    def _put(self, local: Path, remote: str, size: int) -> None:
        """Upload `local` within its deadline, retried; the last failure is raised.

        ! The call runs in a daemon thread because an upload blocked on a connection the
        server closed never returns and cannot be interrupted: past its deadline it is
        abandoned (the thread dies with the process) and the shard is sent again. A shard's
        name is fixed by its files, so a late finish of the abandoned call writes the same
        bytes; the `.jsonl` is written only after `_check`, so a partial shard is never
        counted stored."""
        deadline = self.upload_timeout + size / self.min_bytes_s
        last: BaseException | None = None
        for attempt in range(self.retries + 1):
            box: dict[str, BaseException | None] = {}

            def run(box: dict[str, BaseException | None] = box) -> None:
                try:
                    self.fs.put_file(str(local), remote)
                    box["error"] = None
                except BaseException as exc:  # noqa: BLE001 - handed to the caller
                    box["error"] = exc

            worker = threading.Thread(target=run, name=f"upload {local.name}", daemon=True)
            worker.start()
            worker.join(deadline)
            if "error" not in box:
                last = TimeoutError(
                    f"{remote}: no answer after {deadline:,.0f} s (attempt {attempt + 1} "
                    f"of {self.retries + 1})"
                )
            elif box["error"] is None:
                return
            else:
                last = box["error"]
            if self.on_progress:
                self.on_progress(f"upload retry {local.name}: {last}", attempt + 1)
        assert last is not None
        raise last

    def _check(self, remote: str, size: int, digest: str) -> None:
        """The shard read back at its size, and at its sha256 where the remote states one
        (Hugging Face reports an LFS file's sha256)."""
        info = self.fs.info(remote)
        if int(info.get("size") or 0) != size:
            raise OSError(f"{remote}: {info.get('size')} bytes on the remote, {size} sent")
        lfs = info.get("lfs") or {}
        if isinstance(lfs, dict) and lfs.get("sha256") and lfs["sha256"] != digest:
            raise OSError(f"{remote}: sha256 {lfs['sha256']} on the remote, {digest} sent")

    def write_readme(self, text: str) -> None:
        """The backup's card, at the remote's root (`README.md`)."""
        with self.fs.open(self._remote("README.md"), "w", encoding="utf-8") as handle:
            handle.write(text)

    def totals(self) -> tuple[int, int, int]:
        """What the remote holds: (files at their newest content, raw bytes, shards)."""
        newest: dict[str, Entry] = {}
        stored = self.stored()
        for _, _, files in stored:
            for f in files:
                newest[f.path] = f
        return len(newest), sum(f.bytes for f in newest.values()), len(stored)

    # -- prove --------------------------------------------------------------------
    def prove(self, *, on_shard: Callable[[str, int, int], None] | None = None) -> Report:
        """Whether the backup alone could give back every local file: `files` that some shard
        holds identical, and the rest in `conflicts`.

        ! What dropping the raw files rests on, so nothing recorded is believed: every shard is
        read back and each file inside it hashed, and each local file is hashed again, ✗ taken
        from the shard's index, the digest cache or the fetch manifest.
        """
        report = Report()
        inside: dict[str, set[str]] = {}
        for path in sorted(self.fs.glob(self._remote(f"{SHARDS}/*.tar.zst"))):
            name = str(path).replace("\\", "/").rsplit("/", 1)[-1]
            files = size = 0
            with (
                self.fs.open(path, "rb") as packed,
                tarfile.open(fileobj=packed, mode="r|zst") as tar,
            ):
                for member in tar:
                    if (source := tar.extractfile(member)) is None:
                        continue
                    with source:
                        digest = hashlib.sha256()
                        while block := source.read(1 << 20):
                            digest.update(block)
                    inside.setdefault(member.name, set()).add(digest.hexdigest())
                    files += 1
                    size += member.size
                    self._progress(f"reading {name}", files)
            report.shards += 1
            if on_shard:
                on_shard(name, files, size)
        checked = 0
        for rel, size, _ in self._walk():
            if rel.endswith(_SKIP_SUFFIXES):
                continue
            held = inside.get(rel)
            if held and sha256_file(self.root / rel) in held:
                report.files += 1
                report.bytes += size
            else:
                what = "in no shard" if held is None else "not in a shard at this content"
                report.conflicts.append(f"{rel}: {what}")
            checked += 1
            self._progress("comparing", checked)
        return report

    # -- restore ------------------------------------------------------------------
    def restore(
        self,
        *,
        on_shard: Callable[[str, int, int], None] | None = None,
    ) -> Report:
        """Every stored file that is missing locally, written back and checked by sha256.

        Later shards win for a path stored twice (a file that changed and was archived
        again). A present file at the newest stored content is skipped; one at another
        content is a conflict and is left alone.
        """
        report = Report()
        newest: dict[str, tuple[str, Entry]] = {}
        stored = self.stored()
        for name, _, files in stored:
            for f in files:
                newest[f.path] = (name, f)
        wanted: dict[str, list[Entry]] = {}
        for path, (name, f) in newest.items():
            target = self.root / path
            if target.is_file():
                if target.stat().st_size == f.bytes and sha256_file(target) == f.sha256:
                    report.skipped += 1
                else:
                    report.conflicts.append(f"{path}: present at another content, left as is")
                continue
            wanted.setdefault(name, []).append(f)
        headers = {name: header for name, header, _ in stored}
        for name in sorted(wanted):
            files = wanted[name]
            self._extract(name, headers[name], files)
            report.shards += 1
            report.files += len(files)
            report.bytes += sum(f.bytes for f in files)
            if on_shard:
                on_shard(name, len(files), sum(f.bytes for f in files))
        return report

    def _extract(self, name: str, header: dict[str, Any], files: list[Entry]) -> None:
        self.staging.mkdir(parents=True, exist_ok=True)
        tar_path = self.staging / f"{name}.tar.zst"
        try:
            self.fs.get_file(self._remote(f"{SHARDS}/{name}.tar.zst"), str(tar_path))
            if sha256_file(tar_path) != header["sha256"]:
                raise OSError(f"{name}: the shard read back is not the shard stored")
            want = {f.path: f for f in files}
            with tarfile.open(tar_path, "r:zst") as tar:
                for member in tar:
                    f = want.get(member.name)
                    if f is None:
                        continue
                    target = self.root / f.path
                    target.parent.mkdir(parents=True, exist_ok=True)
                    partial = target.with_name(target.name + ".part")
                    source = tar.extractfile(member)
                    if source is None:
                        raise OSError(f"{name}: {f.path} is not a regular file in the shard")
                    with source, open(partial, "wb") as out:
                        shutil.copyfileobj(source, out)
                    if sha256_file(partial) != f.sha256:
                        partial.unlink()
                        raise OSError(f"{name}: {f.path} does not match its recorded sha256")
                    os.replace(partial, target)
        finally:
            tar_path.unlink(missing_ok=True)
