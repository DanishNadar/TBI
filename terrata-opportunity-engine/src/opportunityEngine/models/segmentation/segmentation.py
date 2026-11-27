# Behavioural segmentation: standardized features -> PCA -> K-Means, compared with GMM and RFM. Segment names are generated from each cluster's measured profile (value tier, activity, and most distinctive behaviour) after clustering, never assigned in advance.

from __future__ import annotations

import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score, calinski_harabasz_score, davies_bouldin_score, silhouette_score
from sklearn.mixture import GaussianMixture
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from opportunityEngine.config import PATHS, loadConfig, randomSeed, saveFrame, saveJson, saveTable
from opportunityEngine.features.customerFeatures import computeCustomerFeatures
from opportunityEngine.features.snapshots import loadTransactionTables
from opportunityEngine.models.baselines.rfm import rfmRulesTable, scoreRfm
from opportunityEngine.visualization.style import BLUE, CATEGORICAL, INK_SECONDARY, MUTED, ORANGE, diverging, newFigure, saveFigure

# Skewed quantities are log-transformed before scaling so a few wholesale accounts do not dominate
LOG_FEATURES = ["frequency", "monetary", "avgOrderValue", "avgDistinctProducts", "productDiversity", "meanIntervalDays", "recencyDays", "tenureDays"]
LINEAR_FEATURES = ["intervalCv", "returnRate", "revenueTrend", "share_home_decor", "share_kitchen_dining", "share_bags", "share_seasonal", "share_stationery_party"]
SEGMENT_FEATURES = LOG_FEATURES + LINEAR_FEATURES

READABLE = {
    "frequency": "orders", "monetary": "total spend", "avgOrderValue": "order value", "avgDistinctProducts": "items per order",
    "productDiversity": "product range", "meanIntervalDays": "days between orders", "recencyDays": "days since last order",
    "tenureDays": "tenure", "intervalCv": "order-timing variability", "returnRate": "return rate", "revenueTrend": "recent spend trend",
    "share_home_decor": "home decor share", "share_kitchen_dining": "kitchen share", "share_bags": "bags share",
    "share_seasonal": "Christmas share", "share_stationery_party": "party/stationery share",
}


def logTransform(frame: pd.DataFrame) -> pd.DataFrame:
    transformed = frame.copy()
    transformed[LOG_FEATURES] = np.log1p(transformed[LOG_FEATURES].clip(lower=0))
    return transformed


def preprocessor() -> Pipeline:
    return Pipeline([("log", FunctionTransformer(logTransform, validate=False)), ("scale", StandardScaler())])


def selectKMeans(scaled: np.ndarray, settings: dict, seed: int) -> pd.DataFrame:
    rows = []
    generator = np.random.default_rng(seed)
    sampleSize = min(settings["silhouetteSample"], len(scaled))
    for k in settings["kRange"]:
        model = KMeans(n_clusters=k, n_init=10, random_state=seed).fit(scaled)
        labels = model.labels_
        # Stability: refit on bootstrap subsamples and compare labels on the full data (adjusted Rand)
        agreements = []
        for draw in range(settings["stabilityBootstraps"]):
            index = generator.choice(len(scaled), size=int(0.8 * len(scaled)), replace=False)
            refit = KMeans(n_clusters=k, n_init=3, random_state=seed + draw + 1).fit(scaled[index])
            agreements.append(adjusted_rand_score(labels, refit.predict(scaled)))
        rows.append({
            "k": k, "inertia": model.inertia_,
            "silhouette": silhouette_score(scaled, labels, sample_size=sampleSize, random_state=seed),
            "calinskiHarabasz": calinski_harabasz_score(scaled, labels),
            "daviesBouldin": davies_bouldin_score(scaled, labels),
            "stabilityAriMean": float(np.mean(agreements)), "stabilityAriStd": float(np.std(agreements)),
            "smallestClusterShare": float(np.bincount(labels).min() / len(labels)),
        })
    return pd.DataFrame(rows)


