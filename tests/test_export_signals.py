"""`ravel export` joins the signal sidecar only where the profile declares signals: a profile
that declares none has no sidecar (`ravel signals` refuses it), so it is never asked for."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

import bundle.dataset
import cli


class _Report:
    rows = shards = sources = 0
    columns: list[str] = []
    signals = vectors = None


def _asked(monkeypatch: pytest.MonkeyPatch, corpus_id: str, tmp_path: Path) -> bool:
    seen: dict[str, Any] = {}

    def export(*args: Any, **kwargs: Any) -> _Report:
        seen.update(kwargs)
        return _Report()

    monkeypatch.setattr(bundle.dataset, "export_dataset", export)
    cli.export_cmd(corpus_id, tmp_path / "out", workspace=tmp_path)
    return bool(seen["with_signals"])


def test_a_profile_without_signals_is_exported_without_a_sidecar(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    assert _asked(monkeypatch, "id_reg_markdown", tmp_path) is False


def test_a_profile_with_signals_still_joins_them(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    assert _asked(monkeypatch, "at_ris", tmp_path) is True
