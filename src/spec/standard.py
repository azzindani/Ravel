"""The chunking and embedding standard (`registry/standard.yaml`, `STANDARD.md`).

A corpus is chunked and embedded to one standard. The values are data in the registry;
this module reads them and refuses a config that is not them, so a build cannot drift
from the standard by a corpus file or profile that states nothing, or names a profile
that does not exist yet.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

import yaml

from spec.loader import registry_root

FILE = "standard.yaml"


class StandardError(ValueError):
    """A corpus would be chunked or embedded to something other than the standard."""


@dataclass(frozen=True, slots=True)
class Standard:
    max_tokens: int
    min_tokens: int
    overlap_tokens: int
    embed_max_length: int

    def check_chunk(self, config: Any, *, where: str) -> None:
        """Refuse a chunk config whose budget is not the standard's."""
        got = (config.max_tokens, config.min_tokens, config.overlap_tokens)
        want = (self.max_tokens, self.min_tokens, self.overlap_tokens)
        if got != want:
            raise StandardError(
                f"{where}: chunks to max/min/overlap {got}, the standard is {want} "
                f"(registry/{FILE}, docs/pipeline/STANDARD.md §2)"
            )


@cache
def _load(path: Path) -> Standard:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    chunk, embed = raw["chunk"], raw["embed"]
    return Standard(
        max_tokens=int(chunk["max_tokens"]),
        min_tokens=int(chunk["min_tokens"]),
        overlap_tokens=int(chunk["overlap_tokens"]),
        embed_max_length=int(embed["max_length"]),
    )


def standard(root: Path | str | None = None) -> Standard:
    return _load(registry_root(root) / FILE)
