# SOURCE_TW_LAW.md — Ravel

Taiwan's laws and orders in force, in Chinese: corpus `tw_law`, profile `tw_law@1.0`,
dialect `moj_tw@1.0`. `SOURCES_NEXT.md` #9. Read by the generic `xml` extractor; two
generic fetch rules were added (§2), the rest is YAML. Built by the process in
`ADDING_A_SOURCE.md`.

## 1. The source

| | |
|---|---|
| publisher | Ministry of Justice, Laws & Regulations Database of the Republic of China (全國法規資料庫, law.moj.gov.tw), keyless OpenAPI (`/api/swagger/docs/v1`) |
| format | `api/Ch/Law/XML` (6.2 MB zip, `ChLaw.xml`) and `api/Ch/Order/XML` (26.2 MB zip, `ChOrder.xml`) on 2026-12-05: one XML file holding every law, one every order, a `<Law>` per text |
| licence | Open Government Data License, version 1.0 |
| status | ✗ not the official text. The official publication is the Presidential Office Gazette (總統府公報) and the Executive Yuan Gazette (行政院公報) |
| updates | in place; `<Laws UpdateDate="2026/11/27 …">` dates the content, the file name carries no date |

data.gov.tw's datasets 18289 / 18290 name the same files at `sendlaw.moj.gov.tw`, which did
not answer from outside Taiwan on 2026-12-05; the OpenAPI is the same database.

## 2. Fetch (`kind: archive_url`)

    ravel sources fetch tw_law      # 2 archives, 32.4 MB, 93 s; 8,283 texts written

The fetch day is the edition, `ChLaw_<yyyymmdd>/`, as for `de_gii`. Two generic rules:

- **`fetch.archives`**: more archives of the same collection, name → URL, each fetched and
  unpacked like the main one (the orders beside the laws). An archive is saved under its
  name and the day, not the publisher's file name, so a corpus with `archives` names
  `provenance.url_map`: without `records` or `index`, each member is cited there as
  `<archive url>#<member>` (Hong Kong; `archive_index` too, for DILA's case law). The
  loader refuses `archives` without it.
- **`fetch.records`**: a member that holds many documents is cut into one file per record,
  `{member folder}/{id}.xml`: the `element` (`Law`), the child holding its URL (`LawURL`),
  a regex with an `id` group over that URL (`pcode=(?P<id>…)`), and a `where` filter on
  children (`LawAbandonNote: ""`: 322 repealed laws and 3,204 repealed orders, `廢`, are
  left out). Each file is cited at the URL its record states, through `url_map`
  (`https://law.moj.gov.tw/LawClass/LawAll.aspx?pcode=A0000001`). Two records with one id,
  or a URL with no id, stop the fetch. A `.records` marker makes a rerun split nothing.

Both are dumped only when set, so no other corpus's `config_hash` changes.

**TLS.** law.moj.gov.tw's certificate has no Subject Key Identifier, which curl and browsers
accept and Python 3.13 refuses under `VERIFY_X509_STRICT`. `fetch.x509_strict: false` drops
that flag for this corpus only; the chain, the expiry and the hostname are still verified.

## 3. Extract (`xml`, dialect `moj_tw`)

The record is flat: its front matter, then `<LawArticles>`, one `<Article>` per row in order.

| element | read as |
|---|---|
| `Law` | the unit `law`: `LawName`, `LawURL` (`pcode`, its number), `LawLevel` (`憲法`, `法律`, `命令`), `LawCategory` (`行政＞內政部＞地政目`, the authority its second step), `LawModifiedDate`, `LawEffectiveDate` |
| `Article` with an `ArticleNo` | the unit `article`, `第 15-1 條` (第十五條之一) |
| `Article` without one | a heading row, `第 一 章 總則`: a division by the designator it names, 編 > 章 > 節 > 款 > 目 (`division1`..`division5`), running to the next heading as deep or shallower (`units.flat`). 7 orders head their parts `甲 總則`: chapters |
| `LawForeword` | the Constitution's preamble |
| `LawHistories`, `LawAttachements` | skipped: the amendment history is not text, the attachments are file names served apart |

A part inserted later keeps its `之一` in the marker (`第 七 編之一 協商程序`), so it is a
part of its own. The xml extractor's NFKC turns full-width punctuation into ASCII (`，` reads
`,`), as for `jp_egov`.

**Repealed in place.** A provision whose whole text is `（刪除）` is counted in `reserved`
(3,155) and not emitted.

## 4. Identity

| field | value |
|---|---|
| `identifier` | `民法第184條` · `民法第15-1條` · `民法 第 二 編 第 一 章 第 一 節` (a heading with rows only under it, named within the headings that hold it) · `民法` |
| `regulation_type` | `憲法`, `法律`, `命令` |
| `regulation_number` | the database's code, `B0000001`: a law keeps it when renamed |
| `about` | the title |
| `year` | of its latest amendment (`LawModifiedDate`), ✗ the year it was made |
| `effective_date` | `LawEffectiveDate` written `2025-09-09`, where the record states a day (8.4% of chunks); `99991231`, a day not yet set, is left empty |
| `enacting_body` | the authority it is filed under (`內政部`), 45 in all (99.2%) |
| `chapter` | the innermost `章`, else `編` (49.3%: most orders have no chapters) |

Sections restart in each chapter and chapters in each part, so a division is cited within
the divisions above it (identifier templates are lists tried in order). The trial had 655
repeated identifiers before that and before `之一`; the build has none.

## 5. Signals

| column | read from |
|---|---|
| `law_references` | `依民法第一百八十四條`, `適用平均地權條例第十一條`: a title ending in 法, 條例, 規則 … then 第…條. `本法`, `本條例` are this text and are not taken |
| `article_references` | `第三條`, `第十五條之一` |

## 6. The first build (2026-12-05)

```bash
ravel sources fetch tw_law                         # 2 archives, 32.4 MB; 8,283 texts, 93 s
W=work/std
ravel extract tw_law -w $W                         # 8,283 extracted, 0 failed, 186 s
ravel chunk   tw_law -w $W --enforce               # 170,329 chunks, 100% with an identifier, 94 s
ravel signals tw_law -w $W                         # 13 s
ravel build   tw_law --no-fetch -w $W --out $W/bundles/tw_law --base-url http://localhost:8000/v1 --queue
                                                   # verify-backend (min cosine 1.00000), queued
```

| | |
|---|---|
| texts | 8,283: 7 `憲法`, 1,022 `法律`, 7,254 `命令` |
| units | 159,249 provisions; 116 / 8,202 / 2,587 / 156 / 14 division chunks at depth 1 to 5; 5 texts are one chunk |
| chunks | 170,329 (126,566 `命令`, 43,532 `法律`, 231 `憲法`); median 67 tokens; 19 over 4,096, 2 over 8,192 |
| identifiers | 100%; 170,329 distinct |
| `law_references` | 8,924 chunks (5.2%) |
| `article_references` | 27,060 (15.9%) |
| warnings | 0; 0 unknown elements |

Embedded 2026-12-05 (`ravel queue run`, 31.9 min, vectors `058f499fdcfc`; 5 rows re-embedded
from the card's template at cosine 1.00000) and published with its `embedding` column as
`Azzindani/TW_LAWS_2612` (card: `datasets/TW_LAWS_2612.md`), Hub commit fa51afe: 170,329
rows and 31 columns in 1 shard, read back from the parquet metadata.
