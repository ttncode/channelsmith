from datetime import UTC, datetime, timedelta

import pytest
from trend_score import fit_score, trend_stage

NOW = datetime(2026, 11, 25, tzinfo=UTC)


def score(**overrides):
    inputs = {
        "velocity": 1.0,
        "relevance": 1.0,
        "competition": 1.0,
        "feasibility": 1.0,
        "stage": "peaking",
        "baseline_uploads": 10,
        **overrides,
    }
    return fit_score(**inputs)


def test_perfect_trend_scores_100():
    assert score()["fit"] == pytest.approx(100.0)


def test_formula_weights():
    expected = 100 * 0.5**0.35 * 0.8**0.30 * 0.6**0.15 * 0.9**0.20

    assert score(velocity=0.5, relevance=0.8, competition=0.6, feasibility=0.9)["fit"] == (
        pytest.approx(expected, abs=0.01)
    )


def test_low_relevance_rejected():
    assert score(relevance=0.39)["rejected"] is True
    assert score(relevance=0.4)["rejected"] is False


def test_stale_halves_fit():
    assert score(stage="stale")["fit"] == pytest.approx(50.0)


def test_low_confidence_under_5_baseline_uploads():
    assert score(baseline_uploads=4)["low_confidence"] is True
    assert score(baseline_uploads=5)["low_confidence"] is False


@pytest.mark.parametrize("value", [-0.1, 1.1])
def test_input_outside_unit_range_rejected(value):
    with pytest.raises(ValueError, match="velocity"):
        score(velocity=value)


def test_unknown_stage_rejected():
    with pytest.raises(ValueError, match="stage"):
        score(stage="hot")


def test_stage_early():
    assert trend_stage(NOW - timedelta(days=3), NOW, 10, 100) == "early"


def test_stage_stale():
    assert trend_stage(NOW - timedelta(days=10), NOW, 40, 100) == "stale"


def test_stage_peaking():
    assert trend_stage(NOW - timedelta(days=10), NOW, 60, 100) == "peaking"


def test_weights_can_be_tuned():
    tuned = {"velocity": 1.0, "relevance": 0.0, "competition": 0.0, "feasibility": 0.0}

    assert score(velocity=0.5, weights=tuned)["fit"] == pytest.approx(50.0)
