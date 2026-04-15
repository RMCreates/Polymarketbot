# Polymarket Bot — PRD & Project Memory

## Original Problem Statement
Add Kalshi as a signal source to the Polymarket trading bot on the `polymarketbot_emergent` branch. Implement dual-consensus blend logic, health check, security hardening, wire Kalshi into politics_signal, update dashboard frontend for Kalshi display, fix deprecated datetime.utcnow() across the entire codebase, and validate Kalshi API integration end-to-end.

## Architecture
- **Language**: Python 3.12+ (async)
- **DB**: SQLite + SQLAlchemy async (naive UTC datetimes)
- **Web**: FastAPI + Jinja2 dashboard (Tailwind CSS + Chart.js)
- **Scheduler**: APScheduler (15-min cycle)
- **Pipeline**: Collect (Gamma/CLOB) -> Signal (combined_signal / politics_signal) -> Paper Trade -> Resolve -> Learn

## Commits on polymarketbot_emergent (3 total)

### Commit 1: ea2814b — Kalshi Integration (Core)
- `signals/sources/kalshi_markets.py` (NEW) — Kalshi public API source
- `signals/plugins/combined_signal.py` (REWRITTEN) — 4-tier blend: dual_consensus / single_weighted / internal / no_signal
- `dashboard/api.py` — Kalshi health check + reasoning display for new blend types
- Security audit passed — no hardcoded secrets, all httpx calls have timeouts

### Commit 2: de3eea7 — Politics Signal + Dashboard Frontend
- `signals/plugins/politics_signal.py` — Kalshi as consensus source: Metaculus -> Manifold+Kalshi
- `dashboard/templates/system.html` — "Kalshi" in pipeline label
- `dashboard/templates/trades.html` — Blend badge + Kalshi/Manifold data in Signal Quality panel
- `dashboard/templates/learning.html` — Color-coded blend type badges

### Commit 3: c30f196 — datetime fix + Kalshi events API
- Fixed Kalshi to use `/events` endpoint (titles are readable questions, not concatenated subtitles)
- Prices use `_dollars` suffix fields (already 0.0-1.0)
- Validated: 10/10 sample Polymarket questions match Kalshi events
- Replaced ALL `datetime.utcnow()` with `datetime.now(timezone.utc).replace(tzinfo=None)` across 13 files
- Added `_utcnow()` helper in db/models.py for column defaults

### All 16 Files Modified
- signals/sources/kalshi_markets.py (NEW)
- signals/plugins/combined_signal.py
- signals/plugins/politics_signal.py
- dashboard/api.py
- dashboard/templates/system.html
- dashboard/templates/trades.html
- dashboard/templates/learning.html
- analyzer/edge_analyzer.py
- collectors/data_collector.py
- collectors/gamma_collector.py
- db/models.py
- executor/paper_executor.py
- learning/store.py
- observability/logger.py
- paper_trader/paper_trader.py
- scheduler/runner.py

## Kalshi API Validation Results
- Endpoint: `https://api.elections.kalshi.com/trade-api/v2/events?status=open&with_nested_markets=true`
- Match rate: 10/10 sample questions matched
- Notable exact matches: "Elon Musk visit Mars" (1.0), "AGI" (1.0), "Speaker of House" (0.955)
- Known limitation: short vague questions can false-positive (e.g., "inflation exceed 3%" -> "nuclear fusion" at 0.548)

## Backlog / Next Steps
- **P0**: Push 3 commits to `polymarketbot_emergent` via "Save to Github"
- **P1**: Add Kalshi info to Telegram alert messages
- **P2**: Kalshi vs Polymarket price divergence alerts (arbitrage detection)
- **P3**: Consider raising fuzzy match threshold to 0.50 for short questions