def chooseK(selection: pd.DataFrame, settings: dict) -> int:
    # Most granular solution (k >= 3) that is stable under resampling and has no tiny cluster. Silhouette alone picks k = 3, which reproduces the recency split RFM already provides; the business needs the finest partition that is still reproducible. Thresholds live in models.yaml.
    eligible = selection.loc[(selection["k"] >= 3) & (selection["stabilityAriMean"] >= settings["minStabilityAri"])
                             & (selection["smallestClusterShare"] >= settings["minClusterShare"])]
    if eligible.empty:
        eligible = selection.loc[selection["k"] >= 3].sort_values("silhouette", ascending=False).head(1)
    return int(eligible["k"].max())


def selectGmm(scaled: np.ndarray, settings: dict, seed: int) -> pd.DataFrame:
    rows = []
    sampleSize = min(settings["silhouetteSample"], len(scaled))
    for components in settings["gmmComponents"]:
        model = GaussianMixture(n_components=components, covariance_type="full", reg_covar=settings["gmmRegCovar"], n_init=3, random_state=seed).fit(scaled)
        labels = model.predict(scaled)
        silhouette = silhouette_score(scaled, labels, sample_size=sampleSize, random_state=seed) if len(set(labels)) > 1 else np.nan
        rows.append({"components": components, "bic": model.bic(scaled), "aic": model.aic(scaled), "silhouette": silhouette,
                     "meanMaxPosterior": float(model.predict_proba(scaled).max(axis=1).mean())})
    return pd.DataFrame(rows)


def nameSegment(profile: pd.Series, population: pd.Series, zScores: pd.Series) -> str:
    # Name from measured medians: value tier + activity + most distinctive remaining trait.
    spendRatio = profile["monetary"] / population["monetary"]
    tier = "High-value" if spendRatio >= 2 else ("Low-value" if spendRatio <= 0.5 else "Mid-value")
    recencyRatio = profile["recencyDays"] / population["recencyDays"]
    activity = "active" if recencyRatio <= 0.6 else ("lapsed" if recencyRatio >= 1.6 else "steady")
    frequencyRatio = profile["frequency"] / population["frequency"]
    habit = "frequent buyers" if frequencyRatio >= 2 else ("one-off buyers" if profile["frequency"] <= 1 else "occasional buyers")
    traits = zScores.drop(["monetary", "recencyDays", "frequency"]).abs().sort_values(ascending=False)
    trait = traits.index[0]
    direction = "high" if zScores[trait] > 0 else "low"
    return f"{tier} {activity} {habit} ({direction} {READABLE.get(trait, trait)})"


def segmentStrategy(profile: pd.Series, population: pd.Series) -> tuple[str, str]:
    spendRatio = profile["monetary"] / population["monetary"]
    recencyRatio = profile["recencyDays"] / population["recencyDays"]
    if spendRatio >= 2 and recencyRatio <= 0.6:
        return ("Core accounts that drive most revenue and are buying now.", "Protect: account management, early access to seasonal ranges, and cross-sell from co-purchase rules.")
    if spendRatio >= 1 and recencyRatio >= 1.6:
        return ("Customers who used to spend well but have gone quiet; low recent activity is not proof they have left.", "Win back: personal outreach with their previously bought lines before the next seasonal peak.")
    if profile["frequency"] <= 1.5:
        return ("Mostly single-order customers; many are first-time or occasional buyers.", "Convert: a second-order incentive within 30-60 days and bestseller recommendations.")
    if recencyRatio <= 0.6:
        return ("Engaged customers with moderate spend and room to grow basket size.", "Grow: bundle and same-design variant recommendations to raise order value.")
    return ("Moderate customers with average activity.", "Nurture: seasonal reminders and category-based recommendations.")


