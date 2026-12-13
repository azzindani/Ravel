"""The National Diet's minutes: one sitting per file, its speeches its paragraphs, cited as
the sitting (`registry/dialects/kokkai@1.0.yaml`, `registry/profiles/jp_kokkai@1.0.yaml`)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from chunk import Builder, ChunkConfig, get
from extract.structure import Structurer
from extract.xml import XmlExtractor
from spec import default_registry
from spec.corpus import CorpusSpec

PROFILE = "jp_kokkai@1.0"


def _speech(order: int, speaker: str, text: str) -> str:
    return f"""<speechRecord><speechID>100105254X00319470806_{order:03d}</speechID>
<speechOrder>{order}</speechOrder><speaker>{speaker}</speaker><speakerYomi>よみ</speakerYomi>
<speakerGroup></speakerGroup><speakerPosition>委員長</speakerPosition><speakerRole></speakerRole>
<speech>{text}</speech><startPage>1</startPage><createTime>2019-01-01 00:00:00</createTime>
<updateTime>2019-01-01 00:00:00</updateTime>
<speechURL>https://kokkai.ndl.go.jp/txt/100105254X00319470806/{order}</speechURL></speechRecord>"""


def _sitting(*speeches: str) -> str:
    return f"""<data><numberOfRecords>1</numberOfRecords><numberOfReturn>1</numberOfReturn>
<startRecord>1</startRecord><records><record><recordData><meetingRecord>
<issueID>100105254X00319470806</issueID><imageKind>会議録</imageKind>
<searchObject>0</searchObject><session>1</session><nameOfHouse>衆議院</nameOfHouse>
<nameOfMeeting>予算委員会</nameOfMeeting><issue>第3号</issue><date>1947-08-06</date>
<closing></closing>{"".join(speeches)}
<meetingURL>https://kokkai.ndl.go.jp/txt/100105254X00319470806</meetingURL>
<pdfURL></pdfURL></meetingRecord></recordData></record></records></data>"""


def _chunks(tmp_path: Path, xml: str, max_tokens: int = 1024) -> tuple[Any, list[Any]]:
    path = tmp_path / "100105254X00319470806.xml"
    path.write_text(xml, encoding="utf-8")
    profile = default_registry().get(PROFILE)
    raw = XmlExtractor().extract(path, title="x", url="u", profile=profile)
    doc = Structurer(profile).apply(raw)
    e = get("markup")
    b = Builder(
        doc=doc,
        chunker=e.id,
        version=e.version,
        config=ChunkConfig(
            max_tokens=max_tokens, min_tokens=0, params=profile.spec.pipeline.chunk.params
        ),
        profile=profile,
    )
    return raw, list(e.fn(doc, b))


def test_a_sitting_is_one_cited_unit_and_its_speeches_its_paragraphs(tmp_path: Path) -> None:
    raw, chunks = _chunks(
        tmp_path,
        _sitting(
            _speech(0, "会議録情報", "昭和二十二年八月六日（水曜日）\n　出席委員"),
            _speech(1, "上林山榮吉", "○上林山委員長　これより会議を開きます。"),
            _speech(
                2,
                "苫米地義三",
                "○苫米地国務大臣　昭和二十二年法律第六十七号について申し上げます。",
            ),
        ),
    )
    assert raw.extraction.warnings == []
    # Three short speeches, one sitting: one chunk, ✗ one per speech.
    assert len(chunks) == 1
    (chunk,) = chunks
    assert chunk.identifier == "衆議院予算委員会第3号（1947-08-06）"
    assert (chunk.regulation_type, chunk.regulation_number) == (
        "会議録",
        "100105254X00319470806",
    )
    assert chunk.about == "衆議院予算委員会第3号"
    assert chunk.enacting_body == "衆議院"
    assert chunk.year == 1947
    # Each speech names its speaker in its own text; the metadata beside it is not read.
    # NFKC: the ideographic space after the speaker reads as a space.
    assert "○上林山委員長 これより会議を開きます。" in chunk.body
    assert "よみ" not in chunk.body and "kokkai.ndl.go.jp" not in chunk.body
    assert chunk.body.index("出席委員") < chunk.body.index("○苫米地国務大臣")


def test_a_long_sitting_is_split_on_speech_boundaries_with_one_citation(tmp_path: Path) -> None:
    speeches = [
        _speech(i, "某", f"○某委員　{'発言' * 60}第{i}の発言を終わります。")
        for i in range(1, 30)
    ]
    _, chunks = _chunks(tmp_path, _sitting(*speeches), max_tokens=256)
    assert len(chunks) > 1
    assert {c.identifier for c in chunks} == {"衆議院予算委員会第3号（1947-08-06）"}
    # No speech is cut between two parts: each opens a paragraph with its speaker.
    for c in chunks:
        assert c.body.lstrip().startswith("○某委員")


def test_the_corpus_reads_the_profile() -> None:
    corpus = CorpusSpec.load(Path(__file__).parents[1] / "corpora" / "jp_kokkai.yaml")
    assert corpus.extract.profile == PROFILE
