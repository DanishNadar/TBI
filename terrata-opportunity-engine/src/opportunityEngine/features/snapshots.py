# Time-based customer snapshots: features before each cutoff joined to outcomes after it.

from __future__ import annotations

import pandas as pd

from opportunityEngine.config import loadFrame, saveFrame
from opportunityEngine.features.countryContext import attachCountryContext
from opportunityEngine.features.customerFeatures import computeCustomerFeatures
from opportunityEngine.features.targets import computeTargets, hasFullHorizon


def loadTransactionTables() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    return loadFrame("processed", "customerOrders"), loadFrame("processed", "salesLines"), loadFrame("processed", "returnLines")


def buildSnapshots(cutoffs: list[str], horizonDays: int, split: str, tables=None, labelled: bool = True) -> pd.DataFrame:
    # Stack one snapshot per cutoff; `split` tags rows for chronological train/validation/test use.
    orders, lines, returns = tables or loadTransactionTables()
    frames = []
    for cutoff in cutoffs:
        features = computeCustomerFeatures(orders, lines, returns, cutoff)
        if labelled:
            if not hasFullHorizon(cutoff, horizonDays):
                raise ValueError(f"Cutoff {cutoff} lacks a full {horizonDays}-day outcome window")
            targets = computeTargets(orders, cutoff, horizonDays)
            features = features.merge(targets, on="customerId", how="left")
            features[["futureOrders", "futureRevenue", "purchased"]] = features[["futureOrders", "futureRevenue", "purchased"]].fillna(0)
            features["purchased"] = features["purchased"].astype(int)
        features["split"] = split
        frames.append(features)
    snapshots = pd.concat(frames, ignore_index=True)
    return attachCountryContext(snapshots)


def buildSplitSnapshots(settings: dict, tables=None) -> dict[str, pd.DataFrame]:
    tables = tables or loadTransactionTables()
    horizon = settings["horizonDays"]
    return {
        "train": buildSnapshots(settings["trainCutoffs"], horizon, "train", tables),
        "validation": buildSnapshots(settings["validationCutoffs"], horizon, "validation", tables),
        "test": buildSnapshots(settings["testCutoffs"], horizon, "test", tables),
        "scoring": buildSnapshots([settings["scoringCutoff"]], horizon, "scoring", tables, labelled=False),
    }


def loadOrBuildSnapshots(prefix: str, settings: dict, rebuild: bool = False) -> dict[str, pd.DataFrame]:
    # Reuse cached snapshots in data/features (rebuild=True recomputes them).
    splits = ["train", "validation", "test", "scoring"]
    if not rebuild:
        try:
            return {split: loadFrame("features", f"{prefix}_{split}") for split in splits}
        except FileNotFoundError:
            pass
    snapshots = buildSplitSnapshots(settings)
    for split, frame in snapshots.items():
        saveFrame(frame, "features", f"{prefix}_{split}")
    return snapshots
