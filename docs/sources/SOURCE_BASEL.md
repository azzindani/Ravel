# SOURCE_BASEL.md — Ravel

The Basel Framework, the Basel Committee's standards for banks: corpus `basel`, profile
`basel@1.0`, dialect `bis_framework@1.0`. Standards, law only where a country made them so.

## 1. The source

| | |
|---|---|
| publisher | Basel Committee on Banking Supervision, Bank for International Settlements, www.bis.org |
| format | a web page per chapter |
| size | 124 chapters of 14 standards, the versions the framework's page lists (2026-12-26) |
| licence | © BIS; may be redistributed for non-commercial purposes |

## 2. Fetch (`kind: listing`)

    ravel sources fetch basel

A chapter's address holds the day it came into force and the day it was published.

## 3. Extract and identity

Each numbered paragraph is a chunk, cited as supervisors cite it, `CRE20.4`: the standard's
letters from the badge above the chapter's title, the number from the paragraph's own heading.
Its footnotes, folded under it on the page, are kept with it.

## 4. The build

`ravel trial basel --n 124` (2026-12-26): 124 extracted, 0 empty, 0 failed, 4,745 chunks, every
one with an identifier, none shared, the longest 4,063 tokens.