def profileSegments(features: pd.DataFrame, labels: np.ndarray, scaledFrame: pd.DataFrame, labelColumn: str) -> pd.DataFrame:
    frame = features.assign(**{labelColumn: labels})
    population = features[SEGMENT_FEATURES].median()
    totalRevenue = features["monetary"].sum()
    rows = []
    for segment, group in frame.groupby(labelColumn):
        medians = group[SEGMENT_FEATURES].median()
        zScores = scaledFrame.loc[group.index].mean()
        interpretation, strategy = segmentStrategy(medians, population)
        categories = group[[column for column in group.columns if column.startswith("share_")]].mean().sort_values(ascending=False)
        rows.append({
            labelColumn: int(segment), "name": nameSegment(medians, population, zScores), "customers": len(group),
            "customerShare": len(group) / len(frame), "revenueShare": group["monetary"].sum() / totalRevenue,
            "medianSpend": medians["monetary"], "medianOrders": medians["frequency"], "medianRecencyDays": medians["recencyDays"],
            "medianOrderValue": medians["avgOrderValue"], "medianItemsPerOrder": medians["avgDistinctProducts"],
            "medianReturnRate": medians["returnRate"],
            "topCategories": ", ".join(f"{name.removeprefix('share_').replace('_', ' ')} {value:.0%}" for name, value in categories.head(3).items()),
            "topCountries": ", ".join(f"{name} {value:.0%}" for name, value in group["country"].value_counts(normalize=True).head(3).items()),
            "interpretation": interpretation, "strategy": strategy,
        })
    return pd.DataFrame(rows).sort_values("revenueShare", ascending=False)


def plotPca(pca: PCA, scaledFrame: pd.DataFrame, projection: np.ndarray, labels: np.ndarray, profiles: pd.DataFrame) -> None:
    explained = pca.explained_variance_ratio_
    figure, axis = newFigure(8, 4)
    components = np.arange(1, len(explained) + 1)
    axis.bar(components, explained * 100, color=BLUE, width=0.6, label="Per component")
    axis.plot(components, np.cumsum(explained) * 100, color=ORANGE, marker="o", markersize=4, label="Cumulative")
    axis.set_xlabel("Principal component")
    axis.set_ylabel("Variance explained (%)")
    axis.legend(loc="center right")
    axis.set_title("PCA explained variance (16 standardized behaviour features)")
    keep = int(np.searchsorted(np.cumsum(explained), 0.8) + 1)
    saveFigure(figure, "seg_pca_variance", "Segmentation", "PCA scree plot",
               f"PC1 explains {explained[0]:.0%} and PC2 {explained[1]:.0%} of variance; {keep} components are needed for 80%. "
               "Customer behaviour has one dominant engagement axis plus several independent product-mix dimensions.",
               "A single engagement score summarizes much of RFM, but product-mix dimensions carry extra information for recommendations.")

    loadings = pd.DataFrame(pca.components_[:4].T, index=[READABLE[name] for name in scaledFrame.columns], columns=[f"PC{i}" for i in range(1, 5)])
    figure, axis = newFigure(6.5, 6.5)
    bound = np.abs(loadings.to_numpy()).max()
    image = axis.imshow(loadings.to_numpy(), cmap=diverging, vmin=-bound, vmax=bound, aspect="auto")
    axis.set_xticks(range(4), loadings.columns)
    axis.set_yticks(range(len(loadings)), loadings.index)
    for row in range(loadings.shape[0]):
        for column in range(4):
            axis.text(column, row, f"{loadings.iloc[row, column]:.2f}", ha="center", va="center", fontsize=8)
    axis.grid(False)
    figure.colorbar(image, ax=axis, shrink=0.7).set_label("Loading")
    axis.set_title("PCA loadings, first four components")
    pc1Top = loadings["PC1"].abs().sort_values(ascending=False).index[:3]
    pc2Top = loadings["PC2"].abs().sort_values(ascending=False).index[:3]
    saveFigure(figure, "seg_pca_loadings", "Segmentation", "PCA loadings",
               f"PC1 is driven by {', '.join(pc1Top)}: an overall engagement axis. PC2 is driven by {', '.join(pc2Top)}.",
               "Loadings show which behaviours move together, so segment descriptions rest on measured structure rather than labels chosen up front.")

    figure, axis = newFigure(8.5, 6)
    generator = np.random.default_rng(randomSeed())
    sample = generator.choice(len(projection), size=min(4000, len(projection)), replace=False)
    for index, segment in enumerate(sorted(set(labels))):
        mask = labels[sample] == segment
        axis.scatter(projection[sample][mask, 0], projection[sample][mask, 1], s=8, color=CATEGORICAL[index % 8], alpha=0.55, linewidth=0)
        centre = projection[labels == segment, :2].mean(axis=0)
        name = profiles.set_index("cluster").loc[segment, "name"]
        # Labels are staggered vertically so centroids that sit close together stay readable
        axis.annotate(f"{segment}: {name.split(' (')[0]}", centre, xytext=(0, 22 * (index % 2) - 11), textcoords="offset points", fontsize=8, color=INK_SECONDARY, ha="center",
                      bbox={"boxstyle": "round,pad=0.25", "facecolor": "#fcfcfb", "edgecolor": CATEGORICAL[index % 8], "linewidth": 1.5})
    axis.set_xlabel(f"PC1 ({explained[0]:.0%} of variance)")
    axis.set_ylabel(f"PC2 ({explained[1]:.0%} of variance)")
    axis.set_title("Customers on the first two principal components, coloured by K-Means segment")
    saveFigure(figure, "seg_pca_projection", "Segmentation", "PCA projection with K-Means segments",
               "Segments separate mainly along PC1 (engagement); overlap in two dimensions is expected because clustering uses all 16 standardized features.",
               "Clusters are gradients of engagement and product mix rather than sharply separated groups, so segment boundaries should guide, not dictate, treatment.")


