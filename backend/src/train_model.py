"""Step 1.3: train the multiclass XGBoost baseline (Configuration A).

Tuning uses a validation slice carved out of the training split. The test
split is used only once, for the final predictions. Tuning results are saved
after each configuration, so an interrupted run resumes where it stopped.

Run from the repository root:
    python -u backend/src/train_model.py

Outputs:
    artifacts/tuning_results.json        per-configuration tuning results (checkpoint)
    artifacts/xgb_baseline.json          trained model
    artifacts/label_classes.json         class-index mapping
    artifacts/test_predictions.csv       predicted class per test record
    docs/results/step1_3_training.md     tuning table and final settings
"""

import itertools
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier

sys.path.insert(0, str(Path(__file__).resolve().parent))
from features import REQUEST_COLUMNS, load_transformer  # noqa: E402


CLEAN_PATH = Path("data/processed/sr_bh_clean.csv")
TRANSFORMER_PATH = Path("artifacts/feature_transformer.joblib")
MODEL_PATH = Path("artifacts/xgb_baseline.json")
CLASSES_PATH = Path("artifacts/label_classes.json")
PREDICTIONS_PATH = Path("artifacts/test_predictions.csv")
TUNING_PATH = Path("artifacts/tuning_results.json")
REPORT_PATH = Path("docs/results/step1_3_training.md")

SEED = 42
GRID = {
    "max_depth": [4, 6],
    "learning_rate": [0.2],
    "min_child_weight": [1],
}
FIXED = {
    "n_estimators": 800,
    "subsample": 0.7,
    "colsample_bytree": 0.3,
    "tree_method": "hist",
    "max_bin": 32,
    "n_jobs": -1,
    "random_state": SEED,
    "eval_metric": "mlogloss",
    "early_stopping_rounds": 30,
}


def same_params(row: dict, params: dict) -> bool:
    return all(row.get(k) == v for k, v in params.items())


ROUND1_PATH = Path("artifacts/tuning_round1_cap300.json")


def round1_note() -> str:
    """Record the first tuning round, which was capped at 300 rounds."""
    if not ROUND1_PATH.exists():
        return ""
    rows = json.loads(ROUND1_PATH.read_text())
    lines = [
        "## Earlier tuning round (capped at 300 rounds)\n",
        "The first round stopped at the 300-round cap, so the models had not converged. "
        "It was rerun with an 800-round cap; the table above is the rerun.\n",
        "| max_depth | best_iteration | val_macro_f1 |",
        "|---|---:|---:|",
    ]
    lines += [f"| {r['max_depth']} | {r['best_iteration']} | {r['val_macro_f1']:.4f} |"
              for r in rows]
    return "\n".join(lines) + "\n\n"


