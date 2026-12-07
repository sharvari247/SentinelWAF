
import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
)
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from features import build_feature_frame, build_request_text


LABEL_COLUMNS = {
    "Normal": "000 - Normal",
    "SQL Injection": "66 - SQL Injection",
    "OS Command Injection": "88 - OS Command Injection",
    "Path Traversal": "126 - Path Traversal",
    "Protocol Manipulation": "272 - Protocol Manipulation",
}

ALL_LABEL_COLUMNS = [
    "000 - Normal",
    "272 - Protocol Manipulation",
    "242 - Code Injection",
    "88 - OS Command Injection",
    "126 - Path Traversal",
    "66 - SQL Injection",
    "16 - Dictionary-based Password Attack",
    "310 - Scanning for Vulnerable Software",
    "153 - Input Data Manipulation",
    "248 - Command Injection",
    "274 - HTTP Verb Tampering",
    "194 - Fake the Source of Data",
    "34 - HTTP Response Splitting",
    "33 - HTTP Request Smuggling",
]


def map_labels(df: pd.DataFrame):
    """Map unambiguous records into five primary classes plus Other Attack."""
    missing = [c for c in ALL_LABEL_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Missing label columns: {missing}")

    labels = df[ALL_LABEL_COLUMNS].fillna(0).astype(int)
    positive_counts = labels.eq(1).sum(axis=1)

    # Exclude rows with multiple positive labels for the first baseline.
    single_label_mask = positive_counts.eq(1)
    clean_df = df.loc[single_label_mask].copy()
    clean_labels = labels.loc[single_label_mask]

    mapped = []

    for _, row in clean_labels.iterrows():
        positives = row.index[row.eq(1)].tolist()
        original = positives[0]

        if original == "000 - Normal":
            mapped.append("Normal")
        elif original == "66 - SQL Injection":
            mapped.append("SQL Injection")
        elif original == "88 - OS Command Injection":
            mapped.append("OS Command Injection")
        elif original == "126 - Path Traversal":
            mapped.append("Path Traversal")
        elif original == "272 - Protocol Manipulation":
            mapped.append("Protocol Manipulation")
        else:
            mapped.append("Other Attack")

    clean_df["target"] = mapped
    return clean_df, int((~single_label_mask).sum())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--csv",
        default="data/raw/data_capec_multilabel.csv",
    )
    parser.add_argument("--max-per-class", type=int, default=10000)
    parser.add_argument("--test-size", type=float, default=0.2)
    parser.add_argument("--random-state", type=int, default=42)
    args = parser.parse_args()

    csv_path = Path(args.csv)
    if not csv_path.exists():
        raise FileNotFoundError(f"Dataset not found: {csv_path}")

    if args.max_per_class < 1:
        raise ValueError("--max-per-class must be at least 1")

    if not 0.05 <= args.test_size <= 0.5:
        raise ValueError("--test-size must be between 0.05 and 0.5")

    print("Loading dataset...")
    df = pd.read_csv(csv_path, low_memory=False)

    clean_df, excluded_count = map_labels(df)
    print(f"Original rows: {len(df):,}")
    print(f"Excluded multi-label rows: {excluded_count:,}")
    print(f"Unambiguous rows: {len(clean_df):,}")

    # Build request-time text. Response fields are never used as features.
    clean_df["request_text"] = clean_df.apply(build_request_text, axis=1)

    # Keep the initial experiment manageable and reduce class imbalance.
    
    sampled_groups = []

    for class_name, group in clean_df.groupby("target"):
        class_sample = group.sample(
            n=min(len(group), args.max_per_class),
            random_state=args.random_state,
        )
        sampled_groups.append(class_sample)

    sampled = pd.concat(
        sampled_groups,
        ignore_index=True,
    )


    print("\nSampled class distribution:")
    print(sampled["target"].value_counts().to_string())

    # Split before fitting the vectorizer or scaler to prevent leakage.
    train_df, test_df = train_test_split(
        sampled,
        test_size=args.test_size,
        random_state=args.random_state,
        stratify=sampled["target"],
    )

    vectorizer = TfidfVectorizer(
        analyzer="char",
        ngram_range=(3, 5),
        max_features=80000,
        sublinear_tf=True,
        dtype=float,
    )

    X_train_text = vectorizer.fit_transform(train_df["request_text"])
    X_test_text = vectorizer.transform(test_df["request_text"])

    train_features = build_feature_frame(train_df["request_text"])
    test_features = build_feature_frame(test_df["request_text"])

    scaler = StandardScaler()
    X_train_numeric = scaler.fit_transform(train_features)
    X_test_numeric = scaler.transform(test_features)

    X_train = hstack([X_train_text, X_train_numeric]).tocsr()
    X_test = hstack([X_test_text, X_test_numeric]).tocsr()

    y_train = train_df["target"]
    y_test = test_df["target"]

    model = XGBClassifier(
        objective="multi:softprob",
        n_estimators=200,
        max_depth=6,
        learning_rate=0.1,
        subsample=0.8,
        colsample_bytree=0.8,
        tree_method="hist",
        eval_metric="mlogloss",
        random_state=args.random_state,
        n_jobs=-1,
    )

    print("\nTraining XGBoost...")
    model.fit(X_train, y_train)

    predictions = model.predict(X_test)
    accuracy = accuracy_score(y_test, predictions)

    report = classification_report(
        y_test,
        predictions,
        output_dict=True,
        zero_division=0,
    )
    matrix = confusion_matrix(
        y_test,
        predictions,
        labels=model.classes_,
    )

    artifacts_dir = Path("artifacts")
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    joblib.dump(
        {
            "model": model,
            "vectorizer": vectorizer,
            "scaler": scaler,
            "numeric_feature_names": list(train_features.columns),
            "class_names": list(model.classes_),
        },
        artifacts_dir / "sentinelwaf_baseline.joblib",
    )

    metrics = {
        "accuracy": accuracy,
        "original_rows": len(df),
        "excluded_multilabel_rows": excluded_count,
        "training_rows": len(train_df),
        "test_rows": len(test_df),
        "class_distribution": sampled["target"].value_counts().to_dict(),
        "random_state": args.random_state,
        "test_size": args.test_size,
        "max_per_class": args.max_per_class,
        "classification_report": report,
    }

    with open(artifacts_dir / "metrics.json", "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    with open(
        artifacts_dir / "classification_report.json",
        "w",
        encoding="utf-8",
    ) as f:
        json.dump(report, f, indent=2)

    pd.DataFrame(
        matrix,
        index=model.classes_,
        columns=model.classes_,
    ).to_csv(artifacts_dir / "confusion_matrix.csv")

    print(f"\nTest accuracy: {accuracy:.4f}")
    print("\nClassification report:")
    print(classification_report(y_test, predictions, zero_division=0))
    print(f"Saved model and metrics to: {artifacts_dir.resolve()}")


if __name__ == "__main__":
    main()
