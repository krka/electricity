#!/bin/bash
set -e
cd "$(dirname "$0")"
[ -d .venv ] || { python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt; }
for s in 01_download 02_prepare 03_validate 04_scenarios 05_charts 06_system_cost 07_nordic_hydro 08_decision_charts 09_wind_correlation 10_storage_value 11_article_charts 12_review_checks 13_review2_checks 14_cost_vs_price; do .venv/bin/python scripts/$s.py; done
