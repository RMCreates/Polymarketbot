# Polymarket Bot — PRD & Project Memory

## Original Problem Statement
Add Kalshi as a signal source to the Polymarket trading bot on the `polymarketbot_emergent` branch. Implement dual-consensus blend logic, health check, security hardening, wire Kalshi into politics_signal, and update dashboard frontend for Kalshi display.

## Architecture
- **Language**: Python 3.12+ (async)
- **DB**: SQLite + SQLAlchemy async
- **Web**: FastAPI + Jinja2 dashboard (Tailwind CSS + Chart.js)
- **Scheduler**: APScheduler (15-min cycle)
- **Pipeline**: Collect (Gamma/CLOB) -> Signal (combined_signal / politics_signal) -> Paper Trade -> Resolve -> Learn

## What's Been Implemented (Jan 2026)

### Commit 1: ea2814b — Kalshi Integration (Core)
1. `signals/sources/kalshi_markets.py` (NEW) — Kalshi public API source, fuzzy match > 0.45, 5s timeout
2. `signals/plugins/combined_signal.py` (REWRITTEN) — 4-tier blend: dual_consensus / single_weighted / internal / no_signal. Replaced inline Manifold with shared function.
3. `dashboard/api.py` — Added Kalshi health check in check_source_health(), updated reasoning summary for new blend types (dual_consensus, kalshi_weighted)
4. Security audit passed — no hardcoded secrets, all httpx calls have timeouts

### Commit 2: de3eea7 — Politics Signal + Dashboard Frontend
5. `signals/plugins/politics_signal.py` — Added Kalshi as consensus source: Metaculus -> Manifold+Kalshi (averages if both match). Tracks consensus_source in metadata.
6. `dashboard/templates/system.html` — Added "Kalshi" to pipeline signal description
7. `dashboard/templates/trades.html` — Blend type badge, Kalshi/Manifold prob+sim display, consensus source indicator
8. `dashboard/templates/learning.html` — Color-coded blend type badges for all blend types

### All Files Modified
- `signals/sources/kalshi_markets.py` (NEW)
- `signals/plugins/combined_signal.py` (REWRITTEN blend logic)
- `signals/plugins/politics_signal.py` (Kalshi consensus + metadata)
- `dashboard/api.py` (health check + reasoning display)
- `dashboard/templates/system.html` (pipeline label)
- `dashboard/templates/trades.html` (signal quality panel)
- `dashboard/templates/learning.html` (blend badges)

### Files NOT Touched (per instructions)
- learning/store.py
- db/models.py
- main.py
- executor/* (any file)
- risk/risk_engine.py
- scheduler/runner.py
- collectors/* (any file)
- notifications/telegram.py
- signals/base.py, signals/registry.py, signals/market_categorizer.py

## Backlog / Next Steps
- **P0**: Push to `polymarketbot_emergent` via "Save to Github"
- **P0**: Run bot end-to-end test to validate Kalshi matches
- **P1**: Fix deprecated `datetime.utcnow()` across codebase
- **P2**: Add Kalshi info to Telegram alert messages
- **P2**: Kalshi vs Polymarket price divergence alerts (arbitrage detection)
- **P3**: Consider adding more consensus sources (PredictIt, etc.)
