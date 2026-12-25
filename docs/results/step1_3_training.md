# Step 1.3: XGBoost Training (Configuration A)

Model: multiclass XGBoost on the Step 1.2 features, fitted on the training split only. Class weights are balanced to offset the imbalance (OS Command Injection is under 1% of records).

Tuning: search over the values below, scored by macro F1 on a 10% stratified validation slice of the training data. Early stopping (patience 30) on validation log loss. The test split is not used for any tuning decision.

Fixed settings: {"n_estimators": 800, "subsample": 0.7, "colsample_bytree": 0.3, "tree_method": "hist", "max_bin": 32, "random_state": 42, "eval_metric": "mlogloss", "early_stopping_rounds": 30}

## Tuning results

| max_depth | learning_rate | min_child_weight | best_iteration | val_macro_f1 | seconds |
|---|---|---|---|---|---|
| 4 | 0.2 | 1 | 774 | 0.8844 | 1596.1 |
| 6 | 0.2 | 1 | 431 | 0.8877 | 1199.7 |

## Selected settings

{"max_depth": 6, "learning_rate": 0.2, "min_child_weight": 1}, n_estimators=432

Final model trained on the full training split in 385.9 s.

Saved artifacts: `artifacts/xgb_baseline.json`, `artifacts/label_classes.json`, `artifacts/test_predictions.csv`.

## Earlier tuning round (capped at 300 rounds)

The first round stopped at the 300-round cap, so the models had not converged. It was rerun with an 800-round cap; the table above is the rerun.

| max_depth | best_iteration | val_macro_f1 |
|---|---:|---:|
| 4 | 299 | 0.8735 |
| 6 | 295 | 0.8821 |
