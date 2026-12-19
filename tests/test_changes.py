"""`ravel changes`: later documents of another corpus that changed a part (`CHANGES.md`)."""

from __future__ import annotations

import pytest

from enrich.changes import later_changes, named_parts
from spec.corpus import ChangesSpec, CorpusSpec


def spec() -> ChangesSpec:
    found = CorpusSpec.find("us_cfr").changes
    assert found is not None
    return found


def fr(unit: str, seq: int, date: str, cite: str, head: str, cid: str | None = None) -> dict:
    return {
        "id": cid or f"{unit}-{seq}",
        "seq": seq,
        "body": head,
        "identifier": cite,
        "effective_date": date,
        "about": f"About {unit}",
        "regulation_number": unit,
    }


TIP = """DEPARTMENT OF LABOR

Wage and Hour Division

29 CFR Part 531

RIN 1235-AA21

Tip Regulations Under the Fair Labor Standards Act (FLSA); Restoration of Regulatory Language

ACTION: Final rule; technical amendment.

SUMMARY: ..."""


def test_a_header_names_each_part_once_as_the_target_writes_it() -> None:
    head = "29 CFR Parts 10, 516, 531 and 531\n\n40 CFR Part 52\n\nACTION: Final rule."
    assert named_parts(spec(), head) == [
        "29 CFR Part 10", "29 CFR Part 516", "29 CFR Part 531", "40 CFR Part 52"]  # fmt: skip


def test_only_a_counted_action_after_the_parts_edition_is_kept_newest_first() -> None:
    part = {"effective_date": "2024-07-01"}
    target = [
        {"regulation_number": "29 CFR Part 531", **part},
        {"regulation_number": "29 CFR Part 531", **part},
        {"regulation_number": "29 CFR Part 778", **part},
    ]
    act = "Final rule; technical amendment"
    source = [
        fr("FR Doc. 2024-1", 0, "2024-12-17", "89 FR 101884", TIP, "tip-head"),
        fr("FR Doc. 2024-1", 1, "2024-12-17", "89 FR 101885", "more text, no header"),
        fr("FR Doc. 2023-9", 0, "2023-02-01", "88 FR 1", TIP),  # before the edition
        fr("FR Doc. 2025-2", 0, "2025-01-03", "90 FR 5", TIP.replace(act, "Proposed rule")),
        fr("FR Doc. 2025-3", 0, "2025-03-04", "90 FR 9", TIP.replace("Part 531", "Part 999")),
        fr(
            "FR Doc. 2025-4",
            0,
            "2025-05-05",
            "90 FR 20",
            TIP.replace(act, "Interim final rule"),
        ),
    ]
    found, report = later_changes(spec(), source, target)
    assert [(c.key, c.citation, c.action) for c in found] == [
        ("29 CFR Part 531", "90 FR 20", "Interim final rule."),
        ("29 CFR Part 531", "89 FR 101884", "Final rule; technical amendment."),
    ]
    assert found[1].source_id == "tip-head"
    assert (report.documents, report.counted, report.kept, report.parts) == (5, 4, 2, 1)


def test_a_later_first_chunk_replaces_an_earlier_read_one() -> None:
    target = [{"regulation_number": "29 CFR Part 531", "effective_date": "2024-07-01"}]
    source = [fr("FR Doc. 1", 3, "2025-01-01", "x", "no header"),
              fr("FR Doc. 1", 0, "2025-01-01", "90 FR 1", TIP)]  # fmt: skip
    found, _ = later_changes(spec(), source, target)
    assert [c.citation for c in found] == ["90 FR 1"]


def test_a_key_naming_a_group_names_does_not_capture_is_refused() -> None:
    with pytest.raises(ValueError, match="key names"):
        ChangesSpec(source="x", names=r"(?P<parts>\d+)", key="{title} {part}", counts="x")
    with pytest.raises(ValueError, match="parts"):
        ChangesSpec(source="x", names=r"(\d+)", key="{part}", counts="x")
