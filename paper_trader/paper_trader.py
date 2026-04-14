from __future__ import annotations
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from db.models import Signal, Market, Trade
from risk.risk_engine import DefaultRiskEngine, TradeProposal
from executor.paper_executor import PaperExecutor
from config.settings import settings
from observability.logger import get_logger

log = get_logger(__name__)

MIN_TRADE_USD = 3.0  # don't bother placing trades smaller than $3

async def run_paper_trading_cycle(
    session: AsyncSession,
    signals: list[Signal],
    markets: list[Market],
) -> list[Trade]:
    risk = DefaultRiskEngine()
    executor = PaperExecutor(session)
    market_map = {m.id: m for m in markets}

    starting_capital = settings.starting_capital_usd  # $100 — never changes

    # Realized P&L from completed trades
    realized_pnl = float((await session.execute(
        select(func.sum(Trade.pnl_usd))
        .where(Trade.is_paper == True, Trade.status == "RESOLVED")
    )).scalar() or 0.0)

    # Current open exposure
    open_exposure = float((await session.execute(
        select(func.sum(Trade.size_usd))
        .where(Trade.is_paper == True, Trade.status == "OPEN")
    )).scalar() or 0.0)

    # Available capital = what we started with + profits - what's already deployed
    available_capital = starting_capital + realized_pnl - open_exposure

    if available_capital < MIN_TRADE_USD:
        log.warning("insufficient_capital", extra={
            "available": round(available_capital, 2),
            "starting": starting_capital,
            "realized_pnl": round(realized_pnl, 2),
            "open_exposure": round(open_exposure, 2),
        })
        return []

    executed_trades = []

    for signal in signals:
        market = market_map.get(signal.market_id)
        if not market:
            continue

        # Fix 8: One open position per market — no contradictory bets
        existing = (await session.execute(
            select(Trade).where(
                Trade.market_id == market.id,
                Trade.status == "OPEN",
                Trade.is_paper == True,
            )
        )).scalar_one_or_none()
        if existing:
            log.info("position_already_open", extra={
                "market_id": market.id,
                "existing_trade_id": existing.id,
                "side": existing.side,
            })
            continue

        # Determine direction
        if signal.edge > 0:
            side = "BUY_YES"
            effective_edge = signal.edge
            token_id = market.yes_token_id
        else:
            side = "BUY_NO"
            effective_edge = -signal.edge
            token_id = market.no_token_id

        if effective_edge <= 0:
            continue

        # Full Kelly sizing — aggressive mode for learning (floor $5, cap per tier)
        kelly = effective_edge / max(1 - signal.fair_probability, 0.01)
        kelly_size = kelly * starting_capital  # full Kelly
        kelly_size = max(kelly_size, 5.0)      # minimum $5 so every trade is visible
        is_favorable = (
            effective_edge >= settings.favorable_edge_threshold
            and signal.confidence >= settings.favorable_confidence_threshold
        )
        size_cap = (
            settings.max_favorable_position_usd if is_favorable
            else settings.max_single_position_usd
        )
        proposed_size = min(kelly_size, size_cap, available_capital)  # also cap at available

        proposal = TradeProposal(
            market_condition_id=market.condition_id,
            side=side,
            token_id=token_id,
            edge=effective_edge,
            fair_probability=signal.fair_probability,
            market_midpoint=signal.market_midpoint,
            signal_confidence=signal.confidence,
            proposed_size_usd=proposed_size,
        )

        decision = risk.evaluate(proposal, open_exposure, [])

        reasoning_trace = {
            "signal_id": signal.id,
            "market_id": signal.market_id,
            "market_condition_id": market.condition_id,
            "fair_probability": signal.fair_probability,
            "market_midpoint": signal.market_midpoint,
            "edge": signal.edge,
            "effective_edge": effective_edge,
            "confidence": signal.confidence,
            "provider_name": signal.provider_name,
            "is_favorable_trade": is_favorable,
            "size_cap_used": size_cap,
            "kelly_size": round(kelly_size, 4),
            "proposed_size_usd": round(proposed_size, 4),
            "risk_approved": decision.approved,
            "risk_rejection_reasons": decision.rejection_reasons,
            "risk_rules_applied": decision.applied_rules,
            "final_size_usd": decision.final_size_usd,
            "available_capital": round(available_capital, 2),
            "starting_capital": starting_capital,
            "realized_pnl": round(realized_pnl, 2),
        }

        if decision.approved:
            # Security Fix 3: Re-read open exposure atomically before committing
            fresh_open = float((await session.execute(
                select(func.sum(Trade.size_usd))
                .where(Trade.is_paper == True, Trade.status == "OPEN")
            )).scalar() or 0.0)
            fresh_available = starting_capital + realized_pnl - fresh_open

            if fresh_available < decision.final_size_usd:
                log.warning("capital_insufficient_at_commit", extra={
                    "available": round(fresh_available, 2),
                    "attempted": decision.final_size_usd,
                })
                continue

            trade = await executor.execute(proposal, decision, signal.id, reasoning_trace)
            open_exposure += decision.final_size_usd
            available_capital -= decision.final_size_usd
            executed_trades.append(trade)
            try:
                from learning.store import LearningStore
                await LearningStore(session).record_trade_placed(trade, signal, market)
            except Exception as _le:
                log.warning("learning_record_failed", extra={"trade_id": trade.id, "error": str(_le)})
            log.info(
                "paper_trade_executed",
                extra={
                    "trade_id": trade.id,
                    "edge": round(effective_edge, 4),
                    "is_favorable": is_favorable,
                    "available_after": round(available_capital, 2),
                }
            )
        else:
            log.info(
                "paper_trade_rejected",
                extra={"market_id": signal.market_id, "reasons": decision.rejection_reasons}
            )

    return executed_trades
