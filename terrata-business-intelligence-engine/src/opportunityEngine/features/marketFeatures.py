# Country-period market panel for demand forecasting. Periods are seasonal quarters starting in December (Dec-Feb, Mar-May, Jun-Aug, Sep-Nov) so each holiday peak falls inside one period. Features for period t use transactions in periods <= t and annual context lagged one year; the target is log revenue in period t + 1. Each row is one country-period, so national indicators are counted once per country-period, not per transaction.

from __future__ import annotations

import numpy as np
import pandas as pd

from opportunityEngine.config import loadConfig, loadFrame
from opportunityEngine.features.countryContext import GEOGRAPHIC_COLUMNS, TRADE_COLUMNS, laggedContext

TRANSACTION_FEATURES = ["logRevenue", "logRevenuePrev", "logCustomers", "logOrders", "logAvgOrderValue", "repeatRateToDate",
                        "logProducts", "logCumulativeCustomers", "targetIsAutumn", "targetIsWinter"]
MARKET_FEATURE_SETS = {
    "transactionOnly": TRANSACTION_FEATURES,
    "transactionWorldBank": TRANSACTION_FEATURES + GEOGRAPHIC_COLUMNS,
    "transactionComtrade": TRANSACTION_FEATURES + TRADE_COLUMNS,
    "combined": TRANSACTION_FEATURES + GEOGRAPHIC_COLUMNS + TRADE_COLUMNS,
}


def assignPeriods(dates: pd.Series, settings: dict) -> pd.Series:
    start = pd.Timestamp(settings["periodStart"])
    months = (dates.dt.year - start.year) * 12 + (dates.dt.month - start.month)
    period = months // settings["periodMonths"]
    return period.where(period < settings["periods"])  # the partial final period becomes NaN


def periodStartDate(period: int, settings: dict) -> pd.Timestamp:
    return pd.Timestamp(settings["periodStart"]) + pd.DateOffset(months=int(period) * settings["periodMonths"])


def buildMarketPanel(settings: dict | None = None) -> pd.DataFrame:
    settings = settings or loadConfig("models")["geographic"]
    sales = loadFrame("processed", "salesLines").dropna(subset=["iso3"])
    orders = loadFrame("processed", "customerOrders").dropna(subset=["iso3"])
    sales = sales.assign(period=assignPeriods(sales["invoiceDate"], settings)).dropna(subset=["period"])
    orders = orders.assign(period=assignPeriods(orders["invoiceDate"], settings)).dropna(subset=["period"])
    homeIso = loadConfig("datasets")["geography"]["homeCountryIso3"]
    customersPerCountry = orders.groupby("iso3")["customerId"].nunique()
    countries = [iso for iso in customersPerCountry.index[customersPerCountry >= settings["minCustomersForModel"]] if iso != homeIso]

    grid = pd.MultiIndex.from_product([countries, range(settings["periods"])], names=["iso3", "period"]).to_frame(index=False)
    revenue = sales.groupby(["iso3", "period"]).agg(revenue=("revenue", "sum"), products=("stockCode", "nunique")).reset_index()
    activity = orders.groupby(["iso3", "period"]).agg(customers=("customerId", "nunique"), orders=("invoice", "nunique"), orderRevenue=("revenue", "sum")).reset_index()
    panel = grid.merge(revenue, on=["iso3", "period"], how="left").merge(activity, on=["iso3", "period"], how="left").fillna(0)
    panel = panel.sort_values(["iso3", "period"]).reset_index(drop=True)

    # Cumulative customer measures up to and including each period
    firstPeriod = orders.groupby(["iso3", "customerId"])["period"].min().reset_index()
    orderCounts = orders.groupby(["iso3", "customerId", "period"])["invoice"].nunique().reset_index()
    cumulative = []
    for (iso3, period) in panel[["iso3", "period"]].itertuples(index=False):
        seen = firstPeriod.loc[(firstPeriod["iso3"] == iso3) & (firstPeriod["period"] <= period)]
        counts = orderCounts.loc[(orderCounts["iso3"] == iso3) & (orderCounts["period"] <= period)].groupby("customerId")["invoice"].sum()
        cumulative.append((len(seen), float((counts >= 2).mean()) if len(counts) else 0.0))
    panel["cumulativeCustomers"] = [value[0] for value in cumulative]
    panel["repeatRateToDate"] = [value[1] for value in cumulative]

    panel["logRevenue"] = np.log1p(panel["revenue"])
    panel["logRevenuePrev"] = panel.groupby("iso3")["logRevenue"].shift(1)
    panel["logCustomers"] = np.log1p(panel["customers"])
    panel["logOrders"] = np.log1p(panel["orders"])
    panel["logAvgOrderValue"] = np.log1p(np.where(panel["orders"] > 0, panel["orderRevenue"] / panel["orders"].clip(lower=1), 0))
    panel["logProducts"] = np.log1p(panel["products"])
    panel["logCumulativeCustomers"] = np.log1p(panel["cumulativeCustomers"])
    panel["targetLogRevenue"] = panel.groupby("iso3")["logRevenue"].shift(-1)
    panel["targetRevenue"] = panel.groupby("iso3")["revenue"].shift(-1)
    panel["sameSeasonLastYearLogRevenue"] = panel.groupby("iso3")["logRevenue"].shift(3)  # period t+1-4
    targetSeason = (panel["period"] + 1) % 4
    panel["targetIsAutumn"] = (targetSeason == 3).astype(float)
    panel["targetIsWinter"] = (targetSeason == 0).astype(float)
    panel["periodStart"] = panel["period"].map(lambda value: periodStartDate(value, settings))
    panel["targetPeriodStart"] = panel["period"].map(lambda value: periodStartDate(value + 1, settings))

    # Context for the calendar year in which the target period starts, lagged by publication delay
    context = laggedContext()
    panel["featureYear"] = panel["targetPeriodStart"].dt.year
    panel = panel.merge(context, on=["iso3", "featureYear"], how="left")
    for column in GEOGRAPHIC_COLUMNS + TRADE_COLUMNS:
        panel[column] = panel[column].fillna(panel.groupby("featureYear")[column].transform("median"))
    return panel.drop(columns="featureYear")
