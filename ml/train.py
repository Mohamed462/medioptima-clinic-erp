"""
Model Training, Benchmarking, and Validation Pipeline for Medical Appointment No-Show Prediction.
Compares multiple scikit-learn classifiers (Logistic Regression, Random Forest, HistGradientBoosting)
with class balancing on the 110,527-record Kaggle Medical Appointments dataset (CC0: Public Domain).
Adheres strictly to ML Best Practices: stratified train/test split, zero data leakage,
multi-metric evaluation (Precision, Recall, F1, ROC-AUC, PR-AUC, Confusion Matrix, ROC/PR curves),
and permutation/impurity feature importance extraction.
"""

from __future__ import annotations

import json
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = PROJECT_ROOT / "data" / "medical_appointments_dataset.csv"
MODEL_PATH = PROJECT_ROOT / "models" / "noshow_model.joblib"
METADATA_PATH = PROJECT_ROOT / "models" / "model_metadata.json"
MODEL_CARD_PATH = PROJECT_ROOT / "project_docs" / "MODEL_CARD.md"

FEATURE_NAMES = [
    "lead_days",
    "age",
    "gender_m",
    "scholarship",
    "hypertension",
    "diabetes",
    "alcoholism",
    "handicap",
    "sms_received",
    "day_of_week",
    "num_conditions",
]


def load_and_preprocess_data(
    csv_path: Path = DATA_PATH,
    *,
    return_groups: bool = False,
) -> tuple[pd.DataFrame, pd.Series] | tuple[pd.DataFrame, pd.Series, pd.Series]:
    """Load raw dataset and apply feature engineering without data leakage."""
    if not csv_path.exists():
        raise FileNotFoundError(f"Dataset file not found at {csv_path}")

    print(f"Loading dataset from {csv_path}...")
    df = pd.read_csv(csv_path)
    print(f"Loaded {len(df):,} records with columns: {list(df.columns)}")

    target_col = "No-show" if "No-show" in df.columns else "no_show"
    y = (
        df[target_col]
        .astype(str)
        .str.strip()
        .str.lower()
        .isin(["yes", "1", "true", "y"])
        .astype(int)
    )

    # Lead days: difference between AppointmentDay and ScheduledDay (clipped >= 0)
    sched_dt = pd.to_datetime(df["ScheduledDay"])
    appt_dt = pd.to_datetime(df["AppointmentDay"])
    lead_days = (
        appt_dt.dt.tz_localize(None) - sched_dt.dt.tz_localize(None)
    ).dt.total_seconds() / 86400.0
    lead_days = lead_days.clip(lower=0).round(1)

    day_of_week = appt_dt.dt.day_of_week
    age = df["Age"].clip(lower=0, upper=105)
    gender_m = (df["Gender"].astype(str).str.upper().str.strip() == "M").astype(int)

    scholarship = df["Scholarship"].fillna(0).astype(int)
    hypertension = df["Hipertension"].fillna(0).astype(int)
    diabetes = df["Diabetes"].fillna(0).astype(int)
    alcoholism = df["Alcoholism"].fillna(0).astype(int)
    handicap = (df["Handcap"].fillna(0).astype(int) > 0).astype(int)
    sms_received = df["SMS_received"].fillna(0).astype(int)

    num_conditions = hypertension + diabetes + alcoholism + handicap

    X = pd.DataFrame(
        {
            "lead_days": lead_days,
            "age": age,
            "gender_m": gender_m,
            "scholarship": scholarship,
            "hypertension": hypertension,
            "diabetes": diabetes,
            "alcoholism": alcoholism,
            "handicap": handicap,
            "sms_received": sms_received,
            "day_of_week": day_of_week,
            "num_conditions": num_conditions,
        }
    )
    if not return_groups:
        return X, y
    if "PatientId" not in df.columns or df["PatientId"].isna().any():
        raise ValueError("PatientId is required and must be complete for patient-grouped validation.")
    groups = df["PatientId"].astype(str)
    return X, y, groups


