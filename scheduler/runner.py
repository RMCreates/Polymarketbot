from __future__ import annotations
import asyncio
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from db.engine import AsyncSessionLocal
from observability.logger import get_logger

log = get_logger(__name__)


async def run_full_cycle() -> None:
    """
    Full pipeline: collect → analyze → paper trade → resolve → learn → alert.
    Runs every 30 minutes. max_instances=1 prevents overlapping runs.
    """
    try:
        async with AsyncSessionLocal() as session:

            # ── Stage 1: Collect market data ──────────────────────────────────
            from collectors.gamma_collector import GammaCollector
            from collectors.clob_collector import CLOBCollector

            gamma = GammaCollector(session)
            markets = await gamma.fetch_and_upsert_markets()
            await gamma.snapshot_prices(markets)

            clob = CLOBCollector(session)
            await clob.snapshot_orderbooks(markets)

            # ── Stage 2: Load all active markets ─────────────────────────────
            from sqlalchemy import select as sa_select
            from db.models import Market as MarketModel

            all_active = list((await session.execute(
                sa_select(MarketModel).where(MarketModel.is_active == True)
            )).scalars())

            # ── Stage 3: Signal engine ────────────────────────────────────────
            import signals.plugins.politics_signal  # triggers self-registration
            from analyzer.edge_analyzer import run_analysis_cycle

            signals_out = await run_analysis_cycle(session, all_active)

            # ── Stage 4: Paper trading ────────────────────────────────────────
            from paper_trader.paper_trader import run_paper_trading_cycle

            trades_out = await run_paper_trading_cycle(session, signals_out, all_active)

            # ── Stage 4b: Record new trades in learning store ─────────────────
            if trades_out:
                from learning.store import LearningStore
                store = LearningStore(session)
                market_map = {m.id: m for m in all_active}
                signal_map = {s.id: s for s in signals_out}

                from notifications.telegram import send_alert, trade_placed_message
                from db.models import Signal as SignalModel

                for trade in trades_out:
                    sig = signal_map.get(trade.signal_id)
                    mkt = market_map.get(trade.market_id)
                    if sig and mkt:
                        await store.record_trade_placed(trade, sig, mkt)
                        # Telegram alert for new trade
                        await send_alert(trade_placed_message(
                            trade_side=trade.side,
                            question=mkt.question,
                            size_usd=trade.size_usd,
                            entry_price=trade.entry_price,
                            edge=sig.edge,
                            confidence=sig.confidence,
                        ))

            # ── Stage 5: Resolve closed markets ──────────────────────────────
            from collectors.data_collector import DataCollector

            resolver = DataCollector(session)
            await resolver.check_and_resolve_trades()

            # ── Stage 5b: Update learning store with outcomes + send alerts ───
            if resolver.last_resolved:
                from learning.store import LearningStore
                from notifications.telegram import send_alert, trade_resolved_message
                store = LearningStore(session)
                market_map = {m.id: m for m in all_active}

                for trade in resolver.last_resolved:
                    mkt = market_map.get(trade.market_id)
                    if not mkt:
                        from db.models import Market as MarketModel2
                        mkt = await session.get(MarketModel2, trade.market_id)
                    if mkt:
                        await store.record_trade_resolved(trade, mkt)
                        # Telegram alert for resolved trade
                        outcome = "WIN" if (trade.pnl_usd or 0) > 0 else "LOSS" if (trade.pnl_usd or 0) < 0 else "FLAT"
                        await send_alert(trade_resolved_message(
                            outcome=outcome,
                            question=mkt.question,
                            side=trade.side,
                            pnl_usd=trade.pnl_usd or 0.0,
                            entry_price=trade.entry_price,
                            exit_price=trade.exit_price or trade.entry_price,
                        ))

            # ── Stage 6: Archive stale lessons (runs but only deletes after 180 days) ──
            try:
                from learning.store import LearningStore
                store = LearningStore(session)
                await store.archive_stale_lessons()
            except Exception as e:
                log.warning("archive_stale_lessons_failed", extra={"error": str(e)})

            log.info("full_cycle_complete", extra={
                "markets_collected": len(markets),
                "active_markets": len(all_active),
                "signals_generated": len(signals_out),
                "new_trades": len(trades_out),
                "trades_resolved": len(resolver.last_resolved),
            })

    except Exception as e:
        log.error("full_cycle_failed", extra={"error": str(e)})


def start_scheduler() -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        run_full_cycle,
        "interval",
        minutes=30,
        id="full_cycle",
        max_instances=1,  # never overlap — prevents double-trades
    )
    scheduler.start()
    return scheduler
