"""The extraction driver end to end, on a synthetic corpus.

Markdown rather than PDFs, deliberately: these assert the *pipeline's* behaviour —
keys, resume, provenance, the deferred/failed distinction — and a PDF fixture would
make them slow without making them stronger.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from extract import Extraction
from extract.run import STAGE, iter_canon, stage_key
from runtime import Ledger
from sources import scan
from spec import CorpusSpec, default_registry

DOC = """# PERATURAN BUPATI BOYOLALI NOMOR {n} TAHUN 2011

Menimbang bahwa ketentuan berikut berlaku.

## BAB II

Pasal 1

(1) Wajib Pajak wajib menyelenggarakan pembukuan sesuai ketentuan yang berlaku.

Pasal 2

(2) Ketentuan lebih lanjut diatur dengan Peraturan Bupati.
"""


@pytest.fixture
def corpus(tmp_path: Path) -> CorpusSpec:
    sources = tmp_path / "src"
    sources.mkdir()
    for n in range(1, 6):
        (sources / f"perbup_{n}.md").write_text(DOC.format(n=n), encoding="utf-8")
    return CorpusSpec.model_validate(
        {
            "id": "fixture",
            "title": "Fixture corpus",
            "sources": {"root": str(sources), "include": ["**/*.md"]},
            "provenance": {"base_url": "hf://datasets/example/fixture/"},
            "extract": {
                "profile": "id_regulation",
                "extractors": ["text"],
                "shard_target_mb": 1,
            },
        }
    )


def run(corpus: CorpusSpec, workspace: Path, **kw: object):  # noqa: ANN201
    return Extraction(corpus, workspace=workspace).run(**kw)  # type: ignore[arg-type]


# ===========================================================================
def test_a_run_produces_shards_and_a_ledger(corpus: CorpusSpec, tmp_path: Path) -> None:
    report = run(corpus, tmp_path / "ws")

    assert report.extracted == 5
    assert report.failed == 0
    assert report.coverage == 1.0
    assert sorted((tmp_path / "ws" / "canon" / "fixture").glob("*/part-*.parquet"))


def test_a_second_run_does_nothing(corpus: CorpusSpec, tmp_path: Path) -> None:
    """! The whole claim of the execution model. Killing a run and rerunning it must
    process only what is missing (`EXECUTION.md` §1)."""
    workspace = tmp_path / "ws"
    first = run(corpus, workspace)
    second = run(corpus, workspace)

    assert first.extracted == 5
    assert second.extracted == 0
    assert second.skipped_done == 5
    assert second.shards == 0


def test_force_reprocesses_everything(corpus: CorpusSpec, tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    run(corpus, workspace)
    forced = run(corpus, workspace, force=True)
    assert forced.extracted == 5


def test_a_new_document_is_picked_up_without_redoing_the_rest(
    corpus: CorpusSpec, tmp_path: Path
) -> None:
    workspace = tmp_path / "ws"
    run(corpus, workspace)
    (Path(corpus.sources.root) / "perbup_9.md").write_text(DOC.format(n=9), encoding="utf-8")

    second = run(corpus, workspace)
    assert second.extracted == 1
    assert second.skipped_done == 5


def test_provenance_is_carried_from_the_corpus_definition(
    corpus: CorpusSpec, tmp_path: Path
) -> None:
    """! The defect this whole field exists to prevent: all 748,558 rows of the
    incumbent corpus have no source_url, and a citation cannot be back-filled."""
    from extract import iter_canon

    run(corpus, tmp_path / "ws")
    docs = list(iter_canon(tmp_path / "ws", "fixture"))

    assert docs
    for doc in docs:
        assert doc.source.url is not None
        assert doc.source.url.startswith("hf://datasets/example/fixture/")
        assert doc.source.url.endswith(".md")


def test_the_profile_is_applied_during_the_run(corpus: CorpusSpec, tmp_path: Path) -> None:
    from canon import BlockType
    from extract import iter_canon

    run(corpus, tmp_path / "ws")
    doc = next(iter_canon(tmp_path / "ws", "fixture"))

    units = {b.attrs.get("unit") for b in doc.blocks if b.type is BlockType.HEADING}
    assert {"bab", "pasal"} <= units
    assert doc.extraction.params["profile"] == "id_regulation@1.0"


# -- keys -------------------------------------------------------------------
def test_the_key_changes_when_the_profile_changes(corpus: CorpusSpec) -> None:
    """A cache key that omits a parameter lets a stale artifact be reused while the
    manifest claims otherwise — `LOOPHOLES.md` §1."""
    registry = default_registry()
    (source,) = scan(Path(corpus.sources.root), ["**/perbup_1.md"])[0]

    args = {"extractor": "text", "version": "1.0", "corpus_hash": corpus.extraction_hash}
    with_id = stage_key(source, profile=registry.get("id_regulation"), **args)
    with_generic = stage_key(source, profile=registry.get("generic"), **args)

    assert with_id != with_generic


def test_the_key_changes_when_the_corpus_config_changes(corpus: CorpusSpec) -> None:
    """base_url becomes doc.source.url, so it is part of the document's content."""
    moved = corpus.model_copy(deep=True)
    moved.provenance.base_url = "hf://datasets/example/other/"
    assert _key(corpus) != _key(moved)


