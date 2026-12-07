# Model card: hotspot recurrence-risk model

> **Trained on SYNTHETIC data.** These numbers show that the pipeline works. They are not evidence of real-world accuracy.

- **Task:** predict whether a new report appears near an established hotspot within 7 days (binary).
- **Trained at:** 2026-12-07 10:16:53 UTC · **data window:** 2026-04-11 to 2026-12-06
- **Examples:** 1432 (train 903, test 460) from 69 snapshots (one every few days)
- **Positive rate:** train 57%, test 53%
- **Time split:** test snapshots after 2026-09-30; train snapshots end 7 days earlier (gap prevents leakage)
- **Selected model (by cross-validation on train):** `logistic_regression` · shown in the app: **no (does not beat both simple baselines)**

## Results on the untouched test period

| Model | CV ROC-AUC (train) | Test ROC-AUC | Test avg. precision | Brier |
|---|---|---|---|---|
| baseline_priority_score | n/a | 0.557 | 0.566 | n/a |
| baseline_recent_activity | n/a | 0.681 | 0.664 | n/a |
| logistic_regression | 0.676 ± 0.012 | 0.635 | 0.627 | 0.239 |
| random_forest | 0.665 ± 0.030 | 0.671 | 0.667 | 0.228 |
| gradient_boosting | 0.614 ± 0.077 | 0.642 | 0.629 | 0.235 |

Random guessing gives ROC-AUC 0.5 and average precision ≈ 0.53 (the positive rate).

## Calibration (test)

| Predicted | Observed | n |
|---|---|---|
| 0.29 | 0.39 | 92 |
| 0.42 | 0.45 | 92 |
| 0.49 | 0.48 | 92 |
| 0.60 | 0.62 | 92 |
| 0.81 | 0.72 | 92 |

## Permutation importance (drop in test ROC-AUC when a feature is shuffled)

| Feature | Meaning | Importance |
|---|---|---|
| n_total | all reports ever made at this hotspot | 0.023 ± 0.016 |
| rate_per_day | average reports per day since the first report | 0.014 ± 0.011 |
| days_since_last | days since the latest report | 0.013 ± 0.007 |
| max_sev | max severity of open reports | 0.009 ± 0.005 |
| n_last28 | new reports in the last 28 days | 0.009 ± 0.003 |
| days_since_resolved | days since a report here was last resolved (365 = never) | 0.007 ± 0.004 |
| n_last14 | new reports in the last 14 days | 0.006 ± 0.003 |
| n_last7 | new reports in the last 7 days | 0.005 ± 0.004 |
| n_prev14 | new reports 14-28 days ago | 0.004 ± 0.002 |
| net_feedback | community confirmations minus denials | 0.002 ± 0.008 |
| n_open | reports still open | 0.001 ± 0.002 |
| n_reporters | distinct anonymous reporters | -0.000 ± 0.001 |
| share_resolved | share of reports already resolved | -0.004 ± 0.003 |
| mean_sev | mean severity of open reports | -0.004 ± 0.004 |
| mean_open_age | mean age (days) of open reports | -0.007 ± 0.012 |

## Limitations

- Predicts *recurrence of reports*, which mixes real recurrence with reporting behaviour. It is a risk signal, not a measurement of waste.
- Only established hotspots (DBSCAN clusters) are modelled; isolated reports are not.
- Reporting bias (some areas report more) is learned too. Do not use as the only basis for decisions.
- It does not replace the explainable priority score; it is shown beside it, labelled experimental.
