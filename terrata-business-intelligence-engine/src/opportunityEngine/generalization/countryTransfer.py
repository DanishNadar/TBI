# Can the retailer's country patterns plus World Bank context say anything about countries the models never saw? Four tests: which of the
# world's countries became markets at all (presence), leave-one-country-out market size and behaviour, scoring of countries outside the
# dataset checked against UK export flows, and whether a customer model trained on UK buyers works on foreign buyers.

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LinearRegression, LogisticRegression, Ridge
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import RepeatedStratifiedKFold
from sklearn.neighbors import KNeighborsRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from opportunityEngine.config import loadFrame, randomSeed
from opportunityEngine.evaluation.ols import fitOls
from opportunityEngine.features.customerFeatures import featureColumns
from opportunityEngine.generalization import sources

# Each block adds one theory of why a country buys from a UK gift wholesaler
THEORY_BLOCKS: dict[str, list[str]] = {
    "distance": ["logDistanceKm"],
    "gravity": ["logGdpPerCapita", "logPopulation", "logDistanceKm"],
    "gravity + Linder": ["logGdpPerCapita", "logPopulation", "logDistanceKm", "incomeGapToUk"],
    "gravity + digital": ["logGdpPerCapita", "logPopulation", "logDistanceKm", "internetUsersPct"],
    "gravity + proximity": ["logGdpPerCapita", "logPopulation", "logDistanceKm", "euMember", "englishOfficial"],
    "all theories": ["logGdpPerCapita", "logPopulation", "logDistanceKm", "incomeGapToUk", "internetUsersPct", "euMember", "englishOfficial", "landlocked"],
}
THEORY_NOTES = {
    "distance": "trade falls with distance (the simplest gravity term)",
    "gravity": "Tinbergen gravity: market size (population), purchasing power (GDP per capita), and trade cost (distance)",
    "gravity + Linder": "Linder hypothesis: countries with income close to the UK's share its taste for this kind of product",
    "gravity + digital": "an online wholesaler needs online buyers: internet adoption",
    "gravity + proximity": "institutional and cultural proximity: EU single market and English as an official language",
    "all theories": "every block together",
}


def worldFrame() -> pd.DataFrame:
    # One row per World Bank country: 2010 context, distance from London, proximity flags, and what the retailer saw there
    countries = sources.worldCountries()
    indicators = sources.worldIndicators()
    wide = indicators.loc[indicators["year"] == 2010].pivot_table(index="iso3", columns="variable", values="value")
    frame = countries.merge(wide, left_on="iso3", right_index=True, how="left").merge(sources.countryFacts(), on="iso3", how="left")
    london = frame.loc[frame["iso3"] == "GBR"].iloc[0]
    frame["logDistanceKm"] = np.log(np.maximum(sources.haversineKm(london["capitalLng"], london["capitalLat"], frame["capitalLng"], frame["capitalLat"]), 50.0))
    frame["logGdpPerCapita"] = np.log(frame["gdpPerCapitaUsd"])
    frame["logPopulation"] = np.log(frame["population"])
    frame["incomeGapToUk"] = (frame["logGdpPerCapita"] - frame.loc[frame["iso3"] == "GBR", "logGdpPerCapita"].iloc[0]).abs()
    frame["euMember"] = frame["iso3"].isin(sources.EU_2010).astype(int)
    frame["englishOfficial"] = frame["english"].fillna(0).astype(int)
    frame["landlocked"] = frame["landlocked"].fillna(False).astype(int)
    # Internet adoption is missing for a few small economies; the regional median keeps them in the sample, and a flag records it
    frame["internetImputed"] = frame["internetUsersPct"].isna().astype(int)
    frame["internetUsersPct"] = frame["internetUsersPct"].fillna(frame.groupby("region")["internetUsersPct"].transform("median"))
    retailer = retailerByCountry()
    frame = frame.merge(retailer, on="iso3", how="left")
    # A market is any country with sales lines, identified customer or not (Hong Kong and Bermuda only have anonymous orders)
    sold = set(loadFrame("processed", "salesLines")["iso3"].dropna().unique())
    frame["present"] = frame["iso3"].isin(sold).astype(int)
    frame = frame.loc[frame["iso3"] != "GBR"]
    return frame.dropna(subset=["logGdpPerCapita", "logPopulation", "logDistanceKm"]).reset_index(drop=True)


