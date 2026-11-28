# Does anything learned on the UK wholesaler carry over to other businesses and regions? Olist (a Brazilian online marketplace, 2016-2018)
# and CDNOW (a US online music retailer, 1997-1998) test three things: a repeat-purchase model built on portable features, the gravity
# theory across Brazilian states, and whether the UK product vocabulary and co-purchase patterns describe another catalogue.

from __future__ import annotations

import re

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from opportunityEngine.config import loadFrame, randomSeed
from opportunityEngine.data.productCategories import OTHER_CATEGORY, categorizeDescription
from opportunityEngine.evaluation.ols import fitOls
from opportunityEngine.generalization import sources

HORIZON_DAYS = 60
PORTABLE_FEATURES = ["recencyDays", "frequency", "logMonetary", "tenureDays", "logAvgOrderValue", "meanIntervalDays", "ordersLast90", "logRevenueLast90"]
# Cutoffs per business: train on the earlier block, test once on the later block, with a full horizon of outcomes after each test cutoff
CUTOFFS = {
    "UK gift wholesaler": (pd.date_range("2010-06-01", "2011-01-01", freq="MS"), pd.date_range("2011-08-01", "2011-10-01", freq="MS")),
    "Olist marketplace (Brazil)": (pd.date_range("2017-03-01", "2017-12-01", freq="MS"), pd.date_range("2018-02-01", "2018-06-01", freq="MS")),
    "CDNOW music (US)": (pd.date_range("1997-04-01", "1997-10-01", freq="MS"), pd.date_range("1997-12-01", "1998-04-01", freq="MS")),
}


def businessOrders() -> dict[str, pd.DataFrame]:
    # One row per order (customerId, invoiceDate, revenue) for each business, in its own currency
    uk = loadFrame("processed", "customerOrders")[["customerId", "invoiceDate", "revenue"]]
    olist = sources.olistTables()
    items = olist["order_items"].groupby("order_id")["price"].sum().rename("revenue")
    orders = olist["orders"].loc[olist["orders"]["order_status"] != "canceled"].merge(olist["customers"], on="customer_id").merge(items, left_on="order_id", right_index=True)
    olistOrders = orders.rename(columns={"customer_unique_id": "customerId"}).assign(invoiceDate=lambda f: pd.to_datetime(f["order_purchase_timestamp"]))[["customerId", "invoiceDate", "revenue"]]
    cdnow = sources.cdnowTransactions().groupby(["customerId", "invoiceDate"], as_index=False)["revenue"].sum()
    cdnow = cdnow.loc[cdnow["revenue"] > 0]
    return {"UK gift wholesaler": uk, "Olist marketplace (Brazil)": olistOrders, "CDNOW music (US)": cdnow}


def portableSnapshot(orders: pd.DataFrame, cutoff: pd.Timestamp) -> pd.DataFrame:
    # Features any transaction log supports: who bought, when, and how much
    past = orders.loc[orders["invoiceDate"] < cutoff]
    future = orders.loc[(orders["invoiceDate"] >= cutoff) & (orders["invoiceDate"] < cutoff + pd.Timedelta(days=HORIZON_DAYS))]
    grouped = past.groupby("customerId")
    frame = pd.DataFrame({
        "recencyDays": (cutoff - grouped["invoiceDate"].max()).dt.days,
        "frequency": grouped.size(),
        "logMonetary": np.log1p(grouped["revenue"].sum()),
        "tenureDays": (cutoff - grouped["invoiceDate"].min()).dt.days,
        "logAvgOrderValue": np.log1p(grouped["revenue"].mean()),
    })
    span = (grouped["invoiceDate"].max() - grouped["invoiceDate"].min()).dt.days
    frame["meanIntervalDays"] = np.where(frame["frequency"] > 1, span / (frame["frequency"] - 1).clip(lower=1), np.nan)
    recent = past.loc[past["invoiceDate"] >= cutoff - pd.Timedelta(days=90)].groupby("customerId")
    frame["ordersLast90"] = recent.size().reindex(frame.index, fill_value=0)
    frame["logRevenueLast90"] = np.log1p(recent["revenue"].sum().reindex(frame.index, fill_value=0))
    frame["purchased"] = frame.index.isin(future["customerId"].unique()).astype(int)
    frame["cutoff"] = cutoff
    return frame.reset_index()


