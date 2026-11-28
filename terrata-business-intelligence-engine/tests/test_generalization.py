# Generalization helpers: held-out countries never inform their own prediction, and portable features look only backward.

import numpy as np
import pandas as pd
import pytest

from opportunityEngine.generalization.businessTransfer import PORTABLE_FEATURES, portableSnapshot, rankNormalized
from opportunityEngine.generalization.countryTransfer import leaveOneCountryOut, pairedMaeDifference
from opportunityEngine.generalization.sources import haversineKm


class RecordingModel:
    def __init__(self):
        self.seen = []

    def fit(self, frame, target):
        self.seen.append(set(frame.index))
        self.mean = target.mean()
        return self

    def predict(self, frame):
        return np.full(len(frame), self.mean)


def test_leave_one_country_out_never_trains_on_the_held_out_row():
    data = pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0], "y": [10.0, 20.0, 30.0, 40.0]})
    model = RecordingModel()
    predictions = leaveOneCountryOut(data, "y", ["x"], model)
    for position, seen in enumerate(model.seen):
        assert data.index[position] not in seen
    assert predictions[0] == pytest.approx(30.0)


def test_naive_leave_one_out_is_the_mean_of_the_others():
    data = pd.DataFrame({"y": [1.0, 2.0, 6.0]})
    assert leaveOneCountryOut(data, "y", [], None).tolist() == pytest.approx([4.0, 3.5, 1.5])


def test_paired_mae_difference_sign():
    actual = np.array([1.0, 2.0, 3.0, 4.0])
    good, bad = actual + 0.1, actual + 1.0
    diff, low, high = pairedMaeDifference(actual, good, bad, seed=1, draws=200)
    assert diff == pytest.approx(-0.9) and high < 0


def test_portable_snapshot_uses_only_orders_before_the_cutoff():
    orders = pd.DataFrame({"customerId": ["a", "a", "b", "a"], "invoiceDate": pd.to_datetime(["2020-01-01", "2020-02-01", "2020-02-15", "2020-03-10"]),
                           "revenue": [10.0, 20.0, 5.0, 999.0]})
    snap = portableSnapshot(orders, pd.Timestamp("2020-03-01")).set_index("customerId")
    assert snap.loc["a", "frequency"] == 2
    assert snap.loc["a", "logMonetary"] == pytest.approx(np.log1p(30.0))
    assert snap.loc["a", "purchased"] == 1 and snap.loc["b", "purchased"] == 0
    changed = orders.assign(revenue=[10.0, 20.0, 5.0, 1.0])
    assert portableSnapshot(changed, pd.Timestamp("2020-03-01"))[PORTABLE_FEATURES].equals(portableSnapshot(orders, pd.Timestamp("2020-03-01"))[PORTABLE_FEATURES])


def test_rank_normalized_features_are_percentiles_within_cutoff():
    frame = pd.DataFrame({feature: [1.0, 2.0, 3.0, 4.0] for feature in PORTABLE_FEATURES})
    frame["cutoff"] = ["c1", "c1", "c2", "c2"]
    ranked = rankNormalized(frame)
    assert ranked["frequency"].tolist() == [0.5, 1.0, 0.5, 1.0]


def test_haversine_london_paris():
    assert haversineKm(-0.1276, 51.5072, 2.3522, 48.8566) == pytest.approx(344, abs=5)
