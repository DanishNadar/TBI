# Cross-sell recommendation pipeline: candidate recommenders, a learned reranker, evaluation, scoring. Temporal protocol - Reranker training: history before 2011-06-01, labels = new items bought 2011-06-01..2011-08-31. - Test: history before 2011-09-01, truth = items new to the customer bought 2011-09-01..2011-12-09. - Final recommendations: history to the end of the data, reranker refit on the test-period labels. Recommendations are never evaluated on the baskets used to build them.

from __future__ import annotations

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance

from opportunityEngine.config import PATHS, loadConfig, loadFrame, randomSeed, saveFrame, saveJson, saveTable
from opportunityEngine.evaluation.metrics import recommendationMetrics
from opportunityEngine.models.recommendations.recommenders import (AssociationRuleRecommender, ImplicitFactorRecommender, InteractionData,
                                                                   ItemSimilarityRecommender, PopularityRecommender, topItems)
from opportunityEngine.visualization.style import BLUE, CATEGORICAL, INK_SECONDARY, MUTED, ORANGE, newFigure, saveFigure

METHOD_LABELS = {"popularity": "Popularity", "associationRules": "Association rules", "itemCF": "Item-item CF",
                 "matrixFactorization": "Matrix factorization (SVD)", "rankFusion": "Rank fusion (untrained hybrid)", "reranker": "Learned reranker (GBM)"}
SOURCES = ["popularity", "associationRules", "itemCF", "matrixFactorization"]
RERANK_FEATURES = [f"{source}Score" for source in SOURCES] + [f"{source}Rank" for source in SOURCES] + [
    "ruleLift", "customerOrders", "customerRecencyDays", "customerItemsOwned", "categoryAffinity", "itemMedianPrice", "itemTrend", "itemCustomers"]


def buildRecommenders(settings: dict) -> list:
    return [PopularityRecommender(), AssociationRuleRecommender(settings["minRuleSupportCount"]), ItemSimilarityRecommender(),
            ImplicitFactorRecommender(settings["svdComponents"], randomSeed())]


def fitAndScore(data: InteractionData, settings: dict) -> tuple[dict, dict]:
    recommenders, scores = {}, {}
    for recommender in buildRecommenders(settings):
        recommender.fit(data)
        recommenders[recommender.name] = recommender
        scores[recommender.name] = recommender.score(data)
    return recommenders, scores


def futureNewItems(lines: pd.DataFrame, data: InteractionData, start: pd.Timestamp, end: pd.Timestamp) -> dict:
    # Items each known customer bought in [start, end) that they had not bought before `start`.
    future = lines.loc[(lines["invoiceDate"] >= start) & (lines["invoiceDate"] < end) & lines["customerId"].isin(data.customerPosition)
                       & lines["stockCode"].isin(data.itemIndex.position)]
    owned = data.history.groupby("customerId")["stockCode"].apply(set)
    truth = {}
    for customer, items in future.groupby("customerId")["stockCode"].apply(set).items():
        truth[customer] = items - owned.get(customer, set())
    return truth


def toLists(data: InteractionData, topIndex: np.ndarray) -> dict:
    return {customer: list(data.itemIndex.items[topIndex[row]]) for row, customer in enumerate(data.customers)}


def rankFusion(scores: dict, depth: int) -> np.ndarray:
    # Reciprocal-rank fusion of the four sources (no training): sum of 1 / (60 + rank).
    fused = None
    for source in SOURCES:
        top = topItems(scores[source], depth)
        contribution = np.zeros_like(scores[source])
        rows = np.arange(top.shape[0])[:, None]
        contribution[rows, top] = 1.0 / (60 + np.arange(1, depth + 1))[None, :]
        fused = contribution if fused is None else fused + contribution
    return fused


