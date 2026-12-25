# SOURCE_EU_TREATIES.md — Ravel

The European Union's primary law in English: corpus `eu_treaties`, profile `eu_treaties@1.0`,
dialect `eu_treaty@1.0`. The Treaty on European Union, the Treaty on the Functioning of the
European Union, their protocols, annexes and declarations, and the Charter of Fundamental
Rights. `eu_lex` lists CELEX sector 3 (acts) and so holds none of them.

## 1. The source

| | |
|---|---|
| publisher | Publications Office of the European Union, the Cellar (EUR-Lex) |
| format | Formex 4, two packages: `12016ME/TXT` (the treaties) and `12016P/TXT` (the Charter) |
| edition | Official Journal C 202 of 7 June 2016 |
| licence | reuse authorised (Commission Decision 2011/833/EU) |
| status | a consolidation for information; the treaties as signed are authentic |

## 2. Fetch (`kind: sparql`)

    ravel sources fetch eu_treaties   # 2 packages, 0.3 MB; 55 files (2026-12-25, 5 s)

The query names the two CELEX numbers: sector 1 holds every treaty in every version since
1951, and a superseded one would be cited as the law. ! A newer consolidation is a new number,
to be named here by hand.

## 3. Extract (`xml`, dialect `eu_treaty`)

- **Each file is a document**, ✗ the package: `eu_formex` reads a package as one act, which
  would number the articles of 40 texts as one.
- **Left out**: the tables of contents and of equivalences, the pages that only name a group
  of texts, and two draft decisions annexed to a declaration, whose dates have passed. ! One
  names the TFEU in its title and was first cited as the TFEU.
- Footnotes are dropped: they are the Journal's.

## 4. Identity

`TFEU, Article 101`, `TEU, Article 50`, `Charter, Article 8`, `Protocol (No 7), Article 3`.
! An annex's file names no parent, and `ANNEX I` is the title of two. Its sequence number in
the Journal says whose it is: `Protocol (No 3), Annex I, Article 1`, `TFEU, Annex I`.

A protocol's `Sole Article` is cited as the protocol.

## 5. Build

2026-12-25: 46 texts, 7 files left out (§3), 0 failed; 809 chunks, 133,403 tokens, the largest
4,023; every chunk cited. Signals: `regulation_references`, `paragraph_first` and
`paragraph_last` (10.9%). ✗ defined terms: the treaties define almost none, and the EU acts'
pattern found only `DESIRING to contribute, by …`.

Published 2026-12-25 as `Azzindani/EU_TREATIES_2612`, with vectors; the raw files are in
`Azzindani/RAW_EU_TREATIES`. Both were read back: every file at its size and hash.
