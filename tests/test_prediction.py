"""
Unit Tests for Machine Learning No-Show Prediction Pipeline
"""

from datetime import date, timedelta

import pytest

import modules.no_show_prediction as prediction
from modules.no_show_prediction import (
    ModelUnavailableError,
    load_model_and_metadata,
    predict_noshow,
)


def test_model_and_metadata_exist():
    """Verifies that trained joblib model and metadata JSON exist and load properly."""
    model, metadata = load_model_and_metadata()
    assert model is not None, "Trained model must load from models/noshow_model.joblib"
    assert metadata is not None, (
        "Model metadata must load from models/model_metadata.json"
    )
    assert "test_metrics" in metadata
    assert metadata["test_metrics"]["roc_auc"] > 0.70, "ROC-AUC must exceed 0.70"
    assert metadata["test_metrics"]["recall"] > 0.75, "Recall must exceed 0.75"
    assert len(metadata.get("model_comparison", [])) == 3
    assert "roc" in metadata.get("curves", {})
    assert "pr" in metadata.get("curves", {})
    assert metadata["split_method"].startswith("GroupShuffleSplit")
    assert metadata["patient_group_overlap"] == 0
    assert metadata["test_metrics"]["brier_score"] >= 0
    assert set(metadata["subgroup_metrics"]) >= {"gender", "age_band"}
    assert metadata["model_sha256"]


def test_predict_noshow_low_risk_profile():
    """A same-day booking with an older patient and SMS reminder should produce lower risk."""
    patient = {
        "age": 68,
        "gender": "F",
        "scholarship": 0,
        "hypertension": 1,
        "diabetes": 0,
        "alcoholism": 0,
        "disability": 0,
    }
    today_str = date.today().strftime("%Y-%m-%d")
    result = predict_noshow(
        patient=patient,
        appointment_date=today_str,
        scheduled_date=today_str,
        sms_received=1,
    )

    assert 0.0 <= result["probability"] <= 1.0
    assert result["risk_category"] in ("Low", "Medium", "High")
    assert isinstance(result["factors"], list)
    assert len(result["factors"]) > 0
    assert isinstance(result["contributions"], list)


def test_predict_noshow_high_risk_profile():
    """A long lead-time booking (35 days out) with no SMS reminder should produce higher risk."""
    patient = {
        "age": 21,
        "gender": "M",
        "scholarship": 1,
        "hypertension": 0,
        "diabetes": 0,
        "alcoholism": 1,
        "disability": 0,
    }
    today_str = date.today().strftime("%Y-%m-%d")
    far_future = (date.today() + timedelta(days=35)).strftime("%Y-%m-%d")

    result = predict_noshow(
        patient=patient,
        appointment_date=far_future,
        scheduled_date=today_str,
        sms_received=0,
    )

    assert 0.0 <= result["probability"] <= 1.0
    assert result["probability"] > 0.30
    assert any("lead time" in f.lower() for f in result["factors"])
    assert any("sms" in f.lower() for f in result["factors"])
    assert len(result["contributions"]) > 0


def test_missing_model_never_returns_a_baseline_prediction(monkeypatch):
    monkeypatch.setattr(prediction, "load_model_and_metadata", lambda: (None, None))
    with pytest.raises(ModelUnavailableError, match="no prediction was generated"):
        predict_noshow(
            patient={"age": 40, "gender": "F"},
            appointment_date=(date.today() + timedelta(days=3)).isoformat(),
            lang="en",
        )


def test_model_artifact_hash_mismatch_fails_closed(tmp_path, monkeypatch):
    model_path = tmp_path / "tampered.joblib"
    metadata_path = tmp_path / "metadata.json"
    model_path.write_bytes(b"tampered model")
    metadata_path.write_text(
        '{"model_sha256":"not-the-artifact-hash","features":[]}',
        encoding="utf-8",
    )
    monkeypatch.setattr(prediction, "MODEL_PATH", model_path)
    monkeypatch.setattr(prediction, "METADATA_PATH", metadata_path)
    prediction.load_model_and_metadata.cache_clear()
    try:
        assert prediction.load_model_and_metadata() == (None, None)
    finally:
        prediction.load_model_and_metadata.cache_clear()
