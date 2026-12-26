"""One embedding at a time on a machine, and a queue that feeds it.

! Five `ravel build`s started side by side (work/std, 2026-11-29) each ran its CPU stages
and then reached the endpoint check and the embed together: the embeds shared one 8 GB
card and one vLLM engine, stalled it, restarted, and hours were lost. The CPU stages
(extract, chunk, signals, sparse) are safe in parallel; the embed is not.

So the pipeline is split in two:

- `ravel build --queue` runs the CPU stages and, when they are saved, puts the corpus in
  the workspace's queue (`queue/ready/`). Any number of these run at once.
- `ravel queue run` is the one consumer: it takes the queue in the order the corpora
  became ready and runs, for each, verify -> embed -> bundle -> load.

And every embed, wherever it starts, holds the machine's embed lock, so two cannot
overlap even when the queue is bypassed: a second one is refused, or waits with `--wait`.

The locks are OS file locks: a process that dies releases its lock with it, so nothing is
left behind to clear by hand.

**The side lane** (`queue/side/`): a corpus slow for what it adds (fr_juri, 1.4M whole court
decisions at 3 chunks/s, about five days, 2026-12-06) embeds only while nothing is ready.
Before each window it asks whether a corpus became ready, and yields if one did: the
windows it sealed are kept, the ready corpus runs, and the side corpus resumes after it.
"""

from __future__ import annotations

import contextlib
import json
import os
import socket
import sys
import time
from collections.abc import Callable, Iterator
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from spec.loader import default_registry

LOCK_ENV = "RAVEL_EMBED_LOCK"
"""Overrides where the machine's embed lock lives (default `~/.ravel/embed.lock`)."""

HELD_ENV = "RAVEL_EMBED_LOCK_HELD"
"""Set by a lock holder for a child it starts (the endpoint check), so the child does not
wait on its own parent."""

# ! Windows locks are mandatory: a locked byte cannot be read by any other handle, so the
# lock sits far past the end of the file and the holder's note goes to a file beside it.
_LOCK_OFFSET = 1 << 30


YIELD_WHEN: ContextVar[Callable[[], bool] | None] = ContextVar("yield_when", default=None)
"""Set by the queue while a side corpus embeds: the embed asks it before each window."""


class Yielded(RuntimeError):  # noqa: N818 - a signal, not an error
    """A side corpus stopped after its last landed batch for a corpus that became ready."""


class Busy(RuntimeError):
    """The lock is held by another process."""

    def __init__(self, path: Path, holder: dict[str, Any] | None) -> None:
        self.path = path
        self.holder = holder or {}
        super().__init__(f"{path} is held by {describe_holder(self.holder)}")


def describe_holder(holder: dict[str, Any]) -> str:
    if not holder:
        return "another process"
    since = holder.get("since")
    age = (
        f", for {(time.time() - since) / 60:.0f} min" if isinstance(since, int | float) else ""
    )
    return f"pid {holder.get('pid')} ({holder.get('what', '?')}{age})"


def default_lock_path() -> Path:
    return Path(os.environ.get(LOCK_ENV) or Path.home() / ".ravel" / "embed.lock")


def _try_lock(fd: int) -> bool:
    if sys.platform == "win32":
        import msvcrt

        os.lseek(fd, _LOCK_OFFSET, os.SEEK_SET)
        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        except OSError:
            return False
        return True
    import fcntl

    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


def _unlock(fd: int) -> None:
    if sys.platform == "win32":
        import msvcrt

        os.lseek(fd, _LOCK_OFFSET, os.SEEK_SET)
        with contextlib.suppress(OSError):
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        return
    import fcntl

    fcntl.flock(fd, fcntl.LOCK_UN)


def _note_path(lock: Path) -> Path:
    return lock.with_name(lock.name + ".json")


def read_holder(lock: Path) -> dict[str, Any] | None:
    try:
        data: dict[str, Any] = json.loads(_note_path(lock).read_text(encoding="utf-8"))
        return data
    except OSError, ValueError:
        return None


def is_held(lock: Path) -> bool:
    """Whether some live process holds `lock` (taking and dropping it if not)."""
    if not lock.exists():
        return False
    fd = os.open(lock, os.O_RDWR | os.O_CREAT)
    try:
        if _try_lock(fd):
            _unlock(fd)
            return False
        return True
    finally:
        os.close(fd)


_held: dict[Path, int] = {}


