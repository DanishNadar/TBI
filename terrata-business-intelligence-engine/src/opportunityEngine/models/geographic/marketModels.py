# Geographic market intelligence: demand forecasting with an external-data ablation, cross-country regression, market clustering, and country-category opportunity screening. Python builds the country-period panel and the country tables; R/marketModels.R fits and evaluates the models. All country models use one row per country (or country-period). National indicators describe markets, never individual customers.

from __future__ import annotations

import json

import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter

from opportunityEngine.config import PATHS, loadConfig, loadFrame, saveFrame, saveJson, saveTable
from opportunityEngine.data.countries import countryReference
from opportunityEngine.data.productCategories import categoryChapters, categoryHsTable
from opportunityEngine.features.marketFeatures import MARKET_FEATURE_SETS, buildMarketPanel
from opportunityEngine.rModels import R_INPUTS, result, resultFrame, runR, writeInput
from opportunityEngine.visualization.style import BLUE, CATEGORICAL, INK_SECONDARY, MUTED, ORANGE, formatUsd, newFigure, saveFigure

FAMILY_LABELS = {"ols": "Multiple regression", "ridge": "Ridge", "lasso": "Lasso", "randomForest": "Random forest", "gam": "GAM (splines)"}
SET_LABELS = {"historicalBaseline": "Historical baseline (seasonal naive)", "transactionOnly": "Transactions only", "transactionWorldBank": "+ World Bank",
              "transactionComtrade": "+ UN Comtrade", "combined": "Combined"}


def plotAblation(table: pd.DataFrame) -> None:
    families = list(FAMILY_LABELS)
    sets = list(MARKET_FEATURE_SETS)
    figure, axis = newFigure(11, 4.8)
    width = 0.18
    positions = np.arange(len(families))
    for index, featureSet in enumerate(sets):
        subset = table.set_index("key").reindex([f"{featureSet}|{family}" for family in families])
        axis.bar(positions + (index - 1.5) * width, subset["maeLog"], width=width * 0.92, color=CATEGORICAL[index], label=SET_LABELS[featureSet],
                 yerr=[subset["maeLog"] - subset["maeLogCiLow"], subset["maeLogCiHigh"] - subset["maeLog"]], ecolor=INK_SECONDARY, error_kw={"elinewidth": 0.8})
    baseline = table.set_index("key").loc["historicalBaseline", "maeLog"]
    axis.axhline(baseline, color=MUTED, linestyle="--", linewidth=1.5)
    axis.text(len(families) - 0.5, baseline, " seasonal naive", color=INK_SECONDARY, fontsize=8, va="bottom", ha="right")
    axis.set_xticks(positions, [FAMILY_LABELS[family] for family in families])
    axis.set_ylabel("Test MAE of log revenue (≈ relative error)")
    axis.legend(loc="upper left", ncols=2)
    axis.set_title("Next-quarter country demand: does external data help? (test: last two quarters)")
    best = table.iloc[0]
    worldBank = table.loc[table["featureSet"] == "transactionWorldBank"]
    helped = int((worldBank["diffCiHigh"] < 0).sum())
    saveFigure(figure, "geo_external_ablation", "Geography", "External-data ablation for country demand forecasts",
               f"The best configuration is {best['label']} (MAE {best['maeLog']:.2f} log units). Adding World Bank indicators significantly reduces error for {helped} of "
               f"{len(worldBank)} model families (bootstrap CI of the difference below zero); intervals overlap heavily because only {int(table.attrs.get('countries', 0)) or 'about 30'} export countries are observed.",
               "External context is reported honestly: where it does not improve forecasts, the engine uses it only as descriptive market context, not as a ranking signal.")


