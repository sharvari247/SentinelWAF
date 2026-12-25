# Step 1.4: Baseline Evaluation (Configuration A)

Evaluated on the held-out test split: 74,354 records (stratified 20% of the cleaned SR-BH 2020 data). Predictions come from `artifacts/test_predictions.csv`, produced in Step 1.3.

## Overall metrics

| Metric | Value |
|---|---:|
| Accuracy | 0.9783 |
| Macro precision | 0.8614 |
| Macro recall | 0.9590 |
| Macro F1 | 0.8919 |
| Weighted precision | 0.9859 |
| Weighted recall | 0.9783 |
| Weighted F1 | 0.9811 |

## Per-class precision, recall and F1

| Class | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Normal | 0.9854 | 0.9539 | 0.9694 | 18,192 |
| SQL Injection | 0.9991 | 0.9917 | 0.9954 | 36,581 |
| OS Command Injection | 0.8393 | 0.9507 | 0.8915 | 588 |
| Path Traversal | 0.9853 | 0.9878 | 0.9865 | 2,301 |
| Protocol Manipulation | 0.3727 | 0.8913 | 0.5256 | 644 |
| Other Attack | 0.9866 | 0.9788 | 0.9827 | 16,048 |

## False-positive and false-negative rates (one-vs-rest)

FPR = share of other-class records predicted as this class. FNR = share of this class's records predicted as another class.

| Class | FPR | FNR |
|---|---:|---:|
| Normal | 0.0046 | 0.0461 |
| SQL Injection | 0.0008 | 0.0083 |
| OS Command Injection | 0.0015 | 0.0493 |
| Path Traversal | 0.0005 | 0.0122 |
| Protocol Manipulation | 0.0131 | 0.1087 |
| Other Attack | 0.0037 | 0.0212 |

## Binary view: Normal versus any attack

| Metric | Value |
|---|---:|
| Binary accuracy | 0.9853 |
| FPR (normal requests blocked) | 0.0461 (838 of 18,192) |
| FNR (attacks allowed) | 0.0046 (258 of 56,162) |

## Confusion matrix (counts)

| True \ Predicted | Normal | SQL Injection | OS Command Injection | Path Traversal | Protocol Manipulation | Other Attack |
|---|---:|---:|---:|---:|---:|---:|
| Normal | 17,354 | 11 | 27 | 8 | 720 | 72 |
| SQL Injection | 94 | 36,277 | 33 | 7 | 60 | 110 |
| OS Command Injection | 4 | 1 | 559 | 3 | 15 | 6 |
| Path Traversal | 5 | 0 | 8 | 2,273 | 8 | 7 |
| Protocol Manipulation | 33 | 0 | 15 | 4 | 574 | 18 |
| Other Attack | 122 | 20 | 24 | 12 | 163 | 15,707 |

Figure: `docs/results/figures/confusion_matrix_config_a.png`. Raw matrix: `docs/results/step1_4_confusion_matrix.csv`.

## Notes

- Results are performance against the SR-BH 2020 labels, not proof of real-world WAF effectiveness (see `docs/dataset_notes.md`).
- Multi-label records were excluded before training, so these results apply to single-label requests only.

## Protocol Manipulation analysis (training split)

Share of each class whose request target starts with /blog, /icons or / (ordinary site paths), with an empty body, and containing a `www.` or `.com` string. If the Protocol Manipulation label reflected a distinct request pattern, its profile would differ clearly from Normal. It does not, which suggests label noise or a weakly defined class.

| Class | Train rows | Ordinary site path | Empty body | www./.com string |
|---|---:|---:|---:|---:|
| Normal | 72,765 | 87.3% | 97.1% | 1.7% |
| Protocol Manipulation | 2,578 | 97.4% | 91.2% | 5.0% |
| SQL Injection | 146,325 | 97.1% | 95.8% | 0.4% |
