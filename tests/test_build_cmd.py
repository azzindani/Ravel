"""`ravel build` and `ravel update`: every stage, in order, from what git holds.

The stages are replaced by recorders: each is tested on its own, and what is worth failing
on here is the order, and the steps that run only when asked for."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import typer

import cli

STAGES = (
    "sources_fetch",
    "extract",
    "chunk_cmd",
    "signals_cmd",
    "sparse_cmd",
    "verify_backend_apart",
    "embed_cmd",
    "bundle_build",
    "load_cmd",
)


@pytest.fixture(autouse=True)
def key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EMBED_API_KEY", "local")


@pytest.fixture
def ran(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, dict[str, Any]]]:
    calls: list[tuple[str, dict[str, Any]]] = []
    for name in STAGES:

        def record(*args: Any, _name: str = name, **kwargs: Any) -> None:
            calls.append((_name, kwargs))

        monkeypatch.setattr(cli, name, record)
    return calls


def test_a_build_runs_every_stage_from_the_publisher(
    ran: list[tuple[str, dict[str, Any]]], tmp_path: Path
) -> None:
    cli.build_cmd("ca_laws", tmp_path / "bundle", workspace=tmp_path / "ws")
    assert [name for name, _ in ran] == [
        "sources_fetch",
        "extract",
        "chunk_cmd",
        "signals_cmd",
        "sparse_cmd",
        "embed_cmd",
        "bundle_build",
    ]
    # ! A first build fits its own vocabulary and reuses nothing.
    assert dict(ran)["sparse_cmd"].get("vocab") is None
    assert not dict(ran)["embed_cmd"].get("reuse")


def test_an_endpoint_is_verified_before_anything_is_embedded_through_it(
    ran: list[tuple[str, dict[str, Any]]], tmp_path: Path
) -> None:
    cli.build_cmd(
        "ca_laws",
        tmp_path / "bundle",
        workspace=tmp_path / "ws",
        fetch=False,
        base_url="http://localhost:8000/v1",
        dsn="postgresql://x",
    )
    names = [name for name, _ in ran]
    assert "sources_fetch" not in names
    assert names.index("verify_backend_apart") < names.index("embed_cmd")
    assert names[-1] == "load_cmd" and dict(ran)["load_cmd"]["replace"] is True
    # ! The bundle's canary is embedded by the same endpoint, ✗ a second, in-process copy of
    # the model beside it on the one GPU.
    assert dict(ran)["bundle_build"]["base_url"] == "http://localhost:8000/v1"


def _passed_check(ws: Path, corpus_id: str, **changes: Any) -> None:
    import json

    from spec import CorpusSpec

    spec = CorpusSpec.find("ca_laws")
    assert spec.embed is not None
    note = {
        "base_url": "http://localhost:8000/v1",
        "server": cli._server_identity(),
        "model": spec.embed.model,
        "chunks": "abc",
        "worst_cosine": 0.99999,
        "at": 1796566203.0,
        **changes,
    }
    (ws / "state" / corpus_id).mkdir(parents=True)
    (ws / "state" / corpus_id / "verify-backend.json").write_text(json.dumps(note))


def test_skip_verify_takes_another_corpus_check_on_the_same_endpoint_and_model(
    ran: list[tuple[str, dict[str, Any]]], tmp_path: Path
) -> None:
    """! The check proves the endpoint, and a CPU-bound rerun per corpus starved the search
    engine's embedder for ~15 minutes (2026-12-13). It is taken, recorded with its source."""
    import json

    ws = tmp_path / "ws"
    _passed_check(ws, "de_gii")
    cli.build_cmd(
        "ca_laws",
        tmp_path / "bundle",
        workspace=ws,
        fetch=False,
        base_url="http://localhost:8000/v1",
        skip_verify=True,
    )
    assert "verify_backend_apart" not in [name for name, _ in ran]
    mine = json.loads((ws / "state" / "ca_laws" / "verify-backend.json").read_text())
    assert mine["from"] == "de_gii"


@pytest.mark.parametrize(
    "changes",
    [{"model": "another/model"}, {"base_url": "http://elsewhere/v1"}, {"server": "0" * 16}],
)
def test_skip_verify_checks_as_usual_when_no_check_matches(
    ran: list[tuple[str, dict[str, Any]]], tmp_path: Path, changes: dict[str, str]
) -> None:
    ws = tmp_path / "ws"
    _passed_check(ws, "de_gii", **changes)
    cli.build_cmd(
        "ca_laws",
        tmp_path / "bundle",
        workspace=ws,
        fetch=False,
        base_url="http://localhost:8000/v1",
        skip_verify=True,
    )
    assert "verify_backend_apart" in [name for name, _ in ran]
    assert not (ws / "state" / "ca_laws" / "verify-backend.json").exists()


def test_a_corpus_with_no_signals_skips_the_stage_and_is_still_embedded(
    ran: list[tuple[str, dict[str, Any]]], tmp_path: Path
) -> None:
    cli.build_cmd(
        "id_reg_markdown", tmp_path / "bundle", workspace=tmp_path / "ws", fetch=False
    )
    names = [name for name, _ in ran]
    assert "signals_cmd" not in names
    assert names[-3:] == ["sparse_cmd", "embed_cmd", "bundle_build"]


