from __future__ import annotations
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession
from db.models import Trade, Signal, Market, OrderBookSnapshot, PriceSnapshot, LearningEntry
from datetime import datetime, timedelta


async def get_trades_with_signals(session: AsyncSession, limit: int = 100) -> list[dict]:
    result = await session.execute(
        select(Trade, Signal, Market)
        .join(Signal, Trade.signal_id == Signal.id, isouter=True)
        .join(Market, Trade.market_id == Market.id)
        .order_by(desc(Trade.placed_at))
        .limit(limit)
    )
    rows = []
    for trade, signal, market in result:
        # Compute unrealized P&L for open trades using latest price snapshot
        current_price = None
        unrealized_pnl = None
        if trade.status == "OPEN":
            latest_snap = (await session.execute(
                select(PriceSnapshot)
                .where(PriceSnapshot.market_id == trade.market_id)
                .order_by(PriceSnapshot.captured_at.desc())
                .limit(1)
            )).scalar_one_or_none()
            if latest_snap:
                current_price = latest_snap.yes_price if "YES" in trade.side else latest_snap.no_price
                direction = 1 if "YES" in trade.side else -1
                unrealized_pnl = round(
                    (current_price - trade.entry_price) * trade.size_usd * direction, 2
                )

        rows.append({
            "id": trade.id,
            "question": market.question,
            "side": trade.side,
            "size_usd": round(trade.size_usd, 2),
            "entry_price": trade.entry_price,
            "current_price": current_price,
            "unrealized_pnl": unrealized_pnl,
            "exit_price": trade.exit_price,
            "pnl_usd": round(trade.pnl_usd, 2) if trade.pnl_usd is not None else None,
            "status": trade.status,
            "placed_at": trade.placed_at.strftime("%Y-%m-%d %H:%M") if trade.placed_at else "",
            "is_paper": trade.is_paper,
            "fair_probability": signal.fair_probability if signal else None,
            "market_midpoint": signal.market_midpoint if signal else None,
            "edge": round(signal.edge, 4) if signal else None,
            "signal_confidence": round(signal.confidence, 2) if signal else None,
            "provider_name": signal.provider_name if signal else "unknown",
            "signal_metadata": signal.metadata_json if signal else {},
            "reasoning_trace": trade.reasoning_trace or {},
        })
    return rows


async def get_system_status(session: AsyncSession) -> dict:
    now = datetime.utcnow()
    today = now - timedelta(hours=24)

    markets_count = (await session.execute(select(func.count(Market.id)))).scalar() or 0
    signals_today = (await session.execute(
        select(func.count(Signal.id)).where(Signal.created_at >= today)
    )).scalar() or 0
    avg_edge_row = await session.execute(
        select(func.avg(Signal.edge)).where(Signal.created_at >= today)
    )
    avg_edge = float(avg_edge_row.scalar() or 0.0)
    trades_open = (await session.execute(
        select(func.count(Trade.id)).where(Trade.status == "OPEN", Trade.is_paper == True)
    )).scalar() or 0
    trades_today = (await session.execute(
        select(func.count(Trade.id)).where(Trade.placed_at >= today, Trade.is_paper == True)
    )).scalar() or 0
    total_exposure_row = await session.execute(
        select(func.sum(Trade.size_usd)).where(Trade.status == "OPEN", Trade.is_paper == True)
    )
    total_exposure = float(total_exposure_row.scalar() or 0.0)
    total_pnl_row = await session.execute(
        select(func.sum(Trade.pnl_usd)).where(Trade.is_paper == True, Trade.pnl_usd.isnot(None))
    )
    total_pnl = float(total_pnl_row.scalar() or 0.0)
    ob_count = (await session.execute(
        select(func.count(OrderBookSnapshot.id)).where(OrderBookSnapshot.captured_at >= today)
    )).scalar() or 0

    return {
        "markets_tracked": markets_count,
        "orderbook_snapshots_today": ob_count,
        "signals_today": signals_today,
        "avg_edge_today": round(avg_edge, 4),
        "open_positions": trades_open,
        "trades_today": trades_today,
        "total_exposure_usd": round(total_exposure, 2),
        "total_pnl_usd": round(total_pnl, 2),
    }


async def get_learning_summary(session: AsyncSession) -> dict:
    """Data for the /learning Teaching Center dashboard page."""
    from learning.store import LearningStore
    store = LearningStore(session)
    return await store.get_performance_summary()
