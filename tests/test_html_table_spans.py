"""`extract.xml._html_table`: spans read as a browser reads them."""

from __future__ import annotations

import xml.etree.ElementTree as ET

import pytest

from extract.xml import _html_table, _span


@pytest.mark.parametrize(
    ("value", "span"),
    [(None, 1), ("", 1), ("2", 2), (" 3", 3), ("2px", 2), ("0", 1), ("-1", 1), ("NaN", 1)],
)
def test_a_span_is_its_leading_digits_or_one(value: str | None, span: int) -> None:
    assert _span(value) == span


def test_a_cell_spanning_nan_columns_is_one_cell() -> None:
    """JORF prints `colspan="NaN"` (JORFARTI000029140818): three texts failed whole."""
    table = ET.fromstring(
        '<table><tr><td colspan="NaN">a</td><td>b</td></tr>'
        "<tr><td>c</td><td>d</td></tr></table>"
    )
    rows, _, _ = _html_table(table, lambda e: "".join(e.itertext()))
    assert rows == [["a", "b"], ["c", "d"]]
