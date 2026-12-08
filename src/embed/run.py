"""Phase B, third stage driven: chunk shards to vector shards.

    chunk shards -> embed_text -> batch by bytes -> embed -> check -> vector shard -> ledger

The expensive half of the pipeline (a GPU, hours), so the shape is chosen for what goes
wrong on a GPU box: the run dies, the card runs out of memory on the one 30 KB chunk, the
instance is reclaimed. Interruption is the normal path (`EXECUTION.md` §1).

* **The resume unit is a window of `shard_rows` vectors.** A shard is sealed on disk
  before its keys reach the ledger, never the other way round, so a resumed run cannot skip
  work that was never written.
* **Every key includes the embedder's fingerprint and the embed template.** A different
  model, pooling, padding side, instruction or template is a different key and a different
  directory: one variant can never reuse another's vectors (`CLAUDE.md` §7.7).
* **Every window is checked before it is written**: the right width, finite, unit norm when
  the manifest says normalised. A model that returns NaN for one pathological chunk, or a
  pooling bug that returns unit-norm nonsense of the wrong width, is a stack trace here and
  not a corpus.
* **Nothing is skipped.** An unindexable document is embedded too (a few percent of the
  work): the bundle joins vectors to chunks one-to-one and refuses a chunk without one, and
  `indexable` already keeps the document out of search (`QUALITY.md` §6).

`body` is never touched. What the model saw is `embed_text`, a function of the chunk and the
profile, and the template is recorded beside the vectors (`EMBEDDING.md` §5).
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from collections import deque
from collections.abc import Callable, Sequence
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.parquet as pq

from chunk.derive import embed_text
from chunk.store import iter_chunk_range
from embed.progress import Progress, Tracker
from embed.reuse import MIN_COSINE, SAMPLE, ReuseError, VectorReuse, check_reproduced
from embed.spec import Embedder
from runtime.batching import batched, batched_by_tokens
from runtime.ledger import Ledger, Status
from runtime.shards import generation_of, newest_generation
from spec import Profile, Registry, default_registry
from spec.corpus import CorpusSpec, EmbedSpec

__all__ = [
    "EmbedReport",
    "Embedding",
    "check_vectors",
    "earlier_vectors",
    "locate_vectors",
    "template_hash_of",
    "window_key",
]

STAGE = "embed"


def window_key(
    *,
    shard: str,
    start: int,
    end: int,
    fingerprint: str,
    template: str,
    chunk_generation: str,
) -> str:
    """The content-addressed key for one window of vectors.

    Everything that changes a vector is in here. `chunk_generation` is too, for the reason
    `chunk.run.stage_key` carries `generation`: shard names repeat across generations, and
    a re-chunked corpus must not find its old vectors "already done".
    """
    material = json.dumps(
        {
            "shard": shard,
            "rows": [start, end],
            "embedder": fingerprint,
            "template": template,
            "chunks": chunk_generation,
        },
        sort_keys=True,
    )
    return hashlib.sha256(material.encode()).hexdigest()[:32]


def check_vectors(
    matrix: np.ndarray[Any, Any],
    *,
    dim: int,
    rows: int,
    normalized: bool,
    tolerance: float = 1e-2,
) -> None:
    """Refuse a window that cannot be right.

    ! Asserts the invariant rather than replaying the construction (`CLAUDE.md` §15): the
    shape the manifest promised, finite numbers, and unit norm if it said normalised. A
    pooling or padding bug returns a perfectly shaped, perfectly unit-norm matrix of
    garbage, which this cannot catch and the preflight round trip exists for; what this does
    catch is the loud half of the failures, before they are written.
    """
    if matrix.shape != (rows, dim):
        raise ValueError(f"expected {rows} vectors of {dim} dimensions, got {matrix.shape}")
    if not np.isfinite(matrix).all():
        bad = int((~np.isfinite(matrix).all(axis=1)).sum())
        raise ValueError(f"{bad} of {rows} vectors contain NaN or infinity")
    if normalized:
        norms = np.linalg.norm(matrix.astype(np.float32), axis=1)
        off = np.abs(norms - 1.0) > tolerance
        if off.any():
            raise ValueError(
                f"{int(off.sum())} of {rows} vectors are not unit length "
                f"(norm {float(norms[off][0]):.4f}), but the manifest says normalised"
            )


def routed_template_hash(registry: Registry) -> str:
    """The templates a routed corpus may show the model: every profile's in the registry,
    by ref. ! Any of them changing is a new generation, since any could have made a chunk."""
    templates = {
        p.ref: (d.model_dump(mode="json") if (d := p.spec.pipeline.derive.embed_text) else None)
        for p in registry
    }
    return hashlib.sha256(json.dumps(templates, sort_keys=True).encode()).hexdigest()[:16]


def profile_named(registry: Registry, ref: str | None) -> Profile | None:
    """A chunk's own profile. ! A chunk naming a profile this registry does not hold
    fails: shown bare it would be another text, embedded as if it were the same."""
    if not ref:
        return None
    return registry.get(ref)


def template_hash_of(profile: Profile | None) -> str:
    """Hash of the `embed_text` template alone (what `Embedding.template_hash` is)."""
    derived = profile.spec.pipeline.derive.embed_text if profile else None
    template = derived.model_dump(mode="json") if derived else None
    return hashlib.sha256(json.dumps(template, sort_keys=True).encode()).hexdigest()[:16]


def locate_vectors(
    corpus: CorpusSpec,
    *,
    workspace: Path | str,
    variant: str = "default",
    chunk_generation: str | None = None,
    registry: Registry | None = None,
    fingerprint: str | None = None,
) -> tuple[Path, Path]:
    """`(chunk directory, vector directory)` for a corpus, without loading a model.

    `fingerprint` is the embedder's when it is not the corpus's own (`--reuse` passes the
    running embedder's, so an earlier run is looked for in this run's space and no other).

    The bundle builder needs to find what `Embedding` wrote, and the directory name is a hash
    of the embedder, the template and the chunk generation; computing it here from the config
    keeps one definition of that name (`Embedding.vector_dir` is the other caller).
    """
    from embed.factory import spec_of

    if corpus.embed is None:
        raise ValueError(f"{corpus.id}: no `embed:` section")
    base = Path(workspace) / "chunks" / corpus.id / variant
    found = base / chunk_generation if chunk_generation else newest_generation(base)
    if found is None or not found.is_dir():
        raise FileNotFoundError(f"no chunks at {base} · run `ravel chunk` first")
    ref = corpus.extract.profile
    reg = registry or default_registry()
    try:
        profile = reg.get(ref) if ref else None
    except KeyError:
        profile = None
    generation = generation_of(
        found.name,
        fingerprint or spec_of(corpus.embed).fingerprint(),
        routed_template_hash(reg) if ref == "auto" else template_hash_of(profile),
    )
    return found, Path(workspace) / "vectors" / corpus.id / variant / generation


def earlier_vectors(
    corpus: CorpusSpec,
    *,
    workspace: Path | str,
    variant: str = "default",
    registry: Registry | None = None,
    fingerprint: str,
) -> tuple[Path, Path]:
    """`(chunk directory, vector directory)` of an earlier snapshot, for `--reuse`.

    The directory this profile would name, when it is there. Otherwise a finished run of
    the newest chunks in the same space, made with another template: the corpus has since
    moved to a newer profile version (`VectorReuse` rebuilds its texts with the old one).
    With neither, the named path, which `VectorReuse` refuses with the reason.
    """
    chunk_dir, named = locate_vectors(
        corpus,
        workspace=workspace,
        variant=variant,
        registry=registry,
        fingerprint=fingerprint,
    )
    if named.is_dir():
        return chunk_dir, named
    finished = []
    for meta_path in sorted(named.parent.glob("*/embed.json")):
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if (
            meta["embedder"]["fingerprint"] == fingerprint
            and meta.get("chunk_generation") == chunk_dir.name
        ):
            finished.append(meta_path.parent)
    if not finished:
        return chunk_dir, named
    return chunk_dir, max(finished, key=lambda d: (d / "embed.json").stat().st_mtime)


class Interrupted(Exception):  # noqa: N818 — a signal, not an error
    """`stop` said so inside a window: every batch that landed is in its `Checkpoint`."""


@dataclass
class EmbedReport:
    corpus: str
    variant: str
    windows: int = 0
    skipped_done: int = 0
    vectors: int = 0
    #: Of `vectors`, taken from an earlier snapshot (`embed.reuse`), not embedded.
    reused: int = 0
    #: The lowest cosine of the reproduction check on reused vectors (1.0 when none ran).
    reuse_cosine: float = 1.0
    shards: int = 0
    bytes_written: int = 0
    characters: int = 0
    seconds: float = 0.0
    longest: int = 0
    errors: list[str] = field(default_factory=list)
    #: Of `vectors`, taken from a window's checkpoint: embedded by a run that stopped.
    resumed: int = 0
    #: Stopped because `stop` said so: the run is not finished; the windows it sealed and
    #: the batches of the window it was in are kept (`runtime.embed_queue` side lane).
    stopped: bool = False

    @property
    def per_second(self) -> float:
        return self.vectors / self.seconds if self.seconds else 0.0


class Checkpoint:
    """The vectors of an unsealed window, kept on disk as they land.

    Append-only segments beside the shards, `.partial-<window key>-<n>.npz`, each the
    window positions it holds and their vectors, written to a temporary name and renamed,
    so a segment is whole or absent. Keyed by the window key, which hashes the embedder,
    template and chunk generation: a checkpoint from another space is never read. Removed
    when the window is sealed.
    """

    def __init__(self, directory: Path, key: str, *, dim: int) -> None:
        self.directory = directory
        self.key = key
        self.dim = dim
        self._written = len(self._segments())

    def _segments(self) -> list[Path]:
        return sorted(self.directory.glob(f".partial-{self.key}-*.npz"))

    def load(self, rows: int) -> tuple[list[int], np.ndarray[Any, Any]]:
        """Positions kept so far and their vectors; whatever cannot be right is skipped."""
        positions: list[int] = []
        parts: list[np.ndarray[Any, Any]] = []
        seen: set[int] = set()
        for path in self._segments():
            try:
                with np.load(path) as data:
                    idx, vec = data["positions"], data["vectors"]
            except OSError, ValueError, KeyError:
                continue
            if vec.ndim != 2 or vec.shape != (len(idx), self.dim) or not np.isfinite(vec).all():
                continue
            fresh = [k for k, i in enumerate(idx.tolist()) if 0 <= i < rows and i not in seen]
            seen.update(int(idx[k]) for k in fresh)
            positions.extend(int(idx[k]) for k in fresh)
            parts.append(vec[fresh].astype(np.float32))
        if not parts:
            return [], np.empty((0, self.dim), dtype=np.float32)
        return positions, np.concatenate(parts)

    def add(self, positions: list[int], vectors: np.ndarray[Any, Any]) -> None:
        """Keep one batch, the moment it lands: a stop loses only the batches in flight."""
        if not positions:
            return
        self.directory.mkdir(parents=True, exist_ok=True)
        path = self.directory / f".partial-{self.key}-{self._written:05d}.npz"
        tmp = path.with_name(path.name + ".tmp")
        with open(tmp, "wb") as fh:
            np.savez(
                fh,
                positions=np.asarray(positions, dtype=np.int32),
                vectors=np.asarray(vectors, dtype=np.float32),
            )
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
        self._written += 1

    def clear(self) -> None:
        for path in self._segments():
            path.unlink(missing_ok=True)


class Embedding:
    """Runs one corpus, one variant, through the embedding stage."""

    def __init__(
        self,
        corpus: CorpusSpec,
        *,
        workspace: Path | str,
        embedder: Embedder,
        config: EmbedSpec | None = None,
        variant: str = "default",
        chunk_generation: str | None = None,
        registry: Registry | None = None,
        worker: tuple[int, int] | None = None,
        reuse: Sequence[Path | str] = (),
    ) -> None:
        if worker is not None:
            index, of = worker
            if of < 1 or not 0 <= index < of:
                raise ValueError(f"worker {index}/{of}: need 0 <= index < count")
        self.worker = worker
        cfg = config or corpus.embed
        if cfg is None:
            raise ValueError(f"{corpus.id}: no `embed:` section, and none was passed")
        self.corpus = corpus
        self.config = cfg
        self.embedder = embedder
        self.workspace = Path(workspace)
        self.variant = variant
        self.registry = registry or default_registry()
        self.profile = self._pinned()
        #: A corpus that routes each document to its own profile (`extract.profile: auto`):
        #: each chunk is shown to the model with the template of the profile that made it.
        #: ! Pinned to none, every chunk was embedded as its bare body, ✗ as its profile says.
        self.routed = corpus.extract.profile == "auto"

        base = self.workspace / "chunks" / corpus.id / variant
        found = base / chunk_generation if chunk_generation else newest_generation(base)
        if found is None or not found.is_dir():
            raise FileNotFoundError(f"no chunks at {base} · run `ravel chunk` first")
        self.chunk_dir = found

        spec = embedder.spec
        if spec.dim != cfg.dim:
            raise ValueError(
                f"{spec.id}: the embedder declares {spec.dim} dimensions, the corpus "
                f"config {cfg.dim}"
            )
        self.reuse: VectorReuse | None = None
        if reuse:
            sources = [
                earlier_vectors(
                    corpus,
                    workspace=w,
                    variant=variant,
                    registry=self.registry,
                    fingerprint=spec.fingerprint(),
                )
                for w in reuse
            ]
            self.reuse = VectorReuse(
                sources,
                profile=self.profile,
                routed=self.routed,
                fingerprint=spec.fingerprint(),
                template_hash=self.template_hash,
                dim=spec.dim,
                registry=self.registry,
            )

    def _pinned(self) -> Profile | None:
        ref = self.corpus.extract.profile
        if not ref:
            return None
        try:
            return self.registry.get(ref)
        except KeyError:
            return None

    # -- identity -------------------------------------------------------------
    @property
    def template_hash(self) -> str:
        """What the model is shown, apart from the body: the profile's `embed_text` template.

        ! `search_normalize` and the rest of `derive` are not here: they feed the keyword
        index, and changing them must not re-embed anything.
        """
        if self.routed:
            return routed_template_hash(self.registry)
        return template_hash_of(self.profile)

    def profile_of(self, chunk: Any) -> Profile | None:
        """The profile whose `embed_text` template this chunk is shown with."""
        if not self.routed:
            return self.profile
        return profile_named(self.registry, chunk.profile)

    @property
    def output_generation(self) -> str:
        return generation_of(
            self.chunk_dir.name, self.embedder.spec.fingerprint(), self.template_hash
        )

    @property
    def vector_dir(self) -> Path:
        return (
            self.workspace / "vectors" / self.corpus.id / self.variant / self.output_generation
        )

    @property
    def worker_tag(self) -> str:
        """`-w2of5` for worker 2 of 5, empty for a single process."""
        return f"-w{self.worker[0]}of{self.worker[1]}" if self.worker else ""

    @property
    def ledger_path(self) -> Path:
        # ! One ledger per worker. Two processes writing one SQLite file over a synced object
        # store is how a ledger is corrupted; each worker's windows are disjoint, so each
        # needs only its own record (and reads the shared one, below, for earlier work).
        name = f"ledger-embed{self.worker_tag}.db" if self.worker else "ledger.db"
        return self.workspace / "state" / self.corpus.id / name

    def _stage(self) -> str:
        return f"{STAGE}:{self.variant}"

    # -- one window -------------------------------------------------------------
    @property
    def progress_path(self) -> Path:
        name = f"embed-progress-{self.variant}{self.worker_tag}.json"
        return self.workspace / "state" / self.corpus.id / name

    def owns(self, window_index: int) -> bool:
        """Whether this process embeds the window at this position in corpus order.

        Static round-robin, so workers need no coordination and cannot collide: window k is
        worker `k % count`'s. A window's file name is a function of (shard, start), so a
        window embedded twice (a changed worker count) overwrites itself with identical bytes.
        """
        return self.worker is None or window_index % self.worker[1] == self.worker[0]

    def count_rows(self) -> tuple[int, int]:
        """(chunks, windows) this process will cover, from the parquet footers alone."""
        import pyarrow.parquet as pq

        rows = self.config.shard_rows
        total = windows = index = 0
        for shard in sorted(self.chunk_dir.glob("part-*.parquet")):
            n = int(pq.ParquetFile(str(shard)).metadata.num_rows)
            for begin in range(0, n, rows):
                if self.owns(index):
                    total += min(rows, n - begin)
                    windows += 1
                index += 1
        return total, windows

    def embed_texts(
        self,
        texts: list[str],
        on_batch: Callable[[int, int, float], None] | None = None,
        on_vectors: Callable[[list[int], np.ndarray[Any, Any]], None] | None = None,
        stop: Callable[[], bool] | None = None,
    ) -> np.ndarray[Any, Any]:
        """Embed in batches bounded by payload size, longest first, in the input order.

        `stop`, asked after each batch lands: when it says so, the requests in flight land
        too and `Interrupted` is raised, so a stop loses no batch that was sent.

        Longest first so an out-of-memory fails in the first minute and not the fourth hour;
        results go back to their own positions, so the order the chunks were read in is the
        order the vectors come out in. `on_batch(items, characters)` is called after each
        batch, which is what makes progress visible between sealed windows.
        """
        lengths_of = getattr(self.embedder, "token_lengths", None)
        tokens = self.config.batch_tokens
        if tokens > 0 and lengths_of is not None:
            # True token lengths, longest first, filled to a padded-token budget: the padding
            # in a batch is the gap between neighbours. By bytes, a third of the GPU's work
            # was padding on this corpus (`ravel embed` benchmark, 2026-11-08).
            lengths = lengths_of(texts)
            order = sorted(range(len(texts)), key=lambda i: lengths[i], reverse=True)
            batches = batched_by_tokens(
                order, lengths, budget=tokens, max_items=self.config.batch_items
            )
        else:
            order = sorted(range(len(texts)), key=lambda i: len(texts[i]), reverse=True)
            batches = None
        out = np.empty((len(texts), self.embedder.spec.dim), dtype=np.float32)

        def run_batch(batch: list[int]) -> tuple[np.ndarray[Any, Any], float]:
            began = time.perf_counter()
            vectors = np.asarray(
                self.embedder.embed_documents([texts[i] for i in batch]), dtype=np.float32
            )
            took = time.perf_counter() - began
            if vectors.shape[0] != len(batch):
                raise ValueError(
                    f"sent {len(batch)} texts, received {vectors.shape[0]} vectors"
                )
            return vectors, took

        def land(batch: list[int], vectors: np.ndarray[Any, Any], took: float) -> None:
            out[batch] = vectors
            if on_vectors is not None:
                on_vectors(batch, vectors)
            if on_batch is not None:
                on_batch(len(batch), sum(len(texts[i]) for i in batch), took)

        if batches is None:
            batches = batched(
                order,
                text_of=lambda i: texts[i],
                max_bytes=self.config.batch_bytes,
                max_items=self.config.batch_items,
                max_square=self.config.batch_square,
            )
        width = self.config.concurrency if getattr(self.embedder, "thread_safe", False) else 1
        if width <= 1:
            for batch in batches:
                land(batch, *run_batch(batch))
                if stop is not None and stop():
                    raise Interrupted
            return out

        # ! Several requests in flight, landed in submission order. A serving engine batches
        # across requests; one at a time leaves it idle between round trips. At most
        # `width` are outstanding, so a slow server is a slow run, not a pile of memory, and
        # an exception surfaces at the batch that raised it instead of at the end.
        with ThreadPoolExecutor(max_workers=width) as pool:
            pending: deque[tuple[list[int], Future[tuple[np.ndarray[Any, Any], float]]]] = (
                deque()
            )
            stopped = False
            for batch in batches:
                pending.append((batch, pool.submit(run_batch, batch)))
                if len(pending) >= width:
                    done_batch, future = pending.popleft()
                    land(done_batch, *future.result())
                    if stop is not None and stop():
                        stopped = True
                        break
            while pending:
                done_batch, future = pending.popleft()
                land(done_batch, *future.result())
        if stopped:
            raise Interrupted
        return out

    # -- the run ------------------------------------------------------------------
    def run(
        self,
        *,
        limit: int = 0,
        force: bool = False,
        on_progress: Callable[[EmbedReport], None] | None = None,
        on_status: Callable[[Progress], None] | None = None,
        status_every: float = 5.0,
        stop: Callable[[], bool] | None = None,
    ) -> EmbedReport:
        report = EmbedReport(corpus=self.corpus.id, variant=self.variant)
        started = time.time()
        self.vector_dir.mkdir(parents=True, exist_ok=True)

        total, windows_total = self.count_rows()
        tracker = Tracker(
            corpus=self.corpus.id,
            variant=self.variant,
            total=total,
            windows_total=windows_total,
            path=self.progress_path,
            every=status_every,
            device=getattr(self.embedder, "device_status", None),
            on_update=on_status,
        )
        tracker.emit(force=True)
        try:
            return self._run(
                report,
                started,
                tracker,
                limit=limit,
                force=force,
                on_progress=on_progress,
                stop=stop,
            )
        except BaseException as exc:
            tracker.finish("failed", f"{type(exc).__name__}: {exc}"[:300])
            raise

    def _run(
        self,
        report: EmbedReport,
        started: float,
        tracker: Tracker,
        *,
        limit: int,
        force: bool,
        on_progress: Callable[[EmbedReport], None] | None,
        stop: Callable[[], bool] | None = None,
    ) -> EmbedReport:
        spec = self.embedder.spec
        rows = self.config.shard_rows
        window_index = [0]

        if force and self.worker:
            raise ValueError(
                "--force with --worker would delete the shards other workers wrote; "
                "force from a single process"
            )
        with Ledger(self.ledger_path) as ledger:
            if force:
                ledger.forget(self._stage())
                for stale in [
                    *self.vector_dir.glob("part-*.parquet"),
                    *self.vector_dir.glob(".partial-*.npz"),
                ]:
                    stale.unlink()
            done = ledger.done_keys(self._stage())
            shared = self.workspace / "state" / self.corpus.id / "ledger.db"
            if self.worker and shared.exists():  # windows an earlier single process sealed
                with Ledger(shared) as earlier:
                    done |= earlier.done_keys(self._stage())

            def embed_window(shard: Path, begin: int, end: int, key: str) -> bool:
                """Embed one window. False once `limit` has been reached."""
                with tracker.phase("read"):
                    chunks = list(iter_chunk_range(str(shard), begin, end))
                with tracker.phase("prepare"):
                    texts = [embed_text(c, self.profile_of(c)) for c in chunks]
                matrix = self._kept_vectors(texts, key, tracker, report, stop)
                with tracker.phase("write"):
                    check_vectors(
                        matrix, dim=spec.dim, rows=len(chunks), normalized=spec.normalize
                    )
                    # ! Imported here: `bundle` imports `embed.spec`, and this module is
                    # loaded by `embed/__init__`, so a top-level import is a cycle.
                    from bundle.writer import write_vectors

                    path = self.vector_dir / f"{shard.stem}-{begin:08d}.parquet"
                    write_vectors(
                        path,
                        [c.id for c in chunks],
                        matrix,
                        dim=spec.dim,
                        dtype=self.config.vector_dtype,
                    )
                    # ! After the shard is durable, never before.
                    ledger.record_many([(key, self._stage(), Status.DONE, None, str(path))])
                    Checkpoint(self.vector_dir, key, dim=spec.dim).clear()
                tracker.seal(len(chunks))
                report.vectors += len(chunks)
                report.shards += 1
                report.bytes_written += path.stat().st_size
                report.characters += sum(len(t) for t in texts)
                report.longest = max(report.longest, max(len(t) for t in texts))
                if on_progress:
                    on_progress(report)
                return not (limit and report.vectors >= limit)

            for shard in sorted(self.chunk_dir.glob("part-*.parquet")):
                total = int(pq.ParquetFile(str(shard)).metadata.num_rows)
                for begin in range(0, total, rows):
                    end = min(begin + rows, total)
                    index = window_index[0]
                    window_index[0] += 1
                    if not self.owns(index):
                        continue
                    key = window_key(
                        shard=shard.name,
                        start=begin,
                        end=end,
                        fingerprint=spec.fingerprint(),
                        template=self.template_hash,
                        chunk_generation=self.chunk_dir.name,
                    )
                    report.windows += 1
                    # ! A sealed window is skipped without reading its rows. A resume used to
                    # rebuild every earlier chunk object just to throw it away, and that cost
                    # grows with progress: the later a box is reclaimed, the longer its
                    # replacement idles before the first new vector.
                    if key in done:
                        report.skipped_done += 1
                        tracker.skip(end - begin)
                        continue
                    # Asked before a window starts, and after each batch inside one.
                    if stop is not None and stop():
                        report.stopped = True
                        report.seconds = time.time() - started
                        tracker.finish("stopped", "yielded before a window")
                        return report
                    try:
                        more = embed_window(shard, begin, end, key)
                    except Interrupted:
                        # ! Inside the window too, ✗ only at its end: a side-lane window of
                        # long court decisions took ~40 minutes, and the corpus that queued
                        # meanwhile waited for it with the GPU busy on the side lane
                        # (2026-12-08). Every landed batch is in the checkpoint.
                        report.stopped = True
                        report.seconds = time.time() - started
                        tracker.finish("stopped", "yielded inside a window, its batches kept")
                        return report
                    if not more:
                        report.seconds = time.time() - started
                        tracker.finish("done", f"stopped at --limit {limit:,}")
                        return report

        self._write_manifest(report)
        report.seconds = time.time() - started
        tracker.finish("done")
        return report

    def _vectors(
        self,
        texts: list[str],
        tracker: Tracker,
        report: EmbedReport,
        on_vectors: Callable[[list[int], np.ndarray[Any, Any]], None] | None = None,
        stop: Callable[[], bool] | None = None,
    ) -> np.ndarray[Any, Any]:
        """The window's vectors: reused where an earlier run embedded the same text, the
        rest embedded now."""
        if self.reuse is None:
            return self.embed_texts(
                texts, on_batch=tracker.advance, on_vectors=on_vectors, stop=stop
            )
        with tracker.phase("reuse"):
            positions, stored = self.reuse.find(texts)
        if positions and not self.reuse.verified:
            # ! Before the first reused vector is written: the embedder must reproduce them.
            sample = positions[:SAMPLE]
            fresh = self.embed_texts([texts[i] for i in sample])
            cosine = check_reproduced(stored[: len(sample)], fresh)
            report.reuse_cosine = cosine
            if cosine < MIN_COSINE:
                raise ReuseError(
                    f"this embedder reproduces the earlier vectors at cosine {cosine:.5f}, "
                    f"below {MIN_COSINE} · they are not this run's vectors"
                )
            self.reuse.verified = True
        out = np.empty((len(texts), self.embedder.spec.dim), dtype=np.float32)
        if positions:
            out[positions] = stored
            tracker.advance(len(positions))  # done, but not timed: no model ran
            report.reused += len(positions)
        taken = set(positions)
        missing = [i for i in range(len(texts)) if i not in taken]
        if missing:

            def landed(batch: list[int], vectors: np.ndarray[Any, Any]) -> None:
                if on_vectors is not None:
                    on_vectors([missing[i] for i in batch], vectors)

            out[missing] = self.embed_texts(
                [texts[i] for i in missing],
                on_batch=tracker.advance,
                on_vectors=landed,
                stop=stop,
            )
        return out

    def _kept_vectors(
        self,
        texts: list[str],
        key: str,
        tracker: Tracker,
        report: EmbedReport,
        stop: Callable[[], bool] | None = None,
    ) -> np.ndarray[Any, Any]:
        """The window's vectors, keeping every one on disk as it lands (`Checkpoint`).

        ! A window is sealed whole, so a run stopped inside one used to lose all of it:
        fr_juri lost 7,776 vectors, ~35 minutes of GPU, stopped at the end of a day inside
        its first window of ~8,500 (2026-12-06). Now every batch is kept the moment it
        lands, and a resumed window embeds only what is missing.
        """
        dim = self.embedder.spec.dim
        keep = Checkpoint(self.vector_dir, key, dim=dim)
        positions, stored = keep.load(len(texts))
        out = np.empty((len(texts), dim), dtype=np.float32)
        if positions:
            out[positions] = stored
            tracker.resume(len(positions))
            report.resumed += len(positions)
        taken = set(positions)
        todo = [i for i in range(len(texts)) if i not in taken]
        if todo:

            def landed(batch: list[int], vectors: np.ndarray[Any, Any]) -> None:
                keep.add([todo[i] for i in batch], vectors)

            out[todo] = self._vectors(
                [texts[i] for i in todo], tracker, report, on_vectors=landed, stop=stop
            )
        return out

    def _write_manifest(self, report: EmbedReport) -> None:
        """What these vectors are, next to the vectors (`BUNDLE.md` §3 reads it back)."""
        (self.vector_dir / "embed.json").write_text(
            json.dumps(
                {
                    "embedder": self.embedder.spec.manifest(),
                    "template_hash": self.template_hash,
                    # The profile that made the texts: a later version can rebuild them.
                    "profile": self.profile.ref if self.profile else None,
                    "chunk_generation": self.chunk_dir.name,
                    "vector_dtype": self.config.vector_dtype,
                    "shard_rows": self.config.shard_rows,
                },
                indent=2,
                default=str,
            ),
            encoding="utf-8",
        )
