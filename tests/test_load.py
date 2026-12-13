"""The load gate: seven checks, and a plan that can be read before it runs.

    Fail any check → load nothing. Partial loads are the worst outcome, because the
    resulting corpus looks fine.  — `BUNDLE.md` §5

Every check below is tested in the direction that matters: **capable of failing**. A gate
that only ever goes green is the defect `embed/preflight.py` shipped with on its first
day, when its own test passed the same embedder as both build and query side and reported
three green checks against cosine 1.000000 (`CLAUDE.md` §15).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pytest

from bundle import BundleLayoutError, BundleManifest, BundleWriter, read_bundle, write_vectors
from chunk.models import Chunk
from chunk.store import write_chunks
from embed import spec_for
from load import Status, copy_from, load_plan, preflight, quote_literal
from load.plan import _merge, _tsv_step

DIM = 8


def _chunks(n: int) -> list[Chunk]:
    return [
        Chunk(
            id=f"c{i}",
            doc_id="d0",
            body=f"Pasal {i + 1} memuat ketentuan umum.",
            token_count=5,
            source_title="Peraturan Bupati Nomor 5 Tahun 2020",
            source_url="https://peraturan.go.id/id/perbup-5-2020",
            source_sha256="b" * 64,
            chunker="unit",
            chunker_version="1.0",
            config_hash="h",
        )
        for i in range(n)
    ]


@pytest.fixture
def built(tmp_path: Path) -> tuple[Path, np.ndarray]:
    """A small, complete, sealed bundle — the thing every check is run against."""
    manifest = BundleManifest(
        corpus_id="id_legal",
        run_id="r1",
        chunk_count=3,
        source_manifest_sha256="a" * 64,
        dense=spec_for(dim=DIM, id="q"),
        chunker="unit",
        chunker_version="1.0",
        text_search_config="indonesian",
    )
    writer = BundleWriter(root=tmp_path / "v1", manifest=manifest)
    rows = write_chunks(_chunks(3), str(writer.shard_path("chunks", 0)))
    writer.record("chunks/part-00000.parquet", rows)

    matrix = np.random.default_rng(0).normal(size=(3, DIM)).astype(np.float32)
    rows = write_vectors(writer.shard_path("vectors", 0), ["c0", "c1", "c2"], matrix, dim=DIM)
    writer.record("vectors/part-00000.parquet", rows)
    writer.write_reference(matrix[0], "Pasal 1")
    writer.write_failed([])
    writer.seal(clustering={"algo": "kmeans/cosine", "k": 2, "generation": 1})
    return writer.root, matrix


def green(root: Path, vector: np.ndarray, **over: object):
    kwargs: dict[str, object] = {
        "target_dim": DIM,
        "deployment": spec_for(dim=DIM, id="q"),
        "query_vector": vector.tolist(),
        "free_bytes": 10**12,
    }
    return preflight(root, **(kwargs | over))  # type: ignore[arg-type]


def named(report, name: str):
    return next(c for c in report.checks if c.name == name)


# -- the happy path, and the gate's own honesty ------------------------------------------


def test_a_complete_bundle_passes_every_check(built) -> None:
    root, matrix = built

    report = green(root, matrix[0])

    assert report.passed(), report.describe()
    assert not report.skipped


def test_a_check_that_could_not_run_is_skipped_not_passed(built) -> None:
    """! The rule most likely to be eroded in a hurry. A preflight that goes green on a
    laptop with none of its inputs available is worse than no preflight — it is one
    somebody trusts."""
    root, _ = built

    report = green(root, np.zeros(DIM), query_vector=None, free_bytes=None)

    assert {c.name for c in report.skipped} == {"canary", "disk"}
    assert not report.passed()
    assert report.passed(allow_skipped=True)


def test_a_failing_report_refuses_to_load_and_says_so(built) -> None:
    root, _ = built

    report = green(root, np.zeros(DIM), target_dim=1024)

    with pytest.raises(BundleLayoutError, match="nothing was loaded"):
        report.raise_for_status()


def test_a_directory_without_a_manifest_is_not_a_bundle(tmp_path: Path) -> None:
    report = preflight(tmp_path)

    assert not report.passed()
    assert "unsealed build directory" in named(report, "manifest").detail


# -- 1. dimension · 2. consistency · 3. canary ---------------------------------------------


def test_a_width_mismatch_names_both_widths(built) -> None:
    root, matrix = built

    check = named(green(root, matrix[0], target_dim=1024), "dimension")

    assert check.status is Status.FAIL
    assert "8-dimensional" in check.detail and "1024" in check.detail


def test_consistency_names_the_field_that_moved(built) -> None:
    """! Field by field, not by fingerprint. "Manifest mismatch" sends someone to diff two
    JSON blobs; "padding_side: bundle=left deployment=right" is the answer."""
    from embed import PaddingSide

    root, matrix = built
    drifted = spec_for(dim=DIM, id="q", padding_side=PaddingSide.RIGHT)

    check = named(green(root, matrix[0], deployment=drifted), "consistency")

    assert check.status is Status.FAIL
    assert "padding_side" in check.detail


def test_the_canary_fails_when_the_query_embedder_is_a_different_model(built) -> None:
    """! The one check that tests the live system rather than a recorded claim, and the
    one that catches what a manifest cannot describe: a quantised checkpoint, a different
    pooling implementation, a tokenizer that loaded with the other padding side."""
    root, matrix = built
    elsewhere = np.random.default_rng(99).normal(size=DIM)

    check = named(green(root, matrix[0], query_vector=elsewhere.tolist()), "canary")

    assert check.status is Status.FAIL
    assert "quietly worse" in check.detail


def test_the_canary_fails_when_the_reference_is_missing(built) -> None:
    root, matrix = built
    (root / "reference.npy").unlink()

    check = named(green(root, matrix[0]), "canary")

    assert check.status is Status.FAIL
    assert "only trusted" in check.detail


# -- 4. completeness ------------------------------------------------------------------------


def test_a_bundle_short_of_its_claimed_chunks_is_refused(built) -> None:
    """! "A bundle missing 400 documents must not load silently." The incumbent's
    extraction produced 994,602 records against a 748,558-row corpus and nothing recorded
    what happened to the missing quarter."""
    root, matrix = built
    document = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    document["chunk_count"] = 748_558
    (root / "manifest.json").write_text(json.dumps(document), encoding="utf-8")

    check = named(green(root, matrix[0]), "completeness")

    assert check.status is Status.FAIL
    assert "748,558" in check.detail


def test_failures_beyond_the_corpus_tolerance_are_refused(built) -> None:
    root, matrix = built
    document = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    document["inventory"]["counts"]["failed.jsonl"] = 400
    (root / "manifest.json").write_text(json.dumps(document), encoding="utf-8")

    check = named(green(root, matrix[0], failure_tolerance=0.01), "completeness")

    assert check.status is Status.FAIL
    assert "400" in check.detail


def test_a_tolerated_failure_rate_passes(built) -> None:
    root, matrix = built
    document = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    document["inventory"]["counts"]["failed.jsonl"] = 1
    (root / "manifest.json").write_text(json.dumps(document), encoding="utf-8")

    assert named(green(root, matrix[0], failure_tolerance=0.5), "completeness").ok


def test_the_failure_share_is_of_documents_not_of_chunks(built) -> None:
    """25 failures among 45,204 documents is 0.055%, however many chunks they hold.

    The share used to divide by chunks plus failures, so a corpus of many small chunks
    looked far healthier than it was, and a tolerance set in documents meant nothing.
    """
    root, matrix = built
    document = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    counts = document["inventory"]["counts"]
    counts["failed.jsonl"] = 500
    counts["doc_status.parquet"] = 1_000

    # 500 of 1,500 documents is a third; as a share of this bundle's few chunks it would
    # be far smaller, which is the error.
    (root / "manifest.json").write_text(json.dumps(document), encoding="utf-8")
    refused = named(green(root, matrix[0], failure_tolerance=0.02), "completeness")
    assert refused.status is Status.FAIL
    assert "of 1,500 documents" in refused.detail

    counts["failed.jsonl"] = 25
    counts["doc_status.parquet"] = 45_179
    (root / "manifest.json").write_text(json.dumps(document), encoding="utf-8")
    assert named(green(root, matrix[0], failure_tolerance=0.02), "completeness").ok
    assert named(green(root, matrix[0], failure_tolerance=0.0), "completeness").status is (
        Status.FAIL
    )


# -- 5. checksums ---------------------------------------------------------------------------


def test_an_altered_shard_is_caught(built) -> None:
    root, matrix = built
    target = root / "chunks" / "part-00000.parquet"
    target.write_bytes(target.read_bytes() + b"\x00")

    check = named(green(root, matrix[0]), "checksums")

    assert check.status is Status.FAIL
    assert "missing or altered" in check.detail


def test_a_shard_the_inventory_does_not_mention_is_caught(built) -> None:
    """! The two-generations bug. A re-run that appended shards beside stale ones loads
    both, nothing raises, and the corpus is silently larger than it should be."""
    root, matrix = built
    (root / "chunks" / "part-00001.parquet").write_bytes(b"stale generation")

    check = named(green(root, matrix[0]), "checksums")

    assert check.status is Status.FAIL
    assert "not in the inventory" in check.detail


# -- 6. disk · 7. provenance -------------------------------------------------------------------


def test_insufficient_disk_fails_before_the_copy_rather_than_during_it(built) -> None:
    """At ~0.8TB for 100M rows, running out mid-`COPY` rolls back after hours and leaves
    the disk still full."""
    root, matrix = built

    check = named(green(root, matrix[0], free_bytes=1024), "disk")

    assert check.status is Status.FAIL
    assert "projected load needs" in check.detail


def test_a_provenance_incomplete_bundle_fails_by_default(built, tmp_path: Path) -> None:
    """! The incumbent has no `source_url` on 100% of its rows and is worth loading as a
    scored baseline — flagged, never dressed up as verifiable."""
    root, matrix = built
    document = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    document["provenance_complete"] = False
    (root / "manifest.json").write_text(json.dumps(document), encoding="utf-8")

    assert named(green(root, matrix[0]), "provenance").status is Status.FAIL


def test_loading_it_anyway_downgrades_to_skipped_not_to_passed(built) -> None:
    """! The operator made a choice and the report keeps saying so: a bundle loaded under
    `allow_incomplete_provenance` still cannot report a clean preflight."""
    root, matrix = built
    document = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    document["provenance_complete"] = False
    (root / "manifest.json").write_text(json.dumps(document), encoding="utf-8")

    report = green(root, matrix[0], allow_incomplete_provenance=True)

    assert named(report, "provenance").status is Status.SKIPPED
    assert not report.passed()
    assert report.passed(allow_skipped=True)


# -- the plan ------------------------------------------------------------------------


def test_indexes_are_built_after_the_commit(built) -> None:
    """! `BUNDLE.md` §6. Index maintenance during `COPY` turns a 20-minute load into a
    six-hour one, and the ordering is structural here rather than remembered."""
    root, _ = built
    names = [s.name for s in load_plan(read_bundle(root), root)]

    assert names.index("indexes") > names.index("commit")
    assert (
        names.index("copy chunks") < names.index("build chunks") < names.index("verify counts")
    )


def test_the_count_check_happens_before_the_commit(built) -> None:
    """! A check that runs after the commit cannot honour "load nothing": by then the
    partial load exists and the only remedy is a truncate."""
    root, _ = built
    plan = load_plan(read_bundle(root), root)
    names = [s.name for s in plan]

    assert names.index("verify counts") < names.index("commit")
    assert next(s for s in plan if s.name == "verify counts").transactional
    assert not next(s for s in plan if s.name == "indexes").transactional


def test_vectors_are_merged_by_insert_rather_than_update(built) -> None:
    """A documented divergence from §6. An UPDATE over 100M rows writes a second version
    of every row and leaves the first as a dead tuple."""
    root, _ = built
    build = next(s for s in load_plan(read_bundle(root), root) if s.name == "build chunks")
    assert "CREATE TABLE chunks AS SELECT" in build.sql and "ANALYZE chunks_stage;" in build.sql
    assert "UPDATE" not in build.sql
    # A delta, or a bundle with an omni space, merges by INSERT as before.
    merge = _merge("c", with_vectors=True)
    assert "\nINSERT INTO chunks (" in merge and "UPDATE" not in merge


def test_every_copy_names_its_columns() -> None:
    """! Positional `COPY` binds by order, so adding a schema column silently shifts every
    value one place — a corpus that loads without error and is wrong in every field."""
    statement = copy_from("chunks", ("id", "body"), "chunks/part-00000.parquet")

    assert '"id", "body"' in statement


def test_a_copy_reads_from_stdin_not_from_a_parquet_path() -> None:
    """! Postgres `COPY` reads text, CSV or its own binary format from a server-side file.
    A bundle holds parquet, so `FROM '<path>.parquet'` is not a slow load — it is a format
    the server has no reader for, and the statement fails at the first shard.

    The file still has to be named somewhere a reader can see it, so it is a comment and a
    `Step.inputs` entry rather than part of the statement.
    """
    statement = copy_from("chunks", ("id",), "chunks/part-00000.parquet")

    assert "FROM STDIN" in statement
    assert "'chunks/part-00000.parquet'" not in statement
    assert "-- from chunks/part-00000.parquet" in statement


def test_identifiers_and_literals_are_quoted() -> None:
    """The values come from a reviewed YAML file in git, and that is still not a reason to
    interpolate them raw."""
    assert quote_literal("O'Brien") == "'O''Brien'"
    assert quote_literal(None) == "NULL"
    assert quote_literal(True) == "TRUE"


def test_the_stamped_recipe_carries_the_fields_corpus_meta_was_missing(built) -> None:
    """`padding_side` and the three instruction columns — the two places Ravel's manifest
    is deliberately stricter than the table it was modelled on."""
    root, _ = built
    stamp = next(s for s in load_plan(read_bundle(root), root) if s.name == "stamp corpus_meta")

    for column in (
        "dense_padding_side",
        "dense_instruction_style",
        "dense_doc_instruction",
        "dense_query_instruction",
        "manifest_sha256",
    ):
        assert f'"{column}"' in stamp.sql


def test_a_text_only_bundle_plans_a_load_without_vectors(tmp_path: Path) -> None:
    manifest = BundleManifest(
        corpus_id="text_only",
        run_id="r1",
        chunk_count=2,
        source_manifest_sha256="a" * 64,
        dense=spec_for(dim=DIM, id="q"),
    )
    writer = BundleWriter(root=tmp_path / "v1", manifest=manifest)
    rows = write_chunks(_chunks(2), str(writer.shard_path("chunks", 0)))
    writer.record("chunks/part-00000.parquet", rows)
    writer.write_failed([])
    writer.seal()

    names = [s.name for s in load_plan(read_bundle(writer.root), writer.root)]

    assert "copy vectors" not in names
    assert "merge" in names


# -- the machine-readable report -----------------------------------------------------


def test_the_json_report_survives_a_narrow_terminal(built, tmp_path: Path) -> None:
    """! The defect this exists for. CI grepped the *rendered* report for a phrase and
    went red while the command was behaving correctly: rich reflows prose to the terminal
    width, and at the runner's 80 columns the line broke between "build" and "directory".

    Anything that acts on a preflight result reads `--json`, which no renderer touches.
    """
    import json as json_module
    import subprocess
    import sys as sys_module

    empty = tmp_path / "not-a-bundle"
    empty.mkdir()
    result = subprocess.run(
        [sys_module.executable, "-m", "cli", "bundle", "verify", str(empty), "--json"],
        capture_output=True,
        text=True,
        env={
            **os.environ,
            "COLUMNS": "40",
            "PYTHONPATH": str(Path(__file__).parents[1] / "src"),
        },
    )

    report = json_module.loads(result.stdout)

    assert result.returncode == 1
    assert report["passed"] is False
    assert report["failed"] == ["manifest"]
    assert "unsealed build directory" in report["checks"][0]["detail"], (
        "the message is intact in JSON however narrow the terminal is"
    )


def test_a_bundle_without_a_vocabulary_stamps_null_not_an_empty_object(built) -> None:
    """! The distinction the engine acts on. NULL is "not recorded" -- the engine falls
    back to its built-in tables AND REPORTS that it did -- while `{}` claims the corpus
    declares no hierarchy, which is a claim no profile made."""
    root, _ = built
    stamp = next(s for s in load_plan(read_bundle(root), root) if s.name == "stamp corpus_meta")

    assert '"scoring_vocabulary"' in stamp.sql
    assert "NULL" in stamp.sql


def test_a_bundle_with_a_vocabulary_stamps_it_as_json(tmp_path: Path) -> None:
    """The whole point of the column: the engine stops carrying its own copy."""
    from spec import Registry

    vocabulary = Registry.load().get("id_regulation").spec.scoring_vocabulary
    manifest = BundleManifest(
        corpus_id="v",
        run_id="r",
        chunk_count=0,
        source_manifest_sha256="a" * 64,
        dense=spec_for(dim=4, id="h"),
        scoring_vocabulary=vocabulary,
    )
    root = tmp_path / "v1"
    BundleWriter(root=root, manifest=manifest).seal()
    stamp = next(s for s in load_plan(read_bundle(root), root) if s.name == "stamp corpus_meta")

    assert "UNDANG-UNDANG" in stamp.sql
    assert "LAMPIRAN" in stamp.sql


# -- relation sidecars ---------------------------------------------------------------


def test_the_relation_columns_are_the_writers(tmp_path: Path) -> None:
    """! The loader's column list and the file's columns are two copies of one fact. A
    column added to one and not the other loads a shifted corpus or fails in a database."""
    from bundle.writer import RELATION_SCHEMA, STATUS_SCHEMA
    from load.plan import RELATION_COLUMNS, STATUS_COLUMNS

    assert tuple(RELATION_SCHEMA.names) == RELATION_COLUMNS
    assert tuple(STATUS_SCHEMA.names) == STATUS_COLUMNS


def test_a_bundle_with_relations_plans_stage_copy_merge_and_drop(tmp_path: Path) -> None:
    from bundle import write_doc_status, write_relations

    manifest = BundleManifest(
        corpus_id="with_relations",
        run_id="r1",
        chunk_count=2,
        source_manifest_sha256="a" * 64,
        dense=spec_for(dim=DIM, id="q"),
    )
    writer = BundleWriter(root=tmp_path / "v1", manifest=manifest)
    writer.record(
        "chunks/part-00000.parquet",
        write_chunks(_chunks(2), str(writer.shard_path("chunks", 0))),
    )
    writer.record("relations.parquet", write_relations(writer.root / "relations.parquet", []))
    writer.record(
        "doc_status.parquet", write_doc_status(writer.root / "doc_status.parquet", [])
    )
    writer.write_failed([])
    writer.seal()

    plan = load_plan(read_bundle(writer.root), writer.root)
    names = [s.name for s in plan]

    assert names.index("stage relations") < names.index("copy relations")
    assert names.index("copy relations") < names.index("merge relations")
    assert names.index("copy doc_status") < names.index("merge doc_status")
    assert names.index("merge relations") < names.index("verify counts") < names.index("commit")
    merge = next(s for s in plan if s.name == "merge relations").sql
    assert "'with_relations'" in merge  # corpus_id is assigned here, not by the file
    assert "relations_stage" in next(s for s in plan if s.name == "drop staging").sql


def test_a_bundle_without_relations_plans_none(built) -> None:
    root, _ = built
    names = [s.name for s in load_plan(read_bundle(root), root)]

    assert not [n for n in names if "relations" in n or "doc_status" in n or "quality" in n]


def test_the_schema_declares_the_sidecars_and_indexes_them_after_the_load(built) -> None:
    root, _ = built
    schema = (root / "schema.sql").read_text(encoding="utf-8")
    indexes = (root / "indexes.sql").read_text(encoding="utf-8")

    assert "CREATE TABLE IF NOT EXISTS doc_relations" in schema
    assert "CREATE TABLE IF NOT EXISTS doc_status" in schema
    assert "doc_relations_target_idx" in indexes
    assert "doc_relations_target_idx" not in schema


# -- quality sidecar -----------------------------------------------------------------


def test_the_quality_columns_are_the_writers() -> None:
    from bundle.writer import QUALITY_SCHEMA
    from load.plan import QUALITY_COLUMNS

    assert tuple(QUALITY_SCHEMA.names) == QUALITY_COLUMNS


def test_a_bundle_with_quality_plans_stage_copy_merge_and_drop(tmp_path: Path) -> None:
    from bundle import write_doc_quality

    manifest = BundleManifest(
        corpus_id="with_quality",
        run_id="r1",
        chunk_count=2,
        source_manifest_sha256="a" * 64,
        dense=spec_for(dim=DIM, id="q"),
    )
    writer = BundleWriter(root=tmp_path / "v1", manifest=manifest)
    writer.record(
        "chunks/part-00000.parquet",
        write_chunks(_chunks(2), str(writer.shard_path("chunks", 0))),
    )
    writer.record(
        "doc_quality.parquet", write_doc_quality(writer.root / "doc_quality.parquet", [])
    )
    writer.write_failed([])
    writer.seal()

    plan = load_plan(read_bundle(writer.root), writer.root)
    names = [s.name for s in plan]

    assert names.index("stage quality") < names.index("copy doc_quality")
    assert names.index("copy doc_quality") < names.index("merge doc_quality")
    assert (
        names.index("merge doc_quality") < names.index("verify counts") < names.index("commit")
    )
    merge = next(s for s in plan if s.name == "merge doc_quality").sql
    assert "'with_quality'" in merge
    assert "quality_stage" in next(s for s in plan if s.name == "drop staging").sql
    apply = next(s for s in plan if s.name == "apply quality").sql
    assert "SET indexable = FALSE" in apply and "'with_quality'" in apply
    assert names.index("merge doc_quality") < names.index("apply quality")
    assert names.index("apply quality") < names.index("verify counts")


def test_the_schema_declares_doc_quality(built) -> None:
    root, _ = built
    assert "CREATE TABLE IF NOT EXISTS doc_quality" in (root / "schema.sql").read_text(
        encoding="utf-8"
    )


def test_a_bundle_with_a_reference_loads_it_as_the_corpus_canary(built) -> None:
    """The loader records the reference sentence and vector in the database, so the engine
    that serves the corpus can check its embedder against the recipe with that row alone."""
    root, _ = built
    for path in ("reference.txt", "reference.npy"):
        (root / path).unlink(missing_ok=True)
    assert not [s for s in load_plan(read_bundle(root), root) if s.name == "stamp canary"]

    (root / "reference.txt").write_text("Setiap orang wajib menaati hukum.", encoding="utf-8")
    np.save(root / "reference.npy", np.array([0.5, -0.25, 0.0], dtype=np.float32))
    plan = load_plan(read_bundle(root), root)
    step = next(s for s in plan if s.name == "stamp canary")
    assert "[0.5,-0.25,0]" in step.sql
    assert "Setiap orang wajib menaati hukum." in step.sql
    names = [s.name for s in plan]
    assert names.index("stamp corpus_meta") < names.index("stamp canary") < names.index("stage")


def test_a_placement_is_written_with_the_row_and_the_centroids_come_with_it(
    built, tmp_path
) -> None:
    """Cluster ids ride in the same merge as the rows: no UPDATE afterwards, and the
    centroids are inserted in the same transaction."""
    from load import Placement

    root, _ = built
    dim = int(read_bundle(root)["dense"]["dim"])
    placement = Placement(
        assignments=tmp_path / "placement.parquet",
        centroids=np.eye(3, dim, dtype=np.float32),
        row_counts=(2, 1, 0),
        generation=4,
    )
    plan = load_plan(read_bundle(root), root, placement=placement)
    names = [s.name for s in plan]
    assert names.index("copy placement") < names.index("build chunks") < names.index("clusters")
    build = next(s for s in plan if s.name == "build chunks").sql
    assert "pl.cluster_id" in build and "LEFT JOIN placement_stage" in build
    clusters = next(s for s in plan if s.name == "clusters").sql
    assert "INSERT INTO clusters" in clusters and "(0, " in clusters and ", 4)" in clusters
    assert "DROP TABLE placement_stage" in next(s for s in plan if s.name == "drop staging").sql
    plain = [s.name for s in load_plan(read_bundle(root), root)]
    assert "copy placement" not in plain and "clusters" not in plain


def test_a_placement_of_the_wrong_width_is_refused(built, tmp_path) -> None:
    from load import Placement

    root, _ = built
    dim = int(read_bundle(root)["dense"]["dim"])
    placement = Placement(
        assignments=tmp_path / "p.parquet",
        centroids=np.zeros((2, dim + 1), dtype=np.float32),
        row_counts=(1, 1),
    )
    with pytest.raises(ValueError, match="dimensional"):
        load_plan(read_bundle(root), root, placement=placement)


def test_place_assigns_every_chunk_to_one_cluster(built, tmp_path) -> None:
    import pyarrow.parquet as pq

    from db import place

    root, _ = built
    placement = place(root, tmp_path, rows_per_cluster=1)
    rows = pq.read_table(str(placement.assignments)).to_pylist()
    chunk_ids = {
        i
        for shard in sorted((root / "chunks").glob("part-*.parquet"))
        for i in pq.read_table(shard, columns=["id"]).column("id").to_pylist()
    }
    assert {r["chunk_id"] for r in rows} == chunk_ids
    assert sum(placement.row_counts) == len(rows)
    assert all(0 <= r["cluster_id"] < len(placement.row_counts) for r in rows)


def test_the_layout_is_built_from_the_staged_vectors_before_they_are_dropped(
    built, tmp_path
) -> None:
    """! `chunk_vectors` from `vectors_stage`, sorted by cluster, ✗ from `chunks.dense`, whose
    TOAST is one random read per vector in cluster order: 7,017 s for fr_jorf's 2.58M
    (2026-12-12). The staged vectors are inline so the sort carries them."""
    from load import Placement

    root, _ = built
    dim = int(read_bundle(root)["dense"]["dim"])
    placement = Placement(
        assignments=tmp_path / "placement.parquet",
        centroids=np.eye(3, dim, dtype=np.float32),
        row_counts=(2, 1, 0),
    )
    plan = load_plan(read_bundle(root), root, placement=placement)
    names = [s.name for s in plan]
    assert names.index("verify counts") < names.index("layout") < names.index("drop staging")
    layout = next(s for s in plan if s.name == "layout")
    assert layout.transactional, "in the transaction: no corpus without its layout"
    assert "FROM chunks c JOIN vectors_stage v" in layout.sql
    assert "ORDER BY c.cluster_id, c.id" in layout.sql and "SET STORAGE PLAIN" in layout.sql
    assert "(SELECT count(*) FROM corpus_meta) = 1" in layout.sql, "a shared schema: prepare"
    stage = next(s for s in plan if s.name == "stage").sql
    assert "ALTER TABLE vectors_stage ALTER COLUMN embedding SET STORAGE PLAIN" in stage
    # Without a placement there is no cluster to sort by, and a delta syncs the layout.
    assert "layout" not in [s.name for s in load_plan(read_bundle(root), root)]


def test_the_text_vectors_are_computed_in_parallel_before_the_merge(built) -> None:
    """! `tsv` is written by the load, ✗ GENERATED: a generated column is computed by the one
    backend doing the INSERT, 75% of de_gii's merge (2026-12-12). `CREATE TABLE AS` runs on
    the server's parallel workers."""
    root, _ = built
    document = read_bundle(root)
    plan = load_plan(document, root)
    names = [s.name for s in plan]
    # A full load computes `tsv` inside the one parallel build: no tsv_stage is written.
    assert "text vectors" not in names and "merge" not in names
    build = next(s for s in plan if s.name == "build chunks").sql
    assert "to_tsvector(" in build and "c.body)" in build
    assert "current_setting('max_parallel_workers')" in build, "the server's workers, not ours"
    assert "tsv_stage" not in next(s for s in plan if s.name == "drop staging").sql
    # The merge path (a delta, an omni space) keeps the parallel tsv_stage.
    assert "CREATE UNLOGGED TABLE tsv_stage AS" in _tsv_step("simple").sql
    merge = _merge("c", with_vectors=True)
    assert "JOIN tsv_stage t ON t.id = c.id" in merge and "t.tsv" in merge


def test_the_schema_leaves_tsv_to_the_load_and_gin_to_a_server_without_rum() -> None:
    from bundle.schema import render_indexes, render_schema
    from db.accelerate import OPTIONAL

    manifest = BundleManifest(
        corpus_id="t",
        run_id="r1",
        chunk_count=0,
        source_manifest_sha256="a" * 64,
        dense=spec_for(dim=DIM, id="q"),
        chunker="unit",
        chunker_version="1.0",
        text_search_config="indonesian",
    )
    assert "GENERATED" not in render_schema(manifest).split("tsv tsvector")[1].split(",")[0]
    assert "USING GIN (tsv)" not in render_indexes(manifest)
    text = dict(OPTIONAL)["text index (rum)"]
    assert "USING rum" in text[0] and "USING GIN (tsv)" in text[1], "GIN is RUM's fallback"