def crossSectionFrame(sales: pd.DataFrame, orders: pd.DataFrame, context: pd.DataFrame) -> pd.DataFrame:
    # One row per export country: log 2011 revenue (Jan-Nov), customers, and 2010 context for the gravity regression
    homeIso = loadConfig("datasets")["geography"]["homeCountryIso3"]
    window = sales.loc[(sales["invoiceDate"] >= "2011-01-01") & (sales["invoiceDate"] < "2011-12-01") & sales["iso3"].notna() & (sales["iso3"] != homeIso)]
    countries = window.groupby("iso3").agg(revenue=("revenue", "sum")).join(orders.groupby("iso3")["customerId"].nunique().rename("customers"))
    countries["logRevenue2011"] = np.log(countries["revenue"])
    countries["logCustomers"] = np.log(countries["customers"])
    base = context.loc[context["indicatorYear"] == 2010].set_index("iso3")
    return countries.join(base[["logGdpPerCapita", "logPopulation", "logDistanceKm", "internetUsersPct", "logUkImportsMappedPc"]])


def plotGravity(gravity: dict) -> None:
    table = pd.DataFrame(gravity["coefficients"]).iloc[1:]
    labels = {"logGdpPerCapita": "log GDP per capita", "logPopulation": "log population", "logDistanceKm": "log distance from UK", "internetUsersPct": "internet users (%)"}
    figure, axis = newFigure(7.5, 3.8)
    positions = np.arange(len(table))
    axis.errorbar(table["estimate"], positions, xerr=[table["estimate"] - table["ciLow"], table["ciHigh"] - table["estimate"]], fmt="o", color=BLUE, ecolor=MUTED,
                  elinewidth=1.5, markersize=7)
    axis.axvline(0, color=ORANGE, linestyle="--", linewidth=1.5)
    axis.set_yticks(positions, [labels[term] for term in table["term"]])
    axis.set_xlabel("Coefficient on log 2011 revenue (95% CI)")
    axis.set_title(f"Cross-country regression (n = {gravity['n']} export countries, adj. R² = {gravity['adjRSquared']:.2f})")
    significant = [labels[term] for term, p in zip(table["term"], table["pValue"]) if p < 0.05]
    saveFigure(figure, "geo_gravity_regression", "Geography", "Gravity-style regression of country revenue",
               f"With one row per export country, {', '.join(significant) if significant else 'no indicator'} is significant at 5%. Adjusted R² is {gravity['adjRSquared']:.2f}: "
               "macro indicators explain part of which countries buy, but most variation reflects which individual importers the retailer happens to have.",
               "Distance and market size set a ceiling on export potential; actual revenue depends on winning specific trade customers.")


def clusterInput(panel: pd.DataFrame, sales: pd.DataFrame, orders: pd.DataFrame, context: pd.DataFrame) -> pd.DataFrame:
    # Nine market measures per country for clustering; missing context is filled with the median market
    countries = panel["iso3"].unique()
    frame = pd.DataFrame(index=countries)
    known = orders.loc[orders["iso3"].isin(countries)]
    frame["logRevenue"] = np.log(sales.loc[sales["iso3"].isin(countries)].groupby("iso3")["revenue"].sum())
    frame["logCustomers"] = np.log(known.groupby("iso3")["customerId"].nunique())
    frame["logAvgOrderValue"] = np.log(known.groupby("iso3")["revenue"].mean())
    perCustomer = known.groupby(["iso3", "customerId"])["invoice"].nunique()
    frame["repeatRate"] = (perCustomer >= 2).groupby("iso3").mean()
    first = sales.loc[(sales["invoiceDate"] >= "2010-01-01") & (sales["invoiceDate"] < "2010-12-01")].groupby("iso3")["revenue"].sum()
    second = sales.loc[(sales["invoiceDate"] >= "2011-01-01") & (sales["invoiceDate"] < "2011-12-01")].groupby("iso3")["revenue"].sum()
    frame["revenueGrowth"] = np.log1p(second.reindex(countries).fillna(0)) - np.log1p(first.reindex(countries).fillna(0))
    base = context.loc[context["indicatorYear"] == 2010].set_index("iso3")
    frame = frame.join(base[["logGdpPerCapita", "internetUsersPct", "logDistanceKm"]])
    return frame.fillna(frame.median())


