"""Trend-fit score and trend stage (design §8.3)."""

import math
from collections.abc import Mapping
from datetime import datetime, timedelta

WEIGHTS = {"velocity": 0.35, "relevance": 0.30, "competition": 0.15, "feasibility": 0.20}
MIN_RELEVANCE = 0.4
STALE_PENALTY = 0.5
STALE_SHARE_OF_PEAK = 0.5
MIN_BASELINE_UPLOADS = 5
EARLY_DAYS = 3
STAGES = ("early", "peaking", "stale")


def trend_stage(first_seen: datetime, now: datetime, current_vph: float, peak_vph: float) -> str:
    """`early` when first seen 3 days ago or less; `stale` below half its peak VPH; else `peaking`."""
    if now - first_seen <= timedelta(days=EARLY_DAYS):
        return "early"
    if current_vph < STALE_SHARE_OF_PEAK * peak_vph:
        return "stale"
    return "peaking"


def fit_score(
    *,
    velocity: float,
    relevance: float,
    competition: float,
    feasibility: float,
    stage: str,
    baseline_uploads: int,
    weights: Mapping[str, float] | None = None,
) -> dict:
    """Return `fit = 100 · V^0.35 · R^0.30 · C^0.15 · F^0.20`, halved when stale.

    Each input is in [0, 1]; `competition` means room, so 1 is no competition.
    Raises ValueError for an input outside [0, 1] or an unknown stage.
    """
    inputs = {
        "velocity": velocity,
        "relevance": relevance,
        "competition": competition,
        "feasibility": feasibility,
    }
    for name, value in inputs.items():
        if not 0 <= value <= 1:
            raise ValueError(f"{name} must be between 0 and 1, got {value}")
    if stage not in STAGES:
        raise ValueError(f"stage must be one of {list(STAGES)}, got {stage!r}")

    weights = weights or WEIGHTS
    fit = 100 * math.prod(value ** weights[name] for name, value in inputs.items())
    if stage == "stale":
        fit *= STALE_PENALTY
    return {
        "fit": round(fit, 2),
        "rejected": relevance < MIN_RELEVANCE,
        "stage": stage,
        "low_confidence": baseline_uploads < MIN_BASELINE_UPLOADS,
    }