def candidateFrame(data: InteractionData, scores: dict, recommenders: dict, lines: pd.DataFrame, depth: int) -> pd.DataFrame:
    # Union of each source's top-`depth` items per customer, with features for the reranker.
    pairs = set()
    ranks = {}
    for source in SOURCES:
        top = topItems(scores[source], depth)
        rankMatrix = np.full(scores[source].shape, depth + 1, dtype=np.int16)
        rows = np.arange(top.shape[0])[:, None]
        rankMatrix[rows, top] = np.arange(1, depth + 1)[None, :]
        ranks[source] = rankMatrix
        pairs.update(zip(np.repeat(np.arange(top.shape[0]), top.shape[1]), top.ravel()))
    rows, columns = map(np.asarray, zip(*sorted(pairs)))
    frame = pd.DataFrame({"row": rows, "column": columns})
    for source in SOURCES:
        values = scores[source][rows, columns]
        frame[f"{source}Score"] = np.where(np.isfinite(values), values, 0.0)
        frame[f"{source}Rank"] = ranks[source][rows, columns]
    frame["ruleLift"] = [recommenders["associationRules"].rules.lift[data.binary[row].indices, column].max() if data.binary[row].nnz else 0.0
                         for row, column in zip(rows, columns)]

    history = data.history
    customerStats = history.groupby("customerId").agg(orders=("invoice", "nunique"), last=("invoiceDate", "max"))
    customers = data.customers[rows]
    frame["customerId"] = customers
    frame["stockCode"] = data.itemIndex.items[columns]
    frame["customerOrders"] = customerStats["orders"].reindex(customers).to_numpy()
    frame["customerRecencyDays"] = (data.cutoff - customerStats["last"].reindex(customers)).dt.days.to_numpy()
    frame["customerItemsOwned"] = np.asarray(data.binary.sum(axis=1)).ravel()[rows]

    category = lines.drop_duplicates("stockCode").set_index("stockCode")["category"]
    categoryShare = history.pivot_table(index="customerId", columns="category", values="revenue", aggfunc="sum", fill_value=0)
    categoryShare = categoryShare.div(categoryShare.sum(axis=1), axis=0)
    itemCategory = category.reindex(frame["stockCode"]).to_numpy()
    shareLookup = categoryShare.stack()
    frame["categoryAffinity"] = shareLookup.reindex(list(zip(customers, itemCategory))).fillna(0).to_numpy()

    itemStats = history.groupby("stockCode").agg(itemMedianPrice=("price", "median"), itemCustomers=("customerId", "nunique"))
    recent = history.loc[history["invoiceDate"] >= data.cutoff - pd.Timedelta(days=30)].groupby("stockCode")["customerId"].nunique()
    prior = history.loc[(history["invoiceDate"] < data.cutoff - pd.Timedelta(days=30)) & (history["invoiceDate"] >= data.cutoff - pd.Timedelta(days=90))].groupby("stockCode")["customerId"].nunique()
    itemStats["itemTrend"] = np.log1p(recent.reindex(itemStats.index).fillna(0)) - np.log1p(prior.reindex(itemStats.index).fillna(0) / 2)
    frame = frame.join(itemStats, on="stockCode")
    return frame


def labelCandidates(frame: pd.DataFrame, truth: dict) -> pd.DataFrame:
    frame = frame.copy()
    frame["label"] = [int(item in truth.get(customer, set())) for customer, item in zip(frame["customerId"], frame["stockCode"])]
    return frame


def sampleTraining(frame: pd.DataFrame, negativesPerPositive: int, seed: int) -> pd.DataFrame:
    # All positives plus a random sample of negatives from customers who had at least one positive.
    positives = frame.loc[frame["label"] == 1]
    activeCustomers = set(positives["customerId"])
    negatives = frame.loc[(frame["label"] == 0) & frame["customerId"].isin(activeCustomers)]
    negatives = negatives.sample(n=min(len(negatives), negativesPerPositive * len(positives)), random_state=seed)
    return pd.concat([positives, negatives]).sample(frac=1.0, random_state=seed)


def rerankedTop(frame: pd.DataFrame, model, data: InteractionData, k: int) -> dict:
    frame = frame.assign(score=model.predict_proba(frame[RERANK_FEATURES])[:, 1])
    ordered = frame.sort_values(["customerId", "score"], ascending=[True, False])
    return ordered.groupby("customerId")["stockCode"].apply(lambda items: list(items[:k])).to_dict(), frame