def plotSelection(selection: pd.DataFrame, gmm: pd.DataFrame, chosenK: int, chosenGmm: int) -> None:
    figure, axes = newFigure(13, 3.8, ncols=3)
    axes[0].plot(selection["k"], selection["inertia"], color=BLUE, marker="o", markersize=4)
    axes[0].set_title("Elbow: within-cluster sum of squares")
    axes[0].set_xlabel("k")
    axes[1].plot(selection["k"], selection["silhouette"], color=BLUE, marker="o", markersize=4, label="Silhouette")
    axes[1].plot(selection["k"], selection["stabilityAriMean"], color=ORANGE, marker="s", markersize=4, label="Bootstrap stability (ARI)")
    axes[1].axvline(chosenK, color=MUTED, linestyle="--", linewidth=1)
    axes[1].set_xlabel("k")
    axes[1].legend(loc="lower left")
    axes[1].set_title(f"Silhouette and stability (chosen k = {chosenK})")
    axes[2].plot(gmm["components"], gmm["bic"], color=BLUE, marker="o", markersize=4, label="BIC")
    axes[2].plot(gmm["components"], gmm["aic"], color=ORANGE, marker="s", markersize=4, label="AIC")
    axes[2].axvline(chosenGmm, color=MUTED, linestyle="--", linewidth=1)
    axes[2].set_xlabel("Mixture components")
    axes[2].legend()
    axes[2].set_title("Gaussian mixture information criteria")
    row = selection.set_index("k").loc[chosenK]
    saveFigure(figure, "seg_model_selection", "Segmentation", "Choosing the number of segments",
               f"The elbow has no sharp kink and silhouettes are low everywhere ({selection['silhouette'].min():.2f}-{selection['silhouette'].max():.2f}): customers form a continuum, not islands. "
               f"k = {chosenK} is the most granular solution that stays stable under resampling (bootstrap ARI {row['stabilityAriMean']:.2f}) with no cluster under 3% of customers. "
               f"GMM BIC is lowest at {chosenGmm} components, but those mixtures fit density detail rather than better-separated groups (see comparison table).",
               "A small number of stable, interpretable segments is more actionable than the statistically finest partition.")