def plotMarketClusters(frame: pd.DataFrame, info: dict) -> pd.DataFrame:
    names = countryReference().dropna(subset=["iso3"]).set_index("iso3")["countryName"]
    profile = frame.groupby("cluster").agg(countries=("pc1", "size"), logRevenue=("logRevenue", "mean"), repeatRate=("repeatRate", "mean"),
                                           revenueGrowth=("revenueGrowth", "mean"), logGdpPerCapita=("logGdpPerCapita", "mean"), logDistanceKm=("logDistanceKm", "mean"))
    profile["members"] = frame.groupby("cluster").apply(lambda group: ", ".join(sorted(names.get(iso, iso) for iso in group.index)), include_groups=False)
    revenueRank = profile["logRevenue"].rank(ascending=False)
    profile["label"] = [("Established" if rank == 1 else "Developing") + (" nearby" if distance < profile["logDistanceKm"].median() else " distant") + " markets"
                        for rank, distance in zip(revenueRank, profile["logDistanceKm"])]
    profile["label"] = profile["label"] + " (" + profile.index.astype(str) + ")"
    figure, axis = newFigure(9, 6.5)
    for cluster in sorted(frame["cluster"].unique()):
        group = frame.loc[frame["cluster"] == cluster]
        axis.scatter(group["pc1"], group["pc2"], s=60, color=CATEGORICAL[cluster], edgecolor="#fcfcfb", linewidth=1.5, label=profile.loc[cluster, "label"], zorder=3)
        for iso, row in group.iterrows():
            axis.annotate(iso, (row["pc1"], row["pc2"]), xytext=(4, 3), textcoords="offset points", fontsize=8, color=INK_SECONDARY)
    loadings = pd.DataFrame(info["loadings"]).set_index("feature")
    scale = np.abs(frame[["pc1", "pc2"]]).max().max() * 0.8
    for feature, (x, y) in loadings.iterrows():
        axis.annotate("", xy=(x * scale, y * scale), xytext=(0, 0), arrowprops={"arrowstyle": "->", "color": MUTED, "linewidth": 1})
        axis.text(x * scale * 1.08, y * scale * 1.08, feature, fontsize=7.5, color=MUTED)
    axis.set_xlabel(f"PC1 ({info['explainedVariance'][0]:.0%})")
    axis.set_ylabel(f"PC2 ({info['explainedVariance'][1]:.0%})")
    axis.legend(loc="best", fontsize=8)
    axis.set_title(f"Export markets: PCA biplot with K-Means clusters (k = {info['chosenK']})")
    saveFigure(figure, "geo_market_clusters", "Geography", "Market clustering (PCA biplot)",
               f"K-Means on nine standardized market measures picks k = {info['chosenK']} by silhouette ({info['silhouetteByK'][str(info['chosenK'])]:.2f}). "
               "Arrows show how each measure loads on the two components; established European markets separate from small, distant ones.",
               "Market clusters suggest different playbooks: deepen accounts in established markets, test demand cautiously in distant ones.")
    return profile