def test_a_build_through_an_endpoint_without_its_key_stops_before_any_stage(
    ran: list[tuple[str, dict[str, Any]]], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """! ✗ an hour of extract, chunk and signals first: the key is read at the endpoint
    check, the last step before the queue (Austria, 2026-12-05)."""
    monkeypatch.delenv("EMBED_API_KEY")
    for queue in (False, True):
        with pytest.raises(typer.Exit):
            cli.build_cmd(
                "ca_laws",
                tmp_path / "bundle",
                workspace=tmp_path / "ws",
                fetch=False,
                base_url="http://localhost:8000/v1",
                queue=queue,
            )
    assert ran == []


def test_a_sealed_bundle_is_never_built_over(
    ran: list[tuple[str, dict[str, Any]]], tmp_path: Path
) -> None:
    (tmp_path / "bundle").mkdir()
    with pytest.raises(typer.Exit):
        cli.build_cmd("ca_laws", tmp_path / "bundle", workspace=tmp_path / "ws")
    assert ran == []


def test_publish_takes_its_card_from_git_and_stages_it_beside_the_data(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    exported: list[Path] = []

    def export(corpus_id: str, out_dir: Path, **kwargs: Any) -> None:
        (out_dir / "data").mkdir(parents=True)
        exported.append(out_dir)

    monkeypatch.setattr(cli, "export_cmd", export)
    card = tmp_path / "X_2611.md"
    card.write_text("# X", encoding="utf-8")
    cli.publish_cmd("ca_laws", "Owner/X_2611", workspace=tmp_path, card=card, dry_run=True)
    assert exported == [tmp_path / "publish" / "X_2611"]
    assert (exported[0] / "README.md").read_text(encoding="utf-8") == "# X"


def test_publish_reuse_staged_uploads_the_export_left_without_exporting_again(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(cli, "export_cmd", lambda *a, **k: pytest.fail("exported again"))
    staged = tmp_path / "publish" / "X_2611"
    (staged / "data").mkdir(parents=True)
    (staged / "sources").mkdir()
    (staged / "data" / "train-0.parquet").write_bytes(b"kept")
    card = tmp_path / "X_2611.md"
    card.write_text("# X, edited", encoding="utf-8")
    cli.publish_cmd(
        "ca_laws",
        "Owner/X_2611",
        workspace=tmp_path,
        card=card,
        dry_run=True,
        reuse_staged=True,
    )
    assert (staged / "data" / "train-0.parquet").read_bytes() == b"kept"
    assert (staged / "README.md").read_text(encoding="utf-8") == "# X, edited"


def test_publish_reuse_staged_without_a_finished_export_is_refused(tmp_path: Path) -> None:
    card = tmp_path / "X_2611.md"
    card.write_text("# X", encoding="utf-8")
    (tmp_path / "publish" / "X_2611" / "data").mkdir(parents=True)
    with pytest.raises(typer.Exit):
        cli.publish_cmd(
            "ca_laws",
            "Owner/X_2611",
            workspace=tmp_path,
            card=card,
            dry_run=True,
            reuse_staged=True,
        )


def test_publish_without_a_card_in_git_is_refused(tmp_path: Path) -> None:
    with pytest.raises(typer.Exit):
        cli.publish_cmd("ca_laws", "Owner/NO_CARD_2611", workspace=tmp_path, dry_run=True)


def test_build_queue_saves_the_cpu_stages_and_queues_the_rest(
    ran: list[tuple[str, dict[str, Any]]], tmp_path: Path
) -> None:
    from runtime.embed_queue import Queue

    ws = tmp_path / "ws"
    cli.build_cmd(
        "ca_laws",
        tmp_path / "bundle",
        workspace=ws,
        fetch=False,
        base_url="http://localhost:8000/v1",
        queue=True,
    )
    # ! It joins the queue verified: the check runs on the CPU before the corpus is queued.
    assert [name for name, _ in ran] == [
        "extract",
        "chunk_cmd",
        "signals_cmd",
        "sparse_cmd",
        "verify_backend_apart",
    ]
    [entry] = Queue(ws).ready()
    assert entry.corpus == "ca_laws"
    assert entry.args["base_url"] == "http://localhost:8000/v1"

    ran.clear()
    cli.queue_run(workspace=ws)
    assert [name for name, _ in ran] == ["verify_backend_apart", "embed_cmd", "bundle_build"]
    assert dict(ran)["embed_cmd"]["wait"] is True
    assert dict(ran)["bundle_build"]["base_url"] == "http://localhost:8000/v1"
    assert Queue(ws).ready() == [] and len(Queue(ws).finished("done")) == 1


def test_a_corpus_already_queued_is_not_queued_again(
    ran: list[tuple[str, dict[str, Any]]], tmp_path: Path
) -> None:
    ws = tmp_path / "ws"
    cli.build_cmd("ca_laws", tmp_path / "b1", workspace=ws, fetch=False, queue=True)
    with pytest.raises(typer.Exit):
        cli.build_cmd("ca_laws", tmp_path / "b2", workspace=ws, fetch=False, queue=True)


def test_an_embed_beside_a_running_one_is_refused() -> None:
    hold = subprocess.Popen(
        [
            sys.executable,
            "-c",
            "import sys\nfrom runtime.embed_queue import embed_lock\n"
            "with embed_lock('embed es_boe'):\n    print('held', flush=True)\n"
            "    sys.stdin.read()\n",
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert hold.stdout is not None and hold.stdout.readline().strip() == "held"
        with pytest.raises(typer.Exit), cli._embed_slot("embed eu_lex", wait=False):
            pass
    finally:
        hold.communicate("")
    with cli._embed_slot("embed eu_lex", wait=False):
        pass
