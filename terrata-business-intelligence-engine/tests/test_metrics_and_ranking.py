# Evaluation metrics, statistics helpers, recommenders, and opportunity ranking.

import numpy as np
import pandas as pd
import pytest

from opportunityEngine.analysis.statisticalTests import benjaminiHochberg, holmAdjust
from opportunityEngine.evaluation.metrics import ndcgAtK, precisionAtK, recommendationMetrics, regressionMetrics
from opportunityEngine.evaluation.ols import fitOls
from opportunityEngine.explainability.evidence import confidenceFrom, percentileRank, pseudonymize, scoreComponents
from opportunityEngine.models.opportunityRanking.opportunityEngine import engineScore, rankingMetrics
from opportunityEngine.models.recommendations.affinity import AssociationRules, ItemIndex
from opportunityEngine.models.recommendations.recommenders import InteractionData, topItems


def test_precision_and_ndcg():
    labels = np.array([1, 0, 1, 0])
    scores = np.array([0.9, 0.8, 0.7, 0.1])
    assert precisionAtK(labels, scores, 2) == 0.5
    assert ndcgAtK(["a", "b"], {"a"}, 2) == pytest.approx(1.0)
    assert ndcgAtK(["b", "a"], {"a"}, 2) == pytest.approx(1 / np.log2(3))


def test_recommendation_metrics():
    result = recommendationMetrics({1: ["a", "b"], 2: ["c", "d"]}, {1: {"a"}, 2: {"x"}}, k=2, catalogSize=4)
    assert result["hitRateAt2"] == 0.5
    assert result["precisionAt2"] == 0.25
    assert result["recallAt2"] == 0.5
    assert result["catalogCoverage"] == 1.0


def test_regression_metrics_capture():
    actual = np.array([0, 0, 0, 0, 0, 0, 0, 0, 0, 100.0])
    perfect = regressionMetrics(actual, actual)
    assert perfect["mae"] == 0 and perfect["top10RevenueCapture"] == 1.0


def test_multiple_testing_adjustments():
    pValues = np.array([0.01, 0.04, 0.03, 0.20])
    np.testing.assert_allclose(holmAdjust(pValues), [0.04, 0.09, 0.09, 0.20])
    np.testing.assert_allclose(benjaminiHochberg(pValues), [0.04, 0.0533333, 0.0533333, 0.20], rtol=1e-5)


def test_ols_matches_least_squares():
    generator = np.random.default_rng(0)
    frame = pd.DataFrame({"x1": generator.normal(size=200), "x2": generator.normal(size=200)})
    frame["y"] = 1.5 + 2 * frame["x1"] - frame["x2"] + generator.normal(scale=0.1, size=200)
    result = fitOls(frame, "y", ["x1", "x2"])
    np.testing.assert_allclose(result["coefficients"]["estimate"], [1.5, 2.0, -1.0], atol=0.05)
    assert result["rSquared"] > 0.99


def test_association_rules_confidence_and_lift():
    lines = pd.DataFrame({"invoice": ["1", "1", "2", "2", "3", "4"], "stockCode": ["A", "B", "A", "B", "A", "C"]})
    rules = AssociationRules(minSupportCount=1).fit(lines, ItemIndex(["A", "B", "C"]))
    a, b = rules.itemIndex.position["A"], rules.itemIndex.position["B"]
    assert rules.confidence[a, b] == pytest.approx(2 / 3)
    assert rules.confidence[b, a] == pytest.approx(1.0)
    assert rules.lift[a, b] == pytest.approx((2 / 3) / (2 / 4))


def test_interactions_mask_owned_items():
    lines = pd.DataFrame({"invoice": ["1", "2", "3"], "customerId": [1, 1, 2], "stockCode": ["A", "B", "A"],
                          "invoiceDate": pd.to_datetime(["2010-01-01", "2010-01-02", "2010-01-03"]), "hasCustomer": True})
    data = InteractionData(lines, pd.Timestamp("2011-01-01"), minItemCustomers=1)
    scores = data.mask(np.ones((2, 2), dtype=np.float32))
    assert np.isinf(scores[0]).all()  # customer 1 owns both items
    assert np.isfinite(scores[1, data.itemIndex.position["B"]])
    np.testing.assert_array_equal(topItems(np.array([[0.1, 0.9, 0.5]]), 2), [[1, 2]])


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
