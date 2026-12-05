"""Taiwan's 全國法規資料庫: `fetch.records` cuts one file of every law into a file per law,
`fetch.archives` takes the orders' archive beside the laws', and the `moj_tw` dialect reads
a flat record whose heading rows open divisions (`SOURCE_TW_LAW.md`)."""

from __future__ import annotations

import io
import json
import ssl
import zipfile
from pathlib import Path
from typing import Any

import pytest

from chunk import Builder, ChunkConfig, get
from extract.structure import Structurer
from extract.xml import XmlExtractor
from sources.fetch import Fetcher, _lenient_context
from spec import default_registry
from spec.corpus import CorpusSpec

BASE = "https://law.example.tw/"
LAWS = f"{BASE}api/Ch/Law/XML"
ORDERS = f"{BASE}api/Ch/Order/XML"


def _law(pcode: str, name: str, abandon: str = "", articles: str = "") -> str:
    return f"""  <Law>
    <LawLevel>法律</LawLevel>
    <LawName>{name}</LawName>
    <LawURL>{BASE}LawClass/LawAll.aspx?pcode={pcode}</LawURL>
    <LawCategory>行政＞內政部＞地政目</LawCategory>
    <LawModifiedDate>20210120</LawModifiedDate>
    <LawEffectiveDate>
    </LawEffectiveDate>
    <LawEffectiveNote>
    </LawEffectiveNote>
    <LawAbandonNote>{abandon}</LawAbandonNote>
    <LawHasEngVersion>N</LawHasEngVersion>
    <EngLawName>
    </EngLawName>
    <LawAttachements>
    </LawAttachements>
    <LawHistories>1.中華民國八十七年一月二十一日總統令制定公布全文 3 條</LawHistories>
    <LawForeword>
    </LawForeword>
    <LawArticles>{articles}
    </LawArticles>
  </Law>
"""


ARTICLES = """
      <Article>
        <ArticleType>C</ArticleType>
        <ArticleNo>
        </ArticleNo>
        <ArticleConctent>第 一 章 總則</ArticleConctent>
      </Article>
      <Article>
        <ArticleType>A</ArticleType>
        <ArticleNo>第 1 條</ArticleNo>
        <ArticleConctent>為規範土地登記，特制定本法。
本法未規定者，適用其他法律之規定。</ArticleConctent>
      </Article>
      <Article>
        <ArticleType>C</ArticleType>
        <ArticleNo>
        </ArticleNo>
        <ArticleConctent>第 一 節 登記機關</ArticleConctent>
      </Article>
      <Article>
        <ArticleType>A</ArticleType>
        <ArticleNo>第 2 條</ArticleNo>
        <ArticleConctent>（刪除）</ArticleConctent>
      </Article>
      <Article>
        <ArticleType>A</ArticleType>
        <ArticleNo>第 2-1 條</ArticleNo>
        <ArticleConctent>登記機關依第一條及民法第七百五十八條辦理之。</ArticleConctent>
      </Article>
      <Article>
        <ArticleType>C</ArticleType>
        <ArticleNo>
        </ArticleNo>
        <ArticleConctent>第 一 章之一 登記規費</ArticleConctent>
      </Article>
      <Article>
        <ArticleType>A</ArticleType>
        <ArticleNo>第 2-2 條</ArticleNo>
        <ArticleConctent>登記規費依本法之規定徵收之。</ArticleConctent>
      </Article>
      <Article>
        <ArticleType>C</ArticleType>
        <ArticleNo>
        </ArticleNo>
        <ArticleConctent>第 二 章 附則</ArticleConctent>
      </Article>
      <Article>
        <ArticleType>A</ArticleType>
        <ArticleNo>第 3 條</ArticleNo>
        <ArticleConctent>本法自公布日施行。</ArticleConctent>
      </Article>"""


def _collection(*laws: str) -> bytes:
    body = "".join(laws)
    return (
        '<?xml version="1.0" encoding="utf-8"?>\r\n'
        f'<Laws UpdateDate="2026/11/27 上午 12:00:00">\r\n{body}</Laws>\r\n'
    ).encode()


def _zip(name: str, data: bytes) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(name, data)
        archive.writestr("manifest.csv", b"x")
    return buffer.getvalue()


