"""A trial build on a sample of a corpus's own files (`ADDING_A_SOURCE.md` §6).

`ravel trial <corpus>` extracts and chunks a few dozen files exactly as `extract` and
`chunk` would, writing nothing, and reports what a new dialect or profile must get right
before the full build: failures and empties with their reasons, unknown elements, chunks,
identifier coverage, and identifiers that name more than one place.

! The same code as the build, ✗ a copy of it: `Extraction.process` reads each file and
`Chunking.chunks_for` cuts it. A trial that passed on a scratch script and failed in the
build cost KALI a rebuild (its pattern matched no file; 2026-12-06).
"""

from __future__ import annotations

import random
import re
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from chunk.models import Chunk
from chunk.run import Chunking, check_standard
from extract.run import Extraction
from sources.scan import scan, walk
from spec.corpus import CorpusSpec

__all__ = ["TrialReport", "sample_paths", "trial"]


@dataclass
class TrialReport:
    files: int = 0
    extracted: int = 0
    chunks: int = 0
    empty: list[tuple[str, str]] = field(default_factory=list)
    failed: list[tuple[str, str]] = field(default_factory=list)
    deferred: list[tuple[str, str]] = field(default_factory=list)
    warnings: Counter[str] = field(default_factory=Counter)
    with_identifier: int = 0
    over_budget: int = 0
    max_tokens: int = 0
    #: identifier -> the heading paths it names, where it names more than one.
    shared: dict[str, set[str]] = field(default_factory=dict)
    #: The first chunks of the first document, to read by eye.
    first: list[Chunk] = field(default_factory=list)


def sample_paths(
    corpus: CorpusSpec, n: int, *, seed: int = 7, grep: str | None = None
) -> list[str]:
    """Up to `n` of the corpus's source paths, relative to its root: from its snapshot list
    when it has one, else every file its `include` globs match; shuffled by `seed`. With
    `grep`, only files whose text matches it (to trial, say, texts in force)."""
    root = Path(corpus.sources.root)
    globs = corpus.sources.include
    listed = corpus.sources.listed()
    if listed is not None:
        paths = [p for p in listed if any(PurePosixPath(p).full_match(g) for g in globs)]
    else:
        paths = [p.relative_to(root).as_posix() for p in walk(root, globs)]
    random.Random(seed).shuffle(paths)
    if grep is None:
        return paths[:n]
    pattern = re.compile(grep)
    picked: list[str] = []
    for relative in paths:
        text = (root / relative).read_text(encoding="utf-8", errors="replace")
        if pattern.search(text):
            picked.append(relative)
            if len(picked) >= n:
                break
    return picked


def trial(corpus: CorpusSpec, paths: list[str], *, show: int = 8) -> TrialReport:
    """Extract and chunk `paths` (relative to the corpus root) as the build does."""
    root = Path(corpus.sources.root)
    report = TrialReport(files=len(paths))
    files, scanned = scan(
        root,
        corpus.sources.include,
        skip_hidden=corpus.sources.skip_hidden,
        only=paths,
    )
    for problem in scanned.unreadable:
        report.failed.append((problem, "unreadable source"))
    places: dict[str, set[str]] = defaultdict(set)
    with tempfile.TemporaryDirectory(prefix="ravel-trial-") as scratch:
        extraction = Extraction(corpus, workspace=Path(scratch))
        chunking = Chunking(corpus, workspace=Path(scratch), generation="trial")
        check_standard(chunking)
        for source in files:
            result = extraction.process(source, root, corpus_hash="trial")
            name = PurePosixPath(source.path).name
            if result.deferred:
                report.deferred.append((name, result.error or ""))
                continue
            if result.empty:
                report.empty.append((name, result.error or ""))
                continue
            if result.doc is None:
                report.failed.append((name, result.error or "no document"))
                continue
            report.extracted += 1
            for warning in result.doc.extraction.warnings:
                # `unknown element X x7: ...`: the count is the file's, the kind is the finding.
                report.warnings[re.sub(r" x\d+:", ":", str(warning))[:120]] += 1
            chunks = chunking.chunks_for(result.doc)
            report.chunks += len(chunks)
            if not report.first:
                report.first = chunks[:show]
            budget = chunking.config_for(result.doc).max_tokens
            for chunk in chunks:
                report.with_identifier += bool(chunk.identifier)
                report.over_budget += chunk.token_count > budget
                report.max_tokens = max(report.max_tokens, chunk.token_count)
                if chunk.identifier:
                    places[chunk.identifier].add(chunk.heading_path or "")
    report.shared = {k: v for k, v in places.items() if len(v) > 1}
    return report