def retailerByCountry() -> pd.DataFrame:
    orders = loadFrame("processed", "customerOrders")
    perCustomer = orders.groupby(["iso3", "customerId"]).agg(orders=("invoice", "nunique"))
    summary = orders.groupby("iso3").agg(revenue=("revenue", "sum"), customers=("customerId", "nunique"), orderCount=("invoice", "nunique"),
                                         medianOrderValue=("revenue", "median"))
    summary["repeatRate"] = perCustomer["orders"].gt(1).groupby("iso3").mean()
    summary["logRevenue"] = np.log(summary["revenue"])
    summary["logCustomers"] = np.log(summary["customers"])
    summary["logMedianOrderValue"] = np.log(summary["medianOrderValue"])
    return summary.reset_index()


def presenceTest(world: pd.DataFrame, seed: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    # Which of ~210 countries ever bought? Repeated stratified 5-fold CV, so every country is scored by a model that never saw it
    labels = world["present"].to_numpy()
    splitter = RepeatedStratifiedKFold(n_splits=5, n_repeats=10, random_state=seed)
    rows, oof = [], {}
    candidates = {**{f"logistic · {name}": (cols, "logistic") for name, cols in THEORY_BLOCKS.items()},
                  "random forest · all theories": (THEORY_BLOCKS["all theories"], "forest")}
    for label, (columns, kind) in candidates.items():
        aucs, aps, scores = [], [], np.zeros(len(world))
        for train, test in splitter.split(world, labels):
            model = (make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=2000)) if kind == "logistic"
                     else RandomForestClassifier(n_estimators=400, min_samples_leaf=3, random_state=seed, n_jobs=1))
            model.fit(world.iloc[train][columns], labels[train])
            probability = model.predict_proba(world.iloc[test][columns])[:, 1]
            scores[test] += probability / 10
            aucs.append(roc_auc_score(labels[test], probability))
            aps.append(average_precision_score(labels[test], probability))
        oof[label] = scores
        rows.append({"model": label, "theory": label.split(" · ")[1], "rocAuc": float(np.mean(aucs)), "rocAucSd": float(np.std(aucs)),
                     "prAuc": float(np.mean(aps)), "baseRate": float(labels.mean()), "countries": int(len(world)), "positives": int(labels.sum())})
    table = pd.DataFrame(rows).sort_values("rocAuc", ascending=False)
    scores = pd.DataFrame({"iso3": world["iso3"], **{f"oof_{k}": v for k, v in oof.items()}})
    return table, scores


def locoModels(seed: int) -> dict:
    return {
        "naive mean": None,
        "OLS": LinearRegression(),
        "ridge": make_pipeline(StandardScaler(), Ridge(alpha=3.0)),
        "random forest": RandomForestRegressor(n_estimators=400, min_samples_leaf=3, random_state=seed, n_jobs=1),
        "nearest markets (k=5)": make_pipeline(StandardScaler(), KNeighborsRegressor(n_neighbors=5, weights="distance")),
    }


def leaveOneCountryOut(data: pd.DataFrame, target: str, columns: list[str], model) -> np.ndarray:
    predictions = np.zeros(len(data))
    for position in range(len(data)):
        train = data.drop(data.index[position])
        if model is None:
            predictions[position] = train[target].mean()
            continue
        model.fit(train[columns], train[target])
        predictions[position] = model.predict(data.iloc[[position]][columns])[0]
    return predictions


def pairedMaeDifference(actual: np.ndarray, first: np.ndarray, second: np.ndarray, seed: int, draws: int = 2000) -> tuple[float, float, float]:
    rng = np.random.default_rng(seed)
    gap = np.abs(actual - first) - np.abs(actual - second)
    boots = [gap[rng.integers(0, len(gap), len(gap))].mean() for _ in range(draws)]
    return float(gap.mean()), float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))


