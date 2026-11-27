# Profile the raw workbook and visualize data quality before and after cleaning.

from __future__ import annotations

import numpy as np
import pandas as pd

from opportunityEngine.config import PATHS, loadFrame, saveJson, saveTable
from opportunityEngine.data.fxRates import convertToUsd
from opportunityEngine.data.ingest import loadRaw
from opportunityEngine.visualization.style import BLUE, INK_SECONDARY, MUTED, ORANGE, formatUsd, newFigure, saveFigure

KEY_COLUMNS = ["invoice", "stockCode", "description", "quantity", "invoiceDate", "price", "customerId", "country"]


def profileRaw(raw: pd.DataFrame) -> dict:
    lineRevenue = raw["quantity"] * raw["price"]
    isCancellation = raw["invoice"].str.startswith("C")
    standardCode = raw["stockCode"].str.strip().str.match(r"^\d{5}[A-Za-z]{0,2}$")
    quantiles = raw["quantity"].quantile([0.001, 0.01, 0.5, 0.99, 0.999]).to_dict()
    q1, q3 = raw["quantity"].quantile([0.25, 0.75])
    iqrUpper = q3 + 3 * (q3 - q1)
    return {
        "rows": len(raw),
        "rowsBySheet": raw["sourceSheet"].value_counts().to_dict(),
        "columns": {column: str(dtype) for column, dtype in raw[KEY_COLUMNS].dtypes.items()},
        "missing": raw[KEY_COLUMNS].isna().sum().to_dict(),
        "missingPct": (raw[KEY_COLUMNS].isna().mean() * 100).round(3).to_dict(),
        "invoices": int(raw["invoice"].nunique()),
        "cancellationInvoices": int(raw.loc[isCancellation, "invoice"].nunique()),
        "cancellationLines": int(isCancellation.sum()),
        "adjustmentLines": int(raw["invoice"].str.startswith("A").sum()),
        "customers": int(raw["customerId"].nunique()),
        "stockCodes": int(raw["stockCode"].nunique()),
        "nonStandardStockCodeLines": int((~standardCode).sum()),
        "descriptions": int(raw["description"].nunique()),
        "countries": int(raw["country"].nunique()),
        "dateMin": raw["invoiceDate"].min(),
        "dateMax": raw["invoiceDate"].max(),
        "exactDuplicateRows": int(raw.duplicated(KEY_COLUMNS).sum()),
        "nonPositivePriceLines": int((raw["price"] <= 0).sum()),
        "negativeQuantityLines": int((raw["quantity"] < 0).sum()),
        "quantityQuantiles": {str(key): float(value) for key, value in quantiles.items()},
        "quantityOutlierLinesIqr3": int((raw["quantity"] > iqrUpper).sum()),
        "quantityIqr3UpperFence": float(iqrUpper),
        "lineRevenue": {
            "grossPositive": float(lineRevenue[lineRevenue > 0].sum()),
            "negative": float(lineRevenue[lineRevenue < 0].sum()),
            "median": float(lineRevenue.median()),
            "p99": float(lineRevenue.quantile(0.99)),
            "max": float(lineRevenue.max()),
        },
    }


def plotMissingAndIssues(raw: pd.DataFrame, profile: dict) -> None:
    figure, (left, right) = newFigure(11, 4.2, ncols=2)
    missing = pd.Series(profile["missingPct"]).sort_values()
    left.barh(missing.index, missing.values, color=BLUE, height=0.6)
    for position, value in enumerate(missing.values):
        if value > 0:
            left.text(value + 0.4, position, f"{value:.1f}%", va="center", fontsize=9)
    left.set_xlabel("Rows missing (%)")
    left.set_title("Missing values by column (raw rows)")
    issues = pd.Series({
        "Missing customer ID": profile["missing"]["customerId"],
        "Exact duplicate rows": profile["exactDuplicateRows"],
        "Negative quantity": profile["negativeQuantityLines"],
        "Cancellation lines": profile["cancellationLines"],
        "Non-standard stock code": profile["nonStandardStockCodeLines"],
        "Price <= 0": profile["nonPositivePriceLines"],
        "Missing description": profile["missing"]["description"],
    }).sort_values()
    right.barh(issues.index, issues.values, color=ORANGE, height=0.6)
    for position, value in enumerate(issues.values):
        right.text(value * 1.02, position, f"{value:,}", va="center", fontsize=9)
    right.set_xlabel("Raw rows affected")
    right.set_title("Data-quality issues (rows can carry several)")
    right.set_xlim(0, issues.max() * 1.25)
    saveFigure(figure, "dq_missing_and_issues", "Data quality", "Missing values and quality issues in the raw workbook",
               f"{profile['missingPct']['customerId']:.1f}% of raw rows have no customer ID; {profile['exactDuplicateRows']:,} rows are exact duplicates "
               f"(mostly the December 2010 overlap between sheets) and {profile['cancellationLines']:,} lines are cancellations.",
               "Customer-level models can use only identified rows, so revenue attributed to customers is a subset of total sales.")