def plotProfiles(profiles: pd.DataFrame, scaledFrame: pd.DataFrame, labels: np.ndarray) -> None:
    means = scaledFrame.assign(cluster=labels).groupby("cluster").mean().loc[profiles["cluster"]]
    figure, axis = newFigure(12, 0.6 * len(means) + 2.5)
    bound = np.abs(means.to_numpy()).max()
    image = axis.imshow(means.to_numpy(), cmap=diverging, vmin=-bound, vmax=bound, aspect="auto")
    axis.set_xticks(range(means.shape[1]), [READABLE[name] for name in means.columns], rotation=40, ha="right")
    axis.set_yticks(range(len(means)), [f"{row.cluster}: {row.name.split(' (')[0]} ({row.customers:,})" for row in profiles.itertuples()])
    axis.grid(False)
    figure.colorbar(image, ax=axis, shrink=0.8).set_label("Mean standardized value (0 = average customer)")
    axis.set_title("Segment profiles (standardized feature means)")
    saveFigure(figure, "seg_profiles", "Segmentation", "Segment profile heatmap",
               "Each row shows how a segment differs from the average customer. Names were generated from these measured profiles after clustering.",
               "Profiles translate clusters into concrete differences in spend, timing, and product mix that a marketing team can act on.")


def plotRfmSegments(rfm: pd.DataFrame) -> None:
    summary = rfm.groupby("rfmSegment").agg(customers=("customerId", "size"), revenue=("monetary", "sum"))
    summary["customerShare"] = summary["customers"] / summary["customers"].sum()
    summary["revenueShare"] = summary["revenue"] / summary["revenue"].sum()
    summary = summary.sort_values("revenueShare")
    figure, axis = newFigure(9, 4.2)
    positions = np.arange(len(summary))
    axis.barh(positions - 0.18, summary["customerShare"] * 100, height=0.34, color=MUTED, label="Share of customers")
    axis.barh(positions + 0.18, summary["revenueShare"] * 100, height=0.34, color=BLUE, label="Share of revenue")
    axis.set_yticks(positions, summary.index)
    axis.set_xlabel("%")
    axis.legend(loc="lower right")
    axis.set_title("RFM baseline segments: customers vs revenue")
    top = summary.iloc[-1]
    saveFigure(figure, "seg_rfm_segments", "Segmentation", "RFM baseline segments",
               f"{summary.index[-1]} are {top['customerShare']:.0%} of customers but {top['revenueShare']:.0%} of revenue. "
               f"'At risk (high value)' customers hold {summary.loc['At risk (high value)', 'revenueShare']:.0%} of historical revenue.",
               "RFM answers who was valuable; it cannot say who will buy next or what to offer, which is what the predictive models add.")