def countryCategoryScreen(sales: pd.DataFrame, orders: pd.DataFrame, comtrade: pd.DataFrame, minCustomers: int) -> pd.DataFrame:
    # Demonstrated demand (observed sales, growth, buyers) vs speculative potential (UK-sourced imports in mapped HS chapters).
    homeIso = loadConfig("datasets")["geography"]["homeCountryIso3"]
    export = sales.loc[sales["iso3"].notna() & (sales["iso3"] != homeIso) & sales["hasCustomer"]]
    window2010 = export.loc[(export["invoiceDate"] >= "2010-01-01") & (export["invoiceDate"] < "2010-12-01")]
    window2011 = export.loc[(export["invoiceDate"] >= "2011-01-01") & (export["invoiceDate"] < "2011-12-01")]
    grouped = window2011.groupby(["iso3", "category"]).agg(revenue2011=("revenue", "sum"), buyers2011=("customerId", "nunique"))
    grouped = grouped.join(window2010.groupby(["iso3", "category"])["revenue"].sum().rename("revenue2010"), how="outer").fillna(0)
    countryTotal = grouped.groupby("iso3")["revenue2011"].transform("sum")
    overallShare = window2011.groupby("category")["revenue"].sum() / window2011["revenue"].sum()
    grouped = grouped.reset_index()
    grouped["shareIndex"] = 100 * (grouped["revenue2011"] / countryTotal.to_numpy()) / grouped["category"].map(overallShare)
    grouped["growthLog"] = np.log1p(grouped["revenue2011"]) - np.log1p(grouped["revenue2010"])
    chapters = categoryChapters()
    imports = comtrade.loc[(comtrade["partner"] == "UK") & (comtrade["year"] == 2010)]
    confidence = categoryHsTable().set_index("category")["mappingConfidence"]
    grouped["ukImportsMappedUsd2010"] = [imports.loc[(imports["iso3"] == iso) & imports["hsChapter"].isin(chapters.get(category, [])), "importsUsd"].sum()
                                         if chapters.get(category) else np.nan for iso, category in zip(grouped["iso3"], grouped["category"])]
    grouped["hsMappingConfidence"] = grouped["category"].map(confidence).fillna("none")
    countryCustomers = orders.groupby("iso3")["customerId"].nunique()
    grouped["countryCustomers"] = grouped["iso3"].map(countryCustomers)
    grouped["evidenceType"] = np.where((grouped["buyers2011"] >= minCustomers) & (grouped["revenue2011"] > 0), "demonstrated", "speculative")
    return grouped


def plotDemandTrends(panel: pd.DataFrame) -> None:
    totals = panel.groupby("iso3")["revenue"].sum().sort_values(ascending=False)
    top = totals.index[:8]
    names = countryReference().dropna(subset=["iso3"]).set_index("iso3")["countryName"]
    figure, axes = newFigure(13, 5.5, ncols=4, nrows=2, sharex=True)
    for axis, iso in zip(axes.ravel(), top):
        series = panel.loc[panel["iso3"] == iso].sort_values("period")
        axis.bar(series["periodStart"].dt.strftime("%b %y"), series["revenue"], color=[ORANGE if month == 9 else BLUE for month in series["periodStart"].dt.month], width=0.7)
        axis.set_title(names.get(iso, iso), fontsize=10)
        axis.yaxis.set_major_formatter(FuncFormatter(lambda value, _: formatUsd(value)))
        axis.tick_params(axis="x", rotation=60, labelsize=7)
    figure.suptitle("Quarterly revenue, top 8 export markets (orange = Sep-Nov peak quarter)", x=0.01, ha="left", fontweight="bold")
    saveFigure(figure, "geo_demand_trends", "Geography", "Demand trends in the largest export markets",
               "Most large export markets show the same autumn peak as the UK, but quarter-to-quarter swings are large because a handful of importers place most orders.",
               "Country forecasts need wide uncertainty bands; one lost or won account changes a market's quarter.")


def plotForecast(forecast: pd.DataFrame) -> None:
    names = countryReference().dropna(subset=["iso3"]).set_index("iso3")["countryName"]
    top = forecast.sort_values("forecastRevenue", ascending=False).head(15).iloc[::-1]
    figure, axis = newFigure(9, 5.5)
    positions = np.arange(len(top))
    axis.errorbar(top["forecastRevenue"], positions, xerr=[top["forecastRevenue"] - top["forecastLow80"], top["forecastHigh80"] - top["forecastRevenue"]],
                  fmt="o", color=BLUE, ecolor=MUTED, elinewidth=2, markersize=7, label="Forecast with 80% interval")
    axis.scatter(top["sameSeasonLastYearRevenue"], positions, color=ORANGE, marker="D", s=30, label="Same quarter a year earlier", zorder=3)
    axis.set_yticks(positions, [names.get(iso, iso) for iso in top["iso3"]])
    axis.set_xscale("log")
    axis.xaxis.set_major_formatter(FuncFormatter(lambda value, _: formatUsd(value)))
    axis.legend(loc="lower right")
    axis.set_title("Forecast revenue, Dec 2011 - Feb 2012 (top 15 export markets)")
    saveFigure(figure, "geo_forecast_next_quarter", "Geography", "Next-quarter country demand forecast",
               f"Forecasts use {forecast['forecastModel'].iloc[0]}; 80% intervals come from test-period residuals and span roughly a factor of "
               f"{np.median(top['forecastHigh80'] / top['forecastRevenue'].clip(lower=1)):.1f} above to {np.median(top['forecastRevenue'] / top['forecastLow80'].clip(lower=1)):.1f} below the point forecast.",
               "Forecast ranges, not point values, should drive market prioritization; narrow-interval markets are safer bets.")


