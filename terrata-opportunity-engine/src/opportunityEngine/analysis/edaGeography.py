# Geographic EDA: revenue, customers, orders, product preferences, and repeat buying by country.

from __future__ import annotations

import numpy as np
import pandas as pd

from opportunityEngine.analysis.common import wilsonInterval
from opportunityEngine.config import loadFrame, saveJson, saveTable
from opportunityEngine.visualization.maps import drawChoropleth
from opportunityEngine.visualization.style import BLUE, INK_SECONDARY, MUTED, ORANGE, diverging, newFigure, saveFigure


def countryProfile(sales: pd.DataFrame, orders: pd.DataFrame) -> pd.DataFrame:
    named = sales.dropna(subset=["iso3"])
    profile = named.groupby(["iso3", "countryName"]).agg(
        revenue=("revenue", "sum"), invoices=("invoice", "nunique"), products=("stockCode", "nunique"), lines=("stockCode", "size"),
    ).reset_index().set_index("iso3")
    perCustomer = orders.groupby(["iso3", "customerId"]).agg(orders=("invoice", "nunique"), revenue=("revenue", "sum")).reset_index()
    customerStats = perCustomer.groupby("iso3").agg(customers=("customerId", "nunique"), repeatCustomers=("orders", lambda values: int((values >= 2).sum())))
    profile = profile.join(customerStats)
    profile["avgOrderValue"] = orders.groupby("iso3")["revenue"].mean()
    profile["medianOrderValue"] = orders.groupby("iso3")["revenue"].median()
    profile["repeatRate"] = profile["repeatCustomers"] / profile["customers"]
    intervals = profile.apply(lambda row: wilsonInterval(int(row["repeatCustomers"]), int(row["customers"])) if row["customers"] > 0 else (np.nan, np.nan), axis=1)
    profile["repeatRateLow"] = [low for low, _ in intervals]
    profile["repeatRateHigh"] = [high for _, high in intervals]
    profile["revenuePerCustomer"] = profile["revenue"] / profile["customers"]
    profile["revenueShare"] = profile["revenue"] / profile["revenue"].sum()
    return profile.sort_values("revenue", ascending=False)


def plotChoropleth(profile: pd.DataFrame) -> None:
    figure, axis = newFigure(12, 5.6)
    drawChoropleth(axis, profile["revenue"].drop("GBR"), "Net revenue, Dec 2009 - Dec 2011 (log scale)")
    axis.set_title("Export revenue by country (UK excluded so other markets are visible)")
    saveFigure(figure, "geo_choropleth_revenue", "Geography", "World map of export revenue",
               f"Export revenue is concentrated in Western Europe, led by {profile.drop('GBR').iloc[0]['countryName']} and {profile.drop('GBR').iloc[1]['countryName']}; "
               "outside Europe, Australia, Japan, and the United States are the only sizeable markets. Small markets (Channel Islands, Singapore, Hong Kong, Malta) are drawn as dots.",
               "Geographic expansion analysis should focus on European markets where the retailer already has customers to learn from.")


def plotCountryComparison(profile: pd.DataFrame) -> None:
    eligible = profile.loc[(profile["customers"] >= 5)].drop(index="GBR", errors="ignore").sort_values("revenuePerCustomer")
    figure, (left, right) = newFigure(12, 5.5, ncols=2)
    left.barh(eligible["countryName"], eligible["revenuePerCustomer"], color=BLUE, height=0.6)
    left.axvline(profile.loc["GBR", "revenuePerCustomer"], color=ORANGE, linestyle="--", linewidth=1.5)
    left.text(profile.loc["GBR", "revenuePerCustomer"], len(eligible) - 0.5, " UK", color=INK_SECONDARY, fontsize=9, va="top")
    left.set_xlabel("Revenue per customer (£)")
    left.set_title("Revenue per customer (countries with 5+ customers)")
    ordered = eligible.sort_values("repeatRate")
    positions = np.arange(len(ordered))
    right.errorbar(ordered["repeatRate"] * 100, positions, xerr=[(ordered["repeatRate"] - ordered["repeatRateLow"]) * 100, (ordered["repeatRateHigh"] - ordered["repeatRate"]) * 100],
                   fmt="o", color=BLUE, ecolor=MUTED, elinewidth=1.2, capsize=0, markersize=6)
    right.axvline(profile.loc["GBR", "repeatRate"] * 100, color=ORANGE, linestyle="--", linewidth=1.5)
    right.set_yticks(positions, ordered["countryName"])
    right.set_xlabel("Customers with 2+ orders (%), 95% Wilson interval")
    right.set_title("Repeat-customer rate by country (dashed = UK)")
    saveFigure(figure, "geo_country_comparison", "Geography", "Country comparison: value and repeat buying",
               f"Several export markets out-spend the UK per customer (UK £{profile.loc['GBR', 'revenuePerCustomer']:,.0f}); intervals for repeat rates are wide because most countries have under 30 customers.",
               "Small-sample countries need interval-aware scoring: a 100% repeat rate from 5 customers is weaker evidence than 80% from 90.")


