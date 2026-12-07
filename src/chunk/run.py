"""Phase B, first stage driven: canonical shards into chunk shards.

    read canon shards -> route profile -> chunk -> shard -> ledger

The same execution model as Phase A, for the same reason: interruption is the normal
path (`EXECUTION.md` §1). The difference is what a rerun costs. Re-extracting 931
documents takes eighteen minutes of PDF parsing; re-chunking them takes seconds,
because the expensive half already happened and is cached behind the artifact
boundary. That asymmetry is the entire point of the Phase A/B split, and it is what
makes a chunking experiment cheap enough to actually run (`VARIANTS.md`).
"""

from __future__ import annotations

import hashlib
import json
import time
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field, replace
from pathlib import Path

import pyarrow.parquet as pq

from canon import CanonicalDoc, iter_shard
from chunk.base import Builder, ChunkConfig, get
from chunk.expect import Violation, check
from chunk.models import Chunk
from chunk.store import write_chunks
from chunk.tokens import counter_for, tokenizer_ref
from runtime.ledger import Ledger, Status
from runtime.parallel import ordered, workers_for
from runtime.shards import (
    SealedShard,
    ShardWriter,
    clear_shards,
    generation_of,
    newest_generation,
)
from spec import Profile, Registry, default_registry
from spec.corpus import CorpusSpec
from spec.standard import StandardError

STAGE = "chunk"


def stage_key(
    doc_id: str,
    *,
    chunker: str,
    version: str,
    config_hash: str,
    profile: Profile | None,
    generation: str | None = None,
) -> str:
    """The content-addressed key for one document's chunking.

    Every input that changes the chunks is in here — the document itself, which
    chunker, its version, its full configuration, and the profile whose patterns the
    chunker reads. A variant that changed `max_tokens` and reused another variant's
    rows would be `LOOPHOLES.md` §1 at corpus scale.

    ! `generation` is in here because `doc_id` is not enough. A doc_id is the sha256 of
    the *source bytes*, so it is identical across two extractions of the same file —
    and a fixed extractor bug produces a completely different canonical document under
    the same doc_id. Without the generation, re-chunking a corrected extraction found
    every key already done and wrote nothing at all, leaving the old chunks in place
    and reporting success.
    """
    material = json.dumps(
        {
            "doc": doc_id,
            "generation": generation,
            "chunker": f"{chunker}@{version}",
            "config": config_hash,
            "profile": profile.ref if profile else None,
            "profile_hash": profile.config_hash if profile else None,
        },
        sort_keys=True,
    )
    return hashlib.sha256(material.encode()).hexdigest()[:32]


