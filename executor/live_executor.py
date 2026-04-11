from config.settings import settings
from observability.logger import get_logger

log = get_logger(__name__)

class LiveExecutor:
    """
    Live order executor using py-clob-client.
    HARD-GATED: will raise RuntimeError if LIVE_TRADING != True.
    Do NOT enable until all Stage 5 performance metrics are met:
    - Brier score better than market midpoint baseline
    - Sharpe ratio > 1.5
    - >= 30 resolved paper trades
    - Max drawdown < 20% of capital
    """

    def __init__(self):
        if not settings.live_trading:
            raise RuntimeError(
                "LiveExecutor cannot be instantiated: LIVE_TRADING is not True. "
                "This is a safety gate. Set LIVE_TRADING=true in .env ONLY after "
                "all Stage 5 performance thresholds are met and paper trades reviewed."
            )
        from py_clob_client.client import ClobClient
        self._client = ClobClient(
            host=settings.clob_api_url,
            key=settings.polygon_private_key.get_secret_value(),
            chain_id=137,
        )
        log.info("live_executor_initialized — REAL ORDERS WILL BE PLACED")

    async def execute(self, proposal, risk_decision, signal_id: int, reasoning_trace: dict):
        raise NotImplementedError(
            "LiveExecutor.execute: Complete all Stage 5 metric validations "
            "and manually review paper trade reasoning traces before implementing."
        )

    async def close_position(self, trade_id: int, exit_price: float):
        raise NotImplementedError(
            "LiveExecutor.close_position: not yet implemented"
        )
