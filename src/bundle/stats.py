"""What a sealed bundle holds, and whether its vectors still reproduce.

`ravel bundle stats` gives the numbers a dataset card states (`datasets/*.md`); `ravel
bundle recheck` re-embeds a random sample of rows from the profile's own text recipe and
compares them with the stored vectors (`ADDING_A_SOURCE.md` §12).

! Both read the bundle, ✗ the workspace: a card describes what was published, and the
workspace may have moved on since.
"""

from __future__ import annotations

import json
import random
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.parquet as pq

from bundle.relabel import _FIELDS as _TEXT_FIELDS
from bundle.relabel import REPRODUCE, Embed, _chunk_shards, _cos, _texts, _vectors
from spec import Profile

__all__ = ["REPRODUCE", "BundleStats", "Recheck", "bundle_stats", "recheck_bundle"]

#: Columns whose fill rate a card reports.
FILLED = (
    "identifier",
    "regulation_type",
    "regulation_number",
    "about",
    "year",
    "effective_date",
    "enacting_body",
    "chapter",
    "article",
    "locator_section",
    "heading_path",
    "source_url",
)


@dataclass
class BundleStats:
    shards: int = 0
    chunks: int = 0
    docs: int = 0
    tokens: int = 0
    median: int = 0
    p90: int = 0
    p99: int = 0
    max: int = 0
    over_4096: int = 0
    over_8192: int = 0
    identifiers: int = 0
    split_parts: int = 0
    years: tuple[int, int] | None = None
    filled: dict[str, float] = field(default_factory=dict)
    regulation_type: list[tuple[str, int]] = field(default_factory=list)
    units: list[tuple[str, int]] = field(default_factory=list)
    kinds: list[tuple[str, int]] = field(default_factory=list)


def _present(value: Any) -> bool:
    return value not in (None, "", [], "{}")


def bundle_stats(root: Path | str, *, top: int = 12) -> BundleStats:
    """Every number a dataset card states, from the bundle's chunk shards."""
    shards = _chunk_shards(Path(root))
    stats = BundleStats(shards=len(shards))
    tokens: list[np.ndarray[Any, Any]] = []
    docs: set[str] = set()
    identifiers: set[str] = set()
    filled: Counter[str] = Counter()
    types: Counter[str] = Counter()
    units: Counter[str] = Counter()
    kinds: Counter[str] = Counter()
    years: list[int] = []
    for shard in shards:
        have = set(pq.read_schema(shard).names)
        wanted = [
            c for c in (*FILLED, "token_count", "doc_id", "part_of", "attrs") if c in have
        ]
        table = pq.read_table(shard, columns=wanted).to_pydict()
        stats.chunks += pq.read_metadata(shard).num_rows
        tokens.append(np.asarray(table.get("token_count", []), dtype=np.int64))
        docs.update(table.get("doc_id", []))
        identifiers.update(v for v in table.get("identifier", []) if v)
        for column in FILLED:
            if column in table:
                filled[column] += sum(1 for v in table[column] if _present(v))
        types.update(v for v in table.get("regulation_type", []) if v)
        years.extend(int(v) for v in table.get("year", []) if v)
        stats.split_parts += sum(1 for v in table.get("part_of", []) if v and v > 1)
        for raw in table.get("attrs", []):
            attrs = json.loads(raw) if isinstance(raw, str) and raw else (raw or {})
            units[str(attrs.get("unit"))] += 1
            kinds[str(attrs.get("kind"))] += 1
    if not stats.chunks:
        return stats
    counts = np.concatenate(tokens)
    if not counts.size:
        counts = np.zeros(1, dtype=np.int64)
    stats.docs = len(docs)
    stats.tokens = int(counts.sum())
    stats.median = int(np.median(counts))
    stats.p90 = int(np.percentile(counts, 90))
    stats.p99 = int(np.percentile(counts, 99))
    stats.max = int(counts.max())
    stats.over_4096 = int((counts > 4096).sum())
    stats.over_8192 = int((counts > 8192).sum())
    stats.identifiers = len(identifiers)
    stats.years = (min(years), max(years)) if years else None
    stats.filled = {c: filled[c] / stats.chunks for c in FILLED if c in filled}
    stats.regulation_type = types.most_common(top)
    stats.units = units.most_common(top)
    stats.kinds = kinds.most_common(top)
    return stats


@dataclass
class Recheck:
    #: (chunk id, identifier, cosine), lowest first.
    rows: list[tuple[str, str, float]] = field(default_factory=list)

    @property
    def lowest(self) -> float:
        return min((c for _, _, c in self.rows), default=0.0)

    @property
    def ok(self) -> bool:
        return bool(self.rows) and self.lowest >= REPRODUCE


def recheck_bundle(
    root: Path | str, profile: Profile, embed: Embed, *, rows: int = 8, seed: int = 11
) -> Recheck:
    """Re-embed `rows` random chunks of the bundle from `profile`'s text recipe and compare
    them with the vectors stored beside them. Each from a different shard where it can."""
    root = Path(root)
    shards = _chunk_shards(root)
    rng = random.Random(seed)
    picked: list[dict[str, Any]] = []
    per_shard = -(-rows // max(len(shards), 1))
    for shard in rng.sample(shards, len(shards)):
        if len(picked) >= rows:
            break
        have = set(pq.read_schema(shard).names)
        table = pq.read_table(shard, columns=[c for c in _TEXT_FIELDS if c in have])
        take = min(per_shard, rows - len(picked), table.num_rows)
        for i in sorted(rng.sample(range(table.num_rows), take)):
            picked.append(table.slice(i, 1).to_pylist()[0])
    stored = _vectors(root, {r["id"] for r in picked})
    picked = [r for r in picked if r["id"] in stored]
    if not picked:
        return Recheck()
    cos = _cos(embed(_texts(picked, profile)), np.stack([stored[r["id"]] for r in picked]))
    found = [
        (r["id"], r.get("identifier") or "", float(c)) for r, c in zip(picked, cos, strict=True)
    ]
    return Recheck(rows=sorted(found, key=lambda x: x[2]))
