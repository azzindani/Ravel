"""Phase A, driven: a corpus of source files into canonical shards.

    scan/hash -> probe -> route -> extract -> structure -> shard -> ledger

Resume is not a feature bolted on; it is the execution model (`EXECUTION.md` §1).
Every document has a content-addressed key, the ledger records which keys are done,
and a run processes the set difference. Kill it at any instant and rerun: it picks up
where it stopped, having lost at most the documents in the unsealed shard.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from collections import deque
from collections.abc import Callable, Container, Iterable, Iterator, Mapping
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import nullcontext
from dataclasses import dataclass, field
from pathlib import Path

from canon import CANON_VERSION, CanonicalDoc, Severity, validate
from extract.base import ExtractionEmpty, ExtractionFailed, Extractor, Probe
from extract.docling_pdf import DoclingExtractor
from extract.native import PYMUPDF, NativeExtractor
from extract.native import probe as probe_pdf
from extract.structure import Structurer
from extract.text import TextExtractor, probe_text
from extract.xml import Assembly, XmlExtractor, assembly_digest
from runtime.hashcache import FILE as HASHES_FILE
from runtime.hashcache import HashCache, hasher
from runtime.ledger import Assembled, Ledger, Status
from runtime.parallel import ordered, workers_for
from runtime.shards import (
    SealedShard,
    ShardWriter,
    clear_shards,
    generation_of,
    newest_generation,
)
from sources import SourceFile, guess_mime, scan
from spec import Profile, Registry, default_registry
from spec.corpus import CorpusSpec

STAGE = "extract"

FAILED_MARK = "not-written"
#: Backfilled assembly records written per transaction (`Extraction._write`).
BACKFILL_ROWS = 1000
"""The `shard` a failed, empty or deferred document is recorded under: its generation's
directory and this name, never a file. `of_generation` reads it back."""


def of_generation(shard: str | None, corpus_id: str, generation: str) -> bool:
    """Whether a ledger entry's `shard` lies in this generation's canon directory."""
    parts = tuple((shard or "").replace("\\", "/").split("/"))
    return parts[-3:-1] == (corpus_id, generation)


#: How much of a document the router reads to score profiles. Enough to carry a
#: title block and a preamble; small enough to stay free.
ROUTE_SAMPLE_CHARS = 4000


@dataclass
class DocResult:
    key: str
    path: str
    doc: CanonicalDoc | None = None
    profile: str | None = None
    error: str | None = None
    quarantine: bool = False
    deferred: bool = False
    empty: bool = False
    """The document states it holds nothing (`ExtractionEmpty`): quarantined, not failed."""
    assembled: Assembled | None = None
    """What a linked document read, recorded with its result (`Ledger.assembly`)."""
    hashes: tuple[tuple[str, int, int, str], ...] = ()
    """Digests read for this document's check, for `runtime.hashcache` to keep."""


