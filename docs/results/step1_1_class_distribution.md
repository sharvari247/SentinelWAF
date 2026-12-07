# Step 1.1: Class Distribution (SR-BH 2020, cleaned)

Source: `data/raw/data_capec_multilabel.csv`. Split: stratified 80% train / 20% test, random_state=42.

| Class | Train | Test | Total | Share of total |
|---|---:|---:|---:|---:|
| Normal | 72,765 | 18,192 | 90,957 | 24.47% |
| SQL Injection | 146,325 | 36,581 | 182,906 | 49.20% |
| OS Command Injection | 2,352 | 588 | 2,940 | 0.79% |
| Path Traversal | 9,205 | 2,301 | 11,506 | 3.09% |
| Protocol Manipulation | 2,578 | 644 | 3,222 | 0.87% |
| Other Attack | 64,191 | 16,048 | 80,239 | 21.58% |
| **All** | **297,416** | **74,354** | **371,770** | 100.00% |

## Cleaning log

- Raw rows: 907,815
- Label columns found: 14
- Rows with no label: 0
- Rows with exactly one label: 898,577
- Rows with two or more labels: 9,238
- Duplicates removed (request fields + label set): 527,739
- Multi-label records excluded from baseline: 8,306

Remaining after cleaning: 371,770 records.
