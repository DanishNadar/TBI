# Geographic market intelligence: demand forecasting with an external-data ablation, cross-country regression, market clustering, and country-category opportunity screening. All country models use one row per country (or country-period). National indicators describe markets, never individual customers.

from __future__ import annotations

import warnings

import joblib
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter
from pygam import LinearGAM, l, s
from scipy import stats
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Lasso, LinearRegression, Ridge
from sklearn.metrics import silhouette_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from opportunityEngine.config import PATHS, loadConfig, loadFrame, randomSeed, saveFrame, saveJson, saveTable
from opportunityEngine.data.countries import countryReference
from opportunityEngine.data.productCategories import categoryChapters, categoryHsTable
from opportunityEngine.evaluation.ols import fitOls
from opportunityEngine.features.marketFeatures import MARKET_FEATURE_SETS, buildMarketPanel
from opportunityEngine.visualization.style import BLUE, CATEGORICAL, INK_SECONDARY, MUTED, ORANGE, formatPounds, newFigure, saveFigure

FAMILY_LABELS = {"ols": "Multiple regression", "ridge": "Ridge", "lasso": "Lasso", "randomForest": "Random forest", "gam": "GAM (splines)"}
SET_LABELS = {"historicalBaseline": "Historical baseline (seasonal naive)", "transactionOnly": "Transactions only", "transactionWorldBank": "+ World Bank",
              "transactionComtrade": "+ UN Comtrade", "combined": "Combined"}


class GamRegressor:
    # pygam LinearGAM with smoothing splines on the three lagged-demand terms and linear terms elsewhere.

    def __init__(self, lam: float = 1.0):
        self.lam = lam

    def fit(self, frame: np.ndarray, target: np.ndarray):
        self.scaler = StandardScaler().fit(frame)
        scaled = self.scaler.transform(frame)
        terms = s(0, n_splines=6, lam=self.lam) + s(1, n_splines=6, lam=self.lam) + s(2, n_splines=6, lam=self.lam)
        for index in range(3, scaled.shape[1]):
            terms += l(index, lam=self.lam)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            self.model = LinearGAM(terms).fit(scaled, target)
        return self

    def predict(self, frame: np.ndarray) -> np.ndarray:
        return self.model.predict(self.scaler.transform(frame))


def familyCandidates(family: str, settings: dict, seed: int) -> list[tuple[dict, object]]:
    alphas = settings["alphas"]
    if family == "ols":
        return [({}, make_pipeline(StandardScaler(), LinearRegression()))]
    if family == "ridge":
        return [({"alpha": alpha}, make_pipeline(StandardScaler(), Ridge(alpha=alpha))) for alpha in alphas]
    if family == "lasso":
        return [({"alpha": alpha / 100}, make_pipeline(StandardScaler(), Lasso(alpha=alpha / 100, max_iter=50000))) for alpha in alphas]
    if family == "randomForest":
        return [({"min_samples_leaf": leaf}, RandomForestRegressor(n_estimators=400, min_samples_leaf=leaf, max_features=0.5, random_state=seed)) for leaf in (2, 5)]
    if family == "gam":
        return [({"lam": lam}, GamRegressor(lam)) for lam in (0.6, 6.0, 60.0)]
    raise ValueError(family)


def expandingWindowSelect(family: str, rows: pd.DataFrame, columns: list[str], settings: dict, seed: int) -> dict:
    # Time-series CV inside training: fit on earlier periods, validate on the next one.
    periods = sorted(rows["period"].unique())
    folds = [(periods[:index], periods[index]) for index in range(2, len(periods))]
    best, bestError = {}, np.inf
    for params, _ in familyCandidates(family, settings, seed):
        errors = []
        for trainPeriods, validPeriod in folds:
            model = dict((str(p), m) for p, m in familyCandidates(family, settings, seed))[str(params)]
            train, valid = rows.loc[rows["period"].isin(trainPeriods)], rows.loc[rows["period"] == validPeriod]
            model.fit(train[columns].to_numpy(), train["targetLogRevenue"].to_numpy())
            errors.append(np.mean(np.abs(model.predict(valid[columns].to_numpy()) - valid["targetLogRevenue"].to_numpy())))
        if np.mean(errors) < bestError:
            best, bestError = params, float(np.mean(errors))
    return {"params": best, "cvMae": bestError}


