# SOURCE_UK_TAX_TREATIES.md — Ravel

The United Kingdom's double taxation treaties in force: corpus `uk_tax_treaties`, profile
`uk_tax_treaties@1.0`, dialect `govuk_page@1.0`. Which of two countries taxes what.

## 1. The source

| | |
|---|---|
| publisher | HM Revenue and Customs, www.gov.uk |
| format | a web page per text |
| size | 172 entries in the collection; 169 texts in force as web pages (2026-12-26) |
| licence | Open Government Licence v3.0 |

## 2. Fetch (`kind: listing`)

    ravel sources fetch uk_tax_treaties

The collection links a page per country, which links its texts. A text is taken by its title,
`… — in force`, ✗ its address: Andorra's convention is in force under an address that ends
`not-in-force`.

! **113 texts in force are PDF only and not in the corpus**, Canada's, Jersey's and Bangladesh's
among them. A question on one of those finds no treaty.

## 3. Extract and identity

The page's `govspeak` block alone is read, without the site's menus. Each article is a chunk:
`2008 UK-Netherlands Double Taxation Convention and Protocol — in force, Article 10`. A page
that joins a convention, its protocol and an exchange of notes numbers its articles more than
once (36 identifiers); the heading path tells them apart. A "synthesised text" is HMRC's own
reading aid.

## 4. The build

`ravel trial uk_tax_treaties --n 169` (2026-12-26): 169 extracted, 0 empty, 0 failed, 4,506
chunks, every one with an identifier, the longest 4,028 tokens.
