"""`enrich/pages.py`: the publisher's page for each document, filled and checked."""

from __future__ import annotations

import pytest

from enrich.pages import fill, pages, verify
from spec.corpus import CorpusSpec, PagesSpec

BOE = PagesSpec(
    template="https://www.boe.es/buscar/act.php?id={id}",
    fields={"id": {"column": "source_url", "pattern": r"BOE-A-\d{4}-\d+"}},
    verify=2,
    pause_s=0,
)


def test_a_page_is_filled_from_the_documents_own_columns() -> None:
    doc = {"doc_id": "d", "source_url": "https://x/api/id/BOE-A-2015-11430"}
    assert fill(BOE, doc) == "https://www.boe.es/buscar/act.php?id=BOE-A-2015-11430"


def test_a_missing_or_unmatched_field_gives_no_page_never_a_guess() -> None:
    found, report = pages(
        BOE,
        [
            {"doc_id": "a", "source_url": "https://x/id/BOE-A-1995-7730"},
            {"doc_id": "b", "source_url": "https://x/id/DOGC-f-2019-1"},
            {"doc_id": "c", "source_url": None},
        ],
    )
    assert found == {"a": "https://www.boe.es/buscar/act.php?id=BOE-A-1995-7730"}
    assert (report.documents, report.pages, report.missing_field) == (3, 1, 2)


def test_a_map_translates_and_an_unmapped_value_gives_no_page() -> None:
    eli = PagesSpec(
        template="https://eur-lex.europa.eu/eli/{kind}/{year}/{num}/oj",
        fields={
            "kind": {"column": "regulation_type", "map": {"Directive": "dir"}},
            "year": {"column": "regulation_number", "pattern": r"^(\d{4})/"},
            "num": {"column": "regulation_number", "pattern": r"/(\d+)"},
        },
    )
    d = {"doc_id": "d", "regulation_type": "Directive", "regulation_number": "2019/771"}
    assert fill(eli, d) == "https://eur-lex.europa.eu/eli/dir/2019/771/oj"
    assert fill(eli, {**d, "regulation_type": "Opinion"}) is None


def test_verify_samples_the_pages_and_reports_each_status() -> None:
    found = {str(i): f"https://x/{i}" for i in range(10)}
    checked = verify(BOE, found, status=lambda url, agent: 404 if url.endswith("3") else 200)
    assert len(checked) == 2 and all(isinstance(s, int) for _, s in checked)


def test_template_and_fields_must_name_the_same_things() -> None:
    with pytest.raises(ValueError, match="names"):
        PagesSpec(template="https://x/{id}/{other}", fields={"id": {"column": "doc_id"}})


def test_pages_are_outside_the_config_hash() -> None:
    spec = CorpusSpec.find("es_boe")
    assert spec.pages is not None
    assert spec.config_hash == spec.model_copy(update={"pages": None}).config_hash


def test_a_bot_check_is_blocked_not_a_page_and_a_rate_limit_is_retried(monkeypatch) -> None:
    import io
    import urllib.error
    import urllib.request

    from enrich import pages as mod

    calls = []

    def fake(req, timeout, context):  # noqa: ANN001, ARG001
        calls.append(req.full_url)
        if "challenge" in req.full_url:
            raise urllib.error.HTTPError(
                req.full_url, 403, "x", {}, io.BytesIO(b"<title>Just a moment...</title>")
            )
        if len(calls) == 2:
            raise urllib.error.HTTPError(req.full_url, 429, "x", {}, io.BytesIO(b""))

        class R:
            status = 200

            def __enter__(self):  # noqa: ANN204
                return self

            def __exit__(self, *a):  # noqa: ANN002, ANN204
                return False

        return R()

    monkeypatch.setattr(urllib.request, "urlopen", fake)
    assert mod._status("https://x/challenge", "ua", pause=0) == mod.BLOCKED
    assert mod._status("https://x/limited", "ua", pause=0) == 200
