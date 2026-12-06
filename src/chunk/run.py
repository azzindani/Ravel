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

from canon import CanonicalDoc
from chunk.base import Builder, ChunkConfig, get
from chunk.expect import Violation, check
from chunk.models import Chunk
from chunk.store import write_chunks
from chunk.tokens import counter_for, tokenizer_ref
from extract.run import iter_canon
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
            return None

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
        report = RunReport(corpus=self.corpus.id, variant=self.variant)
        started = time.time()
        expected = self.pinned.spec.pipeline.expected if self.pinned else None

        with Ledger(self.ledger_path) as ledger:
            if force:
                # ! Forcing recomputes this generation, so its existing shards are
                # superseded. Left in place they would be read alongside the new ones.
                clear_shards(self.chunk_dir)
            done = set() if force else ledger.done_keys(self._stage())

            def commit(shard: SealedShard) -> None:
                ledger.record_many(
                    (key, self._stage(), Status.DONE, None, str(shard.path))
                    for key in shard.keys
                )
                report.shards += 1
                report.bytes_written += shard.bytes

            with ShardWriter(
                self.chunk_dir,
                target_bytes=self.corpus.chunk.shard_target_mb * 1024 * 1024,
                max_blocks=self.corpus.chunk.shard_max_chunks,
                max_docs=0,
                on_seal=commit,
                write=write_chunks,
                weigh=lambda c: (len(c.body) + 512, 1),
            ) as writer:
                seen: set[str] = set()
                covered = tuple(expected.coverage) if expected else ()
                cap = expected.max_row_tokens if expected else None

                def todo() -> Iterator[tuple[str, CanonicalDoc]]:
                    for doc in iter_canon(self.workspace, self.corpus.id, self.generation):
                        if limit and report.documents >= limit:
                            return
                        report.documents += 1
                        key = self._key(doc)

                        if key in done:
                            report.skipped_done += 1
                            continue
                        # ! One document chunked twice is one document in the corpus
                        # twice. `done` is read once at the start, so it cannot see this
                        # run's own work — 931 documents became 1,862 the first time this
                        # was missing.
                        if key in seen:
                            report.duplicates += 1
                            continue
                        seen.add(key)
                        yield key, doc

                for key, path, chunks, error in self._chunked(todo()):
                    if error is not None:
                        report.failed += 1
                        report.errors.append((path, error))
                        ledger.record(key, self._stage(), Status.FAILED, detail=error[:500])
                        continue

                    if not chunks:
                        # ! Recorded, not ignored. A document that produced nothing is
                        # missing from the corpus, and silent incompleteness is the
                        # failure `LOOPHOLES.md` §3 exists to prevent.
                        report.empty += 1
                        ledger.record(
                            key,
                            self._stage(),
                            Status.QUARANTINED,
                            detail="chunker produced no chunks",
                        )
                        continue

                    for chunk in chunks:
                        writer.add(chunk, key)
                        report.longest = max(report.longest, chunk.token_count)
                        report.oversize += bool(cap and chunk.token_count > cap)
                        for name in covered:
                            report.present[name] += getattr(chunk, name, None) not in (None, "")
                        report.tokens.append(chunk.token_count)
                        report.with_identifier += chunk.identifier is not None
                        report.with_section += chunk.locator_section is not None
                    report.chunked += 1
                    report.chunks += len(chunks)
                    if on_progress:
                        on_progress(report)

        if expected and report.chunks:
            report.violations = check(
                expected, present=report.present, chunks=report.chunks, oversize=report.oversize
            )
        report.seconds = time.time() - started
        return report

    def _chunked(
        self, todo: Iterator[tuple[str, CanonicalDoc]]
    ) -> Iterator[tuple[str, str, list[Chunk], str | None]]:
        """Each document's chunks, in document order: `(key, path, chunks, error)`.

        ! In processes by default (`runtime.parallel`): chunking is Python and counts every
        chunk in the embedder's tokenizer, and one process chunked fr_juri's 1.19M decisions
        at ~70 a second on a 20-core machine. In order, so the shards are the same
        whatever `chunk.workers` says.
        """
        workers = workers_for(self.corpus.chunk.workers)
        if workers <= 1:
            for key, doc in todo:
                yield (key, *_chunk_one(self, doc))
            return
        state = (
            self.corpus,
            self.workspace,
            self._fixed,
            self.entry.id,
            self.variant,
            self.generation,
            self.registry,
        )
        yield from ordered(
            _chunk_in_worker,
            todo,
            workers=workers,
            initializer=_start_chunk_worker,
            initargs=state,
        )

    def _stage(self) -> str:
        # Variants share a ledger file but never a stage namespace, so one variant's
        # completed work can never satisfy another's resume.
        return f"{STAGE}:{self.variant}"

    def _key(self, doc: CanonicalDoc) -> str:
        return stage_key(
            doc.doc_id,
            chunker=self.entry.id,
            version=self.entry.version,
            config_hash=self.config_for(doc).config_hash,
            profile=self.profile_for(doc),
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
# document; a document goes out and its chunks come back.
_WORKER: Chunking | None = None


def _chunk_one(run: Chunking, doc: CanonicalDoc) -> tuple[str, list[Chunk], str | None]:
    try:
        return doc.source.path, run.chunks_for(doc), None
    except Exception as exc:  # noqa: BLE001 — one document must not kill a run
        return doc.source.path, [], f"{type(exc).__name__}: {exc}"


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


def _chunk_in_worker(
    item: tuple[str, CanonicalDoc],
) -> tuple[str, str, list[Chunk], str | None]:
    assert _WORKER is not None, "a worker chunks only after its initializer ran"
    key, doc = item
    return (key, *_chunk_one(_WORKER, doc))
