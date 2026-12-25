"""Every corpus is chunked to one standard (`docs/pipeline/STANDARD.md` §2).

! Until 2026-11-28 each corpus carried its own budget: Indonesia's profile said 4,096
while its corpus file said 512 and won, the XML law profiles said 1,024, and all of them
counted a word estimate. This test is what keeps that from coming back: every profile
states the standard, and every corpus file resolves to it, in the embedder's own tokens.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from chunk import Chunking
from chunk.run import check_standard
from chunk.tokens import ESTIMATE
from spec import CorpusSpec
from spec.corpus import resolve_embedder
from spec.loader import Registry
from spec.standard import StandardError, standard

STANDARD = standard()
MAX_TOKENS = STANDARD.max_tokens
MIN_TOKENS = STANDARD.min_tokens
OVERLAP_TOKENS = STANDARD.overlap_tokens
EMBED_MAX_LENGTH = STANDARD.embed_max_length

ROOT = Path(__file__).resolve().parents[1]
CORPORA = sorted(p.stem for p in (ROOT / "corpora").glob("*.yaml"))
REGISTRY = Registry.load()


def test_a_profile_has_one_version_beside_those_a_dataset_was_published_with() -> None:
    """A superseded version stays only while it is frozen (`registry/published.yaml`): what
    is not published is changed in place, ✗ copied to a new number."""
    published = yaml.safe_load((ROOT / "registry" / "published.yaml").read_text("utf-8"))
    frozen = {Path(f).stem for d in published["published"] for f in d["files"]}
    versions: dict[str, list[tuple[int, ...]]] = {}
    for ref in (p.ref for p in REGISTRY):
        name, _, version = ref.partition("@")
        versions.setdefault(name, []).append(tuple(int(n) for n in version.split(".")))
    assert versions
    for name, found in versions.items():
        for old in sorted(found)[:-1]:
            ref = f"{name}@{'.'.join(map(str, old))}"
            assert ref in frozen, f"{ref} is superseded and no published dataset names it"


@pytest.mark.parametrize("ref", sorted(p.ref for p in REGISTRY))
def test_every_profile_states_the_standard(ref: str) -> None:
    chunk = REGISTRY.get(ref).spec.pipeline.chunk
    assert (chunk.max_tokens, chunk.min_tokens) == (MAX_TOKENS, MIN_TOKENS), ref
    assert chunk.overlap_tokens in (None, OVERLAP_TOKENS), ref


@pytest.mark.parametrize("corpus_id", CORPORA)
def test_every_corpus_chunks_to_the_standard(corpus_id: str, tmp_path: Path) -> None:
    spec = CorpusSpec.find(corpus_id)
    run = Chunking(spec, workspace=tmp_path)
    configs = [run.config]
    if run._routed:
        configs += [run.corpus.chunk.to_config(p) for p in REGISTRY]
    for config in configs:
        assert (config.max_tokens, config.min_tokens, config.overlap_tokens) == (
            MAX_TOKENS,
            MIN_TOKENS,
            OVERLAP_TOKENS,
        ), corpus_id
    assert run.config.tokenizer != ESTIMATE, f"{corpus_id} counts by estimate"


@pytest.mark.parametrize("corpus_id", CORPORA)
def test_every_corpus_embeds_at_the_standard_length(corpus_id: str) -> None:
    embed = CorpusSpec.find(corpus_id).embed
    assert embed is not None and embed.max_length == EMBED_MAX_LENGTH, corpus_id


def test_the_standard_is_the_one_stated_in_the_docs() -> None:
    assert (MAX_TOKENS, MIN_TOKENS, OVERLAP_TOKENS, EMBED_MAX_LENGTH) == (4096, 8, 0, 8192)


def _spec(tmp_path: Path, extract: dict[str, object], chunk: dict[str, object]) -> CorpusSpec:
    return CorpusSpec.model_validate(
        {
            "id": "draft",
            "title": "A draft corpus",
            "sources": {"root": str(tmp_path), "include": ["**/*.xml"]},
            "provenance": {"base_url": "https://example.org/"},
            "extract": extract,
            "chunk": chunk,
            "embed": resolve_embedder({"use": "qwen3-embedding-0.6b@1.0"}, where="draft"),
        }
    )


def test_a_profile_not_written_yet_is_refused_not_defaulted(tmp_path: Path) -> None:
    # 2026-12-06: four drafts named profiles not yet written and resolved to 512 / 16.
    spec = _spec(tmp_path, {"profile": "not_written@1.0"}, {"chunker": "markup"})
    with pytest.raises(StandardError, match="not_written@1.0 is not in the registry"):
        Chunking(spec, workspace=tmp_path)


def test_a_corpus_that_states_another_budget_is_refused(tmp_path: Path) -> None:
    spec = _spec(tmp_path, {"profile": "fr_legi@1.0"}, {"chunker": "markup", "max_tokens": 512})
    with pytest.raises(StandardError, match=r"\(512, 8, 0\)"):
        check_standard(Chunking(spec, workspace=tmp_path))


def test_a_corpus_to_the_standard_passes(tmp_path: Path) -> None:
    spec = _spec(tmp_path, {"profile": "fr_legi@1.0"}, {"chunker": "markup"})
    check_standard(Chunking(spec, workspace=tmp_path))