def evaluateColdStart(lines: pd.DataFrame, data: InteractionData, recommenders: dict, start: pd.Timestamp, end: pd.Timestamp, k: int) -> dict:
    # Customers first seen in the test window get the popularity fallback; measured on what they bought.
    future = lines.loc[(lines["invoiceDate"] >= start) & (lines["invoiceDate"] < end) & lines["hasCustomer"]]
    newCustomers = set(future["customerId"]) - set(data.customerPosition)
    truth = future.loc[future["customerId"].isin(newCustomers) & future["stockCode"].isin(data.itemIndex.position)].groupby("customerId")["stockCode"].apply(set).to_dict()
    ranking = list(data.itemIndex.items[np.argsort(-recommenders["popularity"].itemScores)[:k]])
    metrics = recommendationMetrics({customer: ranking for customer in truth}, truth, k, len(data.itemIndex))
    metrics["newCustomers"] = len(newCustomers)
    return metrics


def plotComparison(table: pd.DataFrame, k: int) -> None:
    metrics = [f"precisionAt{k}", f"recallAt{k}", f"hitRateAt{k}", f"ndcgAt{k}"]
    titles = [f"Precision@{k}", f"Recall@{k}", f"Hit rate@{k}", f"NDCG@{k}"]
    figure, axes = newFigure(14, 4, ncols=4)
    ordered = table.sort_values(f"ndcgAt{k}")
    for axis, metric, title in zip(axes, metrics, titles):
        colors = [ORANGE if method == "reranker" else (MUTED if method == "popularity" else BLUE) for method in ordered["method"]]
        errors = [ordered[metric] - ordered[f"{metric}CiLow"], ordered[f"{metric}CiHigh"] - ordered[metric]]
        axis.barh(ordered["label"], ordered[metric], xerr=errors, color=colors, height=0.6, ecolor=INK_SECONDARY)
        axis.set_title(title)
        if axis is not axes[0]:
            axis.set_yticklabels([])
    best = table.sort_values(f"ndcgAt{k}", ascending=False).iloc[0]
    popularity = table.set_index("method").loc["popularity"]
    saveFigure(figure, "rec_model_comparison", "Products", "Recommendation accuracy on future purchases",
               f"On Sep-Dec 2011 purchases of products new to each customer, {best['label']} reaches hit rate@{k} {best[f'hitRateAt{k}']:.1%} and NDCG@{k} "
               f"{best[f'ndcgAt{k}']:.3f}, versus {popularity[f'hitRateAt{k}']:.1%} and {popularity[f'ndcgAt{k}']:.3f} for popularity. Bars show 95% bootstrap intervals over customers.",
               "Personalized cross-sell lists find products customers will actually add far more often than a generic bestseller list.")


def plotRules(rules: pd.DataFrame) -> None:
    top = rules.sort_values("lift", ascending=False).drop_duplicates(subset=["pairCount"]).head(12).iloc[::-1]
    figure, axis = newFigure(11, 5.2)
    labels = [f"{a[:26]} → {b[:26]}" for a, b in zip(top["antecedentDescription"], top["consequentDescription"])]
    axis.barh(labels, top["lift"], color=BLUE, height=0.6)
    for position, (lift, confidence, count) in enumerate(zip(top["lift"], top["confidence"], top["pairCount"])):
        axis.text(lift * 1.01, position, f"conf {confidence:.0%}, {count:.0f} baskets", va="center", fontsize=8, color=INK_SECONDARY)
    axis.set_xlabel("Lift (x more likely than chance)")
    axis.set_xlim(0, top["lift"].max() * 1.3)
    axis.set_title("Strongest association rules (history to Sep 2011)")
    saveFigure(figure, "rec_top_rules", "Products", "Top association rules by lift",
               f"The strongest rules have lift above {top['lift'].min():.0f}: buying one item makes the paired item many times more likely in the same basket. "
               "Most are matching sets (same design in another colour or size).",
               "Rules give a human-readable reason for every cross-sell suggestion, which makes recommendations easy to trust and act on.")


