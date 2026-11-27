# Feature construction, target construction, temporal splits, and leakage prevention.

import pandas as pd
import pytest

from opportunityEngine.config import loadConfig
from opportunityEngine.features.customerFeatures import FEATURE_GROUPS, computeCustomerFeatures
from opportunityEngine.features.targets import computeTargets, hasFullHorizon


def test_rfm_values(orders, orderLines, emptyReturns):
    features = computeCustomerFeatures(orders, orderLines, emptyReturns, "2010-03-15").set_index("customerId")
    assert set(features.index) == {1, 2}  # customer 3 has no history yet
    assert features.loc[1, "frequency"] == 3
    assert features.loc[1, "monetary"] == pytest.approx(600.0)
    assert features.loc[1, "recencyDays"] == pytest.approx(5.0)
    assert features.loc[1, "meanIntervalDays"] == pytest.approx((31 + 28) / 2)
    assert features.loc[2, "frequency"] == 1
    assert features.loc[1, "share_home_decor"] == pytest.approx(0.5)


def test_features_ignore_future_rows(orders, orderLines, emptyReturns):
    # Leakage guard: changing anything on or after the cutoff must not change any feature.
    cutoff = pd.Timestamp("2010-03-15")
    baseline = computeCustomerFeatures(orders, orderLines, emptyReturns, cutoff)
    future = orders["invoiceDate"] >= cutoff
    alteredOrders = orders.copy()
    alteredOrders.loc[future, "revenue"] *= 1000
    extra = pd.DataFrame([{"invoice": "Z9", "customerId": 2, "invoiceDate": cutoff, "country": "Germany", "iso3": "DEU", "revenue": 9e6,
                           "lines": 1, "distinctProducts": 1, "units": 1}])
    alteredOrders = pd.concat([alteredOrders, extra], ignore_index=True)
    alteredLines = orderLines.copy()
    alteredLines.loc[alteredLines["invoiceDate"] >= cutoff, "revenue"] *= 1000
    altered = computeCustomerFeatures(alteredOrders, alteredLines, emptyReturns, cutoff)
    pd.testing.assert_frame_equal(baseline, altered)


def test_features_exclude_targets():
    columns = {column for group in FEATURE_GROUPS.values() for column in group}
    assert not columns & {"purchased", "futureRevenue", "futureOrders"}


def test_targets_use_window_only(orders):
    targets = computeTargets(orders, "2010-03-15", horizonDays=30).set_index("customerId")
    assert list(targets.index) == [1]  # order on 2010-04-10 is inside the window; 2010-05-01 is outside
    assert targets.loc[1, "futureRevenue"] == pytest.approx(400.0)
    later = computeTargets(orders, "2010-04-11", horizonDays=30).set_index("customerId")
    assert list(later.index) == [3]


def test_censored_windows_rejected(orders):
    assert hasFullHorizon("2011-10-01", 60)
    assert not hasFullHorizon("2011-11-01", 60)
    with pytest.raises(ValueError):
        computeTargets(orders, "2011-11-01", horizonDays=60)


@pytest.mark.parametrize("task", ["repeatPurchase", "customerValue"])
def test_chronological_splits_do_not_overlap(task):
    # Every training label window closes before the first validation cutoff, and validation before test.
    settings = loadConfig("models")[task]
    horizon = pd.Timedelta(days=settings["horizonDays"])
    train = [pd.Timestamp(value) for value in settings["trainCutoffs"]]
    validation = [pd.Timestamp(value) for value in settings["validationCutoffs"]]
    test = [pd.Timestamp(value) for value in settings["testCutoffs"]]
    assert max(train) + horizon <= min(validation)
    assert max(validation) + horizon <= min(test)
    assert all(hasFullHorizon(cutoff, settings["horizonDays"]) for cutoff in train + validation + test)
    assert pd.Timestamp(settings["scoringCutoff"]) > max(test)


def test_recommendation_windows_ordered():
    settings = loadConfig("models")["recommendations"]
    assert pd.Timestamp(settings["trainCutoff"]) < pd.Timestamp(settings["testCutoff"]) < pd.Timestamp(settings["dataEnd"])
