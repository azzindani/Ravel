"""`ravel publish-card`: only the card goes up, and it must read back identical."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli import app

# The samples job installs no publishing extra; this test needs the client to patch it.
huggingface_hub = pytest.importorskip("huggingface_hub")


@pytest.fixture
def hub(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, bytes]:
    store = {"Azzindani/X_LAWS_2612": b"old card\n"}
    monkeypatch.chdir(tmp_path)
    (tmp_path / "datasets").mkdir()

    def download(repo: str, filename: str, **_: object) -> str:
        path = tmp_path / "hub" / repo.replace("/", "_")
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(store[repo])
        return str(path)

    class Api:
        def upload_file(self, *, path_or_fileobj: bytes, repo_id: str, **_: object) -> None:
            store[repo_id] = path_or_fileobj

    monkeypatch.setattr(huggingface_hub, "hf_hub_download", download)
    monkeypatch.setattr(huggingface_hub, "HfApi", Api)
    return store


def test_a_changed_card_is_uploaded_and_read_back(hub: dict[str, bytes]) -> None:
    Path("datasets/X_LAWS_2612.md").write_bytes(b"# new card\r\n")
    result = CliRunner().invoke(app, ["publish-card", "Azzindani/X_LAWS_2612"])
    assert result.exit_code == 0, result.output
    assert hub["Azzindani/X_LAWS_2612"] == b"# new card\n"
    assert "card updated" in result.output


def test_an_unchanged_card_is_skipped_and_dry_run_uploads_nothing(
    hub: dict[str, bytes],
) -> None:
    Path("datasets/X_LAWS_2612.md").write_bytes(b"old card\n")
    result = CliRunner().invoke(app, ["publish-card", "Azzindani/X_LAWS_2612"])
    assert "unchanged" in result.output
    Path("datasets/X_LAWS_2612.md").write_bytes(b"other\n")
    result = CliRunner().invoke(app, ["publish-card", "Azzindani/X_LAWS_2612", "--dry-run"])
    assert "would change" in result.output
    assert hub["Azzindani/X_LAWS_2612"] == b"old card\n"


def test_a_repo_with_no_card_fails(hub: dict[str, bytes]) -> None:
    result = CliRunner().invoke(app, ["publish-card", "Azzindani/NONE_2612"])
    assert result.exit_code == 1