def snapshots(orders: pd.DataFrame, cutoffs) -> pd.DataFrame:
    return pd.concat([portableSnapshot(orders, cutoff) for cutoff in cutoffs], ignore_index=True)


def rankNormalized(frame: pd.DataFrame) -> pd.DataFrame:
    # Percentile of each feature within its business and cutoff: "relative" behaviour, free of currency and catalogue scale
    out = frame.copy()
    out[PORTABLE_FEATURES] = frame.groupby("cutoff")[PORTABLE_FEATURES].rank(pct=True, na_option="keep")
    return out


def customerAuc(labels: np.ndarray, scores: np.ndarray, groups: np.ndarray, seed: int, draws: int = 300) -> tuple[float, float, float]:
    rng = np.random.default_rng(seed)
    unique = np.unique(groups)
    position = {g: i for i, g in enumerate(unique)}
    index = np.array([position[g] for g in groups])
    members = [np.where(index == i)[0] for i in range(len(unique))]
    boots = []
    for _ in range(draws):
        rows = np.concatenate([members[i] for i in rng.integers(0, len(unique), len(unique))])
        if labels[rows].min() != labels[rows].max():
            boots.append(roc_auc_score(labels[rows], scores[rows]))
    return float(roc_auc_score(labels, scores)), float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))


def repeatPurchaseTransfer(orders: dict[str, pd.DataFrame], seed: int) -> pd.DataFrame:
    def model():
        return HistGradientBoostingClassifier(learning_rate=0.05, max_depth=3, max_iter=300, random_state=seed)

    built = {name: (snapshots(frame, CUTOFFS[name][0]), snapshots(frame, CUTOFFS[name][1])) for name, frame in orders.items()}
    rows = []
    for variant, transform in [("raw features", lambda f: f), ("within-business percentiles", rankNormalized)]:
        ukTrain = transform(built["UK gift wholesaler"][0])
        ukModel = model().fit(ukTrain[PORTABLE_FEATURES], ukTrain["purchased"])
        for name, (train, test) in built.items():
            train, test = transform(train), transform(test)
            labels, groups = test["purchased"].to_numpy(), test["customerId"].astype(str).to_numpy()
            own = model().fit(train[PORTABLE_FEATURES], train["purchased"])
            raw = built[name][1]
            candidates = {
                "UK-trained model (zero-shot)": ukModel.predict_proba(test[PORTABLE_FEATURES])[:, 1],
                "model trained on this business": own.predict_proba(test[PORTABLE_FEATURES])[:, 1],
                "RFM rank rule": (-raw["recencyDays"].rank() + raw["frequency"].rank() + raw["logMonetary"].rank()).to_numpy(),
                "recency only": -raw["recencyDays"].to_numpy(),
            }
            for method, scores in candidates.items():
                if (variant != "raw features" and method in ("RFM rank rule", "recency only")) or (name == "UK gift wholesaler" and method.startswith("UK-trained")):
                    continue
                auc, low, high = customerAuc(labels, scores, groups, seed)
                rows.append({"business": name, "variant": variant, "method": method, "rocAuc": auc, "ciLow": low, "ciHigh": high,
                             "prAuc": float(average_precision_score(labels, scores)), "baseRate": float(labels.mean()),
                             "testSnapshots": int(len(test)), "customers": int(test["customerId"].nunique()),
                             "repeatCustomerShare": float((orders[name].groupby("customerId").size() > 1).mean())})
    return pd.DataFrame(rows)


