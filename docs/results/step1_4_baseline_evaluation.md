# Step 1.4: Baseline Evaluation (Configuration A)

Evaluated on the held-out test split: 74,354 records (stratified 20% of the cleaned SR-BH 2020 data). Predictions come from `artifacts/test_predictions.csv`, produced in Step 1.3.

## Overall metrics

| Metric | Value |
|---|---:|
| Accuracy | 0.9770 |
| Macro precision | 0.8559 |
| Macro recall | 0.9602 |
| Macro F1 | 0.8867 |
| Weighted precision | 0.9861 |
| Weighted recall | 0.9770 |
| Weighted F1 | 0.9804 |

## Per-class precision, recall and F1

| Class | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Normal | 0.9855 | 0.9494 | 0.9671 | 18,192 |
| SQL Injection | 0.9993 | 0.9912 | 0.9953 | 36,581 |
| OS Command Injection | 0.8306 | 0.9507 | 0.8866 | 588 |
| Path Traversal | 0.9840 | 0.9878 | 0.9859 | 2,301 |
| Protocol Manipulation | 0.3477 | 0.9037 | 0.5022 | 644 |
| Other Attack | 0.9884 | 0.9785 | 0.9834 | 16,048 |

## False-positive and false-negative rates (one-vs-rest)

FPR = share of other-class records predicted as this class. FNR = share of this class's records predicted as another class.

| Class | FPR | FNR |
|---|---:|---:|
| Normal | 0.0045 | 0.0506 |
| SQL Injection | 0.0006 | 0.0088 |
| OS Command Injection | 0.0015 | 0.0493 |
| Path Traversal | 0.0005 | 0.0122 |
| Protocol Manipulation | 0.0148 | 0.0963 |
| Other Attack | 0.0032 | 0.0215 |

## Binary view: Normal versus any attack

| Metric | Value |
|---|---:|
| Binary accuracy | 0.9842 |
| FPR (normal requests blocked) | 0.0506 (921 of 18,192) |
| FNR (attacks allowed) | 0.0045 (255 of 56,162) |

## Confusion matrix (counts)

| True \ Predicted | Normal | SQL Injection | OS Command Injection | Path Traversal | Protocol Manipulation | Other Attack |
|---|---:|---:|---:|---:|---:|---:|
| Normal | 17,271 | 16 | 31 | 9 | 807 | 58 |
| SQL Injection | 97 | 36,259 | 35 | 7 | 83 | 100 |
| OS Command Injection | 4 | 1 | 559 | 3 | 16 | 5 |
| Path Traversal | 5 | 0 | 5 | 2,273 | 11 | 7 |
| Protocol Manipulation | 28 | 0 | 14 | 5 | 582 | 15 |
| Other Attack | 121 | 7 | 29 | 13 | 175 | 15,703 |

Figure: `docs/results/figures/confusion_matrix_config_a.png`. Raw matrix: `docs/results/step1_4_confusion_matrix.csv`.

## Notes

- Results are performance against the SR-BH 2020 labels, not proof of real-world WAF effectiveness (see `docs/dataset_notes.md`).
- Multi-label records were excluded before training, so these results apply to single-label requests only.
