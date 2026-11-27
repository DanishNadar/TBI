# Prediction targets for customer snapshots, measured strictly after the cutoff.

from __future__ import annotations

import pandas as pd

DATA_END = pd.Timestamp("2011-12-10")  # first instant after the last recorded invoice day


def hasFullHorizon(cutoff: str | pd.Timestamp, horizonDays: int, dataEnd: pd.Timestamp = DATA_END) -> bool:
    # A snapshot is labelled only if its whole outcome window is observed (no right-censored labels).
    return pd.Timestamp(cutoff) + pd.Timedelta(days=horizonDays) <= dataEnd


def computeTargets(orders: pd.DataFrame, cutoff: str | pd.Timestamp, horizonDays: int) -> pd.DataFrame:
    # Per customer: did they order in [cutoff, cutoff + horizon), and how much did they spend.
    cutoff = pd.Timestamp(cutoff)
    if not hasFullHorizon(cutoff, horizonDays):
        raise ValueError(f"Cutoff {cutoff.date()} + {horizonDays} days runs past the end of the data")
    windowEnd = cutoff + pd.Timedelta(days=horizonDays)
    future = orders.loc[(orders["invoiceDate"] >= cutoff) & (orders["invoiceDate"] < windowEnd)]
    outcome = future.groupby("customerId").agg(futureOrders=("invoice", "nunique"), futureRevenue=("revenue", "sum"))
    outcome["purchased"] = 1
    return outcome.reset_index()
