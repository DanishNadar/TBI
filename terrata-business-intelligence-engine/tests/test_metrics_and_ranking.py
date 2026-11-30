# Statistics helpers, evidence scoring, and opportunity ranking. Model metrics and recommenders are tested in R (R/tests).

import numpy as np
import pandas as pd
import pytest

from opportunityEngine.analysis.statisticalTests import benjaminiHochberg, holmAdjust
from opportunityEngine.explainability.evidence import confidenceFrom, percentileRank, pseudonymize, scoreComponents
from opportunityEngine.models.opportunityRanking.opportunityEngine import engineScore, rankingMetrics


def test_multiple_testing_adjustments():
    pValues = np.array([0.01, 0.04, 0.03, 0.20])
    np.testing.assert_allclose(holmAdjust(pValues), [0.04, 0.09, 0.09, 0.20])
    np.testing.assert_allclose(benjaminiHochberg(pValues), [0.04, 0.0533333, 0.0533333, 0.20], rtol=1e-5)


def test_engine_score_is_bounded_and_monotone():
    frame = pd.DataFrame({"predictedSpend": [10.0, 100.0, 1000.0], "purchaseProbability": [0.1, 0.5, 0.9], "monetary": [5.0, 50.0, 500.0]})
    weights = {"predictedSpend": 0.45, "purchaseProbability": 0.35, "historicalValue": 0.20}
    scores = engineScore(frame, weights)
    assert scores.between(0, 100).all()
    assert scores.is_monotonic_increasing
    assert scores.iloc[-1] == pytest.approx(100 * (0.45 + 0.35 * 0.9 + 0.20))


def test_ranking_metrics_revenue_capture():
    frame = pd.DataFrame({"futureRevenue": [0.0, 10.0, 90.0], "purchased": [0, 1, 1]})
    perfect = rankingMetrics(frame, pd.Series([0.0, 1.0, 2.0]), [1])
    assert perfect["revenueCaptureAt1"] == pytest.approx(0.9)
    assert perfect["purchaseRateAt1"] == 1.0


def test_score_components_and_confidence():
    total, components = scoreComponents({"a": 0.6, "b": 0.4}, {"a": 1.0, "b": 0.5})
    assert total == pytest.approx(80.0)
    assert sum(component["contribution"] for component in components) == pytest.approx(total)
    assert confidenceFrom({"x": (1.0, 1.0)})["label"] == "HIGH"
    assert confidenceFrom({"x": (0.1, 1.0)})["label"] == "EMERGING"
    ranks = percentileRank(pd.Series([3.0, 1.0, 2.0]))
    assert list(ranks) == [1.0, 0.0, 0.5]


def test_pseudonyms_are_stable_and_opaque():
    assert pseudonymize(12346) == pseudonymize(12346.0)
    assert pseudonymize(12346) != pseudonymize(12347)
    assert "12346" not in pseudonymize(12346)