def runAblation(panel: pd.DataFrame, settings: dict) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    seed = randomSeed()
    modelRows = panel.dropna(subset=["targetLogRevenue", "logRevenuePrev"])
    lastFeaturePeriod = int(modelRows["period"].max())
    testPeriods = list(range(lastFeaturePeriod - settings["testPeriods"] + 1, lastFeaturePeriod + 1))
    train, test = modelRows.loc[~modelRows["period"].isin(testPeriods)], modelRows.loc[modelRows["period"].isin(testPeriods)]
    predictions = test[["iso3", "period", "targetLogRevenue", "targetRevenue"]].copy()
    baseline = test["sameSeasonLastYearLogRevenue"].fillna(test["logRevenue"]).to_numpy()
    predictions["historicalBaseline"] = baseline
    rows, fitted = [], {}
    for featureSet, columns in MARKET_FEATURE_SETS.items():
        for family in FAMILY_LABELS:
            choice = expandingWindowSelect(family, train, columns, settings, seed)
            model = dict((str(p), m) for p, m in familyCandidates(family, settings, seed))[str(choice["params"])]
            model.fit(train[columns].to_numpy(), train["targetLogRevenue"].to_numpy())
            predicted = model.predict(test[columns].to_numpy())
            key = f"{featureSet}|{family}"
            predictions[key] = predicted
            fitted[key] = {"model": model, "columns": columns, "params": choice["params"], "cvMae": choice["cvMae"]}
    actual = test["targetLogRevenue"].to_numpy()
    groups = test["iso3"].to_numpy()
    generator = np.random.default_rng(seed)
    countries = np.unique(groups)
    draws = [np.concatenate([np.flatnonzero(groups == country) for country in generator.choice(countries, len(countries))]) for _ in range(500)]
    baselineErrors = np.abs(actual - baseline)
    for key in ["historicalBaseline"] + [column for column in predictions.columns if "|" in column]:
        errors = np.abs(actual - predictions[key].to_numpy())
        featureSet, family = (key.split("|") + [""])[:2]
        comparison = np.abs(actual - predictions[f"transactionOnly|{family}"].to_numpy()) if family else baselineErrors
        maeDraws = [errors[index].mean() for index in draws]
        differenceDraws = [errors[index].mean() - comparison[index].mean() for index in draws]
        wilcoxonP = stats.wilcoxon(errors, comparison).pvalue if family and featureSet != "transactionOnly" else np.nan
        rows.append({
            "key": key, "featureSet": featureSet, "family": family or "baseline",
            "label": SET_LABELS[featureSet] + (f" · {FAMILY_LABELS[family]}" if family else ""),
            "maeLog": errors.mean(), "maeLogCiLow": np.quantile(maeDraws, 0.025), "maeLogCiHigh": np.quantile(maeDraws, 0.975),
            "rmseLog": np.sqrt(np.mean(errors ** 2)),
            "maePounds": np.mean(np.abs(np.expm1(actual) - np.expm1(predictions[key].to_numpy()))),
            "diffVsTransactionOnly": np.mean(differenceDraws) if family else np.nan,
            "diffCiLow": np.quantile(differenceDraws, 0.025) if family else np.nan, "diffCiHigh": np.quantile(differenceDraws, 0.975) if family else np.nan,
            "wilcoxonPVsTransactionOnly": wilcoxonP,
            "cvMae": fitted[key]["cvMae"] if family else np.nan, "params": str(fitted[key]["params"]) if family else "",
        })
    table = pd.DataFrame(rows).sort_values("maeLog")
    info = {"trainRows": len(train), "testRows": len(test), "testPeriods": testPeriods, "countries": int(modelRows["iso3"].nunique()), "fitted": fitted}
    return table, predictions, info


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


