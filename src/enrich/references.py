"""Which articles of its own law each chunk names: `§ 17`, `section 13`, `第十七条`.

Why this exists
---------------
A provision rarely stands alone. `§ 15a InsO` sets the duty to file; `§ 17` defines the
insolvency it turns on, and says so by number. A search finds the first and misses the second
(Vera `HUMAN.md` §7: 46 of 113 advisory misses are the wrong article of a law found). Ranked
into the results, the references a chunk names are zero-sum (`studies/references_sim.py`): a
chunk names about three and one in a hundred is a missing answer. So they are **pointers**: the
engine lists them beside a result, and the agent reads the ones it needs.

What is data and what is code
-----------------------------
How a reference is written, what makes it another law's, and where a chunk's own number is
are the corpus file's `references:` (`docs/pipeline/REFERENCES.md`). This module applies them
and resolves each reference to the first chunk of that article **in the same document**; one
that does not resolve is dropped, never guessed.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from spec.corpus import ColumnPattern, ReferencesSpec

__all__ = [
    "ReferencesReport",
    "article_key",
    "chinese",
    "is_own",
    "named",
    "normalise",
    "resolve",
]

_AFTER = 40
"""Characters after a reference read to decide whether it is another law's."""


_DIGIT = {c: i for i, c in enumerate("零一二三四五六七八九")} | {"〇": 0}
_UNIT = {"十": 10, "百": 100, "千": 1000}


def chinese(text: str) -> str:
    """Every run of Chinese numerals as Arabic digits: `第四十九條` → `第49條`."""

    def value(run: str) -> str:
        total, digit = 0, 0
        for ch in run:
            if ch in _DIGIT:
                digit = _DIGIT[ch]
            else:
                total += (digit or 1) * _UNIT[ch]
                digit = 0
        return str(total + digit)

    return re.sub(r"[零〇一二三四五六七八九十百千]+", lambda m: value(m.group(0)), text)


def normalise(text: str, numerals: str = "as_written") -> str:
    """One spelling of an article number: `l. 1234-5` → `L1234-5`, `15 a` → `15A`."""
    if numerals == "chinese":
        text = chinese(text)
    k = re.sub(r"\s+", "", text).upper().replace("–", "-")  # `80a–24`, `80a-24`
    return re.sub(r"^([A-Z])\.", r"\1", k)


def article_key(spec: ReferencesSpec, row: dict[str, Any]) -> str | None:
    """The number of the article a chunk belongs to, or `None`."""
    raw = row.get(spec.article.column)
    if not raw:
        return None
    m = re.search(spec.article.pattern, str(raw))
    if m is None:
        return None
    return normalise(m.group(1) if m.groups() else m.group(0), spec.numerals)


def _column(at: ColumnPattern | None, row: dict[str, Any]) -> str:
    """The number `at` reads from a chunk's column, normalised; empty when it states none."""
    m = re.search(at.pattern, str(row.get(at.column) or "")) if at else None
    return normalise(m.group(1) if m.groups() else m.group(0)) if m else ""


def is_own(own: str | None, mention: str) -> bool:
    """Whether `mention` names the document's own instrument.

    By name (`Housing Act 1988` in `the Housing Act 1988`), or by its numbers when there are
    two or more (`PP 62/2009` and `Peraturan Pemerintah Nomor 62 Tahun 2009`). ! One number
    alone is a year, and `Finance Act 1988` is not the `Housing Act 1988`.
    """
    if not own:
        return False
    if own.lower() in mention.lower():
        return True
    digits = re.findall(r"\d+", own)
    return len(digits) >= 2 and set(digits) <= set(re.findall(r"\d+", mention))


def _foreign_spans(spec: ReferencesSpec, body: str, own: str | None) -> list[tuple[int, int]]:
    """The sentences of `body` that name another instrument: their references are its."""
    if not spec.instrument:
        return []
    spans = []
    start = 0
    for end in [m.start() for m in re.finditer(spec.sentence, body)] + [len(body)]:
        text = body[start:end]
        if any(not is_own(own, m.group(0)) for m in re.finditer(spec.instrument, text)):
            spans.append((start, end))
        start = end
    return spans


