# Model card: hotspot recurrence-risk model

> **Trained on SYNTHETIC data.** These numbers show that the pipeline works. They are not evidence of real-world accuracy.

- **Task:** predict whether a new report appears near an established hotspot within 7 days (binary).
- **Trained at:** 2026-12-08 09:17:27 UTC · **data window:** 2026-04-12 to 2026-12-07
- **Examples:** 1443 (train 891, test 480) from 69 snapshots (one every few days)
- **Positive rate:** train 57%, test 43%
- **Time split:** test snapshots after 2026-10-01; train snapshots end 7 days earlier (gap prevents leakage)
- **Selected model (by cross-validation on train):** `gradient_boosting` · shown in the app: **no (does not beat the best simple baseline by the required margin)**

## Results on the untouched test period

| Model | CV ROC-AUC (train) | Test ROC-AUC | Test avg. precision | Brier |
|---|---|---|---|---|
| baseline_priority_score | n/a | 0.670 | 0.552 | n/a |
| baseline_recent_activity | n/a | 0.713 | 0.608 | n/a |
| logistic_regression | 0.654 ± 0.030 | 0.756 | 0.667 | 0.202 |
| random_forest | 0.655 ± 0.034 | 0.775 | 0.695 | 0.203 |
| gradient_boosting | 0.665 ± 0.029 | 0.728 | 0.672 | 0.210 |

Random guessing gives ROC-AUC 0.5 and average precision ≈ 0.43 (the positive rate).

## Calibration (test)

| Predicted | Observed | n |
|---|---|---|
| 0.27 | 0.23 | 96 |
| 0.38 | 0.32 | 97 |
| 0.47 | 0.23 | 98 |
| 0.60 | 0.62 | 93 |
| 0.85 | 0.75 | 96 |

## Permutation importance (drop in test ROC-AUC when a feature is shuffled)

| Feature | Meaning | Importance |
|---|---|---|
| rate_per_day | average reports per day since the first report | 0.101 ± 0.015 |
| n_last28 | new reports in the last 28 days | 0.080 ± 0.009 |
| n_total | all reports ever made at this hotspot | 0.012 ± 0.003 |
| net_feedback | community confirmations minus denials | 0.012 ± 0.006 |
| n_last14 | new reports in the last 14 days | 0.007 ± 0.003 |
| n_prev14 | new reports 14-28 days ago | 0.006 ± 0.003 |
| mean_open_age | mean age (days) of open reports | 0.002 ± 0.002 |
| n_open | reports still open | 0.001 ± 0.001 |
| max_sev | max severity of open reports | 0.000 ± 0.000 |
| n_last7 | new reports in the last 7 days | -0.000 ± 0.000 |
| days_since_resolved | days since a report here was last resolved (365 = never) | -0.001 ± 0.009 |
| n_reporters | distinct anonymous reporters | -0.003 ± 0.002 |
| share_resolved | share of reports already resolved | -0.005 ± 0.003 |
| days_since_last | days since the latest report | -0.012 ± 0.004 |
| mean_sev | mean severity of open reports | -0.025 ± 0.010 |

## Limitations

- Predicts *recurrence of reports*, which mixes real recurrence with reporting behaviour. It is a risk signal, not a measurement of waste.
- Only established hotspots (DBSCAN clusters) are modelled; isolated reports are not.
- Reporting bias (some areas report more) is learned too. Do not use as the only basis for decisions.
- It does not replace the explainable priority score; it is shown beside it, labelled experimental.
