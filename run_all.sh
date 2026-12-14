#!/usr/bin/env bash
# Rebuilds every result from the raw CSV. Run from the repository root.
set -e
python tests/test_risk_score.py          # score rules + edge cases
python src/analysis.py                   # tables, charts, memo, contact list
python scripts/build_notebook.py         # executed notebook
python scripts/build_site.py             # GitHub Pages site + memo PDF (needs playwright)
