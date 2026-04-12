from __future__ import annotations
import os
import httpx
from typing import Optional, Tuple
from signals.base import SignalProvider, SignalResult
from signals.registry import register
from signals.sources.consensus_markets import (
    find_metaculus_probability,
    find_manifold_probability,
)
from signals.sources.polling_aggregator import fetch_fte_polling_average
from observability.logger import get_logger

log = get_logger(__name__)

POLITICAL_KEYWORDS = [
    "election", "president", "congress", "senate", "house",
    "governor", "poll", "approval", "vote", "ballot",
    "legislation", "impeach", "candidate", "party", "democrat",
    "republican", "primary", "inaugur",
]

class PoliticsSignal:
    """
    Signal plugin for US political prediction markets.
    Sources: Metaculus → Manifold → polling average → news sentiment fallback.
    Confidence score is derived from fuzzy match quality of the best source found.
    """
    name = "politics_signal"

    def is_applicable(self, market) -> bool:
        q = market.question.lower()
        return any(kw in q for kw in POLITICAL_KEYWORDS)

    async def _fetch_consensus_probability(self, question: str) -> Tuple[float, float]:
        """Try Metaculus first, then Manifold. Returns (prob, confidence)."""
        result = await find_metaculus_probability(question)
        if result:
            return result
        result = await find_manifold_probability(question)
        if result:
            return result
        return (0.5, 0.0)  # no match

    async def _fetch_polling_average(self, question: str) -> Optional[float]:
        # Extract 3-5 meaningful words from the question as keywords
        words = [w.strip("?.,") for w in question.split() if len(w.strip("?.,")) > 4]
        return await fetch_fte_polling_average(words[:4])

    async def _fetch_news_sentiment(self, question: str) -> float:
        """
        Returns a sentiment score -0.1 to +0.1 based on headline analysis.
        Requires NEWS_API_KEY env var. Returns 0.0 if not available.
        """
        from config.settings import settings
        api_key = settings.news_api_key.get_secret_value()
        if not api_key:
            return 0.0
        try:
            async with httpx.AsyncClient(timeout=8) as client:
                resp = await client.get(
                    "https://newsapi.org/v2/everything",
                    params={
                        "q": question[:80],
                        "pageSize": 10,
                        "apiKey": api_key,
                        "sortBy": "publishedAt",
                        "language": "en",
                    }
                )
                if resp.status_code != 200:
                    return 0.0
            articles = resp.json().get("articles", [])
            if not articles:
                return 0.0
            positive_words = {"win", "lead", "ahead", "surge", "gain", "victory", "leads"}
            negative_words = {"lose", "behind", "drop", "fall", "trail", "defeat", "loses"}
            positive = 0
            negative = 0
            for article in articles:
                text = (
                    (article.get("title") or "") + " " +
                    (article.get("description") or "")
                ).lower()
                positive += sum(1 for w in positive_words if w in text)
                negative += sum(1 for w in negative_words if w in text)
            total = len(articles)
            raw_sentiment = (positive - negative) / total
            # Clamp to [-0.1, +0.1] — news alone shouldn't swing the estimate much
            return max(-0.1, min(0.1, raw_sentiment * 0.05))
        except Exception as e:
            log.warning("news_sentiment_failed", extra={"error": str(e)})
            return 0.0

    async def compute_signal(self, market, orderbook_snapshot, price_history) -> SignalResult:
        question = market.question
        mid = orderbook_snapshot.midpoint if orderbook_snapshot is not None else 0.5

        consensus_prob, consensus_conf = await self._fetch_consensus_probability(question)
        polling_avg = await self._fetch_polling_average(question)
        news_adj = await self._fetch_news_sentiment(question)

        if consensus_conf > 0.55:
            # Strong external match — use weighted blend
            weight_consensus = 0.60
            weight_polling = 0.30 if polling_avg is not None else 0.0
            weight_news = 0.05
            weight_market = max(0.0, 1.0 - weight_consensus - weight_polling - weight_news)

            fair_prob = (
                consensus_prob * weight_consensus
                + (polling_avg or mid) * weight_polling
                + mid * weight_market
                + (mid + news_adj) * weight_news
            )
            confidence = min(consensus_conf * 0.9, 0.95)
        else:
            # No external match — fall back to midpoint + tiny news adjustment
            fair_prob = mid + news_adj
            confidence = 0.10

        # Clamp to valid probability range
        fair_prob = max(0.01, min(0.99, fair_prob))

        return SignalResult(
            market_condition_id=market.condition_id,
            fair_probability=round(fair_prob, 4),
            confidence=round(confidence, 4),
            provider_name=self.name,
            metadata={
                "consensus_prob": consensus_prob,
                "consensus_conf": round(consensus_conf, 4),
                "polling_avg": polling_avg,
                "news_adjustment": round(news_adj, 4),
                "market_midpoint": mid,
                "blend_used": "weighted" if consensus_conf > 0.55 else "fallback",
            }
        )

register(PoliticsSignal())