def crossSectionRegression(sales: pd.DataFrame, orders: pd.DataFrame, context: pd.DataFrame) -> dict:
    # Gravity-style model: log 2011 revenue (Jan-Nov) ~ log GDP per capita + log population + log distance + internet use.
    homeIso = loadConfig("datasets")["geography"]["homeCountryIso3"]
    window = sales.loc[(sales["invoiceDate"] >= "2011-01-01") & (sales["invoiceDate"] < "2011-12-01") & sales["iso3"].notna() & (sales["iso3"] != homeIso)]
    countries = window.groupby("iso3").agg(revenue=("revenue", "sum")).join(orders.groupby("iso3")["customerId"].nunique().rename("customers"))
    countries["logRevenue2011"] = np.log(countries["revenue"])
    countries["logCustomers"] = np.log(countries["customers"])
    base = context.loc[context["indicatorYear"] == 2010].set_index("iso3")
    countries = countries.join(base[["logGdpPerCapita", "logPopulation", "logDistanceKm", "internetUsersPct", "logUkImportsMappedPc"]])
    gravity = fitOls(countries, "logRevenue2011", ["logGdpPerCapita", "logPopulation", "logDistanceKm", "internetUsersPct"])
    withTrade = fitOls(countries, "logRevenue2011", ["logGdpPerCapita", "logPopulation", "logDistanceKm", "internetUsersPct", "logUkImportsMappedPc"])
    perCustomer = fitOls(countries.assign(logRevenuePerCustomer=countries["logRevenue2011"] - countries["logCustomers"]), "logRevenuePerCustomer",
                         ["logGdpPerCapita", "logDistanceKm"])
    return {"countries": countries, "gravity": gravity, "withTrade": withTrade, "perCustomer": perCustomer}


def plotGravity(result: dict) -> None:
    table = result["gravity"]["coefficients"].iloc[1:]
    labels = {"logGdpPerCapita": "log GDP per capita", "logPopulation": "log population", "logDistanceKm": "log distance from UK", "internetUsersPct": "internet users (%)"}
    figure, axis = newFigure(7.5, 3.8)
    positions = np.arange(len(table))
    axis.errorbar(table["estimate"], positions, xerr=[table["estimate"] - table["ciLow"], table["ciHigh"] - table["estimate"]], fmt="o", color=BLUE, ecolor=MUTED,
                  elinewidth=1.5, markersize=7)
    axis.axvline(0, color=ORANGE, linestyle="--", linewidth=1.5)
    axis.set_yticks(positions, [labels[term] for term in table["term"]])
    axis.set_xlabel("Coefficient on log 2011 revenue (95% CI)")
    gravity = result["gravity"]
    axis.set_title(f"Cross-country regression (n = {gravity['n']} export countries, adj. R² = {gravity['adjRSquared']:.2f})")
    significant = [labels[term] for term, p in zip(table["term"], table["pValue"]) if p < 0.05]
    saveFigure(figure, "geo_gravity_regression", "Geography", "Gravity-style regression of country revenue",
               f"With one row per export country, {', '.join(significant) if significant else 'no indicator'} is significant at 5%. Adjusted R² is {gravity['adjRSquared']:.2f}: "
               "macro indicators explain part of which countries buy, but most variation reflects which individual importers the retailer happens to have.",
               "Distance and market size set a ceiling on export potential; actual revenue depends on winning specific trade customers.")