@dataclass
class RunReport:
    """What a run actually did. Counts first, so a corpus is never silently partial."""

    corpus: str
    considered: int = 0
    skipped_done: int = 0
    duplicates: int = 0
    """Sources whose bytes were already extracted in this same run."""

    extracted: int = 0
    failed: int = 0
    deferred: int = 0
    empty: int = 0
    """Documents that state they hold nothing (`ExtractionEmpty`): ✗ failures, ✗ corpus."""
    invalid: int = 0
    shards: int = 0
    bytes_written: int = 0
    seconds: float = 0.0
    by_extractor: dict[str, int] = field(default_factory=dict)
    by_profile: dict[str, int] = field(default_factory=dict)
    errors: list[tuple[str, str]] = field(default_factory=list)

    def add(self, part: RunReport) -> None:
        """Fold in one batch's report from a worker (`Extraction.extract_batch`)."""
        for name in (
            "skipped_done",
            "duplicates",
            "extracted",
            "failed",
            "deferred",
            "empty",
            "invalid",
            "shards",
            "bytes_written",
        ):
            setattr(self, name, getattr(self, name) + getattr(part, name))
        for mine, theirs in (
            (self.by_extractor, part.by_extractor),
            (self.by_profile, part.by_profile),
        ):
            for name, count in theirs.items():
                mine[name] = mine.get(name, 0) + count
        self.errors.extend(part.errors)

    @property
    def attempted(self) -> int:
        return self.extracted + self.failed

    @property
    def failure_rate(self) -> float:
        """Failed, as a share of the corpus this run read or found already read.

        ! Deferred documents are excluded: they are a missing stage, not a fault. They are
        reported separately and block bundling on their own terms. Documents done in an
        earlier run are counted: a rerun retries only the failures, and a rate over those
        alone would be 100% for a corpus within its tolerance.
        """
        total = self.attempted + self.skipped_done
        return self.failed / total if total else 0.0

    @property
    def coverage(self) -> float:
        """Share of considered documents that actually entered the corpus."""
        # ! `empty` is left out: a document with nothing to read is not one the corpus lacks.
        total = (
            self.extracted + self.failed + self.deferred + self.skipped_done + self.duplicates
        )
        covered = self.extracted + self.skipped_done + self.duplicates
        return covered / total if total else 0.0

    def within(self, tolerance: float) -> bool:
        return self.failure_rate <= tolerance


def probe_any(path: Path) -> Probe:
    """Cheap look at a file, whatever it is."""
    mime = guess_mime(path)
    if mime == "application/pdf":
        return probe_pdf(path)
    if mime.startswith("text/") or mime.endswith("+xml"):
        return probe_text(path)
    try:
        size = path.stat().st_size
    except OSError:
        size = 0
    return Probe(mime=mime, pages=None, text_ratio=0.0, chars=size)


def read_sample(path: Path, probe: Probe, limit: int = ROUTE_SAMPLE_CHARS) -> str:
    """Text for the router to score profiles against."""
    if probe.mime == "application/pdf":
        try:
            import pymupdf

            with pymupdf.open(path) as pdf:
                out: list[str] = []
                for page in pdf:
                    out.append(page.get_text("text"))
                    if sum(map(len, out)) >= limit:
                        break
                return "".join(out)[:limit]
        except Exception:  # noqa: BLE001 — routing must never be the thing that fails
            return ""
    try:
        return path.read_text(encoding="utf-8", errors="replace")[:limit]
    except OSError:
        return ""


def stage_key(
    source: SourceFile, *, extractor: str, version: str, profile: Profile, corpus_hash: str
) -> str:
    """The content-addressed key for one document's extraction.

    ! Every parameter that changes the output is in here. A key that omits one lets
    a stale artifact be reused while the manifest claims otherwise — the highest
    priority failure in `LOOPHOLES.md` §1. Adding a knob without adding it here is a
    review-blocking bug.

    `corpus_hash` is `CorpusSpec.extraction_hash` and the profile contributes its
    `structure_hash` — in both cases the parts that change what a document contains,
    and only those. See those docstrings for why the distinction is load-bearing
    rather than tidy. Chunking keys on the full hashes, because it reads the rest.
    """
    material = json.dumps(
        {
            "sha256": source.sha256,
            "extractor": f"{extractor}@{version}",
            "profile": profile.ref,
            "profile_hash": profile.structure_hash,
            "corpus": corpus_hash,
        },
        sort_keys=True,
    )
    return hashlib.sha256(material.encode()).hexdigest()[:32]


