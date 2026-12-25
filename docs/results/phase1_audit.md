# Phase 1 Audit

Re-verification of Steps 1.1 to 1.4 from the saved artifacts, done before
Step 1.5. Each check was run on the files in the repo. Scripts live outside the
repo because they are one-off checks.

## Checks and results

| Check | Result |
|---|---|
| Raw rows / label columns | 907,815 / 14 |
| Raw rows with zero, one, two-or-more labels | 0 / 898,577 / 9,238 |
| Raw single-label Normal rows | 525,195 (58.45% of single-label rows; 57.85% of all raw rows) |
| Cleaning order | Dedup on request fields + label set (removes 527,739), then drop multi-label rows (8,306 remain after dedup) |
| Clean records | 371,770 = 907,815 - 527,739 - 8,306 |
| Clean split | train 297,416 / test 74,354 (stratified, seed 42) |
| Cleaning rerun after code fix | Byte-identical output (MD5 of `sr_bh_clean.csv` unchanged) |
| Metrics recomputed from `artifacts/test_predictions.csv` | Accuracy 0.9783, macro F1 0.8919 (matches Step 1.4 report) |
| Confusion matrix row sums vs support | Equal for every class |
| Saved model + transformer reload | Reproduces all 74,354 test predictions exactly (agreement 1.0) |
| Transformer output shape on test | 74,354 x 5,019 |
| Tuning uses test split | No. Tuning uses a 10% validation slice of train; test used once |
| Train/test request overlap | 373 test rows (0.50%) have a request text that also appears in train |
| Request texts with more than one class in the clean file | 728 |

## Issues found and status

1. **Paper prompt wording was wrong (fixed in the chat prompt, not in repo).**
   - The 8,306 multi-label figure is the count after deduplication. The raw
     count is 9,238.
   - Normal "58% of raw single-label rows" uses 525,195 / 898,577 = 58.45%.
     The earlier prompt divided by 907,815, which gave 57.85%.
2. **Latent cleaning bug (fixed).** `prepare_data.py` mapped records with no
   label to "Other Attack". The count of such records is zero, so no output
   changed. It now raises an error if any appear.
3. **Missing dependency (fixed).** `matplotlib` was not in
   `backend/requirements.txt`.
4. **Small train/test overlap (open; must be stated in the paper).** 0.50% of
   test rows have a request text seen in training. This is small but not zero.
   A stricter split that groups identical request texts would be a clean
   follow-up, but it is not needed for Phase 1.
5. **Identical requests with different labels (open; must be stated).** 728
   request texts carry more than one class. Together with the
   Protocol Manipulation profile in the Step 1.4 report, this is consistent with
   label noise in SR-BH 2020. The cause is not verified.
6. **Tuning scope (open).** Only two configurations were searched (depth 4 and
   6). Learning rate and min_child_weight were not varied.
7. **Protocol Manipulation label (open decision).** Its precision is 0.37 and
   86% of normal requests flagged as attacks were predicted as this class. The
   decision to keep, merge or drop it is still pending.

## Phase 2 input noted during this audit

BCCC-SFU-SQLInj-2023 was inspected. See [bccc_inspection.md](bccc_inspection.md).
It has no benign class, so it can measure detection recall only.
