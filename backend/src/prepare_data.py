"""Step 1.1: load SR-BH 2020, inspect labels, remove duplicates, split.

Run from the repository root:
    python backend/src/prepare_data.py

Outputs:
    data/processed/sr_bh_clean.csv                 cleaned records with a split column
    docs/results/step1_1_class_distribution.md     class-distribution table
"""

import argparse
from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split


RAW_PATH = Path("data/raw/data_capec_multilabel.csv")
CLEAN_PATH = Path("data/processed/sr_bh_clean.csv")
TABLE_PATH = Path("docs/results/step1_1_class_distribution.md")

REQUEST_FIELDS = [
    "request_http_method",    # HTTP method
    "request_http_request",   # path and query string
    "request_body",           # request body
]

# Label columns follow the CAPEC naming convention, e.g. "66 - SQL Injection".
PRIMARY_CLASSES = {
    "000 - Normal": "Normal",
    "66 - SQL Injection": "SQL Injection",
    "88 - OS Command Injection": "OS Command Injection",
    "126 - Path Traversal": "Path Traversal",
    "272 - Protocol Manipulation": "Protocol Manipulation",
}
OTHER_CLASS = "Other Attack"
CLASS_ORDER = [
    "Normal",
    "SQL Injection",
    "OS Command Injection",
    "Path Traversal",
    "Protocol Manipulation",
    OTHER_CLASS,
]


def find_label_columns(columns) -> list:
    return [
        c for c in columns
        if c == "000 - Normal"
        or (" - " in c and c.split(" - ", 1)[0].strip().isdigit())
    ]


def load_raw(path: Path) -> tuple[pd.DataFrame, list]:
    header = pd.read_csv(path, nrows=0).columns.tolist()
    label_cols = find_label_columns(header)
    usecols = REQUEST_FIELDS + label_cols
    df = pd.read_csv(path, usecols=usecols, low_memory=False)
    df[label_cols] = (
        df[label_cols].apply(pd.to_numeric, errors="coerce").fillna(0).astype(int)
    )
    df[REQUEST_FIELDS] = df[REQUEST_FIELDS].fillna("")
    return df, label_cols


def label_set(row: pd.Series, label_cols: list) -> str:
    return "|".join(c for c in label_cols if row[c] == 1)


def map_class(labels: str) -> str:
    """Map one label set to a primary class. Caller must pass single labels only."""
    return PRIMARY_CLASSES.get(labels, OTHER_CLASS)


def prepare(raw_path: Path, test_size: float, random_state: int, log: list) -> pd.DataFrame:
    df, label_cols = load_raw(raw_path)
    log.append(f"Raw rows: {len(df):,}")
    log.append(f"Label columns found: {len(label_cols)}")

    df["label_set"] = df[label_cols].apply(lambda r: label_set(r, label_cols), axis=1)
    df["n_labels"] = df[label_cols].sum(axis=1)
    log.append(f"Rows with no label: {(df['n_labels'] == 0).sum():,}")
    log.append(f"Rows with exactly one label: {(df['n_labels'] == 1).sum():,}")
    log.append(f"Rows with two or more labels: {(df['n_labels'] > 1).sum():,}")

    # Duplicate = same request-time fields AND same label set.
    before = len(df)
    df = df.drop_duplicates(subset=REQUEST_FIELDS + ["label_set"], keep="first")
    log.append(f"Duplicates removed (request fields + label set): {before - len(df):,}")

    # Multi-label records are excluded from the single-class baseline. Rule is
    # recorded in docs/dataset_notes.md.
    multi = df["n_labels"] > 1
    log.append(f"Multi-label records excluded from baseline: {multi.sum():,}")
    df = df.loc[~multi].copy()

    df["label_raw"] = df["label_set"]
    if (df["n_labels"] == 0).any():
        raise ValueError("Records with no label found; the cleaning rule must be decided first.")
    df["class"] = df["label_raw"].map(map_class)

    train_idx, test_idx = train_test_split(
        df.index,
        test_size=test_size,
        random_state=random_state,
        stratify=df["class"],
    )
    df["split"] = "test"
    df.loc[train_idx, "split"] = "train"

    keep = REQUEST_FIELDS + ["label_raw", "class", "split"]
    return df[keep].reset_index(drop=True)


def distribution_table(df: pd.DataFrame) -> str:
    counts = pd.crosstab(df["class"], df["split"]).reindex(CLASS_ORDER).fillna(0).astype(int)
    counts["total"] = counts.sum(axis=1)
    totals = counts.sum()
    lines = [
        "| Class | Train | Test | Total | Share of total |",
        "|---|---:|---:|---:|---:|",
    ]
    for cls, row in counts.iterrows():
        share = row["total"] / totals["total"]
        lines.append(
            f"| {cls} | {row['train']:,} | {row['test']:,} | {row['total']:,} | {share:.2%} |"
        )
    lines.append(
        f"| **All** | **{totals['train']:,}** | **{totals['test']:,}** | "
        f"**{totals['total']:,}** | 100.00% |"
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=RAW_PATH)
    parser.add_argument("--test-size", type=float, default=0.2)
    parser.add_argument("--random-state", type=int, default=42)
    args = parser.parse_args()

    log: list[str] = []
    clean = prepare(args.csv, args.test_size, args.random_state, log)

    CLEAN_PATH.parent.mkdir(parents=True, exist_ok=True)
    clean.to_csv(CLEAN_PATH, index=False)

    TABLE_PATH.parent.mkdir(parents=True, exist_ok=True)
    table = distribution_table(clean)
    TABLE_PATH.write_text(
        "# Step 1.1: Class Distribution (SR-BH 2020, cleaned)\n\n"
        "Source: `data/raw/data_capec_multilabel.csv`. Split: stratified "
        f"{1 - args.test_size:.0%} train / {args.test_size:.0%} test, "
        f"random_state={args.random_state}.\n\n"
        + table
        + "\n\n## Cleaning log\n\n"
        + "\n".join(f"- {line}" for line in log)
        + "\n\nRemaining after cleaning: "
        + f"{len(clean):,} records.\n",
        encoding="utf-8",
    )

    print("\n".join(log))
    print(f"Clean records: {len(clean):,}")
    print(table)
    print(f"\nSaved: {CLEAN_PATH.resolve()}")
    print(f"Saved: {TABLE_PATH.resolve()}")


if __name__ == "__main__":
    main()
