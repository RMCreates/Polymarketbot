import asyncio
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from db.engine import AsyncSessionLocal, init_db
from collectors.gamma_collector import GammaCollector
from collectors.clob_collector import CLOBCollector
from config.settings import settings
from observability.logger import get_logger

log = get_logger(__name__)

async def collect_markets():
    try:
        async with AsyncSessionLocal() as session:
            gamma = GammaCollector(session)
            markets = await gamma.fetch_and_upsert_markets()
            await gamma.snapshot_prices(markets)
            clob = CLOBCollector(session)
            await clob.snapshot_orderbooks(markets)
            log.info("collection_cycle_complete", extra={"market_count": len(markets)})
    except Exception as e:
        log.error("collection_cycle_failed", extra={"error": str(e)})

def start_scheduler() -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        collect_markets,
        "interval",
        seconds=settings.market_poll_interval,
        id="market_poll",
        max_instances=1,
    )
    scheduler.start()
    return scheduler
