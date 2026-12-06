"""`ravel trial`: a sample extracted and chunked by the build's own code, writing nothing."""

from __future__ import annotations

from pathlib import Path

import pytest

from extract.trial import sample_paths, trial
from spec import CorpusSpec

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
    for n in range(1, 7):
        (sources / f"perbup_{n}.md").write_text(DOC.format(n=n), encoding="utf-8")
    (sources / "notes.txt").write_text("not a source", encoding="utf-8")
    return CorpusSpec.model_validate(
        {
            "id": "fixture",
            "title": "Fixture corpus",
            "sources": {"root": str(sources), "include": ["**/*.md"]},
            "provenance": {"base_url": "hf://datasets/example/fixture/"},
            "extract": {"profile": "id_regulation", "extractors": ["text"]},
        }
    )


def test_the_sample_keeps_to_the_include_globs_and_is_seeded(corpus: CorpusSpec) -> None:
    first = sample_paths(corpus, 4, seed=1)
    assert len(first) == 4
    assert all(p.endswith(".md") for p in first)
    assert sample_paths(corpus, 4, seed=1) == first


def test_grep_picks_only_matching_files(corpus: CorpusSpec) -> None:
    assert sample_paths(corpus, 10, grep=r"NOMOR 3 ") == ["perbup_3.md"]


def test_a_trial_extracts_and_chunks_without_writing(
    corpus: CorpusSpec, tmp_path: Path
) -> None:
    before = sorted(tmp_path.rglob("*"))
    report = trial(corpus, sample_paths(corpus, 3), show=2)

    assert report.files == 3
    assert report.extracted == 3
    assert not report.failed
    assert report.chunks >= 3
    assert len(report.first) <= 2
    assert sorted(tmp_path.rglob("*")) == before


def test_a_missing_listed_file_is_a_failure(corpus: CorpusSpec) -> None:
    report = trial(corpus, ["perbup_1.md", "gone.md"])
    assert report.extracted == 1
    assert [reason for _, reason in report.failed] == ["unreadable source"]