def main() -> None:
    df = pd.read_csv(CLEAN_PATH, low_memory=False)
    df[REQUEST_COLUMNS] = df[REQUEST_COLUMNS].fillna("")

    train_df = df[df["split"] == "train"].reset_index(drop=True)
    test_df = df[df["split"] == "test"].reset_index(drop=True)

    encoder = LabelEncoder().fit(df["class"])
    y_train_all = encoder.transform(train_df["class"])
    y_test = encoder.transform(test_df["class"])

    transformer = load_transformer(TRANSFORMER_PATH)
    t0 = time.time()
    X_train_all = transformer.transform(train_df[REQUEST_COLUMNS])
    X_test = transformer.transform(test_df[REQUEST_COLUMNS])
    print(f"Features ready in {time.time() - t0:.1f}s: "
          f"train {X_train_all.shape}, test {X_test.shape}", flush=True)

    # Validation slice from training data only, for tuning and early stopping.
    idx_fit, idx_val = train_test_split(
        np.arange(X_train_all.shape[0]),
        test_size=0.1,
        random_state=SEED,
        stratify=y_train_all,
    )
    X_fit, X_val = X_train_all[idx_fit], X_train_all[idx_val]
    y_fit, y_val = y_train_all[idx_fit], y_train_all[idx_val]
    w_fit = compute_sample_weight("balanced", y_fit)

    tuning_rows = json.loads(TUNING_PATH.read_text()) if TUNING_PATH.exists() else []

    for values in itertools.product(*GRID.values()):
        params = dict(zip(GRID.keys(), values))
        if any(same_params(r, params) for r in tuning_rows):
            print(f"Skipping completed configuration {params}", flush=True)
            continue

        t1 = time.time()
        model = XGBClassifier(**FIXED, **params)
        model.fit(X_fit, y_fit, sample_weight=w_fit,
                  eval_set=[(X_val, y_val)], verbose=False)
        macro_f1 = f1_score(y_val, model.predict(X_val), average="macro")
        row = {
            **params,
            "best_iteration": int(model.best_iteration),
            "val_macro_f1": round(float(macro_f1), 4),
            "seconds": round(time.time() - t1, 1),
        }
        tuning_rows.append(row)
        TUNING_PATH.parent.mkdir(parents=True, exist_ok=True)
        TUNING_PATH.write_text(json.dumps(tuning_rows, indent=2), encoding="utf-8")
        print(row, flush=True)

    best = max(tuning_rows, key=lambda r: r["val_macro_f1"])
    best_params = {k: best[k] for k in GRID}
    best_rounds = best["best_iteration"] + 1
    print(f"\nBest parameters: {best_params} (rounds={best_rounds}, "
          f"val macro F1={best['val_macro_f1']:.4f})", flush=True)

    # Final model: full training split, chosen settings, rounds from tuning.
    # The test split is not used for early stopping.
    final_fixed = {k: v for k, v in FIXED.items() if k != "early_stopping_rounds"}
    final_fixed["n_estimators"] = best_rounds
    final_model = XGBClassifier(**final_fixed, **best_params)
    t2 = time.time()
    final_model.fit(
        X_train_all,
        y_train_all,
        sample_weight=compute_sample_weight("balanced", y_train_all),
        verbose=False,
    )
    train_seconds = time.time() - t2
    print(f"Final model trained in {train_seconds:.1f}s", flush=True)

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    final_model.save_model(MODEL_PATH)
    CLASSES_PATH.write_text(
        json.dumps({str(i): c for i, c in enumerate(encoder.classes_)}, indent=2),
        encoding="utf-8",
    )

    # Reload the saved model and predict the test set once.
    reloaded = XGBClassifier()
    reloaded.load_model(MODEL_PATH)
    y_pred = reloaded.predict(X_test)
    predictions = pd.DataFrame({
        "true_class": encoder.inverse_transform(y_test),
        "predicted_class": encoder.inverse_transform(y_pred),
    })
    predictions.to_csv(PREDICTIONS_PATH, index=False)
    print(f"Test predictions: {len(predictions):,} rows", flush=True)
    print(f"Saved: {MODEL_PATH.resolve()}", flush=True)

    cols = ["max_depth", "learning_rate", "min_child_weight",
            "best_iteration", "val_macro_f1", "seconds"]
    tuning_table = "\n".join(
        ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
        + ["| " + " | ".join(str(r[c]) for c in cols) + " |" for r in tuning_rows]
    )
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(
        "# Step 1.3: XGBoost Training (Configuration A)\n\n"
        "Model: multiclass XGBoost on the Step 1.2 features, fitted on the "
        "training split only. Class weights are balanced to offset the imbalance "
        "(OS Command Injection is under 1% of records).\n\n"
        "Tuning: search over the values below, scored by macro F1 on a 10% "
        "stratified validation slice of the training data. Early stopping "
        f"(patience {FIXED['early_stopping_rounds']}) on validation log loss. "
        "The test split is not used for any tuning decision.\n\n"
        "Fixed settings: "
        + json.dumps({k: v for k, v in FIXED.items() if k != "n_jobs"}, default=str)
        + "\n\n## Tuning results\n\n" + tuning_table + "\n\n"
        f"## Selected settings\n\n{json.dumps(best_params)}, "
        f"n_estimators={best_rounds}\n\n"
        f"Final model trained on the full training split in {train_seconds:.1f} s.\n\n"
        + round1_note() +
        "Saved artifacts: `artifacts/xgb_baseline.json`, `artifacts/label_classes.json`, "
        "`artifacts/test_predictions.csv`.\n",
        encoding="utf-8",
    )
    print(f"Saved: {REPORT_PATH.resolve()}", flush=True)


if __name__ == "__main__":
    main()
