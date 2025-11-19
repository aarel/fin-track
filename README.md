# FinTrack

## Purpose
- FinTrack imports CSV transaction exports, records them locally, and surfaces lightweight dashboards so you can audit spending without relying on a remote service.
- The application keeps all data, logic, and derived metrics on your machine, giving you a privacy-first way to slice, filter, and visualize historical finances.

## How It Works
1. Users upload bank or budgeting tool CSVs via `/import`. The upload helper normalizes headers, validates required fields, parses amounts, and classifies each row as income or expense based solely on its amount sign in `transaction_type.py`.
2. Sanitized rows are inserted into a SQLite database stored in `instance/fin_track.db`. Duplicate rows are detected via a fingerprint built from date/description/category/amount so repeated imports do not inflate the dataset.
3. Every request to `/transactions`, `/metrics`, or `/charts` loads the latest rows, aggregates summaries (totals, top expenses, recurring vendors, monthly deltas, etc.), and caches JSON snapshots under `data/` for metric/chart rendering.
4. The UI is served by Flask templates (`templates/`), styled by `static/style.css`, and includes Altair-powered charts (`visualizations_altair.py`) plus Matplotlib alternatives (`visualizations.py`) for advanced visual signals.

## Why It Works
- Transactions are classified deterministically (income vs. expense) so visual cues (red/green badges and row shading) stay consistent across the dashboard.
- Summaries and charts are built from the same sanitized dataset, guaranteeing the totals you see on `/transactions` match the derived metrics and Altair visualizations.
- JSON exports in `data/` double as lightweight caches for charting and as a crash-safe snapshot you can examine or import elsewhere.
- The entire stack lives inside this repo—no external APIs or services—so you can inspect, extend, and trust each transformation.

## Getting Started
1. **Create an isolated environment**
   ```bash
   python -m venv .venv
   source .venv/bin/activate   # use `.venv\Scripts\activate` on Windows
   pip install -r requirements.txt
   ```
2. **Initialize the database**
   ```bash
   export FLASK_APP=app.py        # use `set`/`$env:` on Windows PowerShell
   flask init-db
   ```
3. **Run the server**
   ```bash
   flask run --host 0.0.0.0 --port 5000
   ```
   Flask auto-reloads templates and static assets so you can refresh the browser to see changes.
4. **Import data**
   Upload CSVs via `/import`. The `instance/fin_track.db` file plus `data/` snapshots will grow as you add transactions.

## Testing & Validation
- There are no automated tests yet; the `tests/` directory exists as a placeholder for future suites.
- For now, exercise the flows manually:
  1. Upload a representative CSV from `csv/` or your own export.
  2. Visit `/transactions`, `/metrics`, and `/charts` and confirm summaries match inserted rows.
  3. Inspect `data/transactions.json`/`data/metrics.json` to verify the caches update after imports.
- Adding `pytest` or another framework is the recommended next step (see Proposed Updates).

## Project Layout & Supporting Assets
- `app.py`: Flask server that wires routes for home, transactions, metrics, charts, logs, and import flows plus the CLI command to seed the database.
- `db.py`: SQLite helper for connections, schema creation, and import logging.
- `metrics.py`: Computes inflows/outflows, category breakdowns, recurring patterns, month-over-month deltas, and payloads used by templates and charts.
- `visualizations_altair.py`: Builds Altair specs serialized into JSON for `/charts`; `visualizations.py` provides Matplotlib helpers used elsewhere (if needed).
- `templates/` & `static/`: Standalone UI layer following the project guidelines (monetary coloring, responsive tables, modals, etc.).
- `data/`: Auto-created directory that stores `transactions.json` and `metrics.json` snapshots used for dashboards and diagnostics.
- `csv/`: Sample CSV exports used for manual testing and onboarding.

## Environment & Configuration Notes
- Flask config points `DATABASE` to `instance/fin_track.db`; changing `FLASK_APP` or the instance path requires updating `app.config` before calling `init_db()`.
- There are no environment files checked in, but you can create `.env` with `FLASK_ENV=development` to enable debugger mode via Flask CLI.

## Proposed Updates
1. Add automated tests around CSV parsing, classification logic, and metrics aggregation to guard against regression when editing `transaction_type.py` or `metrics.py`.
2. Build `Makefile`/`zsh` helpers for `make init`, `make lint`, `make test`, etc., and document the available tooling in `AGENTS.md` per project guidelines.
3. Extend Altair charts with downloadable PNGs or CSV derivatives so users can archive reports.
4. Introduce coverage thresholds and CI wiring (GitHub Actions, etc.) to ensure future changes keep the visualization logic intact.
