# BCCC-SFU-SQLInj-2023: Dataset Inspection (Phase 2 input, inspected early)

Source: `data/raw/BCCC-SFU-SQLInj-2023.csv` (local only, not committed).
Purpose: record what the file contains before Phase 2 robustness work. This is
not a Phase 2 result and is not used in the Phase 1 paper.

## Structure

- Header: `,Data`. Two columns: an index and one SQL query string per row.
- **No label column.** Every row is a query string; the file has no benign or
  attack label.
- 11,011 rows, no empty rows, no wrong-width rows, index 0 to 11,010.

## Content

| Check | Result |
|---|---|
| Exact duplicate queries | 0 |
| Duplicates after lowercasing and whitespace normalization | 8 |
| Query length (characters) | min 43, median 505, mean 514.7, p95 907, p99 965, max 1,049 |
| SR-BH request text length (for comparison) | median 99, mean 113.3, p95 230 |
| Queries starting with `select * from users ` | 10,956 (99.5%) |
| Contains `select` | 100% |
| Contains `or` / `and` | 99.8% |
| Contains `concat` / `chr` / `char` / `elt` | 80.1% |
| Contains SQL comment markers (`--`, `#`, `/*`) | 34.2% |
| Contains percent-encoding (`%XX`) | 633 |
| Contains hex literal (`0x...`) | 95 |
| Contains backslash-quote | 10,067 |
| Contains `union`, `sleep`/`benchmark`/`waitfor`, stacked `;`, `information_schema` | 0 each |
| Distinct characters / non-ASCII | 71 / 0 |
| Exact overlap with SR-BH request or body strings | 0 |

## What this means

1. **All rows look like SQL injection.** There is no benign class, so this file
   can measure detection recall only. It cannot measure false-positive rate.
   A benign comparison set is needed for Phase 2 (for example, the SR-BH Normal
   test rows, or a separately sourced benign set).
2. **Almost one template.** 99.5% of rows share one prefix. Its variety is in
   the encoding and the injected part. The set is much longer than SR-BH
   requests (median 505 vs 99 characters). Any robustness result on it will
   partly reflect this length and template difference.
3. **Different shape from SR-BH.** BCCC holds SQL query strings. SR-BH holds
   HTTP method, path and body. To run BCCC through the Phase 1 pipeline, the
   text has to be mapped into those fields, and that mapping is a design
   decision that belongs to Step 2.5.

## Phase 1 model applied to BCCC (inspection only)

The Configuration A model was run on all 11,011 rows. Each query was placed
in the path field with empty method and body. This is a format mismatch, so
treat these numbers as a sanity check, not a result.

| Predicted class | Rows | Share |
|---|---:|---:|
| Other Attack | 10,303 | 93.6% |
| SQL Injection | 559 | 5.1% |
| Path Traversal | 141 | 1.3% |
| Normal | 8 | 0.1% |

Flagged as non-Normal: 99.93%. The model sends most rows to Other Attack, not
SQL Injection, so its six-class output does not reflect BCCC's SQL-injection
labels. Detection of "any attack" looks high, but the category assignment does
not transfer. Phase 2 must report both views separately and justify the
field mapping.

## Decisions carried into Phase 2

- BCCC is used for recall (detection) only, unless a benign set is added.
- BCCC is not used in the Phase 1 paper.
- The field mapping for BCCC is fixed in Step 2.5 before any results are
  reported.