@contextlib.contextmanager
def file_lock(
    path: Path,
    what: str,
    *,
    wait: bool = False,
    poll: float = 10.0,
    on_wait: Callable[[dict[str, Any] | None], None] | None = None,
) -> Iterator[None]:
    """Hold `path` exclusively. Re-entrant within a process.

    Busy, it raises `Busy`, or with `wait` polls every `poll` seconds until it is free,
    calling `on_wait` once with the holder's note."""
    path = Path(path).resolve()
    if _held.get(path):
        _held[path] += 1
        try:
            yield
        finally:
            _held[path] -= 1
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_RDWR | os.O_CREAT)
    told = False
    try:
        while not _try_lock(fd):
            holder = read_holder(path)
            if not wait:
                raise Busy(path, holder)
            if on_wait is not None and not told:
                on_wait(holder)
                told = True
            time.sleep(poll)
        note = {
            "pid": os.getpid(),
            "host": socket.gethostname(),
            "what": what,
            "since": time.time(),
        }
        _note_path(path).write_text(json.dumps(note), encoding="utf-8")
        _held[path] = 1
        try:
            yield
        finally:
            _held.pop(path, None)
            with contextlib.suppress(OSError):
                _note_path(path).unlink()
            _unlock(fd)
    finally:
        os.close(fd)


def embed_lock(
    what: str,
    *,
    wait: bool = False,
    poll: float = 10.0,
    on_wait: Callable[[dict[str, Any] | None], None] | None = None,
) -> contextlib.AbstractContextManager[None]:
    """The machine's one embedding slot. A child of a holder (`HELD_ENV`) passes through."""
    if os.environ.get(HELD_ENV):
        return contextlib.nullcontext()
    return file_lock(default_lock_path(), what, wait=wait, poll=poll, on_wait=on_wait)


# ---------------------------------------------------------------------------- the queue


@dataclass(frozen=True)
class Entry:
    """One corpus whose CPU stages are saved, waiting for its embed."""

    path: Path
    corpus: str
    args: dict[str, Any]
    ready_at: float


