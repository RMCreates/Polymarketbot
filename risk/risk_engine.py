from dataclasses import dataclass, field
from config.settings import settings

@dataclass
class TradeProposal:
    market_condition_id: str
    side: str                    # "BUY_YES" | "BUY_NO"
    token_id: str
    edge: float
    fair_probability: float
    market_midpoint: float
    signal_confidence: float
    proposed_size_usd: float

@dataclass
class RiskDecision:
    approved: bool
    final_size_usd: float
    rejection_reasons: list[str] = field(default_factory=list)
    applied_rules: list[str] = field(default_factory=list)

class DefaultRiskEngine:
    def evaluate(
        self,
        proposal: TradeProposal,
        current_exposure_usd: float,
        open_positions: list[dict],
    ) -> RiskDecision:
        rejections = []
        applied = []

        # R1: minimum edge threshold
        applied.append("R1_edge")
        if proposal.edge < settings.min_edge_threshold:
            rejections.append(
                f"Edge {proposal.edge:.4f} below minimum {settings.min_edge_threshold}"
            )

        # R5: total exposure cap
        applied.append("R5_total_exposure")
        if current_exposure_usd + proposal.proposed_size_usd > settings.max_total_exposure_usd:
            rejections.append(
                f"Total exposure would exceed cap: "
                f"${current_exposure_usd:.2f} + ${proposal.proposed_size_usd:.2f} "
                f"> ${settings.max_total_exposure_usd:.2f}"
            )

        # R6: signal confidence minimum
        applied.append("R6_confidence")
        if proposal.signal_confidence < settings.min_signal_confidence:
            rejections.append(
                f"Signal confidence {proposal.signal_confidence:.2f} "
                f"below minimum {settings.min_signal_confidence}"
            )

        # R4: tiered position size cap (reduce, not reject)
        # High-conviction: edge >= 8% AND confidence >= 70% → cap $20, else cap $10
        applied.append("R4_size_cap")
        is_favorable = (
            proposal.edge >= settings.favorable_edge_threshold
            and proposal.signal_confidence >= settings.favorable_confidence_threshold
        )
        size_cap = (
            settings.max_favorable_position_usd if is_favorable
            else settings.max_single_position_usd
        )
        final_size = min(proposal.proposed_size_usd, size_cap)
        applied.append(f"R4_tier={'favorable' if is_favorable else 'standard'}")

        approved = len(rejections) == 0
        return RiskDecision(
            approved=approved,
            final_size_usd=final_size if approved else 0.0,
            rejection_reasons=rejections,
            applied_rules=applied,
        )