def brazilGravity(seed: int) -> tuple[pd.DataFrame, dict]:
    # The gravity theory one level down: Brazilian states buying from a marketplace whose sellers cluster in Sao Paulo
    olist = sources.olistTables()
    centroids = sources.brazilStateCentroids(olist["geolocation"])
    items = olist["order_items"].merge(olist["orders"][["order_id", "customer_id", "order_status"]], on="order_id")
    items = items.loc[items["order_status"] != "canceled"].merge(olist["customers"], on="customer_id").merge(olist["sellers"], on="seller_id")
    sellerShare = items.groupby("seller_state")["price"].sum() / items["price"].sum()
    hub = centroids.set_index("state").loc[sellerShare.idxmax()]
    states = items.groupby("customer_state").agg(revenue=("price", "sum"), customers=("customer_unique_id", "nunique"), orders=("order_id", "nunique"))
    states = states.rename_axis("state").reset_index().merge(sources.brazilStates(), on="state").merge(centroids, on="state")
    states["distanceKm"] = np.maximum(sources.haversineKm(hub["lng"], hub["lat"], states["lng"], states["lat"]), 100.0)
    states["logDistanceKm"] = np.log(states["distanceKm"])
    states["logGdpPerCapita"] = np.log(states["gdpPerCapitaBrl"])
    states["logPopulation"] = np.log(states["population"])
    states["logRevenue"] = np.log(states["revenue"])
    states["logRevenuePerCapita"] = states["logRevenue"] - states["logPopulation"]
    columns = ["logGdpPerCapita", "logPopulation", "logDistanceKm"]
    fit = fitOls(states, "logRevenue", columns)
    loso = {}
    for name, estimator in {"naive mean": None, "OLS gravity": LinearRegression(), "ridge gravity": make_pipeline(StandardScaler(), Ridge(alpha=3.0))}.items():
        predictions = []
        for position in range(len(states)):
            train = states.drop(states.index[position])
            if estimator is None:
                predictions.append(train["logRevenue"].mean())
            else:
                predictions.append(estimator.fit(train[columns], train["logRevenue"]).predict(states.iloc[[position]][columns])[0])
        predictions = np.array(predictions)
        loso[name] = {"mae": float(np.mean(np.abs(states["logRevenue"] - predictions))), "spearman": float(stats.spearmanr(states["logRevenue"], predictions).statistic) if estimator is not None else None}
        states[f"pred_{name}"] = predictions
    # Transfer the UK wholesaler's country elasticities unchanged; only the ranking is compared because the intercepts mean different things
    from opportunityEngine.generalization.countryTransfer import THEORY_BLOCKS, worldFrame
    world = worldFrame()
    ukFit = fitOls(world.loc[world["present"].eq(1)], "logRevenue", THEORY_BLOCKS["gravity"])
    beta = ukFit["coefficients"].set_index("term")["estimate"]
    transferred = sum(beta[c] * states[c] for c in columns)
    summary = {
        "states": int(len(states)), "hubState": str(sellerShare.idxmax()), "hubSellerRevenueShare": float(sellerShare.max()),
        "rSquared": fit["rSquared"], "coefficients": fit["coefficients"].drop(columns=["vif"]).to_dict("records"),
        "ukCoefficients": ukFit["coefficients"].drop(columns=["vif"]).to_dict("records"), "loso": loso,
        "ukElasticitiesSpearman": float(stats.spearmanr(transferred, states["logRevenue"]).statistic),
        "populationOnlySpearman": float(stats.spearmanr(states["logPopulation"], states["logRevenue"]).statistic),
    }
    return states.drop(columns=["lat", "lng"]), summary