@dataclass
class RunReport:
    corpus: str
    variant: str = "default"
    documents: int = 0
    skipped_done: int = 0
    duplicates: int = 0
    chunked: int = 0
    chunks: int = 0
    empty: int = 0
    failed: int = 0
    shards: int = 0
    bytes_written: int = 0
    seconds: float = 0.0
    tokens: list[int] = field(default_factory=list)
    with_identifier: int = 0
    with_section: int = 0
    errors: list[tuple[str, str]] = field(default_factory=list)
    present: Counter[str] = field(default_factory=Counter)
    """How many chunks carried each field the profile has a coverage floor for."""
    longest: int = 0
    oversize: int = 0
    """Chunks above the profile's `max_row_tokens`."""
    violations: list[Violation] = field(default_factory=list)
    """Floors the build fell below (`PIPELINE.md` §6). Empty when it met its profile."""

    def add(self, part: RunReport) -> None:
        """Fold in one shard's report from a worker (`Chunking.chunk_shard`)."""
        for name in ("chunked", "chunks", "empty", "failed", "shards", "bytes_written"):
            setattr(self, name, getattr(self, name) + getattr(part, name))
        self.with_identifier += part.with_identifier
        self.with_section += part.with_section
        self.oversize += part.oversize
        self.longest = max(self.longest, part.longest)
        self.tokens.extend(part.tokens)
        self.errors.extend(part.errors)
        self.present.update(part.present)

    @property
    def chunks_per_doc(self) -> float:
        return self.chunks / self.chunked if self.chunked else 0.0

    @property
    def median_tokens(self) -> int:
        if not self.tokens:
            return 0
        ordered = sorted(self.tokens)
        return ordered[len(ordered) // 2]

    @property
    def identifier_rate(self) -> float:
        """! Reported, never assumed.

        `identifier` is what Vera's exact-match bypass keys on. A corpus where it is
        mostly null looks healthy by every other measure and silently loses every
        query that names a document by number.
        """
        return self.with_identifier / self.chunks if self.chunks else 0.0

    @property
    def section_rate(self) -> float:
        return self.with_section / self.chunks if self.chunks else 0.0


class Chunking:
    """Runs one corpus, one variant, through the chunking stage."""

    def __init__(
        self,
        corpus: CorpusSpec,
        *,
        workspace: Path,
        config: ChunkConfig | None = None,
        chunker: str | None = None,
        variant: str = "default",
        generation: str | None = None,
        registry: Registry | None = None,
    ) -> None:
        self.corpus = corpus
        self.workspace = Path(workspace)
        self.variant = variant
        self.registry = registry or default_registry()
        # ! The profile the corpus pins, if it pins one. The chunker and its settings come
        # from it unless the corpus or the caller states otherwise; a corpus that routes
        # among several profiles has no single answer and keeps the corpus defaults.
        self.pinned = self._pinned()
        self.entry = get(chunker or corpus.chunk.resolved_chunker(self.pinned))
        self._fixed = config
        # ! Counted in the embedder's own tokens (`STANDARD.md` §2), whoever built the config.
        self.tokenizer = tokenizer_ref(corpus.embed)
        self.config = replace(
            config or corpus.chunk.to_config(self.pinned), tokenizer=self.tokenizer
        )
        self._configs: dict[str, ChunkConfig] = {}

        # ! Resolved once, here, to a concrete generation name — never left as a
        # placeholder meaning "whatever is newest". `output_generation` hashes this
        # value, and hashing the word "latest" makes every canonical generation map to
        # the same chunk directory: re-extracting and re-chunking then appended the new
        # rows beside the old ones, which is precisely the defect generations exist to
        # prevent. A fix that names a moving target has not fixed anything.
        self.generation = generation or self._newest_canon()

    def _pinned(self) -> Profile | None:
        ref = self.corpus.extract.profile
        if not ref:
            return None
        try:
            return self.registry.get(ref)
        except KeyError:
            # ! ✗ None: a profile not written yet chunked to the engine's own defaults
            # (512 / 16) without a word (four drafts, 2026-12-06). `auto` names none.
            if ref == "auto":
                return None
            raise StandardError(
                f"{self.corpus.id}: profile {ref} is not in the registry, so its chunk "
                "settings are unknown"
            ) from None

    # -- paths --------------------------------------------------------------
    @property
    def output_generation(self) -> str:
        """Identifies this chunking configuration over this canonical generation.

        ! A variant name is not enough. Re-running one variant after changing the
        chunker or its config appends new shards beside the old ones — a forced
        re-chunk left two generations of rows in one directory, and the stage that
        reads them would have seen every chunk twice (`runtime.shards.generation_of`).
        """
        return generation_of(
            self.generation or "none",
            self.entry.ref,
            self.config.config_hash,
            self._profiles_hash(),
            *(["per-profile"] if self._routed else []),
        )

    @property
    def _routed(self) -> bool:
        """A corpus that routes among profiles, with no config the caller fixed."""
        return self._fixed is None and self.pinned is None

    def config_for(self, doc: CanonicalDoc) -> ChunkConfig:
        """The settings one document is chunked with: its own profile's, under the corpus's.

        ! A corpus that routes (`profile: auto`) used to keep the engine defaults for every
        document. `us_federal` reads the CFR and the Federal Register, whose profiles both
        say 1,024 tokens, and was chunked at 512: 3,422,154 chunks where the two corpora
        built alone make about half, every one of them cut in two (median 438 tokens
        against 919). Each document says which profile read it; that profile decides.
        """
        if not self._routed:
            return self.config
        profile = self.profile_for(doc)
        if profile is None:
            return self.config
        if profile.ref not in self._configs:
            self._configs[profile.ref] = replace(
                self.corpus.chunk.to_config(profile), tokenizer=self.tokenizer
            )
        return self._configs[profile.ref]

    def _profiles_hash(self) -> str:
        """The profiles the chunks are read by, as `stage_key` folds them in per document.

        ! Without it a corrected citation template (fr_legi, 2026-11-22) found no key
        done, chunked every document again, and appended 841,034 rows beside the old
        841,034 in the same directory: the per-document key moved, the directory did not.
        A corpus that routes (`auto`) can be read by any profile, so all of them count.
        """
        if self.pinned is not None:
            return self.pinned.config_hash
        if self.corpus.extract.profile == "auto":
            return generation_of(*sorted(f"{p.ref}={p.config_hash}" for p in self.registry))
        return "none"

    def _newest_canon(self) -> str | None:
        found = newest_generation(self.workspace / "canon" / self.corpus.id)
        return found.name if found else None

    @property
    def chunk_dir(self) -> Path:
        # Variants live side by side, and each variant's generations do too. Two
        # chunkings of one corpus are not interchangeable: a bundle built from a mix
        # of them is unverifiable.
        return (
            self.workspace / "chunks" / self.corpus.id / self.variant / self.output_generation
        )

    @property
    def ledger_path(self) -> Path:
        return self.workspace / "state" / self.corpus.id / "ledger.db"

    def profile_for(self, doc: CanonicalDoc) -> Profile | None:
        """The profile the document was extracted with, not one chosen afresh.

        ! Recorded at extraction, read back here. Re-routing at chunk time would let a
        document be structured by one profile and chunked by another — the headings
        would say pasal and the chunker would be looking for clauses.
        """
        ref = doc.extraction.params.get("profile")
        if not ref:
            return None
        return self.registry.get(str(ref))

    def chunks_for(self, doc: CanonicalDoc) -> list[Chunk]:
        profile = self.profile_for(doc)
        config = self.config_for(doc)
        builder = Builder(
            doc=doc,
            chunker=self.entry.id,
            version=self.entry.version,
            config=config,
            profile=profile,
            count_tokens=counter_for(config.tokenizer),
        )
        return list(self.entry.fn(doc, builder))

    # -- the run ------------------------------------------------------------
    def run(
        self,
        *,
        limit: int = 0,
        force: bool = False,
        on_progress: Callable[[RunReport], None] | None = None,
    ) -> RunReport:
        """Chunk every canonical document not yet done, one canonical shard per task.

        ! The reading and the writing are the workers', ✗ this process's (`CLAUDE.md`
        §5.21): a worker reads its canonical shard, chunks it, seals its own chunk shards,
        named after the shard it read (`part-00012` -> `part-00012-00000`), and records
        them in the ledger once sealed. The names follow the input, so one worker and
        twenty write the same files, and readers meet the documents in canonical order.
        What is skipped as done or as a duplicate is decided here, before any task, from
        the two columns that decide it: a document is chunked once, in one shard.
        """
        report = RunReport(corpus=self.corpus.id, variant=self.variant)
        started = time.time()
        expected = self.pinned.spec.pipeline.expected if self.pinned else None

        with Ledger(self.ledger_path) as ledger:
            if force:
                # ! Forcing recomputes this generation, so its existing shards are
                # superseded. Left in place they would be read alongside the new ones.
                clear_shards(self.chunk_dir)
            done = set() if force else ledger.done_keys(self._stage())

        tasks = self._plan(done, limit, report)
        state = (
            self.corpus,
            self.workspace,
            self._fixed,
            self.entry.id,
            self.variant,
            self.generation,
            self.registry,
        )
        workers = workers_for(self.corpus.chunk.workers)
        # ! One worker is this process and this `Chunking`, ✗ a copy of it.
        parts = (
            (self.chunk_shard(task) for task in tasks)
            if workers <= 1
            else ordered(
                _chunk_shard_in_worker,
                tasks,
                workers=workers,
                initializer=_start_chunk_worker,
                initargs=state,
            )
        )
        for part in parts:
            report.add(part)
            if on_progress:
                on_progress(report)

        if expected and report.chunks:
            report.violations = check(
                expected, present=report.present, chunks=report.chunks, oversize=report.oversize
            )
        report.seconds = time.time() - started
        return report

    def _plan(self, done: set[str], limit: int, report: RunReport) -> list[ShardTask]:
        """Each canonical shard with its rows still to chunk, read from two columns."""
        if self.generation is None:
            return []
        directory = self.workspace / "canon" / self.corpus.id / self.generation
        seen: set[str] = set()
        tasks: list[ShardTask] = []
        for shard in sorted(directory.glob("part-*.parquet")):
            table = pq.read_table(shard, columns=["doc_id", "params"]).to_pydict()
            rows: list[tuple[int, str]] = []
            for row, (doc_id, params) in enumerate(
                zip(table["doc_id"], table["params"], strict=True)
            ):
                if limit and report.documents >= limit:
                    break
                report.documents += 1
                profile = json.loads(params or "{}").get("profile")
                key = self._key_of(doc_id, str(profile) if profile else None)
                if key in done:
                    report.skipped_done += 1
                    continue
                # ! One document chunked twice is one document in the corpus twice.
                # `done` is read once at the start, so it cannot see this run's own
                # work — 931 documents became 1,862 the first time this was missing.
                if key in seen:
                    report.duplicates += 1
                    continue
                seen.add(key)
                rows.append((row, key))
            if rows:
                tasks.append(ShardTask(str(shard), shard.stem, tuple(rows)))
            if limit and report.documents >= limit:
                break
        return tasks

    def chunk_shard(self, task: ShardTask) -> RunReport:
        """One canonical shard's rows, chunked into chunk shards named after it."""
        part = RunReport(corpus=self.corpus.id, variant=self.variant)
        expected = self.pinned.spec.pipeline.expected if self.pinned else None
        covered = tuple(expected.coverage) if expected else ()
        cap = expected.max_row_tokens if expected else None
        wanted = dict(task.rows)
        with Ledger(self.ledger_path) as ledger:

            def commit(shard: SealedShard) -> None:
                ledger.record_many(
                    (key, self._stage(), Status.DONE, None, str(shard.path))
                    for key in shard.keys
                )
                part.shards += 1
                part.bytes_written += shard.bytes

            with ShardWriter(
                self.chunk_dir,
                target_bytes=self.corpus.chunk.shard_target_mb * 1024 * 1024,
                max_blocks=self.corpus.chunk.shard_max_chunks,
                max_docs=0,
                on_seal=commit,
                write=write_chunks,
                weigh=lambda c: (len(c.body) + 512, 1),
                prefix=task.prefix,
                max_seconds=self.corpus.chunk.seal_seconds,
            ) as writer:
                for row, doc in enumerate(iter_shard(task.path)):
                    key = wanted.get(row)
                    if key is None:
                        continue
                    writer.seal_if_due()  # between documents: a key is never half-written
                    try:
                        chunks = self.chunks_for(doc)
                    except Exception as exc:  # noqa: BLE001 — one document must not kill a run
                        part.failed += 1
                        part.errors.append((doc.source.path, f"{type(exc).__name__}: {exc}"))
                        ledger.record(key, self._stage(), Status.FAILED, detail=str(exc)[:500])
                        continue

                    if not chunks:
                        # ! Recorded, not ignored. A document that produced nothing is
                        # missing from the corpus, and silent incompleteness is the
                        # failure `LOOPHOLES.md` §3 exists to prevent.
                        part.empty += 1
                        ledger.record(
                            key,
                            self._stage(),
                            Status.QUARANTINED,
                            detail="chunker produced no chunks",
                        )
                        continue

                    writer.make_room(chunks)
                    for chunk in chunks:
                        writer.add(chunk, key)
                        part.longest = max(part.longest, chunk.token_count)
                        part.oversize += bool(cap and chunk.token_count > cap)
                        for name in covered:
                            part.present[name] += getattr(chunk, name, None) not in (None, "")
                        part.tokens.append(chunk.token_count)
                        part.with_identifier += chunk.identifier is not None
                        part.with_section += chunk.locator_section is not None
                    part.chunked += 1
                    part.chunks += len(chunks)
        return part

    def _stage(self) -> str:
        # Variants share a ledger file but never a stage namespace, so one variant's
        # completed work can never satisfy another's resume.
        return f"{STAGE}:{self.variant}"

    def _key(self, doc: CanonicalDoc) -> str:
        profile = doc.extraction.params.get("profile")
        return self._key_of(doc.doc_id, str(profile) if profile else None)

    def _key_of(self, doc_id: str, profile_ref: str | None) -> str:
        """A document's key from its id and the profile it was extracted with: the two
        columns `_plan` reads, so it is the key `_key` gives the whole document."""
        profile = self.registry.get(profile_ref) if profile_ref else None
        if not self._routed or profile is None:
            config = self.config
        else:
            if profile.ref not in self._configs:
                self._configs[profile.ref] = replace(
                    self.corpus.chunk.to_config(profile), tokenizer=self.tokenizer
                )
            config = self._configs[profile.ref]
        return stage_key(
            doc_id,
            chunker=self.entry.id,
            version=self.entry.version,
            config_hash=config.config_hash,
            profile=profile,
            generation=self.generation,
        )


def iter_chunk_shards(
    workspace: Path | str,
    corpus_id: str,
    variant: str = "default",
    generation: str | None = None,
) -> Iterator[Chunk]:
    """Every chunk of one variant generation, streamed shard by shard."""
    from chunk.store import iter_chunks

    base = Path(workspace) / "chunks" / corpus_id / variant
    directory = base / generation if generation else newest_generation(base)
    if directory is None:
        return
    for shard in sorted(directory.glob("part-*.parquet")):
        yield from iter_chunks(str(shard))


# -- worker processes ---------------------------------------------------------
# ! Module-level: a spawned worker imports these. Each builds its own `Chunking` once, ✗ per
# shard; a task names a canonical shard and its rows, and a report of counts comes back.
_WORKER: Chunking | None = None


@dataclass(frozen=True)
class ShardTask:
    """One canonical shard to chunk: its path, the name its chunk shards take, and its rows
    still to chunk, each with its key."""

    path: str
    prefix: str
    rows: tuple[tuple[int, str], ...]


def _start_chunk_worker(
    corpus: CorpusSpec,
    workspace: Path,
    config: ChunkConfig | None,
    chunker: str,
    variant: str,
    generation: str | None,
    registry: Registry,
) -> None:
    global _WORKER
    _WORKER = Chunking(
        corpus,
        workspace=workspace,
        config=config,
        chunker=chunker,
        variant=variant,
        generation=generation,
        registry=registry,
    )


def _chunk_shard_in_worker(task: ShardTask) -> RunReport:
    assert _WORKER is not None, "a worker chunks only after its initializer ran"
    return _WORKER.chunk_shard(task)


def _chunk_one(run: Chunking, doc: CanonicalDoc) -> tuple[str, list[Chunk], str | None]:
    """One document's chunks, or the error it raised (`runtime.bench`)."""
    try:
        return doc.source.path, run.chunks_for(doc), None
    except Exception as exc:  # noqa: BLE001 — one document must not kill a run
        return doc.source.path, [], f"{type(exc).__name__}: {exc}"


def _chunk_in_worker(
    item: tuple[str, CanonicalDoc],
) -> tuple[str, str, list[Chunk], str | None]:
    """One document chunked in a worker (`runtime.bench`)."""
    assert _WORKER is not None, "a worker chunks only after its initializer ran"
    key, doc = item
    return (key, *_chunk_one(_WORKER, doc))


def check_standard(run: Chunking) -> None:
    """Refuse a corpus whose chunk settings are not the standard (`registry/standard.yaml`).

    ! Called by every command that chunks a corpus file (`build`, `chunk`, `trial`), ✗ by
    `Chunking` itself: a test chunks a fixture at 256 tokens on purpose. Until 2026-12-06
    the standard was held by `tests/test_standard.py` alone, over committed corpus files.
    """
    from spec.standard import standard

    rule = standard()
    rule.check_chunk(run.config, where=run.corpus.id)
    if run._routed:
        for profile in run.registry:
            rule.check_chunk(
                run.corpus.chunk.to_config(profile), where=f"{run.corpus.id} via {profile.ref}"
            )
    embed = run.corpus.embed
    if embed is not None and embed.max_length != rule.embed_max_length:
        raise StandardError(
            f"{run.corpus.id}: embeds at max_length {embed.max_length}, the standard is "
            f"{rule.embed_max_length} (registry/standard.yaml)"
        )
