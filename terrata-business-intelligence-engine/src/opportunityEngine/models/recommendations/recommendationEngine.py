# Cross-sell recommendations. R/recommendations.R builds the four candidate recommenders (popularity, association rules, item-item CF, SVD), trains a gradient-boosted reranker, and evaluates every method on later purchases. Temporal protocol - Reranker training: history before 2011-06-01, labels = new items bought 2011-06-01..2011-08-31. - Test: history before 2011-09-01, truth = items new to the customer bought 2011-09-01..2011-12-09. - Final recommendations: history to the end of the data, reranker refit on the test-period labels. This module prepares the purchase history and turns R's results into figures and the exported lists.

from __future__ import annotations

import pandas as pd

from opportunityEngine.config import PATHS, loadFrame, loadJson, saveFrame
from opportunityEngine.rModels import resultFrame, runR, writeInput
from opportunityEngine.visualization.style import BLUE, INK_SECONDARY, MUTED, ORANGE, newFigure, saveFigure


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
    lines = loadFrame("processed", "salesLines")
    descriptions = lines.drop_duplicates("stockCode").set_index("stockCode")["description"]
    history = lines.loc[lines["hasCustomer"], ["invoice", "invoiceDate", "customerId", "stockCode", "category", "revenue", "price"]]
    writeInput(history.assign(customerId=history["customerId"].astype(int), stockCode=history["stockCode"].astype(str)), "recommendation_lines.csv")
    runR("recommendations.R")

    summary = loadJson("metrics", "recommendations")
    table = pd.read_csv(PATHS["tables"] / "rec_model_comparison.csv")
    rules = resultFrame("recommendations", "topRules")
    rules["antecedentDescription"] = rules["antecedent"].astype(str).map(descriptions)
    rules["consequentDescription"] = rules["consequent"].astype(str).map(descriptions)
    rules.to_csv(PATHS["tables"] / "rec_association_rules_top500.csv", index=False)
    plotComparison(table, summary["k"])
    plotRules(rules)
    plotRerankerImportance(pd.read_csv(PATHS["tables"] / "rec_reranker_importance.csv"))

    recommendations = resultFrame("recommendations", "finalRecommendations").rename(columns={"score": "rerankerScore", "popularityRank": "popularityRankOverall"})
    recommendations["stockCode"] = recommendations["stockCode"].astype(str)
    recommendations["description"] = recommendations["stockCode"].map(descriptions)
    recommendations["becauseBoughtDescription"] = recommendations["becauseBought"].astype(str).map(descriptions)
    keep = ["customerId", "rank", "stockCode", "description", "rerankerScore", "becauseBought", "becauseBoughtDescription", "confidence", "lift", "pairBaskets",
            "mostSimilarOwned", "similarity", "categoryAffinity", "popularityRankOverall", "itemCustomers"]
    recommendations = recommendations[keep]
    saveFrame(recommendations, "features", "crossSellRecommendations")
    recommendations.to_csv(PATHS["recommendations"] / "cross_sell_recommendations.csv", index=False)
    return summary


if __name__ == "__main__":
    run()
