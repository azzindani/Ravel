# SOURCE_US_IRM.md — Ravel

The Internal Revenue Manual: corpus `us_irm`, profile `us_irm@1.0`, dialect `irs_irm@1.0`. How the
IRS tells its own staff to deal with a taxpayer. Guidance on 26 U.S.C. (`us_code`) and 26 CFR
(`us_cfr`), ✗ the law.

## 1. The source

| | |
|---|---|
| publisher | Internal Revenue Service, www.irs.gov/downloads/irm |
| format | a zip per section, its XML and PDF |
| size | six parts of the manual, 809 zips, 237 MB (2026-12-26) |
| licence | a work of the United States Government, public domain |

Taken: 4 examining, 5 collecting, 8 appeals, 20 penalty and interest, 21 customer accounts, 25
special topics. ✗ Taken: the parts that run the agency (its computers, returns processing, staff
and offices), so a question on them finds nothing.

## 2. Fetch (`kind: listing`)

    ravel sources fetch us_irm

The download page lists fifty files a page; `follow` reads each next page. A section whose text
the IRS partly withholds is listed twice (`irm04-002-005.zip`, `…-005r.zip`), each with an
edition of its own: `newest` keeps the newer in the snapshot, 775 sections.

## 3. Extract and identity

- Each subsection is a chunk, cited by its section and heading: `IRM 4.8.11, Terms and Acronyms`.
  ! The file states no number for a subsection (the manual prints `4.8.11.1.6`), and none is
  made up. 290 such names stand more than once in their section; the heading path parts them.
- A paragraph holds its table, so `para` is read as a container and the table as a table.
- Left out: the transmittal, contents and index, and 56 sections withdrawn whole (`This IRM is
  obsolete.`, or a title over no text).

## 4. The build

`ravel trial us_irm --n 775` (2026-12-26): 719 extracted, 56 empty, 0 failed, 41,552 chunks, every
one with an identifier; 6 over the 4,096-token budget, the longest 6,118.
