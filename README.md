# electricity

Code and data analysis behind the article **"Cheap electricity is not the same as a cheap electricity system"**: what wind, solar, nuclear and hydro each contribute to a reliable grid, tested against 45 years of European weather (1980–2024).

- Article: [`article/index.html`](article/index.html), a static page with SVG charts, ready for GitHub Pages.
- Notes: [`FINDINGS.md`](FINDINGS.md) (analysis summary) and [`DECISION_TREE.md`](DECISION_TREE.md) (strategy branches).

## Reproduce

```bash
./run_all.sh
```

This creates a virtualenv, downloads the raw data into `data/raw/` (~1.4 GB, not committed), and runs every script in order. Outputs go to `out/` and `article/img/`.

| Script | What it does |
|---|---|
| `01_download.py` | Downloads OPSD hourly load and Renewables.ninja capacity factors |
| `02_prepare.py` | Cleans the data and builds synthetic load for 1980–2024 (assumption L1) |
| `03_validate.py` | Checks load against national statistics and weather profiles against measured output |
| `04_scenarios.py` | Residual load, storage need and curtailment per country / Nordics / Europe |
| `05_charts.py` | Analysis charts |
| `06_system_cost.py` | Cost grid: wind+solar × nuclear × backup (H₂ or fossil) |
| `07_nordic_hydro.py` | Nordic hydro as backup |
| `08_decision_charts.py` | Cost surface and strategy comparison |
| `09_wind_correlation.py` | Spatial correlation, lulls, simultaneous surplus |
| `10_storage_value.py` | Value of pumped-hydro-like storage |
| `11_article_charts.py` | Simplified article charts and `article/numbers.json` |
| `12_review_checks.py`, `13_review2_checks.py` | Checks added during review (storage boundaries, tail dependence, validation, sensitivities) |
| `14_cost_vs_price.py` | Measured Swedish prices vs modelled system costs |

All modelling assumptions are labelled in the code (A1–A9 in `scripts/vre_lib.py`, B1–B6 in `06_system_cost.py`, and so on) and summarised in the article's methods section.

## Data sources and licences

- **Renewables.ninja** country data v1.4: hourly wind and PV capacity factors 1980–2024. CC BY-NC 4.0 (non-commercial). Pfenninger & Staffell (2016), Staffell & Pfenninger (2016), *Energy* 114.
- **Open Power System Data**, time series package 2020-10-06: ENTSO-E load and generation, Nord Pool day-ahead prices. Open licence with attribution.
- Yearly Swedish spot price averages 2021–2025 come from published statistics; they are cited in the article.

Raw data is not redistributed here. Derived outputs in `out/` are shared for non-commercial use, in line with the Renewables.ninja licence.