# Author's judgement of the acceptable UK category for Olist's 25 largest categories by revenue ("other" = no UK equivalent), used only to
# score the automatic mappings; it is an annotation, not data
SEMANTIC_AUDIT: dict[str, set[str]] = {
    "health_beauty": {"other"}, "watches_gifts": {"jewellery"}, "bed_bath_table": {"textiles"}, "sports_leisure": {"other"},
    "computers_accessories": {"other"}, "furniture_decor": {"home_decor"}, "cool_stuff": {"other", "home_decor", "toys_games"},
    "housewares": {"kitchen_dining", "home_decor"}, "auto": {"other"}, "garden_tools": {"garden_outdoor"}, "toys": {"toys_games"},
    "baby": {"other", "toys_games", "textiles"}, "perfumery": {"other"}, "telephony": {"other"}, "office_furniture": {"other", "home_decor"},
    "stationery": {"stationery_party"}, "computers": {"other"}, "pet_shop": {"other"}, "musical_instruments": {"other"},
    "small_appliances": {"other", "kitchen_dining"}, "unknown": {"other"}, "electronics": {"other"}, "consoles_games": {"toys_games"},
    "fashion_bags_accessories": {"bags"}, "construction_tools_construction": {"other"},
}


def auditMapping(categories: pd.DataFrame, column: str) -> dict:
    audited = categories.loc[categories["englishCategory"].isin(SEMANTIC_AUDIT)]
    correct = audited.apply(lambda r: r[column] in SEMANTIC_AUDIT[r["englishCategory"]], axis=1)
    mapped = audited[column] != OTHER_CATEGORY
    return {"accuracy": float(correct.mean()), "mappedPrecision": float(correct[mapped].mean()) if mapped.any() else None,
            "mappedCount": int(mapped.sum()), "audited": int(len(audited))}


def categoryOf(name: str) -> str:
    return categorizeDescription(name.replace("_", " "))


def vocabularyMatcher(lines: pd.DataFrame):
    # Looser semantic match: a category word matches UK description words sharing a 4+ letter stem ("decor" ~ "decoration"), and the
    # Olist category goes to the UK category whose descriptions use those words most
    words = lines.dropna(subset=["description"]).loc[lines["category"] != OTHER_CATEGORY].assign(word=lambda f: f["description"].str.lower().str.findall(r"[a-z]{3,}"))
    counts = words.explode("word").groupby(["word", "category"]).size().unstack(fill_value=0)
    shares = counts / counts.sum(axis=0)
    stopWords = {"and", "the", "for", "with", "others", "other", "general", "stuff"}

    def match(name: str) -> str:
        score = pd.Series(0.0, index=shares.columns)
        for token in [t for t in name.split("_") if t not in stopWords and len(t) >= 4]:
            stem = token[:5]
            hits = [w for w in shares.index if len(w) >= 4 and (w.startswith(stem) or token.startswith(w))]
            if hits:
                score += shares.loc[hits].sum()
        return str(score.idxmax()) if score.max() > 0 else OTHER_CATEGORY

    return match


