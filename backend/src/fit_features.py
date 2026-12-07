"""Step 1.2: fit the request feature transformer on training data only, save it,
reload it, and verify the reloaded copy gives identical output.

Run from the repository root:
    python backend/src/fit_features.py

Outputs:
    artifacts/feature_transformer.joblib
    docs/results/step1_2_feature_pipeline.md
"""

import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from features import (  # noqa: E402
    REQUEST_COLUMNS,
    RequestFeatureTransformer,
    load_transformer,
    save_transformer,
)


CLEAN_PATH = Path("data/processed/sr_bh_clean.csv")
ARTIFACT_PATH = Path("artifacts/feature_transformer.joblib")
REPORT_PATH = Path("docs/results/step1_2_feature_pipeline.md")


def main() -> None:
    df = pd.read_csv(CLEAN_PATH, low_memory=False)
    df[REQUEST_COLUMNS] = df[REQUEST_COLUMNS].fillna("")

    train = df[df["split"] == "train"]
    test = df[df["split"] == "test"]
    print(f"Train rows: {len(train):,}  Test rows: {len(test):,}")

    t0 = time.time()
    transformer = RequestFeatureTransformer().fit(train[REQUEST_COLUMNS])
    fit_seconds = time.time() - t0
    print(f"Fitted on training data only in {fit_seconds:.1f}s")

    ARTIFACT_PATH.parent.mkdir(parents=True, exist_ok=True)
    save_transformer(transformer, ARTIFACT_PATH)

    reloaded = load_transformer(ARTIFACT_PATH)
    sample = test[REQUEST_COLUMNS].head(2000)
    original_out = transformer.transform(sample)
    reloaded_out = reloaded.transform(sample)
    identical = (original_out != reloaded_out).nnz == 0

    t1 = time.time()
    test_out = reloaded.transform(test[REQUEST_COLUMNS])
    transform_seconds = time.time() - t1

    n_text = len(reloaded.tfidf_.vocabulary_)
    n_numeric = len(reloaded.numeric_columns_)
    size_mb = ARTIFACT_PATH.stat().st_size / (1024 ** 2)

    print(f"Reload check identical: {identical}")
    print(f"Feature count: {test_out.shape[1]} ({n_text} text + {n_numeric} numeric)")
    print(f"Transformed test set: {test_out.shape}, nnz={test_out.nnz:,}")
    print(f"Saved: {ARTIFACT_PATH.resolve()} ({size_mb:.2f} MB)")

    if not identical:
        raise SystemExit("Reloaded transformer output differs from original. Investigate.")

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(
        "# Step 1.2: Feature Pipeline\n\n"
        "Request text is built from `request_http_method`, `request_http_request` "
        "(path and query string) and `request_body`. Response fields are not used.\n\n"
        "Transformer: character n-gram TF-IDF (`char_wb`, 3 to 5, max 20,000 features, "
        "min_df=5, sublinear_tf) concatenated with standardized engineered features "
        "(length, special-character counts, quote and separator counts, SQL and shell "
        "keyword counts, traversal markers, percent-encoding and decode-length delta).\n\n"
        "| Item | Value |\n|---|---|\n"
        f"| Fitted on | training split only ({len(train):,} rows) |\n"
        f"| Text features (TF-IDF) | {n_text:,} |\n"
        f"| Engineered numeric features | {n_numeric} |\n"
        f"| Total features | {test_out.shape[1]:,} |\n"
        f"| Fit time | {fit_seconds:.1f} s |\n"
        f"| Test set transform time | {transform_seconds:.1f} s ({len(test):,} rows) |\n"
        f"| Saved artifact | `artifacts/feature_transformer.joblib` ({size_mb:.2f} MB) |\n"
        f"| Reload check (first 2,000 test rows identical) | {identical} |\n",
        encoding="utf-8",
    )
    print(f"Saved: {REPORT_PATH.resolve()}")


if __name__ == "__main__":
    main()