def _corpus(root: Path, **records: Any) -> CorpusSpec:
    return CorpusSpec.model_validate(
        {
            "id": "tw_law",
            "title": "t",
            "sources": {"root": str(root), "snapshot": "current.txt"},
            "fetch": {
                "kind": "archive_url",
                "listing": LAWS,
                "files": BASE,
                "archive": "ChLaw",
                "archives": {"ChOrder": ORDERS},
                "edition": "20261205",
                "paths": ["*.xml"],
                "records": {
                    "member": "*.xml",
                    "element": "Law",
                    "url": "LawURL",
                    "id": "pcode=(?P<id>[A-Za-z0-9]+)",
                    "where": {"LawAbandonNote": ""},
                    **records,
                },
            },
            "provenance": {
                "base_url": BASE,
                "archive_suffix": ".zip",
                "url_map": "url_map.jsonl",
            },
        }
    )


def _fetch(root: Path, laws: bytes, orders: bytes, **records: Any) -> tuple[CorpusSpec, Any]:
    served = {LAWS: _zip("ChLaw.xml", laws), ORDERS: _zip("ChOrder.xml", orders)}
    asked: list[str] = []

    def opener(url: str, headers: dict[str, str], timeout: float) -> io.BytesIO:
        asked.append(url)
        return io.BytesIO(served[url])

    corpus = _corpus(root, **records)
    report = Fetcher(corpus, opener=opener, sleep=lambda _: None).run()
    # Each archive once; a rerun of the same day's edition asks for nothing.
    assert sorted(asked) in ([LAWS, ORDERS], [])
    return corpus, report


LAND = _law("D0060001", "土地登記法", articles=ARTICLES)
REPEALED = _law("D0060002", "舊土地法", abandon="廢")
ORDER = _law("D0060003", "土地登記規則")


def test_each_record_in_force_is_a_document_cited_at_its_page(tmp_path: Path) -> None:
    corpus, report = _fetch(tmp_path, _collection(LAND, REPEALED), _collection(ORDER))
    assert report.editions == {"archive": "20261205", "ChOrder": "20261205"}
    lines = (tmp_path / "current.txt").read_text(encoding="utf-8").splitlines()
    # The repealed law (`廢`) is in the archive, ✗ in the snapshot.
    assert [x for x in lines if not x.startswith("#")] == [
        "ChLaw_20261205/ChLaw/D0060001.xml",
        "ChOrder_20261205/ChOrder/D0060003.xml",
    ]
    assert corpus.url_for("ChLaw_20261205/ChLaw/D0060001.xml") == (
        f"{BASE}LawClass/LawAll.aspx?pcode=D0060001"
    )
    written = (tmp_path / "fetch.jsonl").read_text("utf-8").splitlines()
    manifest = [json.loads(x) for x in written if x]
    record = next(m for m in manifest if m["path"].endswith("D0060001.xml"))
    assert record["group"] == "ChLaw_20261205/ChLaw.xml"
    assert record["sha256"] and record["bytes"] > 0


def test_a_rerun_splits_nothing_again(tmp_path: Path) -> None:
    _fetch(tmp_path, _collection(LAND), _collection(ORDER))
    written = (tmp_path / "ChLaw_20261205/ChLaw/D0060001.xml").stat().st_mtime_ns
    _fetch(tmp_path, _collection(LAND), _collection(ORDER))
    assert (tmp_path / "ChLaw_20261205/ChLaw/D0060001.xml").stat().st_mtime_ns == written


def test_two_records_with_one_id_stop_the_fetch(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="two records are D0060001"):
        _fetch(tmp_path, _collection(LAND, LAND), _collection(ORDER))
    assert not (tmp_path / "current.txt").exists()


def test_a_record_whose_url_states_no_id_stops_the_fetch(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="matches"):
        _fetch(tmp_path, _collection(LAND), _collection(ORDER), id="code=(?P<id>Z\\d+)")


def test_records_need_a_url_map_and_an_id_group(tmp_path: Path) -> None:
    spec = _corpus(tmp_path).model_dump()
    spec["provenance"]["url_map"] = None
    with pytest.raises(ValueError, match="url_map"):
        CorpusSpec.model_validate(spec)
    spec = _corpus(tmp_path).model_dump()
    spec["fetch"]["records"]["id"] = "pcode=(\\w+)"
    with pytest.raises(ValueError, match="id"):
        CorpusSpec.model_validate(spec)


def test_records_and_archives_change_no_other_corpus_hash(tmp_path: Path) -> None:
    spec = _corpus(tmp_path).model_dump(mode="json")
    del spec["fetch"]["records"], spec["fetch"]["archives"]
    assert "records" not in CorpusSpec.model_validate(spec).model_dump(mode="json")["fetch"]
    assert "archives" not in CorpusSpec.model_validate(spec).model_dump(mode="json")["fetch"]