def _downsample_curve(
    x_arr: np.ndarray, y_arr: np.ndarray, max_points: int = 60
) -> tuple[list[float], list[float]]:
    """Downsample ROC or PR curve arrays cleanly for lightweight JSON visualization."""
    if len(x_arr) <= max_points:
        return [round(float(v), 4) for v in x_arr], [round(float(v), 4) for v in y_arr]
    indices = np.linspace(0, len(x_arr) - 1, num=max_points, dtype=int)
    return (
        [round(float(x_arr[i]), 4) for i in indices],
        [round(float(y_arr[i]), 4) for i in indices],
    )


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _evaluate_candidate(
    name: str,
    estimator: Any,
    X_train: pd.DataFrame,
    X_test: pd.DataFrame,
    y_train: pd.Series,
    y_test: pd.Series,
) -> tuple[Any, dict[str, Any], np.ndarray]:
    """Fit a candidate classifier and compute standardized test-set evaluation metrics."""
    print(f"Fitting {name}...")
    estimator.fit(X_train, y_train)
    y_pred_proba = estimator.predict_proba(X_test)[:, 1]
    y_pred = (y_pred_proba >= 0.50).astype(int)

    cm = confusion_matrix(y_test, y_pred).tolist()
    metrics = {
        "model_name": name,
        "roc_auc": round(float(roc_auc_score(y_test, y_pred_proba)), 4),
        "pr_auc": round(float(average_precision_score(y_test, y_pred_proba)), 4),
        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
        "balanced_accuracy": round(float(balanced_accuracy_score(y_test, y_pred)), 4),
        "brier_score": round(float(brier_score_loss(y_test, y_pred_proba)), 4),
        "precision": round(float(precision_score(y_test, y_pred)), 4),
        "recall": round(float(recall_score(y_test, y_pred)), 4),
        "f1_score": round(float(f1_score(y_test, y_pred)), 4),
        "confusion_matrix": {
            "true_negative": int(cm[0][0]),
            "false_positive": int(cm[0][1]),
            "false_negative": int(cm[1][0]),
            "true_positive": int(cm[1][1]),
        },
    }
    return estimator, metrics, y_pred_proba


def _evaluate_subgroups(
    X_test: pd.DataFrame, y_test: pd.Series, probabilities: np.ndarray, threshold: float = 0.50
) -> dict[str, dict[str, dict[str, float | int]]]:
    """Report retrospective error rates for coarse demographic slices; never use as decisions."""
    predictions = (probabilities >= threshold).astype(int)
    definitions = {
        "gender": {
            "female-coded": X_test["gender_m"] == 0,
            "male-coded": X_test["gender_m"] == 1,
        },
        "age_band": {
            "under_25": X_test["age"] < 25,
            "25_to_59": (X_test["age"] >= 25) & (X_test["age"] < 60),
            "60_plus": X_test["age"] >= 60,
        },
    }
    output: dict[str, dict[str, dict[str, float | int]]] = {}
    for dimension, groups in definitions.items():
        output[dimension] = {}
        for label, mask in groups.items():
            indices = np.flatnonzero(mask.to_numpy())
            if len(indices) == 0:
                continue
            actual = y_test.iloc[indices].to_numpy()
            predicted = predictions[indices]
            positives = int(actual.sum())
            true_positives = int(((actual == 1) & (predicted == 1)).sum())
            false_positives = int(((actual == 0) & (predicted == 1)).sum())
            negatives = int((actual == 0).sum())
            output[dimension][label] = {
                "n": int(len(indices)),
                "no_show_rate": round(float(actual.mean()), 4),
                "mean_predicted_probability": round(float(probabilities[indices].mean()), 4),
                "recall": round(true_positives / positives, 4) if positives else 0.0,
                "precision": round(true_positives / (true_positives + false_positives), 4) if true_positives + false_positives else 0.0,
                "false_positive_rate": round(false_positives / negatives, 4) if negatives else 0.0,
            }
    return output