def plotCleaningImpact(log: pd.DataFrame) -> None:
    steps = log.loc[(log["step"] != "raw") & (log["rowsAffected"] > 0) & (log["step"] != "missing_customer_flag") & (log["step"] != "canonical_description") & (log["step"] != "invoice_consistency")]
    figure, axis = newFigure(9, 4.2)
    axis.barh(steps["step"].str.replace("_", " "), steps["rowsAffected"], color=ORANGE, height=0.6)
    for position, value in enumerate(steps["rowsAffected"]):
        axis.text(value * 1.02, position, f"{value:,}", va="center", fontsize=9)
    axis.invert_yaxis()
    axis.set_xlabel("Rows removed or moved")
    start, end = log["rowsRemaining"].iloc[0], log["rowsRemaining"].iloc[-1]
    axis.set_title(f"Cleaning impact: {start:,} raw rows -> {end:,} sales lines")
    axis.set_xlim(0, steps["rowsAffected"].max() * 1.2)
    saveFigure(figure, "dq_cleaning_impact", "Data quality", "Rows removed at each cleaning step",
               f"Cleaning keeps {end / start:.1%} of raw rows as merchandise sales; the sheet overlap and cancellations are the largest removals. "
               "Cancellations are not discarded: they form the returns table used for return-behaviour features.",
               "Every downstream metric is computed on documented, reproducible rules, so revenue and model results can be audited.")


def plotReturnsAndOutliers(raw: pd.DataFrame) -> None:
    returns = loadFrame("processed", "returnLines")
    sales = loadFrame("processed", "salesLines")
    monthlyReturns = returns.groupby(returns["invoiceDate"].dt.to_period("M").dt.to_timestamp())["returnValue"].sum()
    monthlySales = sales.groupby("invoiceMonth")["revenue"].sum()
    rate = (monthlyReturns / monthlySales).dropna()
    figure, (left, right) = newFigure(11, 4.2, ncols=2)
    left.plot(rate.index, rate.values * 100, color=ORANGE, marker="o", markersize=4)
    left.set_ylabel("Returned value / sales value (%)")
    left.set_title("Monthly return rate (cancellations, by value)")
    positive = raw.loc[raw["quantity"] > 0, "quantity"]
    bins = np.logspace(0, np.log10(positive.max()), 50)
    right.hist(positive, bins=bins, color=BLUE)
    right.set_xscale("log")
    right.set_yscale("log")
    right.axvline(5000, color=MUTED, linestyle="--", linewidth=1)
    right.text(5000 * 1.1, right.get_ylim()[1] * 0.3, "outlier flag\n(5,000 units)", fontsize=8, color=INK_SECONDARY)
    right.set_xlabel("Units per line (log scale)")
    right.set_ylabel("Lines (log scale)")
    right.set_title("Line quantity distribution (raw, quantity > 0)")
    saveFigure(figure, "dq_returns_and_outliers", "Data quality", "Return rate over time and quantity outliers",
               f"Returns average {rate.mean():.1%} of monthly sales value (range {rate.min():.1%}-{rate.max():.1%}). Quantities are heavy-tailed: "
               "the median line is a handful of units while a few wholesale lines exceed 5,000 units.",
               "Return behaviour is a customer-level signal, and extreme quantities mean revenue metrics should use medians or logs.")



def run() -> dict:
    raw = convertToUsd(loadRaw())
    profile = profileRaw(raw)
    saveJson(profile, "metrics", "rawProfile")
    countryCounts = raw.groupby("country").agg(rows=("invoice", "size"), invoices=("invoice", "nunique"), customers=("customerId", "nunique"))
    saveTable(countryCounts.sort_values("rows", ascending=False), "raw_country_counts", index=True)
    plotMissingAndIssues(raw, profile)
    plotCleaningImpact(pd.read_csv(PATHS["tables"] / "cleaning_log.csv"))
    plotReturnsAndOutliers(raw)
    print(f"Profiled {profile['rows']:,} raw rows; revenue p99 line {formatUsd(profile['lineRevenue']['p99'])}")
    return profile


if __name__ == "__main__":
    # Run through the canonical module path so pickled objects reference it, not __main__
    import importlib

    importlib.import_module("opportunityEngine.data.profiling").run()
