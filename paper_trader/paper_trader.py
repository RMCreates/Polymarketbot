from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from db.models import Signal, Market, Trade
from risk.risk_engine import DefaultRiskEngine, TradeProposal
from executor.paper_executor import PaperExecutor
from config.settings import settings
from observability.logger import get_logger

log = get_logger(__name__)

async def run_paper_trading_cycle(
    session: AsyncSession,
    signals: list[Signal],
    markets: list[Market],
) -> list[Trade]:
    risk = DefaultRiskEngine()
    executor = PaperExecutor(session)
    market_map = {m.id: m for m in markets}

    # Current total exposure from open paper positions
    exposure_result = await session.execute(
        select(func.sum(Trade.size_usd))
        .where(Trade.is_paper == True, Trade.status == "OPEN")
    )
    current_exposure = float(exposure_result.scalar() or 0.0)

    executed_trades = []

    for signal in signals:
        market = market_map.get(signal.market_id)
        if not market:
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

        # Quarter-Kelly position sizing with tiered cap
        kelly = effective_edge / max(1 - signal.fair_probability, 0.01)
        kelly_size = 0.25 * kelly * settings.max_total_exposure_usd
        is_favorable = (
            effective_edge >= settings.favorable_edge_threshold
            and signal.confidence >= settings.favorable_confidence_threshold
        )
        size_cap = (
            settings.max_favorable_position_usd if is_favorable
            else settings.max_single_position_usd
        )
        proposed_size = min(kelly_size, size_cap)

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

        decision = risk.evaluate(proposal, current_exposure, [])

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
        }

        if decision.approved:
            trade = await executor.execute(proposal, decision, signal.id, reasoning_trace)
            current_exposure += decision.final_size_usd
            executed_trades.append(trade)
            log.info(
                "paper_trade_executed",
                extra={"trade_id": trade.id, "edge": round(effective_edge, 4), "is_favorable": is_favorable}
            )
        else:
            log.info(
                "paper_trade_rejected",
                extra={"market_id": signal.market_id, "reasons": decision.rejection_reasons}
            )

    return executed_trades
