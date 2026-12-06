# SOURCE_FR_KALI.md — Ravel

France's collective labour agreements in force, in French: corpus `fr_kali`, profile
`fr_kali@1.0`, dialect `kali@1.0`. `SOURCES_NEXT.md` #5. LEGI's schema, read by the generic
`xml` extractor with the links `fr_legi` taught it (`SOURCE_FR_LEGI.md` §3); no code of its
own. Built by the process in `ADDING_A_SOURCE.md`.

## 1. The source

| | |
|---|---|
| publisher | DILA (Direction de l'information légale et administrative), KALI open data |
| index | `https://echanges.dila.gouv.fr/OPENDATA/KALI/`: one full dump, `Freemium_kali_global_<yyyymmdd-hhmmss>.tar.gz`, then daily increments |
| holds | the collective agreements (conventions collectives nationales, régionales, départementales), the agreements and amendments concluded under them (accords, avenants, protocoles, annexes, adhésions), and the ministerial orders that extend them to a whole branch (arrêtés d'extension) |
| format | LEGI's: a text's table of contents `texte/struct/…/KALITEXT*.xml`, its title `texte/version/…`, sections `section_ta/…/KALISCTA*.xml`, one article version `article/…/KALIARTI*.xml` |
| licence | Licence Ouverte / Open Licence 2.0 |
| status | ✗ not the official text. Légifrance is the official reading; an extension order's official publication is the Journal officiel |

## 2. Fetch (`kind: archive_index`)

    ravel sources fetch fr_kali

The newest full dump: `Freemium_kali_global_20261108-140000.tar.gz`, 193,372,077 bytes, 45,129
texts (`texte/struct/*.xml` under `kali/global/`). Unlike LEGI, KALI files by type, ✗ by
text: no `en_vigueur` tree to choose, so every text is a document and the links decide what
is in force. A file is cited as its member of the dump, as in LEGI. The increments are not
applied.

## 3. Extract (`xml`, dialect `kali`)

LEGI's links (`LIEN_TXT`, `LIEN_SECTION_TA`, `LIEN_ART`), with KALI's states of force: an
agreement is in force as `VIGUEUR`, `VIGUEUR_ETEN` (extended by order to every employer of the
branch) or `VIGUEUR_NON_ETEN` (binding only on the signatories' members). Only links in one of
the three are followed, so only the version of each article in force is read.

**A text listed with nothing in force is empty, ✗ failed** (`links.empty_when_nothing_kept`):
13,916 of 45,129, each with `etat=""` or a state out of force on every link.

**The title is `TITREFULL`.** KALI's `TITRE` is often the subject alone (`AMÉNAGEMENT -
RÉDUCTION DU TEMPS DE TRAVAIL`), shared by agreements of many branches; `TITREFULL` adds the
kind and the day (`… Protocole d'accord du 18 août 1998`).

## 4. Identity

| field | value |
|---|---|
| `identifier` | `{TITREFULL}, art. {NUM}`: `Convention collective nationale des hôtels, cafés restaurants (HCR) du 30 avril 1997, art. 1er`; a section outside any article by the sections over it; the text's own text by its title |
| `regulation_type` | `NATURE` as KALI writes it: `ARRETE`, `Avenant`, `Accord`, `AVENANT`, `ACCORD`, `Convention collective nationale` … (case as stated) |
| `regulation_number` | the text's KALI id, `KALITEXT000005640939` |
| `about` | `TITREFULL` |
| `year`, `effective_date` | of `DERNIERE_MODIFICATION`, the text's last modification |

## 5. Signals

`article_references` (`L132-23`), `law_references` (`Loi n° 2008-789`), `eu_references`, and
`nota`, as `fr_legi`'s.

## 6. Build (2026-12-06)

    ravel build fr_kali --no-fetch -w work/std --out work/std/bundles/fr_kali --base-url http://localhost:8000/v1 --queue

| | |
|---|---|
| texts | 45,129 considered, 31,213 extracted, 13,916 empty, 0 failed; generation `66fdf6bde3ff` |
| by type (texts) | 8,889 `ARRETE`, 8,696 `Avenant`, 7,643 `Accord`, 1,745 `AVENANT`, 1,328 `ACCORD`, 481 `Annexe`, 340 `Adhésion par lettre`, 317 `Convention collective nationale` … |
| chunks | 216,697; 100% with an identifier; median 168 tokens, p90 730, p99 3,309 |
| by unit | 175,834 articles, 31,722 held by a section, 9,141 a text's own; 25,555 tables |
| over budget | 1 chunk over 8,192 tokens (15,109: `Accord national du 16 janvier 1979 relatif au champ d'application …`, one block); 2,693 chunks are parts |
| signals | `article_references` 23.3%, `law_references` 3.9%, `eu_references` 100 chunks, `nota` 1.2% |
| embed | verify-backend min cosine 1.00000; 108.7 min on vLLM; bundle run `c08e752432a3` |
| Vera | loaded in `std`, 108 clusters, canary 1.00000 |

**Dates past the snapshot.** 1,584 chunks (48 texts) have a `DERNIERE_MODIFICATION` after
2026: 46 texts in 2027-2028, as KALI states them, and two typed wrongly at the source,
`2207-03-05` (an avenant of 5 March 2007) and one `2999`. Kept as stated.

**Shared identifiers.** 8,762 citations are each shared by several chunks of text (21,743
chunks, tables and parts aside): an agreement that numbers its articles again in each annex,
and texts with one title (`Convention collective nationale des organismes publics et
coopératifs de l'habitat social du 6 avril 2017 … , art. 2`, 43 chunks). `heading_path` and
`source_url` tell them apart.
