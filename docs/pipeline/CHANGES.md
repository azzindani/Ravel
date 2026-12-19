# Changes — later rules of another corpus that changed each part

> Layer: **enrichment**, read after chunking and changing no chunk. Writes
> `later_changes.parquet`, loaded as its own table; Vera merges it into a result's `currency`
> (Vera `SCORING.md` §11). Outside `config_hash`.

## 1. Why

A CFR edition is the text as of its revision date. The Federal Register publishes every rule
that changes it afterwards, and both sit in one Vera domain. A plain agent applied
29 CFR 531.56(f), the 2021 "dual jobs" limits, as in force, though 89 FR 101884 (2024-12-17)
had removed it (Vera `HUMAN.md`, 2026-12-19). Nothing on the CFR result said a later rule
existed.

A Federal Register rule names the parts it changes in its header (`29 CFR Part 531`) and
what it does (`ACTION: Final rule; technical amendment.`): exact, where reading its text
would guess.

## 2. How it runs

```
uv run ravel changes us_cfr --bundle work/std/bundles/us_cfr
uv run ravel db changes us_cfr --from work/std/changes/us_cfr/later_changes.parquet --dsn "..."
```

1. Each change document (`changes.unit`: the `FR Doc.` number, ✗ the daily issue's `doc_id`)
   is read once, from its first chunk's first `head_chars`.
2. Its `action` must match `counts` (`(?:interim )?final rule`): a proposed rule or a notice
   changes nothing.
3. Each part its header `names` becomes a key (`{title} CFR Part {part}`), the target's own
   `regulation_number`.
4. Only changes dated after that part's `effective_date` (its edition) are kept: an earlier
   rule is already in the text.

`load/changes.py` refuses a file naming any part the corpus does not hold, then replaces
the corpus's rows in one transaction. Chunks and vectors are untouched.

All of it is the corpus file's `changes:` block (`corpora/us_cfr.yaml`).

## 3. Measured

`ravel changes us_cfr`, 2026-12-19: 248,761 Federal Register documents, 18,868 final rules,
29,465 parts named, **2,037 later than their part's edition, on 660 of 8,443 parts**
(75,432 of 275,628 chunks). One part has 315 (airworthiness directives).

## 4. Limits

* **The part, ✗ the section.** A rule naming Part 531 labels every section of it; which
  section it touched is in the rule, which the agent reads.
* **Only what the source holds.** A rule outside us_fr's years is not seen.
* **A label, ✗ a status.** The part is `amended`, never `revoked`: a rule removing one
  paragraph does not end the part.
