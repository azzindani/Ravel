"""Source discovery and hashing — the first stage, and the root of every cache key.

! Sources are read-only inputs. Nothing here modifies, renames or deletes a source
file (CLAUDE.md §5 rule 8).

The content hash produced here is `doc_id`. Every downstream key derives from it,
so a change to how it is computed invalidates an entire corpus — treat this file's
constants as part of the format.
"""

from __future__ import annotations

import hashlib
import mimetypes
from collections import deque
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from pydantic import BaseModel, ConfigDict, Field

READ_BLOCK = 1 << 20  # 1 MiB — large enough that syscall overhead disappears.


class SourceFile(BaseModel):
    """One discovered input. `sha256` is the identity of everything downstream."""

    model_config = ConfigDict(extra="forbid")

    path: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    bytes: int = Field(ge=0)
    mime: str
    mtime: datetime
    discovered_at: datetime

    @property
    def doc_id(self) -> str:
        return f"sha256:{self.sha256}"


class ScanReport(BaseModel):
    """What a scan found — counts first, so a corpus is never silently partial."""

    model_config = ConfigDict(extra="forbid")

    root: str
    files: int
    bytes: int
    unique: int
    duplicates: int
    unreadable: list[str] = Field(default_factory=list)
    by_extension: dict[str, int] = Field(default_factory=dict)

    @property
    def duplicate_ratio(self) -> float:
        return self.duplicates / self.files if self.files else 0.0


