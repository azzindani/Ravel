"""`enrich/references.py`: the articles of its own law a chunk names, resolved."""

from __future__ import annotations

import pytest

from enrich.references import article_key, named, normalise, resolve
from spec.corpus import CorpusSpec, ReferencesSpec

DE = CorpusSpec.find("de_gii").references
assert DE is not None


def test_a_number_is_spelled_one_way() -> None:
    assert normalise("l. 1234-5") == "L1234-5"
    assert normalise("15 a") == "15A"


def test_another_laws_reference_is_dropped_and_the_own_abbreviation_kept() -> None:
    body = "Die Pflicht nach § 15a Abs. 1 und § 19 gilt; § 17 InsO und § 3 AO."
    assert named(DE, body, "InsO") == ["15A", "19", "17"]
    assert named(DE, body) == ["15A", "19"]


@pytest.mark.parametrize(
    ("corpus", "body", "want"),
    [
        (
            "uk_legislation",
            "section 13(2) and 14, and section 5 of the Companies Act",
            ["13", "14"],
        ),
        ("es_boe", "el artículo 53.4 de esta ley y el artículo 2 de la Ley 36/2011", ["53"]),
        ("jp_egov", "第三十九条の規定により、民法第七百九条", ["第三十九条"]),
        ("tw_law", "依本憲法第四十九條、第 5 條規定，勞動基準法第三十八條", ["49", "5"]),
        (
            "eu_lex",
            "Article 13 of this Regulation and Article 3 of Regulation (EC) No 593/2008",
            ["13"],
        ),
        ("id_reg_markdown", "Pasal 5 ayat (2) dan Pasal 9 Undang-Undang", ["5"]),
    ],
)
def test_each_corpus_reads_its_own_references(corpus: str, body: str, want: list[str]) -> None:
    spec = CorpusSpec.find(corpus).references
    assert spec is not None
    assert named(spec, body) == want


def test_a_reference_resolves_to_the_first_chunk_of_that_article_in_the_same_document() -> None:
    chunks = [
        {
            "id": "a1",
            "doc_id": "insO",
            "seq": 0,
            "article": "§ 15a",
            "identifier": "§ 15a InsO",
            "body": "Antrag binnen drei Wochen nach Eintritt der Zahlungsunfähigkeit (§ 17).",
        },
        {
            "id": "b1",
            "doc_id": "insO",
            "seq": 1,
            "article": "§ 17",
            "identifier": "§ 17 InsO",
            "body": "Zahlungsunfähigkeit ist ...",
        },
        {
            "id": "b2",
            "doc_id": "insO",
            "seq": 2,
            "article": "§ 17",
            "identifier": "§ 17 InsO",
            "body": "... Fortsetzung; siehe § 99.",
        },
        {
            "id": "c1",
            "doc_id": "other",
            "seq": 0,
            "article": "§ 17",
            "identifier": "§ 17 X",
            "body": "nach § 15a",
        },
    ]

    def rows(columns: list[str]):  # noqa: ANN202
        return ({k: c[k] for k in columns} for c in chunks)

    found, report = resolve(DE, rows)
    # § 99 does not exist; c1's § 15a is in another document; b2 names its own article: none.
    assert found == [("a1", "b1", 0)]
    assert (report.chunks, report.resolved, report.kept) == (4, 1, 1)


def test_the_number_pattern_may_not_capture() -> None:
    with pytest.raises(ValueError, match="capturing"):
        ReferencesSpec(
            patterns=["§ (\\d+)"],
            number="(\\d+)",
            article={"column": "article", "pattern": "x"},
        )


def test_article_key_reads_the_declared_column() -> None:
    assert article_key(DE, {"article": "§ 292"}) == "292"
    assert article_key(DE, {"article": None}) is None


def test_chinese_numerals_read_as_arabic() -> None:
    from enrich.references import chinese

    assert chinese("第四十九條") == "第49條"
    assert chinese("第十條") == "第10條"
    assert chinese("第一百零五條") == "第105條"


def test_an_amending_chunk_names_no_article_of_its_own_law() -> None:
    # ! Localism Act 2011 s. 184 pointed at its own s. 213 (Vera agent run, 2026-12-19).
    uk = CorpusSpec.find("uk_legislation").references
    assert uk is not None
    body = "(1) The Housing Act 2004 is amended as follows. (2) In section 213 for 14 put 30."
    assert named(uk, body, "Localism Act 2011") == []


def test_a_sentence_naming_another_instrument_keeps_its_references_out() -> None:
    uk = CorpusSpec.find("uk_legislation").references
    assert uk is not None
    body = (
        "(1) No section 21 notice may be given while the house is unlicensed. "
        "(2) It means a notice under section 21(1)(b) or (4)(a) of the Housing Act 1988. "
        "(3) The authority acts under section 96."
    )
    assert named(uk, body, "Housing Act 2004") == ["96"]


def test_the_documents_own_name_is_not_another_instrument() -> None:
    from enrich.references import is_own

    assert is_own("Housing Act 1988", "the Housing Act 1988")
    assert not is_own("Housing Act 1988", "the Finance Act 1988")
    assert is_own("PP 62/2009", "Peraturan Pemerintah Nomor 62 Tahun 2009")
    es = CorpusSpec.find("es_boe").references
    assert es is not None
    body = (
        "según el artículo 49 de esta ley y el artículo 2 del Real Decreto Legislativo 2/2015"
    )
    assert named(es, body, "Real Decreto Legislativo 2/2015") == ["49", "2"]