def named(
    spec: ReferencesSpec, body: str, own: str | None = None, within: str = ""
) -> list[str]:
    """The article numbers `body` names, in order, without another law's.

    ! A reference followed by another instrument's name (`§ 17 InsO` in the AO, `section 5 of
    the Companies Act`, `artículo 2 de la Ley 36/2011`) is that instrument's, and so is one in
    a sentence naming another instrument (`section 21(1)(b) or (4)(a) of the Housing Act
    1988`). `own`, the document's own name, keeps `§ 17 InsO` inside the InsO. A chunk that
    amends another law (`The Housing Act 2004 is amended as follows. In section 213 …`)
    names no article of its own: Localism Act 2011 s. 184 pointed at its own s. 213.

    With `spec.within`, an article is `part:number` when its reference names the part, and
    `within:number?` when it does not and the chunk's own part (`within`) is meant.
    """
    if spec.amending and re.search(spec.amending, body):
        return []
    out: list[str] = []
    elsewhere = re.compile(spec.elsewhere) if spec.elsewhere else None
    before = re.compile(spec.before) if spec.before else None
    foreign = _foreign_spans(spec, body, own)
    for pattern in spec.patterns:
        for m in re.finditer(pattern, body):
            after = body[m.end() : m.end() + _AFTER]
            mine = bool(spec.this_law) and re.match(spec.this_law, after) is not None
            if not mine and any(a <= m.start() < b for a, b in foreign):
                continue
            if before is not None and before.search(body[max(0, m.start() - 12) : m.start()]):
                continue
            if (
                elsewhere is not None
                and elsewhere.match(after)
                and not (own and own in after[: len(own) + 12])
            ):
                continue
            groups = m.groupdict()
            span = groups.get("span") or (m.group(1) if m.groups() else m.group(0))
            part = normalise(groups.get("within") or "", spec.numerals)
            for n in re.findall(spec.number, span):
                k = normalise(n, spec.numerals)
                if spec.within is not None:
                    k = f"{part}:{k}" if part else f"{within}:{k}?"
                if k not in out:
                    out.append(k)
    return out


@dataclass
class ReferencesReport:
    chunks: int = 0
    named: int = 0
    resolved: int = 0
    kept: int = 0


def resolve(
    spec: ReferencesSpec, rows: Callable[[list[str]], Iterable[dict[str, Any]]]
) -> tuple[list[tuple[str, str, int]], ReferencesReport]:
    """`(chunk_id, target_id, order)` for every reference that resolves in its own document.

    `rows(columns)` streams the corpus's chunks with those columns, and is called twice:
    ! once for a small index (each document's articles, its abbreviation), then for the
    bodies, so memory holds the index and never the corpus (`laptop stays usable`).
    """
    report = ReferencesReport()
    whole = spec.document == "corpus"
    law = "doc_id" if whole else spec.document
    index_cols = sorted({"id", law, "seq", spec.article.column} | own_cols(spec))
    order: dict[str, int] = {}  # `corpus`: `seq` starts again in each document
    first: dict[tuple[str, str], tuple[Any, str]] = {}
    mine: dict[str, str] = {}
    own_of: dict[str, tuple[Any, str]] = {}
    part_of: dict[str, str] = {}
    parts: dict[tuple[str, str], set[str]] = {}
    own_re = re.compile(spec.own.pattern) if spec.own else None
    for r in rows(index_cols):
        if not r.get(law):
            continue
        if whole:
            r = {**r, law: "*", "seq": (order.setdefault(r[law], len(order)), r["seq"])}
        k = article_key(spec, r)
        if spec.within is not None:
            part = part_of[r["id"]] = _column(spec.within, r)
            if k:
                parts.setdefault((r[law], k), set()).add(part)
                k = f"{part}:{k}"
        if k:
            mine[r["id"]] = k
            at = (r[law], k)
            if at not in first or r["seq"] < first[at][0]:
                first[at] = (r["seq"], r["id"])
        if own_re is not None and spec.own is not None:
            prev = own_of.get(r[law])
            if prev is None or r["seq"] < prev[0]:
                m = own_re.search(str(r.get(spec.own.column) or ""))
                if m:
                    own_of[r[law]] = (r["seq"], m.group(1) if m.groups() else m.group(0))
    out: list[tuple[str, str, int]] = []
    for r in rows(sorted({"id", law, "body"})):
        report.chunks += 1
        if not r.get(law):
            continue
        if whole:
            r = {**r, law: "*"}
        own = own_of.get(r[law], (0, None))[1]
        keys = []
        for k in named(spec, r["body"] or "", own, part_of.get(r["id"], "")):
            if k.endswith("?"):  # no part named: the chunk's own, or the only one there is
                k = k[:-1]
                held = parts.get((r[law], k.split(":", 1)[1]), set())
                if (r[law], k) not in first and len(held) == 1:
                    k = f"{next(iter(held))}:{k.split(':', 1)[1]}"
            if k != mine.get(r["id"]) and k not in keys:
                keys.append(k)
        report.named += len(keys)
        targets = []
        for k in keys:
            hit = first.get((r[law], k))
            if hit is not None and hit[1] != r["id"]:
                targets.append(hit[1])
        report.resolved += len(targets)
        for n, target in enumerate(targets[: spec.per_chunk]):
            out.append((r["id"], target, n))
            report.kept += 1
    return out, report


def own_cols(spec: ReferencesSpec) -> set[str]:
    return {at.column for at in (spec.own, spec.within) if at}
