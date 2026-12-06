# SOURCE_FR_JURI.md — Ravel

France's case law, in French: corpus `fr_juri`, profile `fr_juri@1.0`, dialect
`juri_dila@1.0`. `SOURCES_NEXT.md` #5. Court decisions, ✗ legislation: the first corpus of
the family that holds case law. Read by the generic `xml` extractor; no code of its own.
Built by the process in `ADDING_A_SOURCE.md`.

## 1. The source

| | |
|---|---|
| publisher | DILA (Direction de l'information légale et administrative), open data behind Légifrance |
| collections | JADE (Conseil d'État, administrative courts of appeal, some administrative tribunals), CASS (Cour de cassation, decisions published in its bulletin, and the Tribunal des conflits), INCA (Cour de cassation, unpublished decisions), CAPP (a selection of courts of appeal), CONSTIT (Conseil constitutionnel) |
| format | one XML per decision: `TEXTE_JURI_JUDI`, `TEXTE_JURI_ADMIN` or `TEXTE_JURI_CONSTIT`; `META` states it, `TEXTE/BLOC_TEXTUEL/CONTENU` is its text |
| licence | Licence Ouverte / Open Licence 2.0; personal names are pseudonymised by the publisher |
| status | ✗ not the official reading. Légifrance is |

## 2. Fetch (`kind: archive_index`, five archives)

    ravel sources fetch fr_juri

Each collection's newest full dump of 2026-11-08: JADE 1,321,670,142 bytes, INCA
695,955,092, CAPP 292,476,479, CASS 263,702,285, CONSTIT 13,482,292. 1,187,321 decisions
(`*/TEXT/*.xml`). A file is cited as its member of the dump. The daily increments are not
applied.

## 3. Extract (`xml`, dialect `juri_dila`)

A decision is one unit, its text one block whose lines are `<br/>`. Its heading is the title
as Légifrance cites it (`META_JURI/TITRE`); `META` and `LIENS` are skipped as text, read as
facts. 1,187,092 extracted, 229 failed (0.02%, under the tolerance of 0.1%): files that
produced no text.

**The first build waited on a lock it did not need.** Every file took the PDF reader's
process-wide lock, so 8 workers read one file at a time; a restart spent 14,242 s probing
the files already done. The lock is now taken for PDFs only (commit 877d7b9).

## 4. Identity

| field | value |
|---|---|
| `identifier` | the ECLI (`ECLI:FR:CCASS:2026:CR00812`); else the title (`Cour de cassation, criminelle, Chambre criminelle, 9 juin 2026, 24-85.090, Publié au bulletin`); else the Légifrance id |
| `regulation_type` | `NATURE`: `ARRET`, `ORDONNANCE`, `DC`, `QPC`, `AN` … |
| `regulation_number` | the case number (`24-85090`, `25MA01404`) |
| `enacting_body` | the court, one name per court (§6) |
| `year`, `effective_date` | the day of the decision (`DATE_DEC`) |

## 5. Signals

`code_references` (`articles 1240 et 1241 du code civil`), `text_references` (`loi n°
2016-1088`), `decision_references` (`n° 18-24.256`).

## 6. What the sources state wrongly or not at all

Counted 2026-12-06 over 1.03M chunked decisions, before the first embed, and corrected in
the profile (`identity.markup.values`, `valid`), read at chunk time: the extraction is kept.

- **One court, several names.** JADE states a court as each of its sources wrote it: 22
  courts under two to five spellings (`CAA de MARSEILLE` 22,671 decisions, `Cour
  Administrative d'Appel de Marseille` 24,318, `Cour administrative d'appel de Marseille`
  10,900; `Conseil d'Etat` 75,413 and `Conseil d'État` 41,284). Each is recorded as
  Légifrance names it in its titles.
- **JADE files every decision `Texte`.** A placeholder, ✗ a kind: the decision's kind
  (décision, arrêt, jugement, ordonnance) is stated nowhere in the file, so none is recorded.
- **No kind at all.** 10,871 CAPP and 377 CASS decisions state an empty `NATURE`.
- **Dates typed wrongly.** CAPP dates decisions of 2011 and 2017 `0201-…`
  (`Cour d'appel de Pau, 4 avril 2011, 11/00221` is `0201-04-04`): 8 decisions. A date
  outside 1700-2099 is left out, ✗ guessed at; the title keeps the right one.
