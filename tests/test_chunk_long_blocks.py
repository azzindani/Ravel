"""`chunk.base._fit_text`: a block too long for the budget, cut where a sentence ends."""

from __future__ import annotations

from chunk.base import _fit_text


def _words(text: str) -> int:
    return len(text.split())


def test_whole_sentences_are_packed_and_the_text_is_kept_verbatim() -> None:
    text = "Det anförs bl.a. att budgeten t.o.m. 2002 hålls. " * 30 + "Slut."
    pieces = _fit_text(text, 40, _words)
    assert "".join(pieces) == text
    assert all(_words(p) <= 40 for p in pieces)
    # `bl.a. att` and `t.o.m. 2002` are not ends: a word after them is no capital.
    assert all(p.rstrip().endswith(("hålls.", "Slut.")) for p in pieces)


def test_a_sentence_over_the_budget_is_cut_between_words() -> None:
    text = "ord " * 100
    pieces = _fit_text(text, 30, _words)
    assert "".join(pieces) == text
    assert all(_words(p) <= 30 for p in pieces)


def test_a_run_with_no_space_is_cut_by_characters() -> None:
    text = "字" * 500
    pieces = _fit_text(text, 64, len)
    assert "".join(pieces) == text
    assert all(len(p) <= 64 for p in pieces)


def test_a_text_within_the_budget_is_left_whole() -> None:
    assert _fit_text("Kort. Text.", 10, _words) == ["Kort. Text."]