class Extraction:
    """Runs one corpus through Phase A."""

    def __init__(
        self,
        corpus: CorpusSpec,
        *,
        workspace: Path,
        registry: Registry | None = None,
    ) -> None:
        self.corpus = corpus
        self.workspace = Path(workspace)
        self.registry = registry or default_registry()
        # ! Annotated, not inferred. Two concrete extractor classes join to
        # `object`, which silently makes `.supports()` and `.version`
        # unresolvable — the registry is a protocol registry and has to say so.
        self.extractors: dict[str, Extractor] = {
            "native": NativeExtractor(),
            "text": TextExtractor(),
            "xml": XmlExtractor(),
            # Built from the corpus, because its pipelines are the corpus's choice;
            # cheap to construct, since docling itself is imported only on first use.
            "docling": DoclingExtractor(corpus.extract.docling),
        }
        self._structurers: dict[str, Structurer] = {}
        # One ledger connection per thread that asks it what a linked document read.
        self._local = threading.local()
        self._hashes_lock = threading.Lock()
        self._hash_cache: HashCache | None = None

    # -- paths --------------------------------------------------------------
    @property
    def generation(self) -> str:
        """Identifies one extraction configuration, end to end.

        ! Canonical shards are written under this, and the reason is a defect that
        cost a corpus its correctness silently. `ShardWriter` resumes into a *fresh*
        shard index rather than overwriting — right for resume, wrong when the keys
        change. Bumping the extractor version and re-running therefore appended 17 new
        shards beside the 17 stale ones, and the next stage read every document twice:
        931 documents became 1,862, half of them carrying the heading_path bug the
        re-run existed to fix. Nothing was overwritten, nothing errored, and the count
        was simply wrong.

        A generation directory makes a superseded extraction inert instead of
        invisible. The old artifacts stay on disk and stay addressable; they are just
        no longer in the path anything reads.

        ! Only the profiles this corpus can reach are hashed: the one it names, or the
        whole registry when it routes (`profile: auto`). Hashing every profile made
        adding es_boe's profile move fr_legi to a new generation, and the ledger skipped
        121,460 documents already done in the old one, so the new generation held 3
        documents and chunked to 6 (2026-11-29).
        """
        material = json.dumps(
            {
                "corpus": self.corpus.extraction_hash,
                "extractors": {
                    name: ex.version
                    for name, ex in sorted(self.extractors.items())
                    if name in self.corpus.extract.extractors
                },
                "profiles": {
                    p.ref: p.structure_hash
                    for p in sorted(self._reachable_profiles(), key=lambda x: x.ref)
                },
                "canon": CANON_VERSION,
            },
            sort_keys=True,
        )
        return generation_of(material)

    def _reachable_profiles(self) -> list[Profile]:
        configured = self.corpus.extract.profile
        if configured == "auto":
            return list(self.registry)
        return [self.registry.get(configured)]

    def _done_here(self, ledger: Ledger) -> dict[str, Status]:
        """The keys settled in THIS generation's directory: done, empty or quarantined.

        ! A key done in another generation is not done here: its document sits in a
        directory nothing reads any more. Skipping it is how a new generation of
        fr_legi came out with 3 documents of 121,463 (2026-11-29). An empty or quarantined
        key is settled too (`Ledger.settled`); its mark names this generation, and its
        status is kept, so a resumed run still counts it as empty or failed.
        """
        return {
            key: status
            for key, (status, shard) in ledger.settled(STAGE).items()
            if of_generation(shard, self.corpus.id, self.generation)
        }

    @property
    def canon_dir(self) -> Path:
        return self.workspace / "canon" / self.corpus.id / self.generation

    @property
    def ledger_path(self) -> Path:
        return self.workspace / "state" / self.corpus.id / "ledger.db"

    # -- pieces -------------------------------------------------------------
    def structurer_for(self, profile: Profile) -> Structurer:
        if profile.ref not in self._structurers:
            self._structurers[profile.ref] = Structurer(profile)
        return self._structurers[profile.ref]

    def profile_for(self, path: Path, probe: Probe) -> Profile | None:
        configured = self.corpus.extract.profile
        if configured != "auto":
            return self.registry.get(configured)
        return self.registry.route(mime=probe.mime, sample=read_sample(path, probe))

    def extractor_for(self, path: Path, probe: Probe) -> Extractor | None:
        for name in self.corpus.extract.extractors:
            extractor = self.extractors.get(name)
            if extractor and extractor.supports(path, probe):
                return extractor
        return None

    # -- one document -------------------------------------------------------
    def _settled_unread(
        self, source: SourceFile, root: Path, corpus_hash: str, done: Container[str]
    ) -> DocResult | None:
        """A finished document, known without opening its file; None when that takes a read.

        ! The probe reads the whole file and scores its text, and it ran before the check
        that the document was already done: a resumed se_riksdagen build read and scored
        its 381,255 finished files and fr_jorf its 1.28M, 15 minutes and more with nothing
        new written (2026-12-07). With a fixed profile the key needs no probe: it is the
        source's bytes, an extractor and its version, the profile and the corpus hash, all
        known here. An extractor named by the corpus whose key is settled is the one that
        read this file, so the document is done; a routed (`auto`) profile still probes.
        """
        configured = self.corpus.extract.profile
        if not done or configured == "auto":
            return None
        profile = self.registry.get(configured)
        for name in self.corpus.extract.extractors:
            extractor = self.extractors.get(name)
            if extractor is None:
                continue
            key = stage_key(
                source,
                extractor=extractor.id,
                version=extractor.version,
                profile=profile,
                corpus_hash=corpus_hash,
            )
            known = self._assembled(key)
            if known is not None:
                if known.result_key not in done:
                    return None
                same, fresh = _unchanged(known, root, source.sha256, self._hashes())
                if not same:
                    return None
                return DocResult(key=known.result_key, path=source.path, hashes=fresh)
            if key in done:
                return DocResult(key=key, path=source.path)
        return None

    def process(
        self,
        source: SourceFile,
        root: Path,
        corpus_hash: str,
        done: Container[str] = frozenset(),
    ) -> DocResult:
        settled = self._settled_unread(source, root, corpus_hash, done)
        if settled is not None:
            return settled
        path = root / source.path
        # ! The lock is pymupdf's, ✗ the probe's: held for every file, it made `workers`
        # probe one file at a time. A resumed fr_juri build re-probed its 1.19M finished
        # XML decisions at ~155 files/s, three hours before the first was skipped past.
        lock = PYMUPDF if guess_mime(path) == "application/pdf" else nullcontext()
        with lock:
            probe = probe_any(path)
            profile = self.profile_for(path, probe)
        if profile is None:
            return DocResult(
                key="",
                path=source.path,
                quarantine=True,
                error=f"no profile matches {probe.mime}",
            )

        extractor = self.extractor_for(path, probe)
        if extractor is None:
            reason = (
                f"no text layer ({probe.text_ratio:.0%} of pages) · awaiting the OCR/VLM path"
            )
            return DocResult(key="", path=source.path, deferred=True, error=reason)

        key = stage_key(
            source,
            extractor=extractor.id,
            version=extractor.version,
            profile=profile,
            corpus_hash=corpus_hash,
        )
        known = self._assembled(key) if done else None
        if known is not None:
            # A linked document: settled when the files it read are the ones it read then.
            if known.result_key in done:
                same, fresh = _unchanged(known, root, source.sha256, self._hashes())
                if same:
                    return DocResult(key=known.result_key, path=source.path, hashes=fresh)
        elif key in done:
            # ! Known before reading, so a resumed run costs a probe per finished document,
            # ✗ a second extraction: a restarted docling run re-read every PDF it had
            # already sealed, minutes each, only to skip it.
            return DocResult(key=key, path=source.path)

        assembly = Assembly() if isinstance(extractor, XmlExtractor) else None
        try:
            doc = extractor.extract(
                path,
                title=path.stem,
                url=self.corpus.url_for(source.path),
                profile=profile,
                **({"assembly": assembly} if assembly is not None else {}),
            )
        except ExtractionEmpty as exc:
            return DocResult(
                key=key,
                path=source.path,
                quarantine=True,
                empty=True,
                error=str(exc),
                assembled=_record(assembly, key, key, root, source.sha256, None),
            )
        except ExtractionFailed as exc:
            return DocResult(key=key, path=source.path, quarantine=True, error=str(exc))
        except Exception as exc:  # noqa: BLE001 — transient; retryable, not quarantined
            return DocResult(key=key, path=source.path, error=f"{type(exc).__name__}: {exc}")

        source_key = key
        if doc.source.sha256 != source.sha256:
            # ! A document assembled from linked files is identified by all of them
            # (`xml._assembly_digest`), so its key is too: two folders whose linking files
            # hold the same bytes are two texts, ✗ one duplicate.
            key = stage_key(
                source.model_copy(update={"sha256": doc.source.sha256}),
                extractor=extractor.id,
                version=extractor.version,
                profile=profile,
                corpus_hash=corpus_hash,
            )

        doc = self.structurer_for(profile).apply(doc)

        errors = [i for i in validate(doc) if i.severity is Severity.ERROR]
        if errors:
            # ! An invalid canonical document never enters the corpus. A crash beats
            # an empty success (`LOOPHOLES.md` §2).
            return DocResult(
                key=key,
                path=source.path,
                quarantine=True,
                error=f"invalid canonical document: {errors[0].message}",
            )

        return DocResult(
            key=key,
            path=source.path,
            doc=doc,
            profile=profile.ref,
            assembled=_record(
                assembly,
                source_key,
                key,
                root,
                source.sha256,
                doc.source.sha256 if assembly is not None and assembly.members else None,
            ),
        )

    @property
    def hashes_path(self) -> Path:
        return self.workspace / "state" / self.corpus.id / HASHES_FILE

    def _hashes(self) -> HashCache:
        """The kept digests (`runtime.hashcache`): one connection for the process's threads,
        opened when first asked and closed after each batch (`_close_hashes`)."""
        with self._hashes_lock:
            if self._hash_cache is None:
                self._hash_cache = HashCache(self.hashes_path)
            return self._hash_cache

    def _close_hashes(self) -> None:
        # ! Closed, ✗ left to the process's end: Windows cannot delete an open file, and a
        # benchmark's scratch workspace stayed behind (CI, 2026-12-07).
        with self._hashes_lock:
            if self._hash_cache is not None:
                self._hash_cache.close()
                self._hash_cache = None

    def _assembled(self, key: str) -> Assembled | None:
        """What the linked document whose linking file has `key` read, when it was last
        extracted; one ledger connection per thread asks."""
        ledger = getattr(self._local, "ledger", None)
        if ledger is None:
            ledger = self._local.ledger = Ledger(self.ledger_path)
        return ledger.assembly(key)

    # -- the run ------------------------------------------------------------
    def run(
        self,
        *,
        limit: int = 0,
        force: bool = False,
        largest_first: bool = False,
        on_progress: Callable[[RunReport], None] | None = None,
    ) -> RunReport:
        root = Path(self.corpus.sources.root)
        report = RunReport(corpus=self.corpus.id)
        started = time.time()

        files, scanned = scan(
            root,
            self.corpus.sources.include,
            skip_hidden=self.corpus.sources.skip_hidden,
            only=self.corpus.sources.listed(),
            workers=self.corpus.sources.scan_workers,
            processes=workers_for(self.corpus.extract.workers),
            cache=self.hashes_path,
        )
        # ! A snapshot that names a file it does not have is a partial corpus. Counted as
        # failures, so the tolerance check sees them.
        for problem in scanned.unreadable:
            report.failed += 1
            report.errors.append((problem, "unreadable source"))
        if largest_first:
            # The largest files are the hardest — the most pages, the most scans — so a
            # trial that takes them first meets the worst case before the average one.
            # Ordering decides which files a `limit` keeps, never what a document says.
            files = sorted(files, key=lambda f: (-f.bytes, f.path))
        if limit:
            files = files[:limit]
        report.considered = len(files)
        corpus_hash = self.corpus.extraction_hash

        with Ledger(self.ledger_path) as ledger:
            if force:
                # ! Forcing recomputes this generation, so its existing shards are
                # superseded. Left in place they would be read alongside the new ones.
                clear_shards(self.canon_dir)
            done: dict[str, Status] = {} if force else self._done_here(ledger)

        if self.corpus.extract.pool == "thread":
            self._write(
                self._results(files, root, corpus_hash, done), done, report, on_progress, "part"
            )
        else:
            workers = workers_for(self.corpus.extract.workers)
            # ! One worker is this process and this `Extraction`, ✗ a copy of it.
            parts = (
                (self.extract_batch(b, root, corpus_hash, done) for b in self._batches(files))
                if workers <= 1
                else ordered(
                    _extract_batch_in_worker,
                    self._batches(files),
                    workers=workers,
                    initializer=_start_extract_worker,
                    initargs=(
                        self.corpus,
                        self.workspace,
                        self.registry,
                        root,
                        corpus_hash,
                        done,
                    ),
                )
            )
            for part in parts:
                report.add(part)
                if on_progress:
                    on_progress(report)

        asking: Ledger | None = getattr(self._local, "ledger", None)
        if asking is not None:
            asking.close()
            self._local.ledger = None
        report.seconds = time.time() - started
        return report

    def extract_batch(
        self, batch: ExtractBatch, root: Path, corpus_hash: str, done: Mapping[str, Status]
    ) -> RunReport:
        """One batch of files, read here and sealed into shards named after the batch.

        ! A worker's work end to end (`CLAUDE.md` §5.21): it reads its files, writes its own
        shards (`part-00012-00000`) and records them in the ledger once sealed. A file's
        copies, identical bytes elsewhere in the corpus, are in its batch (`_batches`), so
        the check that two paths holding the same bytes are one document stays whole.
        """
        report = RunReport(corpus=self.corpus.id)
        results = (self.process(s, root, corpus_hash, done) for s in batch.files)
        self._write(results, done, report, None, f"part-{batch.index:05d}")
        return report

    def _batches(self, files: list[SourceFile]) -> Iterator[ExtractBatch]:
        """The files in batches of `extract.batch_files`, in file order; a file whose bytes
        an earlier file holds goes in that file's batch, after it.

        ! Batches depend on the files alone, ✗ the workers, so the shards do too.
        """
        size = self.corpus.extract.batch_files
        groups: list[list[SourceFile]] = []
        home: dict[str, int] = {}
        for source in files:
            where = home.get(source.sha256)
            if where is not None:
                groups[where].append(source)
                continue
            if not groups or len(groups[-1]) >= size:
                groups.append([])
            home[source.sha256] = len(groups) - 1
            groups[-1].append(source)
        for index, group in enumerate(groups):
            yield ExtractBatch(index, tuple(group))

    def _write(
        self,
        results: Iterable[DocResult],
        done: Mapping[str, Status],
        report: RunReport,
        on_progress: Callable[[RunReport], None] | None,
        prefix: str,
    ) -> None:
        """Results into sealed shards named `prefix-NNNNN`, each recorded once sealed."""
        with Ledger(self.ledger_path) as ledger:
            assemblies: dict[str, Assembled] = {}
            backfill: list[Assembled] = []
            kept: list[tuple[str, int, int, str]] = []

            def commit(shard: SealedShard) -> None:
                ledger.record_many(
                    (key, STAGE, Status.DONE, None, str(shard.path)) for key in shard.keys
                )
                # After the record it explains, so an assembly never names an unsealed one.
                ledger.record_assemblies(
                    assemblies.pop(key) for key in shard.keys if key in assemblies
                )
                report.shards += 1
                report.bytes_written += shard.bytes

            with ShardWriter(
                self.canon_dir,
                target_bytes=self.corpus.extract.shard_target_mb * 1024 * 1024,
                max_blocks=self.corpus.extract.shard_max_blocks,
                max_docs=self.corpus.extract.shard_max_docs,
                on_seal=commit,
                prefix=prefix,
                max_seconds=self.corpus.extract.seal_seconds,
            ) as writer:
                seen: set[str] = set()
                for result in results:
                    writer.seal_if_due()  # between documents
                    if result.key and result.key in done:
                        # ! Settled earlier is still counted as what it was: a resumed run
                        # that called its quarantined files "done" would pass a tolerance
                        # the corpus fails.
                        settled = done[result.key]
                        if settled is Status.EMPTY:
                            report.empty += 1
                        elif settled is Status.QUARANTINED:
                            report.failed += 1
                            report.errors.append((result.path, "quarantined in an earlier run"))
                        else:
                            report.skipped_done += 1
                        if result.hashes:
                            kept.extend(result.hashes)
                            if len(kept) >= BACKFILL_ROWS:
                                self._hashes().record(kept)
                                kept.clear()
                        if result.assembled is not None:
                            # Read again for want of this record (sealed before there were
                            # any): kept now, so the next resume checks it by its files.
                            backfill.append(result.assembled)
                            if len(backfill) >= BACKFILL_ROWS:
                                ledger.record_assemblies(backfill)
                                backfill.clear()
                        continue

                    if result.doc is None:
                        if result.deferred:
                            report.deferred += 1
                        elif result.empty:
                            report.empty += 1
                        else:
                            report.failed += 1
                            report.errors.append((result.path, result.error or "unknown"))
                        if result.key:
                            # ! `shard` names this generation's directory, so a bundle takes
                            # the failures of the generation it bundles: a rebuild after a
                            # config change counted Hong Kong's 817 files twice.
                            ledger.record(
                                result.key,
                                STAGE,
                                Status.DEFERRED
                                if result.deferred
                                else Status.EMPTY
                                if result.empty
                                else Status.QUARANTINED
                                if result.quarantine
                                else Status.FAILED,
                                shard=str(self.canon_dir / FAILED_MARK),
                                detail=result.error,
                            )
                            if result.empty and result.assembled is not None:
                                ledger.record_assemblies([result.assembled])
                        continue

                    # ! Two paths can hold identical bytes, and identical bytes are one
                    # document. Checked here rather than earlier so a failure is still
                    # counted as a failure: `done` is read once at the start and cannot
                    # see this run's own work, which is how 931 documents became 1,862.
                    if result.key in seen:
                        report.duplicates += 1
                        continue
                    seen.add(result.key)

                    if result.assembled is not None:
                        assemblies[result.key] = result.assembled
                    writer.add(result.doc, result.key)
                    report.extracted += 1
                    name = result.doc.extraction.extractor
                    report.by_extractor[name] = report.by_extractor.get(name, 0) + 1
                    if result.profile:
                        report.by_profile[result.profile] = (
                            report.by_profile.get(result.profile, 0) + 1
                        )
                    if on_progress:
                        on_progress(report)
                ledger.record_assemblies(backfill)
                self._hashes().record(kept)
                self._close_hashes()

    def _results(
        self, files: list[SourceFile], root: Path, corpus_hash: str, done: Mapping[str, Status]
    ) -> Iterator[DocResult]:
        """`pool: thread`: every file's result, in file order, `workers` read at once.

        ! For an extractor whose work waits on hardware it shares (docling's lanes: one GPU,
        one VLM server). The window is bounded (twice the workers), so finished documents
        waiting behind a slow one cost a few documents of memory, ✗ the corpus.
        """
        workers = workers_for(self.corpus.extract.workers)
        if workers <= 1:
            for source in files:
                yield self.process(source, root, corpus_hash, done)
            return
        with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="extract") as pool:
            pending: deque[Future[DocResult]] = deque()
            queue = iter(files)

            def submit() -> None:
                source = next(queue, None)
                if source is not None:
                    pending.append(pool.submit(self.process, source, root, corpus_hash, done))

            for _ in range(2 * workers):
                submit()
            while pending:
                result = pending.popleft().result()
                submit()
                yield result


