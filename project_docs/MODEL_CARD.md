# MediOptima no-show model card

## Intended use

Estimate historical no-show risk to help clinic staff review appointments. The score is advisory only. It must not diagnose, deny care, rank a patient's access to care, cancel or move appointments, or trigger outreach without staff review and the patient's permitted contact preference.

## Model and provenance

- Model: `HistGradientBoostingClassifier`; artifact: `noshow_model.joblib`.
- Artifact SHA-256: `f9c8e16e9c0d6548f39bb07d73154a887ba33446e5d7b30fee31c6956454f6fa`.
- Dataset: `Kaggle Medical Appointment No Shows (CC0 Public Domain)`; SHA-256: `9132d3e7d0246617df9041d3764f20ad6f08e7b0d9f0997fa254fc5e52eda27d`.
- Records: 110,527; patient groups: 62,299.
- Features: `lead_days, age, gender_m, scholarship, hypertension, diabetes, alcoholism, handicap, sms_received, day_of_week, num_conditions`.
- Training data are public historical outpatient visits from Brazil, not MediOptima clinic data.

## Evaluation protocol

- Patient-grouped holdout: GroupShuffleSplit by PatientId, 80/20, random_state=42.
- Train/test rows: 88,308/22,219; train/test patient groups: 49,839/12,460.
- Patient identifiers shared between train and test: 0.
- Test no-show rate: 20.3%.
- Candidate models were selected by holdout ROC-AUC. Threshold-dependent metrics below use probability threshold 0.50; operational risk bands are configured separately.

## Holdout metrics

| Metric | Result |
| --- | ---: |
| ROC-AUC | 0.7236 |
| PR-AUC | 0.3511 |
| Precision at 0.50 | 0.3053 |
| Recall at 0.50 | 0.8146 |
| Balanced accuracy at 0.50 | 0.6706 |
| Brier score | 0.2136 |

## Subgroup diagnostics

These are descriptive comparisons on the same public holdout, not fairness certification or local validation.

| Dimension | Group | n | Observed no-show | Recall | False-positive rate |
| --- | --- | ---: | ---: | ---: | ---: |
| gender | female-coded | 14,429 | 20.3% | 82.5% | 48.5% |
| gender | male-coded | 7,790 | 20.4% | 79.5% | 45.1% |
| age_band | under_25 | 7,697 | 23.1% | 86.5% | 52.9% |
| age_band | 25_to_59 | 10,340 | 20.5% | 86.6% | 51.5% |
| age_band | 60_plus | 4,182 | 14.8% | 49.8% | 28.4% |

## Limitations and safeguards

- Patient-group separation removes repeated-patient overlap, but this is not a temporal holdout; performance under future time periods is unknown.
- No local clinic validation or calibration study has been completed. Thresholds and probability calibration may not transfer to another country, clinic, or workflow.
- Precision at 0.50 was 30.5%; many appointments flagged at that threshold may be attended. Staff review is required.
- Inputs include demographic and health-related attributes. Data minimization, subgroup review, and local governance are required before operational use.
- Missing model artifacts or a hash mismatch cause inference to fail closed; no baseline score is fabricated.