def run() -> dict:
    settings = loadConfig("models")["geographic"]
    panel = buildMarketPanel(settings)
    saveFrame(panel, "features", "marketPanel")
    saveTable(panel, "geo_market_panel")
    sales, orders = loadFrame("processed", "salesLines"), loadFrame("processed", "customerOrders")
    context = loadFrame("features", "countryYearContext")
    crossSection = crossSectionFrame(sales, orders, context)
    clusterFrame = clusterInput(panel, sales, orders, context)

    writeInput(panel, "market_panel.csv")
    (R_INPUTS / "market_feature_sets.json").write_text(json.dumps(MARKET_FEATURE_SETS, indent=2), encoding="utf-8")
    writeInput(crossSection.reset_index(), "market_cross_section.csv")
    writeInput(clusterFrame.rename_axis("iso3").reset_index(), "market_cluster_input.csv")
    runR("marketModels.R")
    fitted = result("geographic", "summary")

    table = pd.read_csv(PATHS["tables"] / "geo_external_ablation.csv")
    table.attrs["countries"] = fitted["countries"]
    plotAblation(table)
    plotDemandTrends(panel)
    plotGravity(fitted["gravity"]["gravity"])
    saveTable(crossSection, "geo_country_cross_section", index=True)

    clusters = clusterFrame.join(resultFrame("geographic", "clusters").set_index("iso3"))
    clusterProfile = plotMarketClusters(clusters, fitted["clusters"])
    saveTable(clusters, "geo_market_clusters", index=True)
    saveTable(clusterProfile, "geo_market_cluster_profiles", index=True)

    latest = panel.loc[panel["period"] == panel["period"].max()]
    forecast = latest.merge(resultFrame("geographic", "forecast"), on="iso3")
    forecast["sameSeasonLastYearRevenue"] = np.expm1(forecast["sameSeasonLastYearLogRevenue"])
    plotForecast(forecast)
    saveFrame(forecast, "features", "marketForecast")
    saveTable(forecast[["iso3", "forecastRevenue", "forecastLow80", "forecastHigh80", "sameSeasonLastYearRevenue", "forecastModel"]], "geo_forecast_next_quarter")
    screen = countryCategoryScreen(sales, orders, loadFrame("external", "comtradeTidy"), settings["minCustomersForModel"])
    saveFrame(screen, "features", "countryCategoryScreen")
    saveTable(screen, "geo_country_category_screen")

    clusterInfo = fitted["clusters"]
    summary = {
        "ablation": table.to_dict(orient="records"), "trainRows": fitted["trainRows"], "testRows": fitted["testRows"],
        "testPeriods": fitted["testPeriods"], "countries": fitted["countries"], "gravity": fitted["gravity"],
        "clusters": {"chosenK": clusterInfo["chosenK"], "silhouetteByK": {int(k): v for k, v in clusterInfo["silhouetteByK"].items()},
                     "explainedVariance": clusterInfo["explainedVariance"], "profiles": clusterProfile.reset_index().to_dict(orient="records")},
        "forecastModel": forecast["forecastModel"].iloc[0],
    }
    saveJson(summary, "metrics", "geographic")
    return summary


if __name__ == "__main__":
    run()
