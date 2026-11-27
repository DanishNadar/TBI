# Customer EDA: frequency, spend, recency, repeat buying, observed lifetime, intervals, and cohorts.

from __future__ import annotations

import numpy as np
import pandas as pd

from opportunityEngine.config import loadConfig, loadFrame, saveJson, saveTable
from opportunityEngine.visualization.style import BLUE, MUTED, ORANGE, blueRamp, formatPounds, newFigure, saveFigure


def customerSummary(orders: pd.DataFrame, asOf: pd.Timestamp) -> pd.DataFrame:
    summary = orders.groupby("customerId").agg(
        firstOrder=("invoiceDate", "min"), lastOrder=("invoiceDate", "max"),
        orders=("invoice", "nunique"), revenue=("revenue", "sum"), country=("country", "last"),
    )
    summary["recencyDays"] = (asOf - summary["lastOrder"]).dt.days
    summary["observedLifetimeDays"] = (summary["lastOrder"] - summary["firstOrder"]).dt.days
    summary["isRepeat"] = summary["orders"] >= 2
    return summary


def plotDistributions(summary: pd.DataFrame) -> None:
    figure, axes = newFigure(12, 3.8, ncols=3)
    axes[0].hist(summary["recencyDays"], bins=40, color=BLUE)
    axes[0].set_xlabel("Days since last order (as of 2011-12-10)")
    axes[0].set_title("Recency")
    axes[1].hist(np.log10(summary["orders"]), bins=30, color=BLUE)
    axes[1].set_xticks(np.log10([1, 2, 5, 10, 20, 50, 100, 300]), ["1", "2", "5", "10", "20", "50", "100", "300"])
    axes[1].set_xlabel("Orders (log scale)")
    axes[1].set_title("Frequency")
    axes[2].hist(np.log10(summary["revenue"].clip(lower=1)), bins=40, color=BLUE)
    axes[2].set_xticks([1, 2, 3, 4, 5], ["£10", "£100", "£1k", "£10k", "£100k"])
    axes[2].set_xlabel("Total spend (log scale)")
    axes[2].set_title("Monetary value")
    for axis in axes:
        axis.set_ylabel("Customers")
    oneTime = 1 - summary["isRepeat"].mean()
    saveFigure(figure, "cust_rfm_distributions", "Customers", "Recency, frequency, and monetary distributions",
               f"{oneTime:.0%} of customers ordered only once; frequency and spend are right-skewed (median {summary['orders'].median():.0f} orders, "
               f"median spend {formatPounds(summary['revenue'].median())}, mean {formatPounds(summary['revenue'].mean())}).",
               "Skewed distributions call for log transforms or rank scores (RFM quintiles) in models and segments.")


def cohortRetention(orders: pd.DataFrame) -> pd.DataFrame:
    # Share of each monthly acquisition cohort ordering again k months after its first month.
    frame = orders.assign(month=orders["invoiceDate"].dt.to_period("M"))
    frame["cohort"] = frame.groupby("customerId")["month"].transform("min")
    frame["age"] = (frame["month"] - frame["cohort"]).apply(lambda offset: offset.n)
    active = frame.groupby(["cohort", "age"])["customerId"].nunique().unstack(fill_value=0)
    sizes = active[0]
    retention = active.div(sizes, axis=0)
    retention.index = retention.index.astype(str)
    retention.insert(0, "cohortSize", sizes.to_numpy())
    return retention


