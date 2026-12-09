"""`canon.render.render_table_parts` with `split`: a row too long for one chunk."""

from canon.models import Cell, Table
from canon.render import render_table_parts
from chunk.base import _fit_text


def _words(text: str) -> int:
    return len(text.split())


def _table(text: str) -> Table:
    cells = [
        Cell(r=0, c=0, text="§"),
        Cell(r=0, c=1, text="Ärende"),
        Cell(r=1, c=0, text="§ 2"),
        Cell(r=1, c=1, text=text),
        Cell(r=2, c=0, text="§ 3"),
        Cell(r=2, c=1, text="Justering."),
    ]
    return Table(id="t1", n_rows=3, n_cols=2, header_rows=1, cells=cells)


def test_a_row_over_the_budget_becomes_continuation_rows_that_fit() -> None:
    text = " ".join(f"Utskottet överlade punkt {i}." for i in range(60))
    split = lambda t, b: _fit_text(t, b, _words)  # noqa: E731
    parts = render_table_parts(_table(text), 60, _words, split=split)
    assert len(parts) > 1
    assert all(_words(p) <= 60 for p in parts)
    # Every part reads as the same table, and the text survives whole, in order.
    assert all(p.startswith("| § | Ärende |") for p in parts)
    rows = [r for p in parts for r in p.split("\n")[2:]]
    assert rows[0].startswith("| § 2 | Utskottet")
    assert rows[1].startswith("|  | ")
    joined = " ".join(r[2:-2].split(" | ")[1] for r in rows[:-1])
    assert joined.split() == text.split()
    assert rows[-1] == "| § 3 | Justering. |"


def test_without_split_a_long_row_stays_whole() -> None:
    text = " ".join(f"Punkt {i}." for i in range(80))
    parts = render_table_parts(_table(text), 60, _words)
    assert any(text in p for p in parts)
