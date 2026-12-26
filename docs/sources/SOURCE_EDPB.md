# SOURCE_EDPB.md — Ravel

Guidelines and recommendations of the European Data Protection Board: corpus `edpb`, profile
`edpb@1.0`, read by the `native` PDF extractor. How the authorities read the GDPR, ✗ the law,
which `eu_lex` holds.

> **Set aside 2026-12-26** (the user: no PDF sources). Set up and tried, ✗ embedded, ✗ published; its
> files are deleted. `ravel sources fetch edpb` gets them again.

## 1. The source

| | |
|---|---|
| publisher | European Data Protection Board, www.edpb.europa.eu |
| format | PDF with a text layer |
| size | 66 documents in the sitemap, 53 taken (2026-12-26) |
| licence | reuse authorised, commercial too, with the source acknowledged |

## 2. Fetch (`kind: listing`)

    ravel sources fetch edpb

The sitemap names a page per document; the first file a page links is its text as it stands.
✗ Taken: the drafts put to consultation, the two-page `at a glance` sheets, reports, and
translations. Also ✗: WP260 on transparency, which has no number to be cited by, the joint
guidelines with the Commission on the Digital Markets Act, still a draft, and documents whose
page links no file or only a draft.

## 3. Extract and identity

Numbers alone head: `2 SCOPE OF APPLICATION`, `2.1 Personal Data`, `Annex 1`. Larger type does
not, since text boxes and examples are set in it. Within a section the text divides at its
numbered paragraphs, cited by them: `EDPB Guidelines 3/2019 3.1.2Necessity of processing paragraph 27` (the text layer glues a heading to its number).

! PDF: a footnote stands in the text where its page ends, and an executive summary runs on to
the next numbered heading (22 identifiers stand in two places).

## 4. The build

`ravel trial edpb --n 60` (2026-12-26): 53 extracted, 0 failed, 5,190 chunks, every one with an
identifier, the longest 4,058 tokens.
