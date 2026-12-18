# Step 1.2: Feature Pipeline

Request text is built from `request_http_method`, `request_http_request` (path and query string) and `request_body`. Response fields are not used.

Transformer: character n-gram TF-IDF (`char_wb`, 3 to 5, max 5,000 features, min_df=5, sublinear_tf) concatenated with standardized engineered features (length, special-character counts, quote and separator counts, SQL and shell keyword counts, traversal markers, percent-encoding and decode-length delta).

| Item | Value |
|---|---|
| Fitted on | training split only (297,416 rows) |
| Text features (TF-IDF) | 5,000 |
| Engineered numeric features | 19 |
| Total features | 5,019 |
| Fit time | 76.7 s |
| Test set transform time | 16.3 s (74,354 rows) |
| Saved artifact | `artifacts/feature_transformer.joblib` (0.15 MB) |
| Reload check (first 2,000 test rows identical) | True |
