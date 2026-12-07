#!/usr/bin/env bash
# Commit one development phase at a time, so your GitHub history shows real, incremental work.
#
#   ./scripts/git_phase.sh init            # git init + set main branch (once)
#   ./scripts/git_phase.sh 0               # commit phase 0 ... run 1, 2, ... on later days
#   ./scripts/git_phase.sh 3 && git push   # push after each phase
#
# Tip: do real work between phases (collect data, run the notebooks, write up findings,
# tune thresholds) and commit that too. Your contribution graph should reflect what you did.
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
  1)  files=(db tests/__init__.py tests/conftest.py tests/test_db.py)
      msg="Phase 1: SQLite schema, connection layer and repositories with tests" ;;
  2)  files=(services/__init__.py services/geo.py services/timeutil.py services/privacy.py services/image_service.py
             services/status_workflow.py services/report_service.py ui app.py ui/pages/0_Home.py ui/pages/1_Report_Issue.py
             tests/test_privacy.py tests/test_image_service.py tests/test_report_service.py)
      msg="Phase 2: report submission with EXIF stripping, privacy hashing and anti-spam rules" ;;
  3)  files=(ui/pages/2_Issue_Tracker.py tests/test_workflow.py)
      msg="Phase 3: issue tracker, community feedback and status timeline" ;;
  4)  files=(ui/pages/3_Cleanliness_Map.py)
      msg="Phase 4: interactive cleanliness map with clusters and heatmap" ;;
  5)  files=(analytics/__init__.py analytics/quality.py analytics/eda.py analytics/synthetic.py scripts/__init__.py
             scripts/seed_demo_data.py notebooks/01_eda.ipynb)
      msg="Phase 5: data-quality checks, EDA module, flagged synthetic data and EDA notebook" ;;
  6)  files=(analytics/hotspots.py tests/test_hotspots.py notebooks/02_hotspot_clustering.ipynb)
      msg="Phase 6: DBSCAN hotspot detection with tuning and planted-cluster validation" ;;
  7)  files=(analytics/priority.py analytics/pipeline.py scripts/run_analytics.py ui/pages/4_Priority_Rankings.py
             tests/test_priority.py tests/test_pipeline.py)
      msg="Phase 7: explainable priority scoring, snapshots and ranking page" ;;
  8)  files=(analytics/trends.py ui/pages/5_Analytics.py)
      msg="Phase 8: trend analysis and analytics dashboard" ;;
  9)  files=(services/auth.py services/admin_service.py services/export_service.py ui/pages/6_Admin.py
             scripts/create_admin.py scripts/export_dataset.py)
      msg="Phase 9: admin dashboard, moderation, authority-response log and anonymised export" ;;
  10) files=(ui/pages/7_Methodology.py tests/test_ui_smoke.py scripts/git_phase.sh)
      msg="Phase 10: methodology page, UI smoke tests and final polish" ;;
  *)  echo "Usage: $0 {init|0..10}"; exit 1 ;;
esac

git add "${files[@]}"
git commit -m "$msg" || echo "Nothing new to commit for this phase."
