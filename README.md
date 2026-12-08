# Campus Energy Monitor

Prototype for campus facilities: load hourly electricity readings, clean messy data,
compute daily stats, rank buildings, flag threshold hours, and generate a conservation report.

## Quick start (VS Code)
```bash
python -m venv .venv
.venv\Scripts\activate          # Windows   (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python generate_sample.py       # creates data/sample.csv with injected errors
python main.py                  # prints issues + report, saves files in output/
pytest -v                       # edge-case tests
streamlit run app.py            # optional dashboard
```

Options: `python main.py --file data/sample.csv --threshold 150` (fixed kWh limit)
or `--percentile 90` (each building's own limit) or `--rank-by avg_kwh_per_hour`.

CSV format: `timestamp,building,kwh` (one row per building per hour).

## Team split
| Person | Files | Responsibility |
|---|---|---|
| 1 | `loader.py`, `generate_sample.py` | Load CSV, clean data, issues log |
| 2 | `analytics.py` | Daily total / average / peak, building summary |
| 3 | `ranking.py` | Ranking, threshold hours, campus peak window |
| 4 | `report.py`, `main.py`, `app.py`, README | Report, charts, integration, demo |

## Edge cases handled
| Problem | What we do |
|---|---|
| Missing hour | Re-index to full hourly range; gaps <= 3h interpolated, longer gaps left blank and flagged |
| Duplicate timestamp | Same building + hour averaged into one reading, logged |
| Negative reading | Treated as sensor error: set to NaN, logged, excluded from stats |
| Different record counts | Averages use valid readings only; `completeness_pct` reported; fair ranking by kWh per valid hour |
| Missing column / bad timestamp | Clear error / row dropped and logged |

## Outputs (`output/`)
`report.md`, `issues_log.csv`, `daily_stats.csv`, `threshold_violations.csv`,
`ranking_bar.png`, `hourly_heatmap.png`