def test_repackaging_knobs_do_not_invalidate_extracted_documents(
    corpus: CorpusSpec,
) -> None:
    """! The other half of `LOOPHOLES.md` §1, and the easier half to get wrong.

    A key must not omit a parameter that changes the output — but hashing the whole
    corpus spec overshoots: shard sizing and failure tolerance decide how work is
    packaged, never what a document says. Discarding 931 extracted documents because
    a memory cap was lowered teaches people to distrust the cache.
    """
    repackaged = corpus.model_copy(deep=True)
    repackaged.extract.shard_target_mb = 512
    repackaged.extract.shard_max_blocks = 1000
    repackaged.extract.failure_tolerance = 0.5
    repackaged.extract.workers = 4

    assert repackaged.config_hash != corpus.config_hash
    assert _key(repackaged) == _key(corpus)


def test_workers_write_the_same_documents_in_the_same_order(
    corpus: CorpusSpec, tmp_path: Path
) -> None:
    """! `extract.workers` reads documents at once and writes them in file order, so a
    parallel run seals what a sequential one does: same documents, same order."""
    parallel = corpus.model_copy(deep=True)
    parallel.extract.workers = 3
    one, many = run(corpus, tmp_path / "one"), run(parallel, tmp_path / "many")

    assert (one.extracted, many.extracted) == (5, 5)
    first, second = (
        [d.source.path for d in iter_canon(tmp_path / ws, "fixture")] for ws in ("one", "many")
    )
    assert first == second


