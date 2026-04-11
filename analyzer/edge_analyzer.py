import importlib
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from db.models import Signal, Market, OrderBookSnapshot, PriceSnapshot
from signals.registry import get as get_provider
from config.settings import settings
from observability.logger import get_logger

log = get_logger(__name__)

def compute_edge(fair_prob: float, market_mid: float) -> float:
    """Edge = fair probability - market midpoint. Positive = market underpricing YES."""
    return round(fair_prob - market_mid, 6)

async def run_analysis_cycle(session: AsyncSession, markets: list[Market]) -> list[Signal]:
    # Import the plugin module so it self-registers via register() at module level
    try:
        importlib.import_module(f"signals.plugins.{settings.signal_provider}")
    except ModuleNotFoundError:
        log.error("signal_plugin_not_found", extra={"provider": settings.signal_provider})
        return []

    provider = get_provider(settings.signal_provider)
    signals = []

    for market in markets:
        if not provider.is_applicable(market):
            continue

        # Latest order book snapshot
        snap_result = await session.execute(
            select(OrderBookSnapshot)
            .where(OrderBookSnapshot.market_id == market.id)
            .order_by(OrderBookSnapshot.captured_at.desc())
            .limit(1)
        )
        snap = snap_result.scalar_one_or_none()

        # Price history (last 50 snapshots)
        history_result = await session.execute(
            select(PriceSnapshot)
            .where(PriceSnapshot.market_id == market.id)
            .order_by(PriceSnapshot.captured_at.desc())
            .limit(50)
        )
        history = list(history_result.scalars())

        result = await provider.compute_signal(market, snap, history)
        mid = snap.midpoint if snap else 0.5
        edge = compute_edge(result.fair_probability, mid)

        sig = Signal(
            market_id=market.id,
            provider_name=result.provider_name,
            fair_probability=result.fair_probability,
            confidence=result.confidence,
            metadata_json=result.metadata,
            market_midpoint=mid,
            edge=edge,
        )
        session.add(sig)
        signals.append(sig)
        log.info(
            "signal_generated",
            extra={
                "market_id": market.id,
                "edge": edge,
                "confidence": result.confidence,
                "provider": result.provider_name,
            }
        )

    await session.commit()
    return signals