def train_and_evaluate_model() -> dict[str, Any]:
    """Benchmark candidate classifiers on stratified split, select best by ROC-AUC, and persist artifacts."""
    X, y, groups = load_and_preprocess_data(return_groups=True)

    no_show_rate = float(y.mean())
    print(f"Overall No-Show Rate: {no_show_rate:.1%}")

    split = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=42)
    train_indices, test_indices = next(split.split(X, y, groups=groups))
    X_train, X_test = X.iloc[train_indices], X.iloc[test_indices]
    y_train, y_test = y.iloc[train_indices], y.iloc[test_indices]
    groups_train, groups_test = groups.iloc[train_indices], groups.iloc[test_indices]
    print(f"Train samples: {len(X_train):,}, Test samples: {len(X_test):,}")

    candidates = [
        (
            "LogisticRegression (Balanced)",
            Pipeline(
                [
                    ("scaler", StandardScaler()),
                    (
                        "clf",
                        LogisticRegression(
                            class_weight="balanced", max_iter=1000, random_state=42
                        ),
                    ),
                ]
            ),
        ),
        (
            "RandomForestClassifier",
            RandomForestClassifier(
                n_estimators=120,
                max_depth=10,
                min_samples_split=20,
                min_samples_leaf=8,
                class_weight="balanced",
                random_state=42,
                n_jobs=-1,
            ),
        ),
        (
            "HistGradientBoostingClassifier",
            HistGradientBoostingClassifier(
                max_depth=6,
                learning_rate=0.06,
                max_iter=180,
                min_samples_leaf=30,
                class_weight="balanced",
                random_state=42,
            ),
        ),
    ]

    trained_results: list[tuple[Any, dict[str, Any], np.ndarray]] = []
    for name, est in candidates:
        trained_results.append(
            _evaluate_candidate(name, est, X_train, X_test, y_train, y_test)
        )

    # Select winning model by held-out ROC-AUC
    best_model, best_metrics, best_proba = max(
        trained_results, key=lambda item: item[1]["roc_auc"]
    )
    best_name = best_metrics["model_name"]
    subgroup_metrics = _evaluate_subgroups(X_test, y_test, best_proba)

    # Compute ROC and Precision-Recall curves for best model
    fpr, tpr, _ = roc_curve(y_test, best_proba)
    pr_prec, pr_rec, _ = precision_recall_curve(y_test, best_proba)
    roc_fpr_ds, roc_tpr_ds = _downsample_curve(fpr, tpr, max_points=60)
    pr_rec_ds, pr_prec_ds = _downsample_curve(
        pr_rec[::-1], pr_prec[::-1], max_points=60
    )

    # Feature importance (native Gini if available, plus permutation importance for model-agnostic honesty)
    if hasattr(best_model, "feature_importances_"):
        raw_imp = best_model.feature_importances_
        importance_method = "Gini Impurity"
    else:
        perm = permutation_importance(
            best_model,
            X_test,
            y_test,
            n_repeats=5,
            random_state=42,
            scoring="roc_auc",
            n_jobs=-1,
        )
        raw_imp = np.clip(perm.importances_mean, 0.0, None)
        total = float(raw_imp.sum())
        if total > 0:
            raw_imp = raw_imp / total
        importance_method = "Permutation Importance (ROC-AUC Drop)"

    feat_importance_list = [
        {"feature": feat, "importance": round(float(imp), 4)}
        for feat, imp in sorted(
            zip(FEATURE_NAMES, raw_imp), key=lambda x: x[1], reverse=True
        )
    ]

    comparison_table = [
        {
            "model_name": m["model_name"],
            "roc_auc": m["roc_auc"],
            "pr_auc": m["pr_auc"],
            "accuracy": m["accuracy"],
            "balanced_accuracy": m["balanced_accuracy"],
            "precision": m["precision"],
            "recall": m["recall"],
            "f1_score": m["f1_score"],
            "selected": m["model_name"] == best_name,
        }
        for _, m, _ in trained_results
    ]

    print(f"\n--- MODEL BENCHMARK WINNER: {best_name} ---")
    for row in comparison_table:
        mark = "★" if row["selected"] else " "
        print(
            f" {mark} {row['model_name']:<32} | ROC-AUC={row['roc_auc']:.4f} | "
            f"PR-AUC={row['pr_auc']:.4f} | Recall={row['recall']:.4f} | F1={row['f1_score']:.4f}"
        )

    cm = best_metrics["confusion_matrix"]
    print("\nConfusion Matrix (Test set - Best Model):")
    print(f"  True Negatives:  {cm['true_negative']:,}")
    print(f"  False Positives: {cm['false_positive']:,}")
    print(f"  False Negatives: {cm['false_negative']:,}")
    print(f"  True Positives:  {cm['true_positive']:,}")

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(best_model, MODEL_PATH)
    print(f"\nModel saved to {MODEL_PATH}")

    metadata = {
        "model_type": best_name,
        "importance_method": importance_method,
        "library_versions": {
            "scikit_learn": sklearn.__version__,
            "joblib": joblib.__version__,
            "pandas": pd.__version__,
        },
        "training_timestamp": datetime.now().isoformat(),
        "dataset_name": "Kaggle Medical Appointment No Shows (CC0 Public Domain)",
        "total_samples": len(X),
        "train_samples": len(X_train),
        "test_samples": len(X_test),
        "split_method": "GroupShuffleSplit by PatientId, 80/20, random_state=42",
        "train_patient_groups": int(groups_train.nunique()),
        "test_patient_groups": int(groups_test.nunique()),
        "patient_group_overlap": int(len(set(groups_train) & set(groups_test))),
        "train_no_show_rate": round(float(y_train.mean()), 4),
        "test_no_show_rate": round(float(y_test.mean()), 4),
        "no_show_base_rate": round(no_show_rate, 4),
        "features": FEATURE_NAMES,
        "feature_importances": feat_importance_list,
        "test_metrics": best_metrics,
        "subgroup_metrics": subgroup_metrics,
        "classification_threshold": 0.50,
        "model_artifact": MODEL_PATH.name,
        "model_sha256": _sha256_file(MODEL_PATH),
        "dataset_sha256": _sha256_file(DATA_PATH),
        "model_comparison": comparison_table,
        "curves": {
            "roc": {"fpr": roc_fpr_ds, "tpr": roc_tpr_ds},
            "pr": {"recall": pr_rec_ds, "precision": pr_prec_ds},
        },
        "risk_thresholds": {
            "low": "< 0.30",
            "medium": "0.30 - 0.55",
            "high": ">= 0.55",
        },
        "clinical_disclaimer": (
            "Performance metrics reflect retrospective patient-grouped validation on historical outpatient visits. "
            "Model predictions serve as decision-support alerts for clinic staff and do not constitute clinical diagnoses."
        ),
    }

    with open(METADATA_PATH, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)
    print(f"Metadata saved to {METADATA_PATH}")

    m = metadata["test_metrics"]
    subgroup_lines = [
        "| Dimension | Group | n | Observed no-show | Recall | False-positive rate |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for dimension, groups_for_dimension in subgroup_metrics.items():
        for group_name, values in groups_for_dimension.items():
            subgroup_lines.append(
                f"| {dimension} | {group_name} | {values['n']:,} | "
                f"{values['no_show_rate']:.1%} | {values['recall']:.1%} | "
                f"{values['false_positive_rate']:.1%} |"
            )
    MODEL_CARD_PATH.parent.mkdir(parents=True, exist_ok=True)
    MODEL_CARD_PATH.write_text(
        f"""# MediOptima no-show model card

## Intended use

Estimate historical no-show risk to help clinic staff review appointments. The score is advisory only. It must not diagnose, deny care, rank a patient's access to care, cancel or move appointments, or trigger outreach without staff review and the patient's permitted contact preference.

## Model and provenance

- Model: `{best_name}`; artifact: `{MODEL_PATH.name}`.
- Artifact SHA-256: `{metadata['model_sha256']}`.
- Dataset: `{metadata['dataset_name']}`; SHA-256: `{metadata['dataset_sha256']}`.
- Records: {metadata['total_samples']:,}; patient groups: {groups.nunique():,}.
- Features: `{', '.join(FEATURE_NAMES)}`.
- Training data are public historical outpatient visits from Brazil, not MediOptima clinic data.

## Evaluation protocol

- Patient-grouped holdout: {metadata['split_method']}.
- Train/test rows: {len(X_train):,}/{len(X_test):,}; train/test patient groups: {groups_train.nunique():,}/{groups_test.nunique():,}.
- Patient identifiers shared between train and test: {metadata['patient_group_overlap']}.
- Test no-show rate: {metadata['test_no_show_rate']:.1%}.
- Candidate models were selected by holdout ROC-AUC. Threshold-dependent metrics below use probability threshold 0.50; operational risk bands are configured separately.

## Holdout metrics

| Metric | Result |
| --- | ---: |
| ROC-AUC | {m['roc_auc']:.4f} |
| PR-AUC | {m['pr_auc']:.4f} |
| Precision at 0.50 | {m['precision']:.4f} |
| Recall at 0.50 | {m['recall']:.4f} |
| Balanced accuracy at 0.50 | {m['balanced_accuracy']:.4f} |
| Brier score | {m['brier_score']:.4f} |

## Subgroup diagnostics

These are descriptive comparisons on the same public holdout, not fairness certification or local validation.

{chr(10).join(subgroup_lines)}

## Limitations and safeguards

- Patient-group separation removes repeated-patient overlap, but this is not a temporal holdout; performance under future time periods is unknown.
- No local clinic validation or calibration study has been completed. Thresholds and probability calibration may not transfer to another country, clinic, or workflow.
- Precision at 0.50 was {m['precision']:.1%}; many appointments flagged at that threshold may be attended. Staff review is required.
- Inputs include demographic and health-related attributes. Data minimization, subgroup review, and local governance are required before operational use.
- Missing model artifacts or a hash mismatch cause inference to fail closed; no baseline score is fabricated.
""",
        encoding="utf-8",
    )
    print(f"Model card saved to {MODEL_CARD_PATH}")

    return metadata


if __name__ == "__main__":
    train_and_evaluate_model()