def locoTest(world: pd.DataFrame, seed: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    # Leave-one-country-out among countries the retailer sold to: predict each country only from the others
    targets = {"logRevenue": 1, "logCustomers": 1, "repeatRate": 5, "logMedianOrderValue": 5}
    rows, predictionRows = [], []
    for target, minCustomers in targets.items():
        data = world.loc[world["present"].eq(1) & world["customers"].ge(minCustomers)].reset_index(drop=True)
        actual = data[target].to_numpy()
        naive = leaveOneCountryOut(data, target, [], None)
        for theory, columns in THEORY_BLOCKS.items():
            for name, model in locoModels(seed).items():
                if model is None and theory != "gravity":
                    continue
                predicted = naive if model is None else leaveOneCountryOut(data, target, columns, model)
                diff, low, high = pairedMaeDifference(actual, predicted, naive, seed)
                rows.append({"target": target, "theory": "none" if model is None else theory, "model": name, "countries": len(data),
                             "mae": float(np.mean(np.abs(actual - predicted))), "spearman": float(stats.spearmanr(actual, predicted).statistic) if model is not None else np.nan,
                             "maeDiffVsNaive": diff, "diffCiLow": low, "diffCiHigh": high, "beatsNaive": bool(high < 0)})
                if target == "logRevenue":
                    predictionRows.append(pd.DataFrame({"iso3": data["iso3"], "theory": theory if model is not None else "none", "model": name, "actual": actual, "predicted": predicted}))
    return pd.DataFrame(rows), pd.concat(predictionRows, ignore_index=True)


def worldScores(world: pd.DataFrame, presenceTable: pd.DataFrame, locoTable: pd.DataFrame, seed: int) -> tuple[pd.DataFrame, dict]:
    # Score every country with the best presence and size models, flag extrapolation, and compare unseen countries with UK export flows
    bestPresence = presenceTable.iloc[0]
    presenceColumns = THEORY_BLOCKS[bestPresence["theory"]]
    presenceModel = (make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=2000)) if bestPresence["model"].startswith("logistic")
                     else RandomForestClassifier(n_estimators=400, min_samples_leaf=3, random_state=seed, n_jobs=1))
    presenceModel.fit(world[presenceColumns], world["present"])
    revenueRows = locoTable.loc[(locoTable["target"] == "logRevenue") & (locoTable["model"] != "naive mean")].sort_values("mae")
    bestSize = revenueRows.iloc[0]
    sizeColumns = THEORY_BLOCKS[bestSize["theory"]]
    sizeModel = locoModels(seed)[bestSize["model"]]
    present = world.loc[world["present"].eq(1) & world["logRevenue"].notna()]
    sizeModel.fit(present[sizeColumns], present["logRevenue"])
    scored = world[["iso3", "name", "region", "incomeLevel", "present", "revenue", "customers", *THEORY_BLOCKS["all theories"]]].copy()
    scored["presenceProbability"] = presenceModel.predict_proba(world[presenceColumns])[:, 1]
    scored["predictedLogRevenue"] = sizeModel.predict(world[sizeColumns])
    scored["expectedRevenue"] = scored["presenceProbability"] * np.exp(scored["predictedLogRevenue"])
    # Applicability domain: distance to the nearest training market in standardized feature space, against what training markets show
    scaler = StandardScaler().fit(present[sizeColumns])
    trainSpace = scaler.transform(present[sizeColumns])
    allSpace = scaler.transform(world[sizeColumns])
    gaps = np.sqrt(((allSpace[:, None, :] - trainSpace[None, :, :]) ** 2).sum(axis=2))
    trainGaps = np.sort(np.sqrt(((trainSpace[:, None, :] - trainSpace[None, :, :]) ** 2).sum(axis=2)), axis=1)[:, 1]
    threshold = float(np.percentile(trainGaps, 95))
    nearest = np.where(gaps < 1e-9, np.inf, gaps).min(axis=1)
    scored["nearestMarketDistance"] = nearest
    scored["extrapolation"] = nearest > threshold
    scored["nearestMarket"] = present["iso3"].to_numpy()[np.where(gaps < 1e-9, np.inf, gaps).argmin(axis=1)]
    exports = sources.ukGiftExports()
    scored = scored.merge(exports, on="iso3", how="left")
    scored["logUkGiftExports"] = np.log(scored["ukGiftExports"].where(scored["ukGiftExports"] > 0))
    unseen = scored.loc[scored["present"].eq(0)]
    checked = unseen.dropna(subset=["logUkGiftExports"])
    inDomain = checked.loc[~checked["extrapolation"]]
    rho = stats.spearmanr(checked["expectedRevenue"], checked["logUkGiftExports"]).statistic
    rhoPresence = stats.spearmanr(checked["presenceProbability"], checked["logUkGiftExports"]).statistic
    rhoGravityOnly = stats.spearmanr(-checked["logDistanceKm"], checked["logUkGiftExports"]).statistic
    rhoDomain = stats.spearmanr(inDomain["expectedRevenue"], inDomain["logUkGiftExports"]).statistic if len(inDomain) > 5 else np.nan
    seenCheck = scored.loc[scored["present"].eq(1)].dropna(subset=["logUkGiftExports", "revenue"])
    summary = {
        "presenceModel": bestPresence["model"], "presenceColumns": presenceColumns, "sizeModel": f"{bestSize['model']} · {bestSize['theory']}",
        "sizeColumns": sizeColumns, "scoredCountries": int(len(scored)), "unseenCountries": int(len(unseen)),
        "unseenInDomain": int((~unseen["extrapolation"]).sum()), "domainThreshold": threshold,
        "exportCheck": {"countries": int(len(checked)), "spearmanExpectedRevenue": float(rho), "spearmanPresence": float(rhoPresence),
                        "spearmanDistanceOnly": float(rhoGravityOnly), "spearmanInDomain": float(rhoDomain), "inDomainCountries": int(len(inDomain)),
                        "seenCountriesRevenueVsExports": float(stats.spearmanr(seenCheck["revenue"], seenCheck["logUkGiftExports"]).statistic)},
        "topUnseen": unseen.sort_values("expectedRevenue", ascending=False).head(12)[["iso3", "name", "presenceProbability", "expectedRevenue", "extrapolation", "nearestMarket"]].to_dict("records"),
    }
    return scored.sort_values("expectedRevenue", ascending=False), summary


