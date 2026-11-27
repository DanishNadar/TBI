# Confirmatory hypothesis tests with family-wise (Holm) and false-discovery (Benjamini-Hochberg) control. Each test states its null hypothesis and the unit of analysis. Country-level tests use one row per country, never one row per transaction, so national indicators are not over-counted.

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from opportunityEngine.analysis.common import bootstrapInterval
from opportunityEngine.config import loadFrame, randomSeed, saveJson, saveTable
from opportunityEngine.visualization.style import BLUE, MUTED, ORANGE, newFigure, saveFigure


def holmAdjust(pValues: np.ndarray) -> np.ndarray:
    order = np.argsort(pValues)
    count = len(pValues)
    adjusted = np.empty(count)
    running = 0.0
    for rank, index in enumerate(order):
        running = max(running, (count - rank) * pValues[index])
        adjusted[index] = min(1.0, running)
    return adjusted


def benjaminiHochberg(pValues: np.ndarray) -> np.ndarray:
    order = np.argsort(pValues)[::-1]
    count = len(pValues)
    adjusted = np.empty(count)
    running = 1.0
    for position, index in enumerate(order):
        rank = count - position
        running = min(running, pValues[index] * count / rank)
        adjusted[index] = running
    return adjusted


def runTests() -> tuple[pd.DataFrame, dict]:
    orders = loadFrame("processed", "customerOrders")
    sales = loadFrame("processed", "salesLines")
    results = []
    extras = {}

    # H1: export orders are larger than UK orders (unit: order)
    uk = orders.loc[orders["iso3"] == "GBR", "revenue"].to_numpy()
    export = orders.loc[(orders["iso3"] != "GBR") & orders["iso3"].notna(), "revenue"].to_numpy()
    statistic, pValue = stats.mannwhitneyu(export, uk, alternative="two-sided")
    rankBiserial = 2 * statistic / (len(export) * len(uk)) - 1
    results.append({"id": "H1", "question": "Do export and UK order values differ?", "test": "Mann-Whitney U (two-sided)", "unit": "order",
                    "n": f"{len(export)} export / {len(uk)} UK", "statistic": float(statistic), "pValue": float(pValue),
                    "effect": f"rank-biserial r = {rankBiserial:.3f}; medians £{np.median(export):.0f} vs £{np.median(uk):.0f}"})
    extras["medianOrderValueCi"] = {"export": bootstrapInterval(export, seed=randomSeed()), "uk": bootstrapInterval(uk, seed=randomSeed())}

    # H2: order value differs across weekdays (Mon-Fri and Sun; Saturday is too sparse)
    frame = orders.assign(weekday=orders["invoiceDate"].dt.day_of_week)
    groups = [group["revenue"].to_numpy() for day, group in frame.groupby("weekday") if len(group) > 100]
    statistic, pValue = stats.kruskal(*groups)
    epsilonSquared = (statistic - len(groups) + 1) / (len(frame) - len(groups))
    results.append({"id": "H2", "question": "Does order value differ by weekday?", "test": "Kruskal-Wallis", "unit": "order",
                    "n": str(sum(len(group) for group in groups)), "statistic": float(statistic), "pValue": float(pValue), "effect": f"epsilon^2 = {epsilonSquared:.4f}"})

    # H3: repeat-customer rate differs by region (unit: customer)
    customer = orders.groupby("customerId").agg(orders=("invoice", "nunique"), iso3=("iso3", "last"))
    europe = {"IRL", "DEU", "FRA", "NLD", "ESP", "CHE", "BEL", "PRT", "CHI", "ITA", "NOR", "SWE", "CYP", "FIN", "AUT", "DNK", "GRC", "POL", "MLT", "ISL", "LTU", "CZE"}
    customer["region"] = np.where(customer["iso3"] == "GBR", "UK", np.where(customer["iso3"].isin(europe), "Rest of Europe", "Outside Europe"))
    table = pd.crosstab(customer["region"], customer["orders"] >= 2)
    chi2, pValue, dof, _ = stats.chi2_contingency(table)
    cramersV = np.sqrt(chi2 / (table.to_numpy().sum() * (min(table.shape) - 1)))
    rates = (table[True] / table.sum(axis=1)).round(3).to_dict()
    results.append({"id": "H3", "question": "Does the repeat-customer rate differ by region?", "test": "Chi-square test of independence", "unit": "customer",
                    "n": str(int(table.to_numpy().sum())), "statistic": float(chi2), "pValue": float(pValue), "effect": f"Cramer's V = {cramersV:.3f}; repeat rates {rates}"})

    # H4: richer countries have larger orders (unit: country, n ~ 30; not one row per transaction)
    context = loadFrame("features", "countryYearContext")
    gdp = context.loc[context["indicatorYear"] == 2010].set_index("iso3")["logGdpPerCapita"]
    countryOrders = orders.groupby("iso3").agg(medianOrder=("revenue", "median"), customers=("customerId", "nunique"))
    countryOrders = countryOrders.loc[countryOrders["customers"] >= 3].join(gdp, how="inner").dropna()
    rho, pValue = stats.spearmanr(countryOrders["logGdpPerCapita"], countryOrders["medianOrder"])
    results.append({"id": "H4", "question": "Is country GDP per capita associated with median order value?", "test": "Spearman rank correlation", "unit": "country",
                    "n": str(len(countryOrders)), "statistic": float(rho), "pValue": float(pValue), "effect": f"rho = {rho:.3f}"})
    extras["gdpVersusOrderValue"] = countryOrders.reset_index().to_dict(orient="records")

    # H5: log order value changed between 2010 and 2011 (Jan-Nov, same months)
    sameMonths = orders.loc[orders["invoiceDate"].dt.month <= 11]
    first = np.log(sameMonths.loc[sameMonths["invoiceDate"].dt.year == 2010, "revenue"])
    second = np.log(sameMonths.loc[sameMonths["invoiceDate"].dt.year == 2011, "revenue"])
    statistic, pValue = stats.ttest_ind(second, first, equal_var=False)
    cohenD = (second.mean() - first.mean()) / np.sqrt((first.var() + second.var()) / 2)
    results.append({"id": "H5", "question": "Did order value change from 2010 to 2011 (Jan-Nov)?", "test": "Welch t-test on log order value", "unit": "order",
                    "n": f"{len(first)} / {len(second)}", "statistic": float(statistic), "pValue": float(pValue),
                    "effect": f"Cohen's d = {cohenD:.3f}; geometric means £{np.exp(first.mean()):.0f} vs £{np.exp(second.mean()):.0f}"})

    # H6: category mix differs between UK and export revenue (unit: sales line, category counts)
    lines = sales.dropna(subset=["iso3"]).assign(market=lambda frame: np.where(frame["iso3"] == "GBR", "UK", "Export"))
    mix = pd.crosstab(lines["market"], lines["category"])
    chi2, pValue, dof, _ = stats.chi2_contingency(mix)
    cramersV = np.sqrt(chi2 / (mix.to_numpy().sum() * (min(mix.shape) - 1)))
    results.append({"id": "H6", "question": "Does the category mix differ between UK and export buyers?", "test": "Chi-square test of independence", "unit": "sales line",
                    "n": str(int(mix.to_numpy().sum())), "statistic": float(chi2), "pValue": float(pValue), "effect": f"Cramer's V = {cramersV:.3f}"})

    table = pd.DataFrame(results)
    table["pHolm"] = holmAdjust(table["pValue"].to_numpy())
    table["pBH"] = benjaminiHochberg(table["pValue"].to_numpy())
    table["rejectAt05Holm"] = table["pHolm"] < 0.05
    return table, extras


