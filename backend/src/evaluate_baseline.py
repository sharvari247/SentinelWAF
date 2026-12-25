"""Step 1.4: baseline evaluation for Configuration A (XGBoost only).

Reads the saved test predictions and reports accuracy, precision, recall, F1,
the confusion matrix, and false-positive and false-negative rates. Nothing is
recomputed from the model, so the results match the saved predictions exactly.

Run from the repository root:
    python backend/src/evaluate_baseline.py

Outputs:
    docs/results/step1_4_baseline_evaluation.md
    docs/results/step1_4_confusion_matrix.csv
    docs/results/figures/confusion_matrix_config_a.png
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import (  # noqa: E402
    accuracy_score,
    confusion_matrix,
    precision_recall_fscore_support,
)


PREDICTIONS_PATH = Path("artifacts/test_predictions.csv")
REPORT_PATH = Path("docs/results/step1_4_baseline_evaluation.md")
MATRIX_CSV = Path("docs/results/step1_4_confusion_matrix.csv")
FIGURE_PATH = Path("docs/results/figures/confusion_matrix_config_a.png")

CLASS_ORDER = [
    "Normal",
    "SQL Injection",
    "OS Command Injection",
    "Path Traversal",
    "Protocol Manipulation",
    "Other Attack",
]
NORMAL = "Normal"


CLEAN_PATH = Path("data/processed/sr_bh_clean.csv")
PM = "Protocol Manipulation"


def protocol_manipulation_profile() -> str:
    """Share of each class that looks like ordinary traffic, from training rows.

    Used to check whether the Protocol Manipulation label is separable from
    normal requests by request content.
    """
    df = pd.read_csv(CLEAN_PATH, low_memory=False, keep_default_na=False)
    train = df[df["split"] == "train"]
    rows = []
    for cls in ["Normal", PM, "SQL Injection"]:
        sub = train[train["class"] == cls]
        target = sub["request_http_request"]
        rows.append(
            f"| {cls} | {len(sub):,} | "
            f"{target.str.match(r'^/(blog|icons|$)').mean():.1%} | "
            f"{(sub['request_body'] == '').mean():.1%} | "
            f"{target.str.contains(r'www[.]|[.]com', regex=True).mean():.1%} |"
        )
    return (
        "\n## Protocol Manipulation analysis (training split)\n\n"
        "Share of each class whose request target starts with /blog, /icons or / "
        "(ordinary site paths), with an empty body, and containing a `www.` or `.com` "
        "string. If the Protocol Manipulation label reflected a distinct request pattern, "
        "its profile would differ clearly from Normal. It does not, which suggests label "
        "noise or a weakly defined class.\n\n"
        "| Class | Train rows | Ordinary site path | Empty body | www./.com string |\n"
        "|---|---:|---:|---:|---:|\n" + "\n".join(rows) + "\n"
    )


def fmt(x: float) -> str:
    return f"{x:.4f}"


def main() -> None:
    df = pd.read_csv(PREDICTIONS_PATH)
    y_true = df["true_class"].to_numpy()
    y_pred = df["predicted_class"].to_numpy()
    labels = CLASS_ORDER

    accuracy = accuracy_score(y_true, y_pred)
    p_cls, r_cls, f_cls, support = precision_recall_fscore_support(
        y_true, y_pred, labels=labels, zero_division=0
    )
    p_macro, r_macro, f_macro, _ = precision_recall_fscore_support(
        y_true, y_pred, labels=labels, average="macro", zero_division=0
    )
    p_w, r_w, f_w, _ = precision_recall_fscore_support(
        y_true, y_pred, labels=labels, average="weighted", zero_division=0
    )

    cm = confusion_matrix(y_true, y_pred, labels=labels)
    cm_df = pd.DataFrame(cm, index=[f"true: {l}" for l in labels],
                         columns=[f"pred: {l}" for l in labels])
    cm_df.to_csv(MATRIX_CSV)

    # One-vs-rest FPR and FNR for each class.
    per_class_rates = []
    total = cm.sum()
    for i, label in enumerate(labels):
        tp = cm[i, i]
        fn = cm[i, :].sum() - tp
        fp = cm[:, i].sum() - tp
        tn = total - tp - fn - fp
        fpr = fp / (fp + tn) if (fp + tn) else 0.0
        fnr = fn / (fn + tp) if (fn + tp) else 0.0
        per_class_rates.append((label, fpr, fnr))

    # Binary view: Normal versus any attack.
    normal_idx = labels.index(NORMAL)
    benign_total = cm[normal_idx, :].sum()
    benign_flagged = benign_total - cm[normal_idx, normal_idx]
    attack_mask = np.ones(len(labels), dtype=bool)
    attack_mask[normal_idx] = False
    attack_total = cm[attack_mask, :].sum()
    attack_missed = cm[attack_mask, normal_idx].sum()
    binary_fpr = benign_flagged / benign_total
    binary_fnr = attack_missed / attack_total
    binary_accuracy = (
        cm[normal_idx, normal_idx] + cm[attack_mask][:, attack_mask].sum()
    ) / total

    # Confusion-matrix plot, row-normalised colour and raw counts as text.
    row_sums = cm.sum(axis=1, keepdims=True)
    normalised = cm / np.maximum(row_sums, 1)
    fig, ax = plt.subplots(figsize=(9, 7.5))
    im = ax.imshow(normalised, cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks(range(len(labels)), labels, rotation=40, ha="right")
    ax.set_yticks(range(len(labels)), labels)
    ax.set_xlabel("Predicted class")
    ax.set_ylabel("True class")
    ax.set_title("Configuration A: XGBoost baseline (test set)")
    for i in range(len(labels)):
        for j in range(len(labels)):
            colour = "white" if normalised[i, j] > 0.5 else "black"
            ax.text(j, i, f"{cm[i, j]:,}\n{normalised[i, j]:.2%}",
                    ha="center", va="center", fontsize=8, color=colour)
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04, label="Row-normalised rate")
    fig.tight_layout()
    FIGURE_PATH.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURE_PATH, dpi=150)
    plt.close(fig)

    class_rows = "\n".join(
        f"| {label} | {fmt(p)} | {fmt(r)} | {fmt(f)} | {int(s):,} |"
        for label, p, r, f, s in zip(labels, p_cls, r_cls, f_cls, support)
    )
    rate_rows = "\n".join(
        f"| {label} | {fmt(fpr)} | {fmt(fnr)} |" for label, fpr, fnr in per_class_rates
    )
    cm_header = "| True \\ Predicted | " + " | ".join(labels) + " |"
    cm_sep = "|---|" + "---:|" * len(labels)
    cm_rows = "\n".join(
        f"| {labels[i]} | " + " | ".join(f"{v:,}" for v in cm[i]) + " |"
        for i in range(len(labels))
    )

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(
        "# Step 1.4: Baseline Evaluation (Configuration A)\n\n"
        f"Evaluated on the held-out test split: {len(df):,} records "
        "(stratified 20% of the cleaned SR-BH 2020 data). Predictions come from "
        "`artifacts/test_predictions.csv`, produced in Step 1.3.\n\n"
        "## Overall metrics\n\n"
        "| Metric | Value |\n|---|---:|\n"
        f"| Accuracy | {fmt(accuracy)} |\n"
        f"| Macro precision | {fmt(p_macro)} |\n"
        f"| Macro recall | {fmt(r_macro)} |\n"
        f"| Macro F1 | {fmt(f_macro)} |\n"
        f"| Weighted precision | {fmt(p_w)} |\n"
        f"| Weighted recall | {fmt(r_w)} |\n"
        f"| Weighted F1 | {fmt(f_w)} |\n\n"
        "## Per-class precision, recall and F1\n\n"
        "| Class | Precision | Recall | F1 | Support |\n|---|---:|---:|---:|---:|\n"
        f"{class_rows}\n\n"
        "## False-positive and false-negative rates (one-vs-rest)\n\n"
        "FPR = share of other-class records predicted as this class. "
        "FNR = share of this class's records predicted as another class.\n\n"
        "| Class | FPR | FNR |\n|---|---:|---:|\n"
        f"{rate_rows}\n\n"
        "## Binary view: Normal versus any attack\n\n"
        "| Metric | Value |\n|---|---:|\n"
        f"| Binary accuracy | {fmt(binary_accuracy)} |\n"
        f"| FPR (normal requests blocked) | {fmt(binary_fpr)} "
        f"({benign_flagged:,} of {benign_total:,}) |\n"
        f"| FNR (attacks allowed) | {fmt(binary_fnr)} "
        f"({attack_missed:,} of {attack_total:,}) |\n\n"
        "## Confusion matrix (counts)\n\n"
        f"{cm_header}\n{cm_sep}\n{cm_rows}\n\n"
        "Figure: `docs/results/figures/confusion_matrix_config_a.png`. "
        "Raw matrix: `docs/results/step1_4_confusion_matrix.csv`.\n\n"
        "## Notes\n\n"
        "- Results are performance against the SR-BH 2020 labels, not proof of "
        "real-world WAF effectiveness (see `docs/dataset_notes.md`).\n"
        "- Multi-label records were excluded before training, so these results "
        "apply to single-label requests only.\n"
        + protocol_manipulation_profile(),
        encoding="utf-8",
    )

    print(f"Accuracy {fmt(accuracy)}  macro F1 {fmt(f_macro)}  "
          f"binary FPR {fmt(binary_fpr)}  binary FNR {fmt(binary_fnr)}")
    print(f"Saved: {REPORT_PATH.resolve()}")
    print(f"Saved: {FIGURE_PATH.resolve()}")


if __name__ == "__main__":
    main()