def clusterMarkets(panel: pd.DataFrame, sales: pd.DataFrame, orders: pd.DataFrame, context: pd.DataFrame, seed: int) -> tuple[pd.DataFrame, dict]:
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
    frame = frame.fillna(frame.median())
    scaled = StandardScaler().fit_transform(frame)
    pca = PCA(random_state=seed).fit(scaled)
    projection = pca.transform(scaled)
    scores = {k: silhouette_score(scaled, KMeans(k, n_init=20, random_state=seed).fit_predict(scaled)) for k in range(2, 7)}
    chosen = max(scores, key=scores.get)
    labels = KMeans(chosen, n_init=20, random_state=seed).fit_predict(scaled)
    frame["cluster"] = labels
    frame["pc1"], frame["pc2"] = projection[:, 0], projection[:, 1]
    loadings = pd.DataFrame(pca.components_[:2].T, index=frame.columns[:len(pca.components_)], columns=["PC1", "PC2"])
    return frame, {"silhouetteByK": scores, "chosenK": chosen, "explainedVariance": pca.explained_variance_ratio_[:4].round(3).tolist(), "loadings": loadings}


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
    loadings = info["loadings"]
    scale = np.abs(frame[["pc1", "pc2"]]).max().max() * 0.8
    for feature, (x, y) in loadings.iterrows():
        axis.annotate("", xy=(x * scale, y * scale), xytext=(0, 0), arrowprops={"arrowstyle": "->", "color": MUTED, "linewidth": 1})
        axis.text(x * scale * 1.08, y * scale * 1.08, feature, fontsize=7.5, color=MUTED)
    axis.set_xlabel(f"PC1 ({info['explainedVariance'][0]:.0%})")
    axis.set_ylabel(f"PC2 ({info['explainedVariance'][1]:.0%})")
    axis.legend(loc="best", fontsize=8)
    axis.set_title(f"Export markets: PCA biplot with K-Means clusters (k = {info['chosenK']})")
    saveFigure(figure, "geo_market_clusters", "Geography", "Market clustering (PCA biplot)",
               f"K-Means on nine standardized market measures picks k = {info['chosenK']} by silhouette ({info['silhouetteByK'][info['chosenK']]:.2f}). "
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
        axis.yaxis.set_major_formatter(FuncFormatter(lambda value, _: formatPounds(value)))
        axis.tick_params(axis="x", rotation=60, labelsize=7)
    figure.suptitle("Quarterly revenue, top 8 export markets (orange = Sep-Nov peak quarter)", x=0.01, ha="left", fontweight="bold")
    saveFigure(figure, "geo_demand_trends", "Geography", "Demand trends in the largest export markets",
               "Most large export markets show the same autumn peak as the UK, but quarter-to-quarter swings are large because a handful of importers place most orders.",
               "Country forecasts need wide uncertainty bands; one lost or won account changes a market's quarter.")


def forecastNextPeriod(panel: pd.DataFrame, table: pd.DataFrame, predictions: pd.DataFrame, info: dict, settings: dict) -> pd.DataFrame:
    # Refit the best learned configuration on every labelled row and forecast the quarter after the data.
    learned = table.loc[table["family"] != "baseline"].iloc[0]
    featureSet, family = learned["key"].split("|")
    columns = MARKET_FEATURE_SETS[featureSet]
    rows = panel.dropna(subset=["targetLogRevenue", "logRevenuePrev"])
    model = dict((str(p), m) for p, m in familyCandidates(family, settings, randomSeed()))[learned["params"]]
    model.fit(rows[columns].to_numpy(), rows["targetLogRevenue"].to_numpy())
    latest = panel.loc[panel["period"] == panel["period"].max()].copy()
    latest["forecastLogRevenue"] = model.predict(latest[columns].to_numpy())
    residuals = predictions["targetLogRevenue"] - predictions[learned["key"]]
    low, high = np.quantile(residuals, [0.1, 0.9])
    latest["forecastRevenue"] = np.expm1(latest["forecastLogRevenue"]).clip(lower=0)
    latest["forecastLow80"] = np.expm1(latest["forecastLogRevenue"] + low).clip(lower=0)
    latest["forecastHigh80"] = np.expm1(latest["forecastLogRevenue"] + high).clip(lower=0)
    latest["sameSeasonLastYearRevenue"] = np.expm1(latest["sameSeasonLastYearLogRevenue"])
    latest["forecastModel"] = learned["label"]
    joblib.dump({"model": model, "features": columns, "featureSet": featureSet, "family": family, "residualQuantiles": [float(low), float(high)]},
                PATHS["models"] / "market_demand_forecast.joblib")
    return latest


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
    axis.xaxis.set_major_formatter(FuncFormatter(lambda value, _: formatPounds(value)))
    axis.legend(loc="lower right")
    axis.set_title("Forecast revenue, Dec 2011 - Feb 2012 (top 15 export markets)")
    saveFigure(figure, "geo_forecast_next_quarter", "Geography", "Next-quarter country demand forecast",
               f"Forecasts use {forecast['forecastModel'].iloc[0]}; 80% intervals come from test-period residuals and span roughly a factor of "
               f"{np.median(top['forecastHigh80'] / top['forecastRevenue'].clip(lower=1)):.1f} above to {np.median(top['forecastRevenue'] / top['forecastLow80'].clip(lower=1)):.1f} below the point forecast.",
               "Forecast ranges, not point values, should drive market prioritization; narrow-interval markets are safer bets.")


def run() -> dict:
    settings = loadConfig("models")["geographic"]
    seed = randomSeed()
    panel = buildMarketPanel(settings)
    saveFrame(panel, "features", "marketPanel")
    saveTable(panel, "geo_market_panel")
    sales, orders = loadFrame("processed", "salesLines"), loadFrame("processed", "customerOrders")
    context = loadFrame("features", "countryYearContext")

    table, predictions, info = runAblation(panel, settings)
    table.attrs["countries"] = info["countries"]
    saveTable(table, "geo_external_ablation")
    saveTable(predictions, "geo_ablation_test_predictions")
    plotAblation(table)
    plotDemandTrends(panel)

    regression = crossSectionRegression(sales, orders, context)
    plotGravity(regression)
    saveTable(regression["gravity"]["coefficients"], "geo_gravity_ols")
    saveTable(regression["withTrade"]["coefficients"], "geo_gravity_ols_with_trade")
    saveTable(regression["countries"], "geo_country_cross_section", index=True)

    clusters, clusterInfo = clusterMarkets(panel, sales, orders, context, seed)
    clusterProfile = plotMarketClusters(clusters, clusterInfo)
    saveTable(clusters, "geo_market_clusters", index=True)
    saveTable(clusterProfile, "geo_market_cluster_profiles", index=True)

    forecast = forecastNextPeriod(panel, table, predictions, info, settings)
    plotForecast(forecast)
    saveFrame(forecast, "features", "marketForecast")
    saveTable(forecast[["iso3", "forecastRevenue", "forecastLow80", "forecastHigh80", "sameSeasonLastYearRevenue", "forecastModel"]], "geo_forecast_next_quarter")
    screen = countryCategoryScreen(sales, orders, loadFrame("external", "comtradeTidy"), settings["minCustomersForModel"])
    saveFrame(screen, "features", "countryCategoryScreen")
    saveTable(screen, "geo_country_category_screen")

    summary = {
        "ablation": table.drop(columns=[]).to_dict(orient="records"), "trainRows": info["trainRows"], "testRows": info["testRows"],
        "testPeriods": info["testPeriods"], "countries": info["countries"],
        "gravity": {name: {"n": result["n"], "rSquared": result["rSquared"], "adjRSquared": result["adjRSquared"], "fPValue": result["fPValue"],
                           "shapiroP": result["shapiroP"], "coefficients": result["coefficients"].to_dict(orient="records")}
                    for name, result in regression.items() if name != "countries"},
        "clusters": {"chosenK": clusterInfo["chosenK"], "silhouetteByK": clusterInfo["silhouetteByK"], "explainedVariance": clusterInfo["explainedVariance"],
                     "profiles": clusterProfile.reset_index().to_dict(orient="records")},
        "forecastModel": forecast["forecastModel"].iloc[0],
    }
    saveJson(summary, "metrics", "geographic")
    print(table[["label", "maeLog", "maeLogCiLow", "maeLogCiHigh", "diffVsTransactionOnly", "diffCiLow", "diffCiHigh", "wilcoxonPVsTransactionOnly"]].to_string())
    return summary


if __name__ == "__main__":
    # Run through the canonical module path so pickled objects reference it, not __main__
    import importlib

    importlib.import_module("opportunityEngine.models.geographic.marketModels").run()
