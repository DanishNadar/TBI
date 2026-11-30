# CSV inputs for the R Markdown reports in r_analysis/, so the reports and the model scripts use identical data definitions.

from __future__ import annotations

from opportunityEngine.config import PATHS, loadConfig, loadFrame
from opportunityEngine.features.customerFeatures import computeCustomerFeatures, featureColumns
from opportunityEngine.features.snapshots import loadTransactionTables
from opportunityEngine.models.segmentation.segmentation import SEGMENT_FEATURES

R_DIR = PATHS["features"] / "r"


def run() -> list[str]:
    R_DIR.mkdir(parents=True, exist_ok=True)
    written = []
    columns = ["customerId", "cutoff", "purchased", "futureRevenue"] + featureColumns("rfm", "behavioral")
    for split in ("train", "validation", "test"):
        frame = loadFrame("features", f"repeatPurchase_{split}")
        frame[columns].to_csv(R_DIR / f"repeat_{split}.csv", index=False)
        written.append(f"repeat_{split}.csv")
    orders, lines, returns = loadTransactionTables()
    features = computeCustomerFeatures(orders, lines, returns, loadConfig("models")["segmentation"]["asOf"])
    segments = loadFrame("features", "customerSegments")[["customerId", "cluster", "rfmSegment"]]
    features[["customerId"] + SEGMENT_FEATURES].merge(segments, on="customerId").to_csv(R_DIR / "segmentation_features.csv", index=False)
    loadFrame("features", "survivalTable").to_csv(R_DIR / "survival.csv", index=False)
    orders[["invoice", "customerId", "invoiceDate", "iso3", "revenue"]].to_csv(R_DIR / "orders.csv", index=False)
    written += ["segmentation_features.csv", "survival.csv", "orders.csv"]
    print(f"Wrote {len(written)} R input files to {R_DIR}")
    return written


if __name__ == "__main__":
    # Run through the canonical module path so pickled objects reference it, not __main__
    import importlib

    importlib.import_module("opportunityEngine.export.rExport").run()