def plotCohorts(retention: pd.DataFrame) -> dict:
    # Drop December 2011 (partial) and the first cohort (contains customers acquired before the data starts)
    matrix = retention.drop(columns="cohortSize").iloc[1:-1, 1:13].copy()
    # Cells after November 2011 are not observed (or only partly, for December 2011): leave them blank
    lastFullMonth = pd.Period("2011-11", "M")
    for cohort in matrix.index:
        for age in matrix.columns:
            if pd.Period(cohort, "M") + age > lastFullMonth:
                matrix.loc[cohort, age] = np.nan
    figure, axis = newFigure(10, 6)
    colormap = blueRamp.copy()
    colormap.set_bad("#fcfcfb")
    image = axis.imshow(np.ma.masked_invalid(matrix.to_numpy(dtype=float) * 100), cmap=colormap, aspect="auto", vmin=0, vmax=40)
    axis.set_xticks(range(matrix.shape[1]), [str(age) for age in matrix.columns])
    axis.set_yticks(range(matrix.shape[0]), matrix.index)
    axis.set_xlabel("Months since first order")
    axis.set_ylabel("Acquisition cohort")
    axis.grid(False)
    colorbar = figure.colorbar(image, ax=axis, shrink=0.8)
    colorbar.set_label("Customers ordering that month (%)")
    axis.set_title("Monthly cohort retention (cohorts Jan 2010 - Nov 2011)")
    monthOne = matrix[1].dropna()
    saveFigure(figure, "cust_cohort_retention", "Customers", "Cohort retention heatmap",
               f"A median {monthOne.median():.0%} of a new cohort orders again in the following month; retention stays in the teens and "
               "rises again each November as earlier customers return for the holiday season. The December 2009 cohort is excluded because it mixes in long-standing customers.",
               "Repeat buying happens but is slow and seasonal, so a structured second-order programme timed before the autumn peak is a clear opportunity.")
    return {"medianMonth1Retention": float(monthOne.median()), "medianMonth3Retention": float(matrix[3].dropna().median())}


def plotIntervals(orders: pd.DataFrame, summary: pd.DataFrame) -> dict:
    days = orders.assign(day=orders["invoiceDate"].dt.normalize()).drop_duplicates(["customerId", "day"]).sort_values(["customerId", "day"])
    gaps = days.groupby("customerId")["day"].diff().dt.days.dropna()
    figure, (left, right) = newFigure(11, 4, ncols=2)
    left.hist(gaps.clip(upper=365), bins=52, color=BLUE)
    left.axvline(gaps.median(), color=ORANGE, linestyle="--", linewidth=1.5)
    left.text(gaps.median() + 5, left.get_ylim()[1] * 0.9, f"median {gaps.median():.0f} days", color="#52514e", fontsize=9)
    left.set_xlabel("Days between consecutive order days (capped at 365)")
    left.set_ylabel("Intervals")
    left.set_title("Inter-purchase intervals")
    repeaters = summary.loc[summary["isRepeat"], "observedLifetimeDays"]
    right.hist(repeaters, bins=40, color=MUTED)
    right.set_xlabel("Days from first to last observed order")
    right.set_ylabel("Repeat customers")
    right.set_title("Observed customer lifetime (repeat customers)")
    findings = {"medianIntervalDays": float(gaps.median()), "p75IntervalDays": float(gaps.quantile(0.75)), "p90IntervalDays": float(gaps.quantile(0.9)),
                "shareWithin60Days": float((gaps <= 60).mean()), "medianObservedLifetimeDays": float(repeaters.median())}
    saveFigure(figure, "cust_purchase_intervals", "Customers", "Purchase intervals and observed lifetime",
               f"Half of repeat orders arrive within {findings['medianIntervalDays']:.0f} days of the previous one and 90% within {findings['p90IntervalDays']:.0f} days. "
               "Lifetimes are cut off by the two-year window, so they are observed (censored) lifetimes, not true customer lifetimes.",
               f"{findings['shareWithin60Days']:.0%} of repeat orders arrive within 60 days, so a 60-day window matches the typical repurchase cycle; it is the repeat-purchase target horizon.")
    return findings


def run() -> dict:
    orders = loadFrame("processed", "customerOrders")
    asOf = pd.Timestamp(loadConfig("models")["segmentation"]["asOf"])
    summary = customerSummary(orders, asOf)
    saveTable(summary.describe().T, "eda_customer_summary_stats", index=True)
    plotDistributions(summary)
    retention = cohortRetention(orders)
    saveTable(retention, "eda_cohort_retention", index=True)
    findings = {
        "customers": int(len(summary)),
        "repeatCustomerShare": float(summary["isRepeat"].mean()),
        "medianOrders": float(summary["orders"].median()),
        "medianSpend": float(summary["revenue"].median()),
        "meanSpend": float(summary["revenue"].mean()),
        "medianRecencyDays": float(summary["recencyDays"].median()),
        "customersByCountryTop": summary["country"].value_counts().head(10).to_dict(),
    }
    findings.update(plotCohorts(retention))
    findings.update(plotIntervals(orders, summary))
    saveJson(findings, "metrics", "edaCustomers")
    return findings


if __name__ == "__main__":
    # Run through the canonical module path so pickled objects reference it, not __main__
    import importlib

    importlib.import_module("opportunityEngine.analysis.edaCustomers").run()
