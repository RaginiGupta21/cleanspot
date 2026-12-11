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
  0)  files=(.gitignore .env.example requirements.txt pytest.ini .streamlit config assets README.md)
      msg="Phase 0: project skeleton, configuration, theme and brand assets" ;;
  1)  files=(db services/__init__.py services/geo.py tests/__init__.py tests/conftest.py tests/test_db.py tests/test_migration.py)
      msg="Phase 1: SQLite schema with users and audit log, migrations and repositories with tests" ;;
  2)  files=(services/timeutil.py services/privacy.py services/image_service.py services/status_workflow.py
             services/report_service.py services/rbac.py services/auth.py services/geocoding.py
             ui/__init__.py ui/components app.py ui/pages/2_Report_Issue.py ui/pages/10_Account.py
             tests/test_privacy.py tests/test_image_service.py tests/test_rbac.py tests/test_geocoding.py tests/test_tour.py)
      msg="Phase 2: report submission with address search, accounts, role-based access control and professional theme" ;;
  3)  files=(ui/pages/3_Issue_Tracker.py tests/test_workflow.py)
      msg="Phase 3: issue tracker, community feedback and status timeline" ;;
  4)  files=(ui/pages/4_Cleanliness_Map.py)
      msg="Phase 4: interactive cleanliness map with clusters and heatmap" ;;
  5)  files=(analytics/__init__.py analytics/quality.py analytics/eda.py analytics/trends.py analytics/synthetic.py
             scripts/__init__.py scripts/seed_demo_data.py scripts/make_sample_photos.py ui/pages/0_Home.py ui/pages/1_Guide.py notebooks/01_eda.ipynb tests/test_sample_photos.py)
      msg="Phase 5: data quality, EDA, trends, realistic flagged synthetic data, home page and user guide" ;;
  6)  files=(analytics/hotspots.py tests/test_hotspots.py notebooks/02_hotspot_clustering.ipynb)
      msg="Phase 6: DBSCAN hotspot detection with tuning and planted-cluster validation" ;;
  7)  files=(analytics/priority.py tests/test_priority.py)
      msg="Phase 7: explainable priority scoring with confidence capping and sensitivity analysis" ;;
  8)  files=(analytics/recurrence.py services/model_card.py scripts/train_model.py tests/test_recurrence.py
             notebooks/03_recurrence_model.ipynb docs/MODEL_CARD.md)
      msg="Phase 8: recurrence-risk ML model with time-based split, baselines and model card" ;;
  9)  files=(analytics/pipeline.py scripts/run_analytics.py ui/pages/5_Priority_Rankings.py tests/test_pipeline.py)
      msg="Phase 9: analytics pipeline, stored snapshots and priority rankings page" ;;
  10) files=(services/export_service.py services/analytics_service.py ui/pages/6_Analytics.py)
      msg="Phase 10: analytics dashboard with model results and permission-checked operations" ;;
  11) files=(services/user_service.py services/admin_service.py ui/pages/7_Authority_Portal.py ui/pages/8_Administration.py
             scripts/create_user.py scripts/create_admin.py scripts/create_demo_users.py scripts/export_dataset.py
             scripts/import_csv.py tests/test_auth.py tests/test_report_service.py tests/test_import.py)
      msg="Phase 11: authority portal, administration, user management, audit log and public-data importer" ;;
  12) files=(ui/pages/9_Methodology.py tests/test_ui_smoke.py tests/test_push_check.py docs scripts/git_phase.sh scripts/check_before_push.py README.md)
      msg="Phase 12: methodology page, UI tests and project documentation" ;;
  *)  echo "Usage: $0 {init|0..12}"; exit 1 ;;
esac

git add "${files[@]}"
# Safety net: refuse to commit anything that must never reach GitHub (data, secrets, caches, archives ...)
if [ -f scripts/check_before_push.py ] && ! python scripts/check_before_push.py --staged; then
  git reset -q
  echo "Commit cancelled. Fix the problems above and run this phase again."
  exit 1
fi
git commit -m "$msg" || echo "Nothing new to commit for this phase."
