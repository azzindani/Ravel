"""Which later documents of another corpus changed each part of this one: the CFR's record.

Why this exists
---------------
A CFR edition is the text as of its revision date; the Federal Register publishes every rule
that changes it after. An agent read 29 CFR 531.56(f) (the 2021 "dual jobs" limits) as in force,
though 89 FR 101884 (2024-12-17) removed it, and both were in Vera (`HUMAN.md`, 2026-12-19).
A Federal Register rule names the parts it changes in its header (`29 CFR Part 531`) and what
it does (`ACTION: Final rule; technical amendment.`): exact, where reading the text would guess.

What is data and what is code
-----------------------------
Which corpus records the changes, how a part is named, which actions count: the corpus file's
`changes:` (`docs/pipeline/CHANGES.md`). This module reads each change document's first chunk,
keeps the parts the target holds, and only the changes dated after that part's own text
(`effective_date`, the edition): an earlier rule is already in it.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from spec.corpus import ChangesSpec

__all__ = ["Change", "ChangesReport", "later_changes", "named_parts"]


@dataclass(frozen=True)
class Change:
    key: str
    """The target part (`29 CFR Part 531`)."""
    date: str
    citation: str
    title: str
    action: str
    source_id: str
    """The change document's first chunk, in the source corpus: what an agent reads."""


@dataclass
class ChangesReport:
    documents: int = 0
    counted: int = 0
    """Change documents whose action counts."""
    named: int = 0
    """Parts they name, the target's or not."""
    kept: int = 0
    parts: int = 0
    """Target parts with at least one later change."""


def named_parts(spec: ChangesSpec, head: str) -> list[str]:
    """The parts a change document's head names, as target keys, in order, once each."""
    out: list[str] = []
    for m in re.finditer(spec.names, head, re.M):
        fields = {k: v for k, v in m.groupdict().items() if k != "parts" and v is not None}
        for part in re.findall(spec.number, m.group("parts")):
            key = spec.key.format(part=part, **fields)
            if key not in out:
                out.append(key)
    return out


def _action(spec: ChangesSpec, head: str) -> str | None:
    m = re.search(spec.action, head)
    return " ".join(m.group(1).split()) if m else None


def later_changes(
    spec: ChangesSpec,
    source: Iterable[dict[str, Any]],
    target: Iterable[dict[str, Any]],
) -> tuple[list[Change], ChangesReport]:
    """Each target part's changes dated after its own text, newest first.

    `source` rows carry `id`, `seq`, `body`, `identifier`, `effective_date`, `about` and the
    `unit` column; `target` rows `regulation_number` and `effective_date`.
    """
    edition: dict[str, str] = {}
    for r in target:
        key, date = r.get("regulation_number"), r.get("effective_date")
        if key and date and (key not in edition or date < edition[key]):
            edition[key] = date
    # ! Only the parse of each unit's first chunk is kept, ✗ its text: 248,762 Federal
    # Register documents' heads would hold ~370 MB.
    first: dict[str, tuple[int, Any]] = {}
    for r in source:
        unit = r.get(spec.unit)
        if not unit:
            continue
        seq = r.get("seq") or 0
        if unit in first and first[unit][0] <= seq:
            continue
        head = (r.get("body") or "")[: spec.head_chars]
        action = _action(spec, head)
        counted = action is not None and re.match(spec.counts, action, re.I) is not None
        first[unit] = (
            seq,
            (
                named_parts(spec, head) if counted else None,
                action or "",
                r.get("effective_date") or "",
                r.get("identifier") or unit,
                " ".join((r.get("about") or "").split()),
                r["id"],
            ),
        )
    report = ChangesReport(documents=len(first))
    found: list[Change] = []
    for _seq, (parts, action, date, citation, title, source_id) in first.values():
        if parts is None:
            continue
        report.counted += 1
        report.named += len(parts)
        for key in parts:
            if key in edition and date and date > edition[key]:
                found.append(Change(key, date, citation, title, action, source_id))
    found.sort(key=lambda c: (c.key, c.date, c.citation), reverse=True)
    report.kept = len(found)
    report.parts = len({c.key for c in found})
    return found, report