def plotRerankerImportance(importance: pd.DataFrame) -> None:
    top = importance.head(12).iloc[::-1]
    figure, axis = newFigure(8, 5)
    axis.barh(top["feature"], top["importance"], xerr=top["std"], color=BLUE, ecolor=MUTED, height=0.6)
    axis.set_xlabel("Drop in average precision when shuffled")
    axis.set_title("What the learned reranker relies on")
    saveFigure(figure, "rec_reranker_importance", "Products", "Reranker feature importance",
               f"The reranker leans most on {', '.join(top['feature'].iloc[::-1].head(3))}: it blends signals from several recommenders with customer and item context.",
               "Combining evidence sources is what lifts accuracy over any single method.")


def run() -> dict:
    settings = loadConfig("models")["recommendations"]
    seed, k, depth = randomSeed(), settings["k"], settings["candidatesPerSource"]
    lines = loadFrame("processed", "salesLines")
    descriptions = lines.drop_duplicates("stockCode").set_index("stockCode")["description"]
    trainCutoff, testCutoff, dataEnd = (pd.Timestamp(settings[key]) for key in ("trainCutoff", "testCutoff", "dataEnd"))

    # Reranker training data from the earlier window
    trainData = InteractionData(lines, trainCutoff, settings["minItemCustomers"])
    trainRecommenders, trainScores = fitAndScore(trainData, settings)
    trainTruth = futureNewItems(lines, trainData, trainCutoff, testCutoff)
    trainCandidates = labelCandidates(candidateFrame(trainData, trainScores, trainRecommenders, lines, depth), trainTruth)
    trainSample = sampleTraining(trainCandidates, settings["negativesPerPositive"], seed)
    reranker = HistGradientBoostingClassifier(learning_rate=0.05, max_depth=4, max_iter=300, random_state=seed).fit(trainSample[RERANK_FEATURES], trainSample["label"])

    # Test evaluation
    testData = InteractionData(lines, testCutoff, settings["minItemCustomers"])
    testRecommenders, testScores = fitAndScore(testData, settings)
    truth = futureNewItems(lines, testData, testCutoff, dataEnd)
    rows = []
    for source in SOURCES:
        metrics = recommendationMetrics(toLists(testData, topItems(testScores[source], k)), truth, k, len(testData.itemIndex), bootstrapDraws=500, seed=seed)
        rows.append({"method": source, **metrics})
    fusedLists = toLists(testData, topItems(rankFusion(testScores, depth), k))
    rows.append({"method": "rankFusion", **recommendationMetrics(fusedLists, truth, k, len(testData.itemIndex), bootstrapDraws=500, seed=seed)})
    testCandidates = labelCandidates(candidateFrame(testData, testScores, testRecommenders, lines, depth), truth)
    rerankedLists, scoredCandidates = rerankedTop(testCandidates, reranker, testData, k)
    rows.append({"method": "reranker", **recommendationMetrics(rerankedLists, truth, k, len(testData.itemIndex), bootstrapDraws=500, seed=seed)})
    table = pd.DataFrame(rows)
    table["label"] = table["method"].map(METHOD_LABELS)
    candidateRecall = float(testCandidates.groupby("customerId")["label"].sum().sum() / sum(len(items) for items in truth.values() if items))

    importance = permutation_importance(reranker, testCandidates[RERANK_FEATURES], testCandidates["label"], scoring="average_precision",
                                        n_repeats=3, random_state=seed, n_jobs=-1)
    importanceTable = pd.DataFrame({"feature": RERANK_FEATURES, "importance": importance.importances_mean, "std": importance.importances_std}).sort_values("importance", ascending=False)
    coldStart = evaluateColdStart(lines, testData, testRecommenders, testCutoff, dataEnd, k)
    rules = testRecommenders["associationRules"].rules.rulesTable(descriptions, top=0)

    saveTable(table, "rec_model_comparison")
    saveTable(importanceTable, "rec_reranker_importance")
    saveTable(rules.sort_values("lift", ascending=False).head(500), "rec_association_rules_top500")
    plotComparison(table, k)
    plotRules(rules)
    plotRerankerImportance(importanceTable)

    # Final recommendations: refit the reranker on the latest fully observed window, score at data end
    finalSample = sampleTraining(testCandidates, settings["negativesPerPositive"], seed)
    finalReranker = HistGradientBoostingClassifier(learning_rate=0.05, max_depth=4, max_iter=300, random_state=seed).fit(finalSample[RERANK_FEATURES], finalSample["label"])
    finalData = InteractionData(lines, dataEnd, settings["minItemCustomers"])
    finalRecommenders, finalScores = fitAndScore(finalData, settings)
    finalCandidates = candidateFrame(finalData, finalScores, finalRecommenders, lines, depth)
    finalLists, finalScored = rerankedTop(finalCandidates, finalReranker, finalData, 5)
    recommendations = finalScored.sort_values(["customerId", "score"], ascending=[True, False]).groupby("customerId").head(5).copy()
    recommendations["rank"] = recommendations.groupby("customerId").cumcount() + 1
    rulesModel = finalRecommenders["associationRules"]
    cfModel = finalRecommenders["itemCF"]
    evidence = []
    for row, column in zip(recommendations["row"], recommendations["column"]):
        ruleEvidence = rulesModel.evidence(finalData, row, column) if finalData.binary[row].nnz else {}
        cfEvidence = cfModel.evidence(finalData, row, column) if finalData.binary[row].nnz else {}
        evidence.append({**ruleEvidence, **cfEvidence})
    evidenceFrame = pd.DataFrame(evidence, index=recommendations.index)
    recommendations = recommendations.join(evidenceFrame)
    recommendations["description"] = recommendations["stockCode"].map(descriptions)
    recommendations["becauseBoughtDescription"] = recommendations["becauseBought"].map(descriptions)
    recommendations["popularityRankOverall"] = recommendations["popularityRank"]
    keep = ["customerId", "rank", "stockCode", "description", "score", "becauseBought", "becauseBoughtDescription", "confidence", "lift", "pairBaskets",
            "mostSimilarOwned", "similarity", "categoryAffinity", "popularityRankOverall", "itemCustomers"]
    recommendations = recommendations[keep].rename(columns={"score": "rerankerScore"})
    saveFrame(recommendations, "features", "crossSellRecommendations")
    recommendations.to_csv(PATHS["recommendations"] / "cross_sell_recommendations.csv", index=False)
    joblib.dump({"reranker": finalReranker, "features": RERANK_FEATURES, "trainedOnWindow": [str(testCutoff.date()), str(dataEnd.date())]},
                PATHS["models"] / "recommendation_reranker.joblib")

    summary = {
        "k": k, "trainCutoff": str(trainCutoff.date()), "testCutoff": str(testCutoff.date()), "dataEnd": str(dataEnd.date()),
        "catalogItems": len(testData.itemIndex), "testCustomers": len(testData.customers),
        "customersWithNewPurchases": sum(1 for items in truth.values() if items),
        "candidateRecall": candidateRecall, "trainingPairs": len(trainSample), "trainingPositives": int(trainSample["label"].sum()),
        "comparison": table.to_dict(orient="records"), "coldStart": coldStart,
        "svdExplainedVariance": testRecommenders["matrixFactorization"].explainedVariance,
        "rulesWithMinSupport": int(len(rules)), "finalRecommendationCustomers": int(recommendations["customerId"].nunique()),
    }
    saveJson(summary, "metrics", "recommendations")
    print(table[["label", f"precisionAt{k}", f"recallAt{k}", f"hitRateAt{k}", f"ndcgAt{k}", "catalogCoverage"]].to_string())
    print("cold start", coldStart, "candidate recall", candidateRecall)
    return summary


if __name__ == "__main__":
    # Run through the canonical module path so pickled objects reference it, not __main__
    import importlib

    importlib.import_module("opportunityEngine.models.recommendations.recommendationEngine").run()