def _record(
    assembly: Assembly | None,
    source_key: str,
    result_key: str,
    root: Path,
    own: str,
    digest: str | None,
) -> Assembled | None:
    """What a linked document read, for the ledger; None for a document with no links."""
    if assembly is None or assembly.folder is None:
        return None
    folder = assembly.folder
    return Assembled(
        source_key=source_key,
        result_key=result_key,
        digest=digest or assembly_digest(own, folder, assembly.members),
        folder=Path(os.path.relpath(folder, root.resolve())).as_posix(),
        members=tuple(m.relative_to(folder).as_posix() for m in assembly.members),
        absent=tuple(Path(os.path.relpath(a, folder)).as_posix() for a in assembly.absent),
    )


def _unchanged(
    known: Assembled, root: Path, own: str, cache: HashCache | None = None
) -> tuple[bool, tuple[tuple[str, int, int, str], ...]]:
    """Whether a linked document would read the same files now: its linking file's bytes
    are in its key, so the files it read hold the same bytes and the targets it missed are
    still missing. A member's digest comes from `cache` when its size and time are the ones
    it was hashed at (`runtime.hashcache`), else it is read; what is read is returned to be
    kept, so the next resume reads nothing that has not changed."""
    folder = (root / known.folder).resolve()
    if any((folder / name).is_file() for name in known.absent):
        return False, ()
    members = [folder / m for m in known.members]
    fresh: list[tuple[str, int, int, str]] = []
    try:
        digest = assembly_digest(own, folder, members, hasher(cache, members, fresh))
    except OSError:
        return False, ()
    return digest == known.digest, tuple(fresh)


