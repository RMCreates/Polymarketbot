import asyncio
from db.engine import init_db
from scheduler.runner import start_scheduler, collect_markets
from config.settings import settings
from observability.logger import get_logger

log = get_logger("main")

async def main():
    if settings.live_trading:
        log.info("LIVE_TRADING_ENABLED — real orders will be placed")
    else:
        log.info("PAPER_TRADING_MODE — no real orders will be placed")

    await init_db()
    log.info("database_initialized")

    await collect_markets()  # immediate first run

    scheduler = start_scheduler()
    log.info("scheduler_started", extra={"poll_interval": settings.market_poll_interval})

    try:
        while True:
            await asyncio.sleep(60)
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()
        log.info("scheduler_stopped")

if __name__ == "__main__":
    asyncio.run(main())