def plotGdpRelationship(extras: dict) -> None:
    frame = pd.DataFrame(extras["gdpVersusOrderValue"])
    figure, axis = newFigure(7.5, 4.8)
    sizes = 20 + 4 * np.sqrt(frame["customers"])
    axis.scatter(np.exp(frame["logGdpPerCapita"]), frame["medianOrder"], s=sizes, color=BLUE, alpha=0.85, edgecolor="#fcfcfb", linewidth=1.5)
    for _, row in frame.nlargest(6, "customers").iterrows():
        axis.annotate(row["iso3"], (np.exp(row["logGdpPerCapita"]), row["medianOrder"]), xytext=(4, 4), textcoords="offset points", fontsize=8, color="#52514e")
    axis.set_xscale("log")
    axis.set_yscale("log")
    axis.set_xlabel("GDP per capita, 2010 (current US$, log)")
    axis.set_ylabel("Median order value (£, log)")
    axis.set_title("Country wealth vs order size (dot size = customers)")
    rho = stats.spearmanr(frame["logGdpPerCapita"], frame["medianOrder"])[0]
    saveFigure(figure, "geo_gdp_vs_order_value", "Geography", "GDP per capita against median order value",
               f"Across {len(frame)} countries with 3+ customers the Spearman correlation is {rho:.2f}. Order size is driven by the type of business buying "
               "(small shops vs large importers) more than by national income.",
               "National wealth alone is a weak guide to which markets will place large orders; customer behaviour matters more.")


def plotTestSummary(table: pd.DataFrame) -> None:
    figure, axis = newFigure(8, 3.6)
    values = -np.log10(table["pHolm"].clip(lower=1e-300))
    colors = [BLUE if reject else MUTED for reject in table["rejectAt05Holm"]]
    axis.barh(table["id"] + ": " + table["question"].str.slice(0, 48), np.minimum(values, 50), color=colors, height=0.6)
    axis.axvline(-np.log10(0.05), color=ORANGE, linestyle="--", linewidth=1.5)
    axis.text(-np.log10(0.05) + 0.3, -0.45, "p = 0.05", color="#52514e", fontsize=8)
    axis.invert_yaxis()
    axis.set_xlabel("-log10(Holm-adjusted p), capped at 50")
    axis.set_title("Hypothesis tests after multiple-testing correction")
    saveFigure(figure, "stats_hypothesis_tests", "Research", "Hypothesis test results (Holm-adjusted)",
               f"{int(table['rejectAt05Holm'].sum())} of {len(table)} null hypotheses are rejected after Holm correction. With hundreds of thousands of lines, "
               "tiny effects become significant, so the effect sizes in the table matter more than the p-values.",
               "Statistical significance is reported alongside effect size so that business decisions rest on differences large enough to matter.")


def run() -> dict:
    table, extras = runTests()
    saveTable(table, "stats_hypothesis_tests")
    plotGdpRelationship(extras)
    plotTestSummary(table)
    payload = {"tests": table.to_dict(orient="records"), "medianOrderValueCi": extras["medianOrderValueCi"]}
    saveJson(payload, "metrics", "statisticalTests")
    print(table[["id", "test", "statistic", "pValue", "pHolm", "effect"]].to_string())
    return payload


if __name__ == "__main__":
    # Run through the canonical module path so pickled objects reference it, not __main__
    import importlib

    importlib.import_module("opportunityEngine.analysis.statisticalTests").run()