class Queue:
    """`<workspace>/queue/`: preparing/ (CPU stages running), ready/, side/ (embedded only
    while nothing is ready), done/, failed/."""

    def __init__(self, workspace: Path) -> None:
        self.root = Path(workspace) / "queue"
        self.preparing_dir = self.root / "preparing"
        self.ready_dir = self.root / "ready"
        self.side_dir = self.root / "side"
        self.done_dir = self.root / "done"
        self.failed_dir = self.root / "failed"

    def _dirs(self) -> None:
        for d in (
            self.preparing_dir,
            self.ready_dir,
            self.side_dir,
            self.done_dir,
            self.failed_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _entries(directory: Path) -> list[Entry]:
        if not directory.exists():
            return []
        entries = []
        for p in directory.glob("*.json"):
            data = json.loads(p.read_text(encoding="utf-8"))
            entries.append(Entry(p, data["corpus"], data["args"], float(data["ready_at"])))
        return sorted(entries, key=lambda e: (e.ready_at, e.path.name))

    def ready(self) -> list[Entry]:
        """Oldest first: the order the corpora finished their CPU stages."""
        return self._entries(self.ready_dir)

    def side(self) -> list[Entry]:
        """The side lane, oldest first: embedded only while nothing is ready."""
        return self._entries(self.side_dir)

    def to_side(self, corpus: str) -> Entry:
        """Move a ready corpus to the side lane."""
        self._dirs()
        for e in self.ready():
            if e.corpus == corpus:
                target = self.side_dir / e.path.name
                e.path.replace(target)
                return Entry(target, e.corpus, e.args, e.ready_at)
        raise KeyError(f"{corpus} is not in {self.ready_dir}")

    def preparing(self) -> dict[str, bool]:
        """Corpus -> whether its CPU stages are still running (False: the process died)."""
        if not self.preparing_dir.exists():
            return {}
        return {p.stem: is_held(p) for p in sorted(self.preparing_dir.glob("*.lock"))}

    def finished(self, kind: str) -> list[dict[str, Any]]:
        d = self.done_dir if kind == "done" else self.failed_dir
        if not d.exists():
            return []
        rows = [json.loads(p.read_text(encoding="utf-8")) for p in d.glob("*.json")]
        return sorted(rows, key=lambda r: r.get("finished_at", 0))

    @contextlib.contextmanager
    def prepare(self, corpus: str, args: dict[str, Any]) -> Iterator[None]:
        """Mark `corpus` as preparing; on success it joins the ready queue.

        ! A corpus is in the queue once: a second one preparing or waiting is refused,
        since two embeds of the same corpus are the overlap this module exists to stop."""
        self._dirs()
        if any(e.corpus == corpus for e in [*self.ready(), *self.side()]):
            raise Busy(self.ready_dir / f"{corpus}.json", {"what": f"{corpus} already queued"})
        lock = self.preparing_dir / f"{corpus}.lock"
        try:
            with file_lock(lock, f"prepare {corpus}"):
                yield
                stamp = time.time()
                entry = {"corpus": corpus, "args": args, "ready_at": stamp}
                name = f"{time.strftime('%Y%m%d-%H%M%S', time.localtime(stamp))}_{corpus}.json"
                tmp = self.ready_dir / (name + ".tmp")
                tmp.write_text(json.dumps(entry, indent=2), encoding="utf-8")
                tmp.replace(self.ready_dir / name)
        finally:
            with contextlib.suppress(OSError):
                lock.unlink()

    def add(self, corpus: str, args: dict[str, Any]) -> None:
        """Queue a corpus whose CPU stages are already saved, without re-running them.

        ! Re-running them only to have `build --queue` re-check its ledgers cost minutes per
        corpus while the GPU sat idle (2026-11-29); the caller checks the outputs exist."""
        if self.preparing().get(corpus):
            raise Busy(self.preparing_dir / f"{corpus}.lock", {"what": f"{corpus} preparing"})
        with self.prepare(corpus, args):
            pass

    def settle(self, entry: Entry, *, ok: bool, note: str = "", seconds: float = 0.0) -> None:
        self._dirs()
        data = {
            "corpus": entry.corpus,
            "args": entry.args,
            "ready_at": entry.ready_at,
            "finished_at": time.time(),
            "seconds": round(seconds, 1),
            "note": note,
        }
        target = (self.done_dir if ok else self.failed_dir) / entry.path.name
        target.write_text(json.dumps(data, indent=2), encoding="utf-8")
        entry.path.unlink()

    def drain(
        self,
        run: Callable[[Entry], None],
        *,
        follow: bool = False,
        poll: float = 30.0,
        on_event: Callable[[str], None] = lambda _m: None,
    ) -> tuple[int, int]:
        """Run every ready entry, oldest first; one that fails is set aside, the next runs.

        While nothing is ready, the oldest side entry runs, and yields after its next batch
        once something is (`YIELD_WHEN`). With `follow`, waits while a corpus is still
        preparing. Returns (done, failed)."""
        done = failed = 0
        waiting_told = False
        while True:
            entries = self.ready()
            side = False
            if not entries and self.side():
                entries, side = self.side(), True
            if not entries:
                live = [c for c, alive in self.preparing().items() if alive]
                if follow and live:
                    if not waiting_told:
                        on_event(f"waiting for {', '.join(live)} to finish preparing")
                        waiting_told = True
                    time.sleep(poll)
                    continue
                return done, failed
            waiting_told = False
            entry = entries[0]
            on_event(f"start {entry.corpus}" + (" (side lane)" if side else ""))
            # ! A worker runs for days, and a corpus is added while it does: with the registry
            # it read at its start, the first new profile was embedded and then refused at the
            # bundle, "no profile 'uk_immigration@1.0'" (2026-12-26).
            default_registry.cache_clear()
            started = time.time()
            token = YIELD_WHEN.set((lambda: bool(self.ready())) if side else None)
            try:
                run(entry)
            except Yielded:
                ahead = ", ".join(e.corpus for e in self.ready())
                on_event(f"{entry.corpus} yields to {ahead}; its sealed windows are kept")
                continue
            except (Exception, SystemExit) as exc:  # typer.Exit is a RuntimeError subclass
                note = f"{type(exc).__name__}: {exc}".strip()
                self.settle(entry, ok=False, note=note, seconds=time.time() - started)
                on_event(f"failed {entry.corpus}: {note}")
                failed += 1
                continue
            finally:
                YIELD_WHEN.reset(token)
            self.settle(entry, ok=True, seconds=time.time() - started)
            on_event(f"done {entry.corpus} in {(time.time() - started) / 60:.1f} min")
            done += 1