# -- worker processes ---------------------------------------------------------
# ! Module-level: a spawned worker imports these. Each worker builds its own `Extraction`
# once, from what its initializer is handed, ✗ per batch.
_WORKER: tuple[Extraction, Path, str, Mapping[str, Status]] | None = None


@dataclass(frozen=True)
class ExtractBatch:
    """Files a worker reads and seals into shards of its own: `part-{index}-NNNNN`."""

    index: int
    files: tuple[SourceFile, ...]


def _start_extract_worker(
    corpus: CorpusSpec,
    workspace: Path,
    registry: Registry,
    root: Path,
    corpus_hash: str,
    done: Mapping[str, Status],
) -> None:
    global _WORKER
    _WORKER = (
        Extraction(corpus, workspace=workspace, registry=registry),
        root,
        corpus_hash,
        done,
    )


def _extract_batch_in_worker(batch: ExtractBatch) -> RunReport:
    assert _WORKER is not None, "a worker extracts only after its initializer ran"
    run, root, corpus_hash, done = _WORKER
    return run.extract_batch(batch, root, corpus_hash, done)


def _extract_in_worker(source: SourceFile) -> DocResult:
    """One file read in a worker (`runtime.bench`)."""
    assert _WORKER is not None, "a worker extracts only after its initializer ran"
    run, root, corpus_hash, done = _WORKER
    return run.process(source, root, corpus_hash, done)


def iter_canon(
    workspace: Path | str, corpus_id: str, generation: str | None = None
) -> Iterator[CanonicalDoc]:
    """Every canonical document of one extraction generation, shard by shard.

    ! A generation must be named. Reading the corpus directory as a whole would mix
    superseded extractions with current ones — the defect `Extraction.generation`
    exists to prevent. When `generation` is None the newest one is used, which is the
    right default for a workspace but never a substitute for asking.
    """
    from canon import iter_shard

    base = Path(workspace) / "canon" / corpus_id
    directory = base / generation if generation else newest_generation(base)
    if directory is None:
        return
    for shard in sorted(directory.glob("part-*.parquet")):
        yield from iter_shard(str(shard))