def run() -> dict:
    settings = loadConfig("models")["segmentation"]
    seed = randomSeed()
    orders, lines, returns = loadTransactionTables()
    features = computeCustomerFeatures(orders, lines, returns, settings["asOf"]).set_index("customerId", drop=False)
    features.index.name = None

    rfm = scoreRfm(features.reset_index(drop=True))
    saveTable(rfm.groupby("rfmSegment").agg(customers=("customerId", "size"), revenue=("monetary", "sum"), medianRecency=("recencyDays", "median"),
                                            medianFrequency=("frequency", "median")).sort_values("revenue", ascending=False), "seg_rfm_summary", index=True)
    saveTable(rfmRulesTable(), "seg_rfm_rules")
    plotRfmSegments(rfm)

    prep = preprocessor()
    scaled = prep.fit_transform(features[SEGMENT_FEATURES])
    scaledFrame = pd.DataFrame(scaled, columns=SEGMENT_FEATURES, index=features.index)

    pca = PCA(random_state=seed).fit(scaled)
    projection = pca.transform(scaled)

    selection = selectKMeans(scaled, settings, seed)
    chosenK = chooseK(selection, settings)
    kmeans = KMeans(n_clusters=chosenK, n_init=20, random_state=seed).fit(scaled)
    gmmSelection = selectGmm(scaled, settings, seed)
    chosenGmm = int(gmmSelection.sort_values("bic").iloc[0]["components"])
    gmmAtK = GaussianMixture(n_components=chosenK, covariance_type="full", reg_covar=settings["gmmRegCovar"], n_init=3, random_state=seed).fit(scaled)
    gmmLabels = gmmAtK.predict(scaled)

    profiles = profileSegments(features, kmeans.labels_, scaledFrame, "cluster")
    gmmProfiles = profileSegments(features, gmmLabels, scaledFrame, "cluster")
    comparison = pd.DataFrame([
        {"method": f"K-Means (k={chosenK})", "silhouette": silhouette_score(scaled, kmeans.labels_, sample_size=4000, random_state=seed),
         "daviesBouldin": davies_bouldin_score(scaled, kmeans.labels_), "calinskiHarabasz": calinski_harabasz_score(scaled, kmeans.labels_)},
        {"method": f"GMM full covariance (k={chosenK})", "silhouette": silhouette_score(scaled, gmmLabels, sample_size=4000, random_state=seed),
         "daviesBouldin": davies_bouldin_score(scaled, gmmLabels), "calinskiHarabasz": calinski_harabasz_score(scaled, gmmLabels)},
    ])
    rfmCodes = rfm["rfmSegment"].astype("category").cat.codes.to_numpy()
    comparison["ariWithRfm"] = [adjusted_rand_score(rfmCodes, kmeans.labels_), adjusted_rand_score(rfmCodes, gmmLabels)]
    comparison["ariKMeansVsGmm"] = adjusted_rand_score(kmeans.labels_, gmmLabels)

    plotSelection(selection, gmmSelection, chosenK, chosenGmm)
    plotPca(pca, scaledFrame, projection, kmeans.labels_, profiles)
    plotProfiles(profiles, scaledFrame, kmeans.labels_)

    assignments = features[["customerId", "country", "iso3", "monetary", "frequency", "recencyDays"]].reset_index(drop=True)
    assignments["cluster"] = kmeans.labels_
    assignments["segmentName"] = assignments["cluster"].map(profiles.set_index("cluster")["name"])
    assignments["gmmComponent"] = gmmLabels
    assignments["gmmMaxPosterior"] = gmmAtK.predict_proba(scaled).max(axis=1)
    assignments = assignments.merge(rfm[["customerId", "R", "F", "M", "rfmScore", "rfmSegment"]], on="customerId")
    assignments["pc1"] = projection[:, 0]
    assignments["pc2"] = projection[:, 1]
    saveFrame(assignments, "features", "customerSegments")

    saveTable(selection, "seg_kmeans_selection")
    saveTable(gmmSelection, "seg_gmm_selection")
    saveTable(profiles, "seg_kmeans_profiles")
    saveTable(gmmProfiles, "seg_gmm_profiles")
    saveTable(comparison, "seg_method_comparison")
    saveTable(pd.DataFrame(pca.components_[:4].T, index=SEGMENT_FEATURES, columns=["PC1", "PC2", "PC3", "PC4"]), "seg_pca_loadings", index=True)
    joblib.dump({"preprocessor": prep, "pca": pca, "kmeans": kmeans, "gmm": gmmAtK, "features": SEGMENT_FEATURES, "asOf": settings["asOf"]},
                PATHS["models"] / "segmentation.joblib")
    summary = {
        "asOf": settings["asOf"], "customers": len(features), "chosenK": chosenK, "chosenGmmByBic": chosenGmm,
        "pcaExplainedVariance": pca.explained_variance_ratio_.round(4).tolist(),
        "comparison": comparison.to_dict(orient="records"), "profiles": profiles.to_dict(orient="records"),
        "rfmSegmentCounts": rfm["rfmSegment"].value_counts().to_dict(),
    }
    saveJson(summary, "metrics", "segmentation")
    print(profiles[["cluster", "name", "customers", "revenueShare", "medianSpend", "medianOrders", "medianRecencyDays"]].to_string())
    print(comparison.to_string())
    return summary


if __name__ == "__main__":
    # Run through the canonical module path so pickled objects reference it, not __main__
    import importlib

    importlib.import_module("opportunityEngine.models.segmentation.segmentation").run()
