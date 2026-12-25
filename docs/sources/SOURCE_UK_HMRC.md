# SOURCE_UK_HMRC.md — Ravel

HMRC's internal manuals: corpus `uk_hmrc`, profile `uk_hmrc@1.0`, dialect `hmrc_manual@1.0`.
How HM Revenue and Customs tells its own staff to apply tax law, published on GOV.UK. Guidance
on the law, ✗ the law: the Acts are in `uk_legislation`.

## 1. The source

| | |
|---|---|
| publisher | HM Revenue and Customs, www.gov.uk |
| format | JSON per section from the content API, the text as HTML in `details.body` |
| size | 86,207 sections in 254 manuals (2026-12-25) |
| licence | Open Government Licence v3.0 |
| limit | GOV.UK allows 10 requests a second; the fetch asks for about half |

## 2. Fetch (`kind: json_api`)

    ravel sources fetch uk_hmrc

The search API lists every section, 1,500 a page. Each is fetched from
`/api/content/hmrc-internal-manuals/…` and cited at the page a reader opens
(`fetch.item_page`); `fetch.jsonl` keeps the address the bytes came from. A manual HMRC made
to test its publishing system (77 sections) is skipped.

## 3. Extract (`xml`, dialect `hmrc_manual`)

- **A section is one chunk**: it is short and has a reference of its own.
- **Left out**: contents pages, and sections whose whole text is a notice that there is none:
  archived, moved, withdrawn or replaced (some forty wordings, with at most 300 characters on
  where to look), or withheld under the Freedom of Information Act. 23,914 of 86,130 files.
  One withheld in part stays, and so does guidance standing under a notice.
- The banner `Some content of this manual is being considered for archiving` is taken off the
  2,754 debt-management sections that carry it; their guidance holds and stays.
- A section names its manual only by address, and many a title is `Introduction` without it:
  the heading is composed of both (`capital-gains—Introduction`).

## 4. Identity

`HMRC CG64200`.

## 5. Signals and references

- `manual_references`: `HMRC BIM45032`, in about half of 1,500 sections sampled.
- `act_references`: `CTA 2009 s. 54`, `Income Tax Act 2007 s. 64`, as the manual names the
  Act: its short form and its full title are two values. In about a quarter.
- References resolve across all manuals (`references.document: corpus`).
