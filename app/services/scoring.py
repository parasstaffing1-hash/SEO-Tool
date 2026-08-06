import math
from dataclasses import dataclass
from statistics import fmean


@dataclass(frozen=True)
class ScoreInput:
    id: str
    volume: int
    cpc: float
    difficulty: float
    intent: str
    monthly_volumes: list[dict]


@dataclass(frozen=True)
class ScoreResult:
    difficulty: float
    opportunity_score: float
    confidence: float
    trend: str
    seasonality: str
    components: dict


def score_keywords(inputs: list[ScoreInput]) -> dict[str, ScoreResult]:
    if not inputs:
        return {}

    max_volume = max(input.volume for input in inputs) or 1
    max_cpc = max(input.cpc for input in inputs) or 1
    results = {}

    for item in inputs:
        volume_score = min(
            1,
            math.log1p(item.volume) / math.log1p(max_volume),
        )
        cpc_score = min(
            1,
            math.log1p(item.cpc) / math.log1p(max_cpc),
        )

        trend, trend_score = calculate_trend(item.monthly_volumes)
        seasonality, seasonality_score = calculate_seasonality(
            item.monthly_volumes
        )

        intent_score = {
            "transactional": 1.0,
            "commercial": 0.85,
            "informational": 0.60,
            "navigational": 0.35,
        }.get(item.intent, 0.50)

        demand_score = (
            0.32 * volume_score
            + 0.18 * cpc_score
            + 0.18 * intent_score
            + 0.17 * trend_score
            + 0.15 * seasonality_score
        )

        opportunity = round(
            100 * demand_score * (1 - 0.65 * item.difficulty / 100),
            1,
        )

        results[item.id] = ScoreResult(
            difficulty=round(item.difficulty, 1),
            opportunity_score=opportunity,
            confidence=1.0,
            trend=trend,
            seasonality=seasonality,
            components={
                "formula_version": "opportunity-v1",
                "volume_score": round(volume_score, 3),
                "cpc_score": round(cpc_score, 3),
                "intent_score": round(intent_score, 3),
                "trend_score": round(trend_score, 3),
                "seasonality_score": round(seasonality_score, 3),
                "difficulty": item.difficulty,
            },
        )

    return results


def calculate_trend(monthly_volumes: list[dict]) -> tuple[str, float]:
    values = [
        float(item.get("volume", 0))
        for item in monthly_volumes
    ]

    if len(values) < 6:
        return "unknown", 0.5

    previous = max(fmean(values[-6:-3]), 1)
    recent = fmean(values[-3:])
    change = (recent / previous) - 1

    if change > 0.10:
        return "rising", min(1, 0.5 + change)

    if change < -0.10:
        return "falling", max(0, 0.5 + change)

    return "stable", 0.5


def calculate_seasonality(monthly_volumes: list[dict]) -> tuple[str, float]:
    values = [
        float(item.get("volume", 0))
        for item in monthly_volumes
    ]

    if len(values) < 6:
        return "unknown", 0.5

    average = max(fmean(values), 1)
    peak_ratio = max(values) / average
    recent_ratio = fmean(values[-3:]) / average

    if peak_ratio >= 1.55:
        label = "high"
    elif peak_ratio >= 1.25:
        label = "moderate"
    else:
        label = "low"

    return label, min(1, max(0, recent_ratio))