def gravityCoefficients(world: pd.DataFrame) -> dict:
    present = world.loc[world["present"].eq(1)]
    fit = fitOls(present, "logRevenue", THEORY_BLOCKS["gravity"])
    table = fit["coefficients"]
    return {"n": fit["n"], "rSquared": fit["rSquared"], "coefficients": table.drop(columns=["vif"]).to_dict("records")}


def customerTransfer(seed: int) -> tuple[pd.DataFrame, dict]:
    # A repeat-purchase model trained only on UK customers, scored on export customers it never saw; and leave-one-country-out across exports
    train, test = loadFrame("features", "repeatPurchase_train"), loadFrame("features", "repeatPurchase_test")
    columns = featureColumns("rfm", "behavioral")

    def fit(frame: pd.DataFrame):
        model = HistGradientBoostingClassifier(learning_rate=0.05, max_depth=3, max_iter=300, random_state=seed)
        return model.fit(frame[columns], frame["purchased"])

    exportsTest = test.loc[test["iso3"].ne("GBR") & test["iso3"].notna()]
    ukOnly = fit(train.loc[train["iso3"].eq("GBR")])
    pooled = fit(train)
    ukScores = ukOnly.predict_proba(exportsTest[columns])[:, 1]
    pooledScores = pooled.predict_proba(exportsTest[columns])[:, 1]
    rfm = -exportsTest["recencyDays"].rank() + exportsTest["frequency"].rank() + exportsTest["monetary"].rank()
    labels = exportsTest["purchased"].to_numpy()
    rows = []
    for iso3, part in exportsTest.groupby("iso3"):
        if len(part) < 40 or part["purchased"].nunique() < 2:
            continue
        others = fit(train.loc[train["iso3"].ne(iso3)])
        mask = exportsTest["iso3"].eq(iso3).to_numpy()
        rows.append({"iso3": iso3, "testRows": int(len(part)), "positiveRate": float(part["purchased"].mean()),
                     "aucUkOnly": roc_auc_score(part["purchased"], ukScores[mask]),
                     "aucLeaveCountryOut": roc_auc_score(part["purchased"], others.predict_proba(part[columns])[:, 1]),
                     "aucPooled": roc_auc_score(part["purchased"], pooledScores[mask]),
                     "aucRfmRule": roc_auc_score(part["purchased"], rfm[mask])})
    ukTest = test.loc[test["iso3"].eq("GBR")]
    summary = {
        "exportTestRows": int(len(exportsTest)), "exportCountries": int(exportsTest["iso3"].nunique()),
        "aucUkOnlyOnExports": float(roc_auc_score(labels, ukScores)), "aucPooledOnExports": float(roc_auc_score(labels, pooledScores)),
        "aucRfmOnExports": float(roc_auc_score(labels, rfm)), "aucUkOnlyOnUk": float(roc_auc_score(ukTest["purchased"], ukOnly.predict_proba(ukTest[columns])[:, 1])),
        "featureCount": len(columns),
    }
    return pd.DataFrame(rows).sort_values("testRows", ascending=False), summary


def run() -> dict:
    seed = randomSeed()
    world = worldFrame()
    presence, presenceScores = presenceTest(world, seed)
    loco, locoPredictions = locoTest(world, seed)
    scored, worldSummary = worldScores(world, presence, loco, seed)
    customers, customerSummary = customerTransfer(seed)
    return {"world": world, "presence": presence, "presenceScores": presenceScores, "loco": loco, "locoPredictions": locoPredictions,
            "scored": scored, "worldSummary": worldSummary, "gravity": gravityCoefficients(world), "customers": customers,
            "customerSummary": customerSummary}