def _extract(tmp_path: Path) -> tuple[Any, Any]:
    corpus, _ = _fetch(tmp_path, _collection(LAND), _collection(ORDER))
    path = tmp_path / "ChLaw_20261205/ChLaw/D0060001.xml"
    profile = default_registry().get("tw_law@1.0")
    raw = XmlExtractor().extract(path, title="x", url="u", profile=profile)
    return raw, Structurer(profile).apply(raw)


def test_heading_rows_open_divisions_and_articles_cite_as_practice_does(tmp_path: Path) -> None:
    raw, doc = _extract(tmp_path)
    assert raw.extraction.warnings == []
    profile = default_registry().get("tw_law@1.0")
    e = get("markup")
    b = Builder(
        doc=doc,
        chunker=e.id,
        version=e.version,
        config=ChunkConfig(max_tokens=1024, min_tokens=0),
        profile=profile,
    )
    chunks = {c.identifier: c for c in e.fn(doc, b)}
    assert "土地登記法第1條" in chunks and "土地登記法第2-1條" in chunks
    first = chunks["土地登記法第1條"]
    assert (first.regulation_type, first.regulation_number, first.about) == (
        "法律",
        "D0060001",
        "土地登記法",
    )
    assert first.heading_path == "土地登記法 › 第 一 章 總則 › 第 1 條"
    later = chunks["土地登記法第2-1條"]
    assert later.heading_path == "土地登記法 › 第 一 章 總則 › 第 一 節 登記機關 › 第 2-1 條"
    # A chapter inserted later (`第 一 章之一`) is a chapter of its own, ✗ the 第 一 章.
    inserted = chunks["土地登記法第2-2條"]
    assert inserted.heading_path == "土地登記法 › 第 一 章之一 登記規費 › 第 2-2 條"
    # A chapter after a section closes it: 第 3 條 is in 第 二 章 only.
    assert chunks["土地登記法第3條"].heading_path == "土地登記法 › 第 二 章 附則 › 第 3 條"
    # The repealed article (`（刪除）`) is counted, not emitted; the history is not text.
    assert "土地登記法第2條" not in chunks
    assert not any("制定公布" in c.body for c in chunks.values())
    assert "本法未規定者" in first.body
    # `章` is the chapter; the record states no effective day, so none is made up.
    assert first.chapter == "第 一 章 總則" and first.effective_date is None


@pytest.mark.parametrize(
    ("stated", "day"), [("20260101", "2026-01-01"), ("99991231", None), ("", None)]
)
def test_the_effective_day_is_iso_never_the_sentinel(stated: str, day: str | None) -> None:
    import re

    import yaml

    attrs = yaml.safe_load(Path("registry/dialects/moj_tw@1.0.yaml").read_text("utf-8"))
    rules = attrs["units"]["attrs"]["law"]
    parts = []
    for name in ("effective_year", "effective_month", "effective_day"):
        found = re.search(rules[name][0].split("~", 1)[1], stated)
        parts.append(found.group("value") if found else None)
    assert ("-".join(parts) if all(parts) else None) == day  # type: ignore[arg-type]


def test_a_lenient_corpus_drops_only_the_strict_x509_profile() -> None:
    context = _lenient_context()
    assert not context.verify_flags & ssl.VERIFY_X509_STRICT
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
    assert CorpusSpec.load("corpora/tw_law.yaml").fetch.x509_strict is False  # type: ignore[union-attr]


def test_law_references_take_another_texts_title_and_never_this_one() -> None:
    import re

    import yaml

    spec = yaml.safe_load(Path("registry/profiles/tw_law@1.0.yaml").read_text("utf-8"))
    pattern = re.compile(spec["signals"]["lists"]["law_references"][0]["pattern"])
    cases = {
        "登記機關依第一條及民法第七百五十八條辦理之。": ["民法第七百五十八條"],
        "本標準依規費法第十條訂定之。": ["規費法第十條"],
        "出租人收回其農業用地時,不適用平均地權條例第十一條": ["平均地權條例第十一條"],
        "依兒童及少年福利與權益保障法第四十九條規定": ["兒童及少年福利與權益保障法第四十九條"],
        "本辦法依科學技術基本法第十七條訂定之。": ["科學技術基本法第十七條"],
        "保險業依本法第一百四十六條之五": [],
        "當事人行使本法第三條之權利": [],
    }
    for text, refs in cases.items():
        assert [m.group("ref") for m in pattern.finditer(text)] == refs, text