def test_a_resumed_run_never_reads_a_finished_document_again(
    corpus: CorpusSpec, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """! The skip comes before the extractor, ✗ after it: a restarted docling run spent
    minutes per PDF re-reading what it had sealed, only to throw the result away."""
    workspace = tmp_path / "ws"
    run(corpus, workspace)
    extraction = Extraction(corpus, workspace=workspace)

    def never(*_: object, **__: object) -> None:
        raise AssertionError("a finished document was extracted again")

    monkeypatch.setattr(extraction.extractors["text"], "extract", never)
    assert extraction.run().skipped_done == 5


def test_a_resumed_run_never_opens_a_finished_file(
    corpus: CorpusSpec, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """! The probe read and scored every file before the done check: a resumed se_riksdagen
    build spent 15 minutes and more re-reading its 381,255 finished files (2026-12-07).
    With a fixed profile the key is known without the file."""
    import extract.run as extract_run

    workspace = tmp_path / "ws"
    run(corpus, workspace)

    def never(path: Path) -> None:
        raise AssertionError(f"a finished file was probed again: {path}")

    monkeypatch.setattr(extract_run, "probe_any", never)
    assert run(corpus, workspace).skipped_done == 5


def test_a_resumed_run_never_reads_an_empty_or_quarantined_document_again(
    corpus: CorpusSpec, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """! A resumed se_riksdagen build re-read its 211,170 empty files and sealed nothing for
    half an hour (2026-12-06). Settled is settled, and still counted as what it was: a
    quarantine skipped as "done" would hide a failure from the tolerance."""
    from extract.base import ExtractionEmpty

    workspace = tmp_path / "ws"
    (Path(corpus.sources.root) / "blank.md").write_text("   \n", encoding="utf-8")
    first = Extraction(corpus, workspace=workspace)
    original = first.extractors["text"].extract

    def repealed(path: Path, **kw: object):  # noqa: ANN202
        if path.name == "perbup_3.md":
            raise ExtractionEmpty(f"{path.name}: not in force")
        return original(path, **kw)  # type: ignore[arg-type]

    monkeypatch.setattr(first.extractors["text"], "extract", repealed)
    before = first.run()
    assert (before.extracted, before.empty, before.failed) == (4, 1, 1)

    again = Extraction(corpus, workspace=workspace)

    def never(*_: object, **__: object) -> None:
        raise AssertionError("a settled document was extracted again")

    monkeypatch.setattr(again.extractors["text"], "extract", never)
    after = again.run()
    assert (after.skipped_done, after.empty, after.failed) == (4, 1, 1)
    assert after.failure_rate == before.failure_rate


def _key(corpus: CorpusSpec) -> str:
    (source,) = scan(Path(corpus.sources.root), ["**/perbup_1.md"])[0]
    return stage_key(
        source,
        extractor="text",
        version="1.0",
        profile=default_registry().get(corpus.extract.profile),
        corpus_hash=corpus.extraction_hash,
    )


# -- failure handling -------------------------------------------------------
def test_an_empty_document_is_quarantined_not_counted_as_extracted(
    corpus: CorpusSpec, tmp_path: Path
) -> None:
    (Path(corpus.sources.root) / "blank.md").write_text("   \n\n  \n", encoding="utf-8")
    report = run(corpus, tmp_path / "ws")

    assert report.extracted == 5
    assert report.failed == 1
    assert report.coverage < 1.0


def test_failures_are_recorded_so_a_rerun_does_not_retry_forever(
    corpus: CorpusSpec, tmp_path: Path
) -> None:
    workspace = tmp_path / "ws"
    (Path(corpus.sources.root) / "blank.md").write_text("   \n", encoding="utf-8")
    run(corpus, workspace)

    with Ledger(workspace / "state" / "fixture" / "ledger.db") as ledger:
        counts = ledger.counts(STAGE)
    assert counts["done"] == 5
    assert counts.get("quarantined") == 1


def test_tolerance_is_a_number_the_corpus_sets(corpus: CorpusSpec, tmp_path: Path) -> None:
    for n in range(3):
        (Path(corpus.sources.root) / f"blank_{n}.md").write_text("  \n", encoding="utf-8")
    report = run(corpus, tmp_path / "ws")

    assert report.failed == 3
    assert not report.within(0.02)
    assert report.within(0.5)


def test_identical_bytes_enter_the_corpus_once(corpus: CorpusSpec, tmp_path: Path) -> None:
    """! A document is its bytes. Two paths holding the same bytes are one document,
    and counting it twice is how 931 documents became 1,862 in a real run — silently,
    with nothing overwritten and nothing raised."""
    root = Path(corpus.sources.root)
    (root / "copy_of_1.md").write_text(
        (root / "perbup_1.md").read_text(encoding="utf-8"), encoding="utf-8"
    )
    report = run(corpus, tmp_path / "ws")

    assert report.considered == 6
    assert report.extracted == 5
    assert report.duplicates == 1
    assert report.coverage == 1.0


def test_a_new_generation_does_not_read_the_old_one(corpus: CorpusSpec, tmp_path: Path) -> None:
    """! `ShardWriter` resumes into a fresh shard index rather than overwriting, which
    is right for resume and wrong when the keys change. Bumping an extractor version
    appended new shards beside the stale ones and the next stage read every document
    twice. A generation directory makes a superseded extraction inert, not invisible."""
    from extract import iter_canon

    workspace = tmp_path / "ws"
    first = Extraction(corpus, workspace=workspace)
    first.run()

    moved = corpus.model_copy(deep=True)
    moved.provenance.base_url = "hf://datasets/example/other/"
    second = Extraction(moved, workspace=workspace)
    second.run()

    assert first.generation != second.generation
    assert len(list(iter_canon(workspace, "fixture", second.generation))) == 5
    assert all(
        d.source.url.startswith("hf://datasets/example/other/")
        for d in iter_canon(workspace, "fixture", second.generation)
    )


def test_a_profile_the_corpus_cannot_reach_leaves_its_generation(corpus: CorpusSpec) -> None:
    """! Hashing every profile in the registry made adding es_boe's profile move
    fr_legi to a new generation (2026-11-29). A corpus that names its profile is
    identified by that profile alone; one that routes (`auto`) by all of them."""
    from spec import Registry

    full = default_registry()
    fewer = Registry([p for p in full if p.ref != "es_boe@1.0"])
    assert (
        Extraction(corpus, workspace="ws", registry=full).generation
        == Extraction(corpus, workspace="ws", registry=fewer).generation
    )

    routed = corpus.model_copy(deep=True)
    routed.extract.profile = "auto"
    assert (
        Extraction(routed, workspace="ws", registry=full).generation
        != Extraction(routed, workspace="ws", registry=fewer).generation
    )


def test_a_document_done_in_another_generation_is_extracted_again(
    corpus: CorpusSpec, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """! The ledger is keyed by document, the corpus is read by generation. Skipping a
    key finished in a superseded generation left fr_legi's new one with 3 documents of
    121,463, and the build queued 6 chunks for embedding (2026-11-29)."""
    import extract.run as extract_run

    workspace = tmp_path / "ws"
    first = Extraction(corpus, workspace=workspace)
    first.run()
    old = first.generation

    # The canon version moves the generation and leaves every document's key alone.
    monkeypatch.setattr(extract_run, "CANON_VERSION", "test-next")
    second = Extraction(corpus, workspace=workspace)
    report = second.run()

    assert old != second.generation
    assert report.extracted == 5
    assert report.skipped_done == 0
    assert len(list(iter_canon(workspace, "fixture", second.generation))) == 5
    # And a third run in the same generation resumes as before.
    assert Extraction(corpus, workspace=workspace).run().skipped_done == 5


def test_a_document_that_states_it_holds_nothing_is_empty_under_its_generation(
    corpus: CorpusSpec, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from extract.base import ExtractionEmpty
    from extract.run import of_generation

    extraction = Extraction(corpus, workspace=tmp_path / "ws")
    original = extraction.extractors["text"].extract

    def repealed(path: Path, **kw: object):  # noqa: ANN202
        if path.name == "perbup_3.md":
            raise ExtractionEmpty(f"{path.name}: not in force")
        return original(path, **kw)  # type: ignore[arg-type]

    monkeypatch.setattr(extraction.extractors["text"], "extract", repealed)
    report = extraction.run()
    assert report.extracted == 4 and report.empty == 1 and report.failed == 0

    with Ledger(tmp_path / "ws" / "state" / "fixture" / "ledger.db") as ledger:
        (entry,) = ledger.failures(STAGE)
    assert entry.status.value == "empty"
    assert of_generation(entry.shard, "fixture", extraction.generation)
    assert not of_generation(entry.shard, "fixture", "another-generation")


def test_a_text_file_is_probed_without_the_pdf_lock(corpus: CorpusSpec, tmp_path: Path) -> None:
    """! The pymupdf lock is for PDFs: held for every file, it made a resumed build probe
    1.19M finished XML files one at a time (fr_juri, 2026-12-06)."""
    import threading

    from extract.native import PYMUPDF

    files, _ = scan(Path(corpus.sources.root), corpus.sources.include)
    held, release = threading.Event(), threading.Event()
    results: list[object] = []

    def hold() -> None:
        with PYMUPDF:
            held.set()
            release.wait(30)

    def work() -> None:
        run = Extraction(corpus, workspace=tmp_path / "ws")
        results.append(run.process(files[0], Path(corpus.sources.root), corpus_hash="x"))

    holder = threading.Thread(target=hold)
    holder.start()
    held.wait(5)
    worker = threading.Thread(target=work)
    worker.start()
    worker.join(10)
    finished = not worker.is_alive()
    release.set()
    holder.join()
    worker.join()
    assert finished, "probing a text file waited on the PDF lock"


def _canon(workspace: Path) -> tuple[list[str], list[str]]:
    gen = next((workspace / "canon" / "fixture").iterdir())
    files = sorted(gen.glob("part-*.parquet"))
    docs = [d.source.path for d in iter_canon(workspace, "fixture")]
    return [f.name for f in files], docs


def test_extract_workers_write_the_same_shards_whatever_their_number(
    corpus: CorpusSpec, tmp_path: Path
) -> None:
    """! Workers read a batch of files and seal shards named after it (`CLAUDE.md` §5.21):
    batches follow the file list, so one worker and three write the same files."""
    small = corpus.model_copy(deep=True)
    small.extract.batch_files = 2
    many = small.model_copy(deep=True)
    many.extract.workers = 3
    one_report, many_report = run(small, tmp_path / "one"), run(many, tmp_path / "many")

    assert (one_report.extracted, many_report.extracted) == (5, 5)
    assert many_report.shards == 3
    names, docs = _canon(tmp_path / "many")
    assert (names, docs) == _canon(tmp_path / "one")
    assert names == [
        "part-00000-00000.parquet",
        "part-00001-00000.parquet",
        "part-00002-00000.parquet",
    ]


def test_identical_bytes_far_apart_are_one_document_in_parallel(
    corpus: CorpusSpec, tmp_path: Path
) -> None:
    """A copy goes into its original's batch, so the duplicate check sees both."""
    root = Path(corpus.sources.root)
    (root / "zz_copy_of_1.md").write_bytes((root / "perbup_1.md").read_bytes())
    parallel = corpus.model_copy(deep=True)
    parallel.extract.batch_files = 1
    parallel.extract.workers = 3
    report = run(parallel, tmp_path / "ws")
    assert (report.considered, report.extracted, report.duplicates) == (6, 5, 1)
    _, docs = _canon(tmp_path / "ws")
    assert sorted(Path(d).name for d in docs) == [f"perbup_{n}.md" for n in range(1, 6)]