def sha256_file(path: Path, *, block: int = READ_BLOCK) -> str:
    """Streamed, so a 500MB PDF costs 1 MiB of memory, not 500."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while chunk := handle.read(block):
            digest.update(chunk)
    return digest.hexdigest()


def _in_order[T, R](
    items: Iterable[T], work: Callable[[T], R], workers: int
) -> Iterator[tuple[T, R | OSError]]:
    """`work` over `items`, `workers` at once, yielded in the order of `items`.

    The window is bounded (four per worker), so a million files never become a million
    futures. An `OSError` is handed back as the result, ✗ raised, so one unreadable file
    is reported where it stands.
    """

    def guarded(item: T) -> R | OSError:
        try:
            return work(item)
        except OSError as exc:
            return exc

    if workers <= 1:
        for item in items:
            yield item, guarded(item)
        return
    window: deque[tuple[T, Future[R | OSError]]] = deque()
    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="scan") as pool:
        for item in items:
            window.append((item, pool.submit(guarded, item)))
            if len(window) >= 4 * workers:
                head, future = window.popleft()
                yield head, future.result()
        while window:
            head, future = window.popleft()
            yield head, future.result()


def guess_mime(path: Path) -> str:
    mime, _ = mimetypes.guess_type(path.name)
    return mime or "application/octet-stream"


def walk(root: Path, patterns: Iterable[str] = ("**/*",)) -> Iterator[Path]:
    """Files matching any pattern, deduplicated, in a stable order.

    Sorted deliberately: a scan must be reproducible, and filesystem order is not.
    """
    seen: set[Path] = set()
    for pattern in patterns:
        for path in sorted(root.glob(pattern)):
            if path.is_file() and path not in seen:
                seen.add(path)
                yield path


def read_list(root: Path, name: str) -> list[str]:
    """The relative paths a snapshot list names, one per line, `#` for comments.

    ! A listed file that is missing is reported by `scan` as unreadable, never skipped:
    a snapshot that silently lost a volume is a partial corpus that looks whole.
    """
    path = root / name
    lines = path.read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


#: Files one worker process stats and hashes per batch. Small enough that a batch is a few
#: seconds at 8 threads; large enough that handing it over costs nothing beside it.
SCAN_BATCH = 2000

#: A file read by a worker: its relative path, size, mtime and digest; or why it could not be.
_Read = tuple[str, int, float, str]


def _read_batch(
    job: tuple[str, tuple[str, ...], int, bool, str],
) -> tuple[list[_Read | tuple[str, str]], list[tuple[str, int, int, str]]]:
    """Stat and hash one batch of relative paths, `threads` at once, in the batch's order;
    with the digests read now (✗ kept in `cache`), for the caller to record.

    ! A worker process's whole job, so the scan's main process only orders and counts: in
    it, 1.28M fr_jorf files took over half an hour of one core before the first was
    extracted, on every resume (2026-12-06). Module-level, so a spawned worker imports it.
    """
    from runtime.hashcache import HashCache, Row, digest_of

    root, relatives, threads, listed, cache = job
    base = Path(root)
    known: dict[str, tuple[int, int, str]] = {}
    if cache:
        with HashCache(Path(cache)) as kept:
            known = kept.lookup(str(base / r) for r in relatives)
    fresh: list[Row] = []

    def read(relative: str) -> _Read:
        sha, stat = digest_of(base / relative, known, fresh)
        return relative, stat.st_size, stat.st_mtime, sha

    out: list[_Read | tuple[str, str]] = []
    for relative, result in _in_order(relatives, read, threads):
        if isinstance(result, OSError):
            path = base / relative
            missing = listed and isinstance(result, FileNotFoundError)
            out.append(
                (relative, f"{path}: listed but missing")
                if missing
                else (relative, f"{path}: {result.strerror or result}")
            )
        else:
            out.append(result)
    return out, fresh


def scan(
    root: Path,
    patterns: Iterable[str] = ("**/*",),
    *,
    skip_hidden: bool = True,
    only: Iterable[str] | None = None,
    workers: int = 1,
    processes: int = 1,
    cache: Path | None = None,
) -> tuple[list[SourceFile], ScanReport]:
    """Discover and hash every source file under `root`.

    Duplicate content is reported, not dropped: two paths with one hash is a fact
    about the corpus the operator should see, and deciding what it means is not
    this function's job.

    `only` restricts the scan to the relative paths of a snapshot (`read_list`), in
    their sorted order; `patterns` still apply, so a list cannot widen a corpus.

    `processes` worker processes each stat and hash a batch of files, `workers` threads at
    once (`CLAUDE.md` §5.21). Both are packaging: the same files, hashes and order at any
    count. With `cache` (`runtime.hashcache`), a file whose size and time are unchanged is
    not read again, and what is read is recorded batch by batch.
    """
    from runtime.parallel import ordered

    now = datetime.now(UTC)
    found: list[SourceFile] = []
    unreadable: list[str] = []
    by_extension: dict[str, int] = {}
    hashes: set[str] = set()
    duplicates = 0
    total_bytes = 0

    relatives: Iterable[str]
    if only is not None:
        # ! Matched by name, ✗ by walking the root: a mirror holds far more than one
        # snapshot lists (LEGI: 122,946 texts among 1.9M unpacked files), and walking it
        # all to check a list costs more than the extraction's first hour. Whether a
        # listed file exists is the worker's stat, ✗ a second one here.
        globs = list(patterns)
        kept: list[str] = []
        for relative in sorted(set(only)):
            if any(PurePosixPath(relative).full_match(g) for g in globs):
                kept.append(relative)
            elif not (root / relative).is_file():
                unreadable.append(f"{root / relative}: listed but missing")
        relatives = kept
    else:
        relatives = (path.relative_to(root).as_posix() for path in walk(root, patterns))

    visible = (
        relative
        for relative in relatives
        if not (skip_hidden and any(p.startswith(".") for p in PurePosixPath(relative).parts))
    )

    cache_path = str(cache) if cache is not None else ""

    def batches() -> Iterator[tuple[str, tuple[str, ...], int, bool, str]]:
        batch: list[str] = []
        for relative in visible:
            batch.append(relative)
            if len(batch) >= SCAN_BATCH:
                yield str(root), tuple(batch), workers, only is not None, cache_path
                batch = []
        if batch:
            yield str(root), tuple(batch), workers, only is not None, cache_path

    from runtime.hashcache import HashCache

    recorder = HashCache(cache) if cache is not None else None
    # `workers` and `processes` change how fast, ✗ what: files come back in the order listed.
    for results, fresh in ordered(_read_batch, batches(), workers=processes):
        if recorder is not None:
            recorder.record(fresh)  # per batch: a stop keeps every batch already read
        for result in results:
            if len(result) == 2:
                unreadable.append(result[1])
                continue
            relative, size, mtime, digest = result
            if digest in hashes:
                duplicates += 1
            hashes.add(digest)
            total_bytes += size
            ext = PurePosixPath(relative).suffix.lower() or "(none)"
            by_extension[ext] = by_extension.get(ext, 0) + 1
            # `model_construct`: every field is made here, from a stat and a hexdigest, so
            # validating 1.28M of them again is cost without a check.
            found.append(
                SourceFile.model_construct(
                    path=relative,
                    sha256=digest,
                    bytes=size,
                    mime=guess_mime(Path(relative)),
                    mtime=datetime.fromtimestamp(mtime, UTC),
                    discovered_at=now,
                )
            )

    if recorder is not None:
        recorder.close()
    report = ScanReport(
        root=str(root),
        files=len(found),
        bytes=total_bytes,
        unique=len(hashes),
        duplicates=duplicates,
        unreadable=unreadable,
        by_extension=dict(sorted(by_extension.items(), key=lambda kv: -kv[1])),
    )
    return found, report


def write_manifest(files: Iterable[SourceFile], path: Path) -> int:
    """JSONL, one file per line — appendable, streamable, diffable."""
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        for source in files:
            handle.write(source.model_dump_json() + "\n")
            count += 1
    return count


def read_manifest(path: Path) -> list[SourceFile]:
    with open(path, encoding="utf-8") as handle:
        return [SourceFile.model_validate_json(line) for line in handle if line.strip()]


def human_bytes(n: int) -> str:
    size = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size:.1f} TB"


__all__ = [
    "ScanReport",
    "SourceFile",
    "guess_mime",
    "human_bytes",
    "read_list",
    "read_manifest",
    "scan",
    "sha256_file",
    "walk",
    "write_manifest",
]