def semanticTransfer() -> tuple[pd.DataFrame, dict]:
    # Does the UK catalogue's vocabulary describe Olist's catalogue, and do its preferences and co-purchase patterns carry over?
    olist = sources.olistTables()
    translation = olist["product_category_name_translation"]
    products = olist["products"].merge(translation, on="product_category_name", how="left")
    items = olist["order_items"].merge(products[["product_id", "product_category_name_english"]], on="product_id")
    items["englishCategory"] = items["product_category_name_english"].fillna("unknown")
    categories = items.groupby("englishCategory")["price"].sum().rename("revenue").reset_index()
    categories["ukCategory"] = categories["englishCategory"].map(categoryOf)
    categories["mapped"] = categories["ukCategory"] != OTHER_CATEGORY
    lines = loadFrame("processed", "salesLines")
    vocabulary = set(re.findall(r"[a-z]+", " ".join(lines["description"].dropna().str.lower().unique())))
    categories["tokensInUkVocabulary"] = categories["englishCategory"].map(lambda c: np.mean([t in vocabulary for t in c.split("_")]))
    categories["fuzzyUkCategory"] = categories["englishCategory"].map(vocabularyMatcher(lines))
    categories["fuzzyMapped"] = categories["fuzzyUkCategory"] != OTHER_CATEGORY
    ukShares = lines.groupby("category")["revenue"].sum() / lines["revenue"].sum()
    olistShares = categories.loc[categories["mapped"]].groupby("ukCategory")["revenue"].sum() / categories["revenue"].sum()
    shared = sorted(set(olistShares.index) & set(ukShares.index))
    preferenceRho = float(stats.spearmanr(ukShares[shared], olistShares[shared]).statistic) if len(shared) >= 4 else np.nan
    # Co-purchase lift between UK categories, in each business
    items["ukCategory"] = items["englishCategory"].map(categoryOf)
    olistBaskets = items.loc[items["ukCategory"] != OTHER_CATEGORY].groupby("order_id")["ukCategory"].apply(lambda s: frozenset(s))
    ukBaskets = lines.loc[lines["category"] != OTHER_CATEGORY].groupby("invoice")["category"].apply(lambda s: frozenset(s))

    def lifts(baskets: pd.Series) -> dict:
        total = len(baskets)
        support = {c: baskets.map(lambda b: c in b).mean() for c in shared}
        result = {}
        for i, a in enumerate(shared):
            for b in shared[i + 1:]:
                both = baskets.map(lambda s: a in s and b in s).mean()
                if both > 0 and support[a] > 0 and support[b] > 0:
                    result[(a, b)] = both / (support[a] * support[b])
        return result

    ukLift, olistLift = lifts(ukBaskets), lifts(olistBaskets)
    pairs = sorted(set(ukLift) & set(olistLift))
    liftRho = float(stats.spearmanr([ukLift[p] for p in pairs], [olistLift[p] for p in pairs]).statistic) if len(pairs) >= 4 else np.nan
    multiCategoryOrders = items.groupby("order_id")["englishCategory"].nunique().gt(1).mean()
    summary = {
        "olistCategories": int(len(categories)), "mappedCategories": int(categories["mapped"].sum()),
        "mappedRevenueShare": float(categories.loc[categories["mapped"], "revenue"].sum() / categories["revenue"].sum()),
        "ukMappedRevenueShare": float(1 - ukShares.get(OTHER_CATEGORY, 0)),
        "fuzzyMappedCategories": int(categories["fuzzyMapped"].sum()),
        "fuzzyMappedRevenueShare": float(categories.loc[categories["fuzzyMapped"], "revenue"].sum() / categories["revenue"].sum()),
        "fuzzyExamples": categories.loc[categories["fuzzyMapped"]].nlargest(8, "revenue")[["englishCategory", "fuzzyUkCategory"]].values.tolist(),
        "auditKeyword": auditMapping(categories, "ukCategory"), "auditStem": auditMapping(categories, "fuzzyUkCategory"),
        "meanTokenCoverage": float((categories["tokensInUkVocabulary"] * categories["revenue"]).sum() / categories["revenue"].sum()),
        "sharedCategories": shared, "preferenceSpearman": preferenceRho, "liftPairs": len(pairs), "liftSpearman": liftRho,
        "olistMultiCategoryOrderShare": float(multiCategoryOrders), "ukMultiCategoryInvoiceShare": float(ukBaskets.map(len).gt(1).mean()),
        "examplesUnmapped": categories.loc[~categories["mapped"]].nlargest(6, "revenue")["englishCategory"].tolist(),
        "examplesMapped": categories.loc[categories["mapped"]].nlargest(6, "revenue")[["englishCategory", "ukCategory"]].values.tolist(),
    }
    return categories.sort_values("revenue", ascending=False), summary


def run() -> dict:
    seed = randomSeed()
    orders = businessOrders()
    repeat = repeatPurchaseTransfer(orders, seed)
    states, gravity = brazilGravity(seed)
    categories, semantics = semanticTransfer()
    profiles = {name: {"orders": int(len(f)), "customers": int(f["customerId"].nunique()), "from": f["invoiceDate"].min(), "to": f["invoiceDate"].max(),
                       "repeatCustomerShare": float((f.groupby("customerId").size() > 1).mean())} for name, f in orders.items()}
    return {"repeat": repeat, "states": states, "brazilGravity": gravity, "categories": categories, "semantics": semantics, "profiles": profiles}
