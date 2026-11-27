# Customer features as of a cutoff date. Leakage rule: every feature uses only orders, lines, and returns dated strictly before the cutoff. Targets (see targets.py) use only activity on or after it. Feature groups match the research experiments so ablations select columns rather than recompute anything.

from __future__ import annotations

import numpy as np
import pandas as pd

TRACKED_CATEGORIES = ["home_decor", "kitchen_dining", "bags", "lighting_candles", "stationery_party", "seasonal", "textiles", "toys_games"]

FEATURE_GROUPS: dict[str, list[str]] = {
    # Experiment A: the traditional RFM baseline
    "rfm": ["recencyDays", "frequency", "monetary"],
    # Experiment B: behavioural, product, and temporal signals
    "behavioral": [
        "tenureDays", "avgOrderValue", "avgDistinctProducts", "avgUnitsPerOrder", "avgUnitPrice",
        "meanIntervalDays", "intervalCv", "recencyToIntervalRatio", "productDiversity",
        "ordersLast30", "ordersLast90", "revenueLast90", "revenuePrev90", "revenueTrend",
        "returnRate", "returnOrders", "isUk", "cutoffMonthSin", "cutoffMonthCos",
    ] + [f"share_{category}" for category in TRACKED_CATEGORIES],
    # Experiment C: country-level economic context (World Bank, lagged one year) + distance from the UK
    "geographic": ["logGdpPerCapita", "logPopulation", "internetUsersPct", "logHouseholdConsumptionPc", "gdpGrowthPct", "logDistanceKm"],
    # Experiment D: UN Comtrade imports in HS chapters mapped to the retailer's categories (lagged one year)
    "trade": ["logUkImportsMappedPc", "ukShareMappedImports", "logUkImportsTotalPc", "tradeMissing"],
}
# Context columns are attached per country by countryContext.attachCountryContext, not computed here
CONTEXT_GROUPS = ("geographic", "trade")


def _ordersBefore(orders: pd.DataFrame, cutoff: pd.Timestamp) -> pd.DataFrame:
    return orders.loc[orders["invoiceDate"] < cutoff]


def computeCustomerFeatures(orders: pd.DataFrame, lines: pd.DataFrame, returns: pd.DataFrame, cutoff: str | pd.Timestamp) -> pd.DataFrame:
    # One row per customer with at least one order before the cutoff.
    cutoff = pd.Timestamp(cutoff)
    history = _ordersBefore(orders, cutoff)
    if history.empty:
        return pd.DataFrame()
    daysBefore = (cutoff - history["invoiceDate"]).dt.total_seconds() / 86400
    history = history.assign(daysBefore=daysBefore)

    grouped = history.groupby("customerId")
    features = grouped.agg(
        lastOrder=("invoiceDate", "max"),
        firstOrder=("invoiceDate", "min"),
        frequency=("invoice", "nunique"),
        monetary=("revenue", "sum"),
        avgDistinctProducts=("distinctProducts", "mean"),
        avgUnitsPerOrder=("units", "mean"),
        totalUnits=("units", "sum"),
        country=("country", "last"),
        iso3=("iso3", "last"),
    )
    features["recencyDays"] = (cutoff - features["lastOrder"]).dt.total_seconds() / 86400
    features["tenureDays"] = (cutoff - features["firstOrder"]).dt.total_seconds() / 86400
    features["avgOrderValue"] = features["monetary"] / features["frequency"]
    features["avgUnitPrice"] = features["monetary"] / features["totalUnits"].clip(lower=1)

    # Inter-purchase intervals between distinct order days
    orderDays = history[["customerId", "invoiceDate"]].assign(day=history["invoiceDate"].dt.normalize()).drop_duplicates(["customerId", "day"])
    orderDays = orderDays.sort_values(["customerId", "day"])
    gaps = orderDays.groupby("customerId")["day"].diff().dt.days.dropna()
    gapStats = gaps.groupby(orderDays.loc[gaps.index, "customerId"]).agg(["mean", "std"])
    features["meanIntervalDays"] = gapStats["mean"]
    features["intervalCv"] = (gapStats["std"] / gapStats["mean"]).replace([np.inf], np.nan)
    # Customers with one order day have no interval yet; use tenure as the observed lower bound
    features["meanIntervalDays"] = features["meanIntervalDays"].fillna(features["tenureDays"])
    features["intervalCv"] = features["intervalCv"].fillna(0.0)
    features["recencyToIntervalRatio"] = features["recencyDays"] / features["meanIntervalDays"].clip(lower=1)

    for window, label in [(30, "Last30"), (90, "Last90")]:
        features[f"orders{label}"] = history.loc[history["daysBefore"] <= window].groupby("customerId")["invoice"].nunique()
    features["revenueLast90"] = history.loc[history["daysBefore"] <= 90].groupby("customerId")["revenue"].sum()
    features["revenuePrev90"] = history.loc[(history["daysBefore"] > 90) & (history["daysBefore"] <= 180)].groupby("customerId")["revenue"].sum()
    for column in ["ordersLast30", "ordersLast90", "revenueLast90", "revenuePrev90"]:
        features[column] = features[column].fillna(0.0)
    features["revenueTrend"] = np.log1p(features["revenueLast90"]) - np.log1p(features["revenuePrev90"])

    priorLines = lines.loc[(lines["invoiceDate"] < cutoff) & lines["hasCustomer"], ["customerId", "stockCode", "category", "revenue"]]
    features["productDiversity"] = priorLines.groupby("customerId")["stockCode"].nunique()
    categoryRevenue = priorLines.pivot_table(index="customerId", columns="category", values="revenue", aggfunc="sum", fill_value=0.0)
    categoryShare = categoryRevenue.div(categoryRevenue.sum(axis=1), axis=0)
    for category in TRACKED_CATEGORIES:
        features[f"share_{category}"] = categoryShare[category] if category in categoryShare else 0.0

    priorReturns = returns.loc[(returns["invoiceDate"] < cutoff) & returns["customerId"].notna()]
    returnValue = priorReturns.groupby("customerId")["returnValue"].sum()
    features["returnRate"] = (returnValue.reindex(features.index).fillna(0.0) / features["monetary"]).clip(upper=1.0)
    features["returnOrders"] = priorReturns.groupby("customerId")["invoice"].nunique().reindex(features.index).fillna(0.0)

    features["isUk"] = (features["iso3"] == "GBR").astype(float)
    month = cutoff.month
    features["cutoffMonthSin"] = np.sin(2 * np.pi * month / 12)
    features["cutoffMonthCos"] = np.cos(2 * np.pi * month / 12)
    features["cutoff"] = cutoff
    features = features.drop(columns=["lastOrder", "firstOrder", "totalUnits"]).reset_index()
    numeric = [column for name, group in FEATURE_GROUPS.items() if name not in CONTEXT_GROUPS for column in group]
    features[numeric] = features[numeric].fillna(0.0).astype(float)
    return features


def featureColumns(*groups: str) -> list[str]:
    columns: list[str] = []
    for group in groups:
        columns.extend(FEATURE_GROUPS[group])
    return columns
