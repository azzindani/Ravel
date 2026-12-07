"""The digest of every source file a run has read, kept across runs.

! Every resume hashed every file again: fr_jorf's scan read 1.28M files and its linked-text
check re-read the members of ~440,000 assembled texts, about 85 minutes, before the first
new document; a stop in that time kept none of it (2026-12-07). Here a file's digest is
kept with the size and modification time it had when it was read, in
`state/<corpus>/hashes.db`, written as a run goes, so a resume reads only what changed and
a stop keeps what was already read.

A file is read again whenever its size or its modification time (to the nanosecond)
differs from the kept ones. A fetch rewrites a file with a new time, so the one case this
misses is bytes changed in place under an unchanged size and time, which nothing in this
pipeline does.
"""

from __future__ import annotations

import os
import sqlite3
import threading
from collections.abc import Callable, Iterable
from pathlib import Path

from sources.scan import sha256_file

FILE = "hashes.db"

#: (path, size, mtime_ns, sha256): one file as read.
Row = tuple[str, int, int, str]


class HashCache:
    """`hashes.db`: path -> (size, mtime_ns, sha256). Readers in any process; writes batched."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # One connection shared by a process's threads, each call under `_lock`.
        self._lock = threading.Lock()
        self._db = sqlite3.connect(self.path, timeout=60, check_same_thread=False)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA synchronous=NORMAL")
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS hashes ("
            "path TEXT PRIMARY KEY, size INTEGER NOT NULL, mtime_ns INTEGER NOT NULL, "
            "sha256 TEXT NOT NULL)"
        )
        self._db.commit()

    def lookup(self, paths: Iterable[str]) -> dict[str, tuple[int, int, str]]:
        wanted = list(paths)
        out: dict[str, tuple[int, int, str]] = {}
        with self._lock:
            for start in range(0, len(wanted), 900):  # SQLite's bound-parameter limit
                part = wanted[start : start + 900]
                marks = ",".join("?" * len(part))
                for path, size, mtime_ns, sha in self._db.execute(
                    f"SELECT path, size, mtime_ns, sha256 FROM hashes WHERE path IN ({marks})",
                    part,
                ):
                    out[path] = (size, mtime_ns, sha)
        return out

    def record(self, rows: Iterable[Row]) -> None:
        rows = list(rows)
        if rows:
            with self._lock:
                self._db.executemany("INSERT OR REPLACE INTO hashes VALUES (?, ?, ?, ?)", rows)
                self._db.commit()

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def __enter__(self) -> HashCache:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


def digest_of(
    path: Path, known: dict[str, tuple[int, int, str]], fresh: list[Row]
) -> tuple[str, os.stat_result]:
    """The file's sha256: the kept one when its size and time are unchanged, else read now
    (and appended to `fresh`, for the caller to record)."""
    stat = path.stat()
    key = str(path)
    kept = known.get(key)
    if kept is not None and kept[0] == stat.st_size and kept[1] == stat.st_mtime_ns:
        return kept[2], stat
    sha = sha256_file(path)
    fresh.append((key, stat.st_size, stat.st_mtime_ns, sha))
    return sha, stat


def hasher(
    cache: HashCache | None, paths: Iterable[Path], fresh: list[Row]
) -> Callable[[Path], str]:
    """`sha256_file` for these paths, answered from the cache where it can be."""
    known = cache.lookup(str(p) for p in paths) if cache is not None else {}

    def sha(path: Path) -> str:
        return digest_of(path, known, fresh)[0]

    return sha