def plotCategoryPreferences(sales: pd.DataFrame, profile: pd.DataFrame) -> pd.DataFrame:
    top = profile.loc[profile["customers"] >= 10].index
    table = sales.loc[sales["iso3"].isin(top)].pivot_table(index="iso3", columns="category", values="revenue", aggfunc="sum", fill_value=0)
    share = table.div(table.sum(axis=1), axis=0)
    overall = sales.groupby("category")["revenue"].sum() / sales["revenue"].sum()
    index = share.div(overall, axis=1) * 100
    index.index = profile.loc[index.index, "countryName"]
    index = index.drop(columns="other", errors="ignore")
    figure, axis = newFigure(11, 5.5)
    logIndex = np.log2(index.clip(lower=10) / 100)
    bound = np.abs(logIndex.to_numpy()).max()
    image = axis.imshow(logIndex.to_numpy(), cmap=diverging, vmin=-bound, vmax=bound, aspect="auto")
    axis.set_xticks(range(index.shape[1]), index.columns.str.replace("_", " "), rotation=35, ha="right")
    axis.set_yticks(range(index.shape[0]), index.index)
    for row in range(index.shape[0]):
        for column in range(index.shape[1]):
            axis.text(column, row, f"{index.iloc[row, column]:.0f}", ha="center", va="center", fontsize=7, color="#0b0b0b")
    axis.grid(False)
    colorbar = figure.colorbar(image, ax=axis, shrink=0.8)
    colorbar.set_label("log2(category share / overall share)")
    axis.set_title("Category preference index by country (100 = same share as all sales)")
    strongest = index.stack().sort_values(ascending=False)
    exportMedian = index.drop(index="United Kingdom", errors="ignore").median().sort_values()
    over = ", ".join(exportMedian.index[-2:][::-1].str.replace("_", " "))
    under = ", ".join(exportMedian.index[:3].str.replace("_", " "))
    saveFigure(figure, "geo_category_index", "Geography", "Country category preferences",
               f"The strongest over-index is {strongest.index[0][1].replace('_', ' ')} in {strongest.index[0][0]} ({strongest.iloc[0]:.0f}). "
               f"Across export markets the median country over-indexes on {over} and under-indexes on {under}.",
               "Country-category indices identify which ranges to lead with in each market and feed the geographic opportunity scores.")
    return index


def run() -> dict:
    sales = loadFrame("processed", "salesLines")
    orders = loadFrame("processed", "customerOrders")
    profile = countryProfile(sales, orders)
    saveTable(profile, "eda_country_profile", index=True)
    plotChoropleth(profile)
    plotCountryComparison(profile)
    index = plotCategoryPreferences(sales, profile)
    saveTable(index, "eda_country_category_index", index=True)
    nonUk = profile.drop("GBR")
    findings = {
        "countries": int(len(profile)),
        "countriesWith10PlusCustomers": int((profile["customers"] >= 10).sum()),
        "exportRevenueShare": float(nonUk["revenue"].sum() / profile["revenue"].sum()),
        "ukRepeatRate": float(profile.loc["GBR", "repeatRate"]),
        "exportRepeatRate": float(nonUk["repeatCustomers"].sum() / nonUk["customers"].sum()),
        "ukMedianOrderValue": float(profile.loc["GBR", "medianOrderValue"]),
        "exportMedianOrderValue": float(orders.loc[orders["iso3"] != "GBR", "revenue"].median()),
        "topExportMarkets": nonUk["countryName"].head(5).tolist(),
    }
    saveJson(findings, "metrics", "edaGeography")
    return findings


if __name__ == "__main__":
    # Run through the canonical module path so pickled objects reference it, not __main__
    import importlib

    importlib.import_module("opportunityEngine.analysis.edaGeography").run()
