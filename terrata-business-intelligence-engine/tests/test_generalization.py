# Generalization inputs: portable features look only backward. The held-out model tests live in R/tests/test-generalization.R.

import numpy as np
import pandas as pd
import pytest

from opportunityEngine.generalization.businessTransfer import PORTABLE_FEATURES, portableSnapshot
from opportunityEngine.generalization.sources import haversineKm


def test_portable_snapshot_uses_only_orders_before_the_cutoff():
    orders = pd.DataFrame({"customerId": ["a", "a", "b", "a"], "invoiceDate": pd.to_datetime(["2020-01-01", "2020-02-01", "2020-02-15", "2020-03-10"]),
                           "revenue": [10.0, 20.0, 5.0, 999.0]})
    snap = portableSnapshot(orders, pd.Timestamp("2020-03-01")).set_index("customerId")
    assert snap.loc["a", "frequency"] == 2
    assert snap.loc["a", "logMonetary"] == pytest.approx(np.log1p(30.0))
    assert snap.loc["a", "purchased"] == 1 and snap.loc["b", "purchased"] == 0
    changed = orders.assign(revenue=[10.0, 20.0, 5.0, 1.0])
    assert portableSnapshot(changed, pd.Timestamp("2020-03-01"))[PORTABLE_FEATURES].equals(portableSnapshot(orders, pd.Timestamp("2020-03-01"))[PORTABLE_FEATURES])


def test_haversine_london_paris():
    assert haversineKm(-0.1276, 51.5072, 2.3522, 48.8566) == pytest.approx(344, abs=5)
