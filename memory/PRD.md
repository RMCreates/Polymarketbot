# Polymarket Bot — PRD & Project Memory

## Original Problem Statement
Add Kalshi as a signal source to the Polymarket trading bot on the `polymarketbot_emergent` branch. Implement dual-consensus blend logic, health check, and security hardening.

## Architecture
- **Language**: Python 3.12+ (async)
- **DB**: SQLite + SQLAlchemy async
- **Web**: FastAPI + Jinja2 dashboard
- **Scheduler**: APScheduler (15-min cycle)
- **Pipeline**: Collect (Gamma/CLOB) -> Signal (combined_signal) -> Paper Trade -> Resolve -> Learn

## What's Been Implemented (Jan 2026)

### Commit: ea2814b — Kalshi Integration
1. **CHANGE 1**: `signals/sources/kalshi_markets.py` — New Kalshi public API source (no auth, 5s timeout, fuzzy match > 0.45)
2. **CHANGE 2**: `signals/plugins/combined_signal.py` — Rewrote blend logic for dual consensus (Manifold + Kalshi), replaced inline Manifold code with shared function, added kalshi_prob/kalshi_conf to metadata
3. **CHANGE 3**: `dashboard/api.py` — Added Kalshi health check in check_source_health(), updated reasoning summary for new blend types
4. **CHANGE 4**: Security audit passed — no hardcoded secrets, all httpx calls have timeouts

### Files Modified
- `signals/sources/kalshi_markets.py` (NEW)
- `signals/plugins/combined_signal.py` (REWRITTEN blend logic)
- `dashboard/api.py` (health check + reasoning display)

### Files NOT Touched (per instructions)
- learning/store.py
- db/models.py
- main.py
- executor/* (any file)
- risk/risk_engine.py
- scheduler/runner.py
- collectors/* (any file)
- notifications/telegram.py

## Backlog / Next Steps
- **P0**: Run bot end-to-end test with Kalshi integration enabled
- **P1**: Fix deprecated `datetime.utcnow()` across codebase (LOW severity)
- **P1**: Unify Manifold timeout (10s in consensus_markets vs was 3s in old combined_signal — now using shared function)
- **P2**: Add Kalshi to politics_signal.py (currently only in combined_signal)
- **P2**: Dashboard frontend updates for Kalshi display
- **P2**: Add Kalshi to Telegram alert messages
- **P3**: Consider adding Polymarket <-> Kalshi arbitrage detection
