#!/usr/bin/env bash
# Commit one development phase at a time, so your GitHub history shows real, incremental work.
# Phases are ordered so that every commit still runs.
#
#   ./scripts/git_phase.sh init            # git init + main branch (once)
#   ./scripts/git_phase.sh 0               # commit phase 0 ... run 1, 2, ... on later days
#   ./scripts/git_phase.sh 3 && git push   # push after each phase
#
# Between phases do REAL work (collect data, run notebooks, tune thresholds, write findings) and commit it too.
# Your contribution graph should reflect what you actually did.
set -euo pipefail
cd "$(dirname "$0")/.."

phase="${1:-}"
case "$phase" in
  init)
    git init -b main
    echo "Repository initialised. Add your remote:  git remote add origin <your-github-url>"
    exit 0 ;;
  0)  files=(.gitignore requirements.txt pytest.ini .streamlit config README.md)
      msg="Phase 0: project skeleton, configuration and theme" ;;
  1)  files=(db services/__init__.py services/geo.py tests/__init__.py tests/conftest.py tests/test_db.py)
      msg="Phase 1: SQLite schema, connection layer and repositories with tests" ;;
  2)  files=(services/timeutil.py services/privacy.py services/image_service.py
             services/status_workflow.py services/report_service.py ui/__init__.py ui/components app.py
             ui/pages/1_Report_Issue.py tests/test_privacy.py tests/test_image_service.py)
      msg="Phase 2: report submission with EXIF stripping, privacy hashing and anti-spam rules" ;;
  3)  files=(ui/pages/2_Issue_Tracker.py tests/test_workflow.py)
      msg="Phase 3: issue tracker, community feedback and status timeline" ;;
  4)  files=(ui/pages/3_Cleanliness_Map.py)
      msg="Phase 4: interactive cleanliness map with clusters and heatmap" ;;
  5)  files=(analytics/__init__.py analytics/quality.py analytics/eda.py analytics/trends.py analytics/synthetic.py
             scripts/__init__.py scripts/seed_demo_data.py ui/pages/0_Home.py notebooks/01_eda.ipynb)
      msg="Phase 5: data-quality checks, EDA, trends, realistic flagged synthetic data, home page" ;;
  6)  files=(analytics/hotspots.py tests/test_hotspots.py notebooks/02_hotspot_clustering.ipynb)
      msg="Phase 6: DBSCAN hotspot detection with tuning and planted-cluster validation" ;;
  7)  files=(analytics/priority.py tests/test_priority.py)
      msg="Phase 7: explainable priority scoring with confidence capping and sensitivity analysis" ;;
  8)  files=(analytics/recurrence.py services/model_card.py scripts/train_model.py tests/test_recurrence.py
             notebooks/03_recurrence_model.ipynb docs/MODEL_CARD.md)
      msg="Phase 8: recurrence-risk ML model with time-based split, baselines and model card" ;;
  9)  files=(analytics/pipeline.py scripts/run_analytics.py ui/pages/4_Priority_Rankings.py tests/test_pipeline.py)
      msg="Phase 9: analytics pipeline, stored snapshots and priority rankings page" ;;
  10) files=(ui/pages/5_Analytics.py)
      msg="Phase 10: analytics dashboard including model-training results" ;;
  11) files=(services/auth.py services/admin_service.py services/export_service.py ui/pages/6_Admin.py
             scripts/create_admin.py scripts/export_dataset.py scripts/import_csv.py
             tests/test_report_service.py tests/test_import.py)
      msg="Phase 11: admin dashboard, moderation, authority-response log, export and public-data importer" ;;
  12) files=(ui/pages/7_Methodology.py tests/test_ui_smoke.py docs scripts/git_phase.sh README.md)
      msg="Phase 12: methodology page, UI smoke tests and project documentation" ;;
  *)  echo "Usage: $0 {init|0..12}"; exit 1 ;;
esac

git add "${files[@]}"
git commit -m "$msg" || echo "Nothing new to commit for this phase."
