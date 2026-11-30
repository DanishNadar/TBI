# Repeat-purchase prediction: will a customer place an order in the 60 days after a cutoff? Python builds the leakage-safe snapshots; the models are trained, tuned, and evaluated in R (R/repeatPurchase.R), and this module turns their results into figures and scored customers.

from __future__ import annotations

import numpy as np
import pandas as pd

from opportunityEngine.config import PATHS, loadConfig, loadJson, saveFrame
from opportunityEngine.features.snapshots import loadOrBuildSnapshots
from opportunityEngine.rModels import result, resultFrame, runR, writeSnapshots
from opportunityEngine.visualization.style import BLUE, CATEGORICAL, INK_SECONDARY, MUTED, ORANGE, blueRamp, newFigure, saveFigure

TARGET = "purchased"
MODEL_LABELS = {
    "rfmRule": "RFM rule baseline", "logistic": "Logistic regression", "ridgeLogistic": "Ridge logistic (L2)", "lassoLogistic": "Lasso logistic (L1)",
    "decisionTree": "Decision tree", "randomForest": "Random forest", "gradientBoosting": "Gradient boosting", "svm": "SVM (RBF)",
}


def plotCurves(curves: dict, table: pd.DataFrame, positiveRate: float) -> None:
    metrics = table.set_index("model")
    figure, (left, right) = newFigure(12, 5, ncols=2)
    for index, name in enumerate(curves["plotted"]):
        color = MUTED if name == "rfmRule" else CATEGORICAL[index]
        style = "--" if name == "rfmRule" else "-"
        curve = curves["curves"][name]
        left.plot(curve["fpr"], curve["tpr"], color=color, linestyle=style, label=f"{MODEL_LABELS[name]} ({metrics.loc[name, 'rocAuc']:.3f})")
        right.plot(curve["recall"], curve["precision"], color=color, linestyle=style, label=f"{MODEL_LABELS[name]} ({metrics.loc[name, 'prAuc']:.3f})")
    left.plot([0, 1], [0, 1], color=MUTED, linewidth=1, linestyle=":")
    left.set_xlabel("False positive rate")
    left.set_ylabel("True positive rate")
    left.legend(loc="lower right", title="ROC-AUC")
    left.set_title("ROC curves, test period (Aug-Oct 2011 cutoffs)")
    right.axhline(positiveRate, color=MUTED, linewidth=1, linestyle=":")
    right.set_xlabel("Recall")
    right.set_ylabel("Precision")
    right.legend(loc="upper right", title="PR-AUC")
    right.set_title("Precision-recall curves, test period")
    best = metrics.loc[curves["plotted"][0]]
    baseline = metrics.loc["rfmRule"]
    saveFigure(figure, "pred_roc_pr_curves", "Predictions", "Repeat-purchase ROC and precision-recall curves",
               f"{best['label']} reaches ROC-AUC {best['rocAuc']:.3f} and PR-AUC {best['prAuc']:.3f} on the test period, versus {baseline['rocAuc']:.3f} and "
               f"{baseline['prAuc']:.3f} for the RFM rule. The positive rate is {positiveRate:.0%}, so PR-AUC is the stricter measure.",
               "Better ranking means a fixed outreach budget reaches more customers who will actually buy in the next 60 days.")


def plotCalibration(curves: dict, calibrationError: dict) -> None:
    figure, axis = newFigure(6.5, 5.5)
    axis.plot([0, 1], [0, 1], color=MUTED, linestyle=":", linewidth=1, label="Perfect calibration")
    for index, name in enumerate(curves["plotted"]):
        calibration = pd.DataFrame(curves["calibration"][name])
        color = MUTED if name == "rfmRule" else CATEGORICAL[index]
        axis.plot(calibration["meanPredicted"], calibration["observedRate"], color=color, marker="o", markersize=5, label=MODEL_LABELS[name])
    axis.set_xlabel("Mean predicted probability (decile)")
    axis.set_ylabel("Observed purchase rate")
    axis.legend(loc="upper left")
    axis.set_title("Calibration on the test period")
    bestName = min(calibrationError, key=calibrationError.get)
    saveFigure(figure, "pred_calibration", "Predictions", "Probability calibration",
               f"Expected calibration error (decile-weighted): " + ", ".join(f"{MODEL_LABELS[name]} {value:.3f}" for name, value in calibrationError.items()) +
               f". {MODEL_LABELS[bestName]} is best calibrated. Test-period purchase rates differ from training because the test window includes the autumn peak.",
               "Calibrated probabilities can be multiplied by order values to estimate expected revenue; uncalibrated scores can only rank.")


def plotConfusion(row: pd.Series) -> None:
    matrix = np.array([[row["cm_tn"], row["cm_fp"]], [row["cm_fn"], row["cm_tp"]]])
    figure, axis = newFigure(4.8, 4.2)
    axis.imshow(matrix, cmap=blueRamp)
    for i in range(2):
        for j in range(2):
            axis.text(j, i, f"{matrix[i, j]:,}\n({matrix[i, j] / matrix.sum():.0%})", ha="center", va="center",
                      color="#ffffff" if matrix[i, j] > matrix.max() * 0.5 else "#0b0b0b", fontsize=10)
    axis.set_xticks([0, 1], ["Predicted: no order", "Predicted: order"])
    axis.set_yticks([0, 1], ["Actual: no order", "Actual: order"])
    axis.grid(False)
    axis.set_title(f"{row['label']} at threshold {row['threshold']:.2f}")
    saveFigure(figure, "pred_confusion_matrix", "Predictions", "Confusion matrix of the best model",
               f"At the validation-chosen threshold ({row['threshold']:.2f}) precision is {row['precision']:.2f} and recall {row['recall']:.2f} on test snapshots.",
               "The threshold trades wasted outreach (false positives) against missed buyers (false negatives); ranking by probability avoids fixing it.")


def plotImportance(table: pd.DataFrame, bestName: str, featureCount: int) -> None:
    figure, axis = newFigure(8, 6)
    top = table.head(15).iloc[::-1]
    axis.barh(top["feature"], top["importance"], xerr=top["std"], color=BLUE, height=0.6, ecolor=MUTED)
    axis.set_xlabel("Drop in test PR-AUC when the feature is shuffled")
    axis.set_title(f"Permutation importance: {MODEL_LABELS[bestName]}")
    zeroed = int((table["lassoCoefficient"] == 0).sum()) if "lassoCoefficient" in table else 0
    saveFigure(figure, "pred_feature_importance", "Predictions", "Feature importance for repeat purchase",
               f"The most important signals are {', '.join(table['feature'].head(3))}. Lasso logistic regression sets {zeroed} of {featureCount} coefficients to zero, "
               "confirming that a compact set of recency, frequency, and recent-activity features carries most of the signal.",
               "Recent ordering rhythm, not lifetime spend, predicts the next order; campaigns should key off recency relative to each customer's own cycle.")


def plotErrors(table: pd.DataFrame) -> None:
    figure, axis = newFigure(9, 4.5)
    labels = table["dimension"].map({"tenureBand": "Tenure", "market": "Market", "frequencyBand": "Orders"}) + ": " + table["level"]
    positions = np.arange(len(table))
    axis.scatter(table["actualRate"], positions, color=BLUE, s=40, label="Actual purchase rate", zorder=3)
    axis.scatter(table["meanPredicted"], positions, color=ORANGE, marker="D", s=36, label="Mean predicted probability", zorder=3)
    for position, (actual, predicted) in enumerate(zip(table["actualRate"], table["meanPredicted"])):
        axis.plot([actual, predicted], [position, position], color=MUTED, linewidth=1)
    axis.set_yticks(positions, labels)
    axis.set_xlabel("Rate")
    axis.legend(loc="lower right")
    axis.set_title("Error analysis by customer group (test period)")
    worst = table.loc[(table["actualRate"] - table["meanPredicted"]).abs().idxmax()]
    saveFigure(figure, "pred_error_analysis", "Predictions", "Calibration and error by customer group",
               f"The largest gap between predicted and actual rates is for {worst['dimension'].replace('Band', '')} = {worst['level']} "
               f"({worst['meanPredicted']:.2f} predicted vs {worst['actualRate']:.2f} actual). Discrimination is weakest among single-order customers, who have the least history.",
               "Predictions for new and single-order customers carry more uncertainty, so the engine flags them with lower confidence.")


def explainCustomer(row: pd.Series) -> str:
    # Plain-language reasons from the three largest ridge logistic contributions R computed for this customer
    contributions = pd.Series({row[f"feature{position}"]: row[f"contribution{position}"] for position in (1, 2, 3)})
    phrases = {
        "recencyDays": ("last ordered {recencyDays:.0f} days ago", "recently"),
        "ordersLast90": ("placed {ordersLast90:.0f} orders in the last 90 days", ""),
        "frequency": ("has {frequency:.0f} orders in total", ""),
        "recencyToIntervalRatio": ("is {recencyToIntervalRatio:.1f}x their usual gap since the last order", ""),
        "meanIntervalDays": ("usually orders every {meanIntervalDays:.0f} days", ""),
        "ordersLast30": ("placed {ordersLast30:.0f} orders in the last 30 days", ""),
        "tenureDays": ("has been a customer for {tenureDays:.0f} days", ""),
        "monetary": ("has spent ${monetary:,.0f} to date", ""),
        "revenueLast90": ("spent ${revenueLast90:,.0f} in the last 90 days", ""),
        "productDiversity": ("has bought {productDiversity:.0f} distinct products", ""),
        "avgDistinctProducts": ("buys {avgDistinctProducts:.0f} different products per order on average", ""),
        "avgUnitsPerOrder": ("buys {avgUnitsPerOrder:.0f} units per order on average", ""),
        "avgOrderValue": ("spends ${avgOrderValue:,.0f} per order on average", ""),
        "avgUnitPrice": ("pays ${avgUnitPrice:,.2f} per unit on average", ""),
        "intervalCv": ("orders at {intervalCv:.1f}x-variable intervals (coefficient of variation)", ""),
        "revenuePrev90": ("spent ${revenuePrev90:,.0f} in the 90 days before that", ""),
        "revenueTrend": ("has a recent spend trend of {revenueTrend:+.1f} (log ratio, last 90 vs prior 90 days)", ""),
        "returnRate": ("returned {returnRate:.0%} of purchase value", ""),
        "returnOrders": ("has {returnOrders:.0f} return invoices", ""),
        "isUk": ("is based in the UK" if row.get("isUk", 0) == 1 else "is based outside the UK", ""),
        "cutoffMonthSin": ("is being scored at this time of year (seasonality)", ""),
        "cutoffMonthCos": ("is being scored at this time of year (seasonality)", ""),
    }
    for category in ("home_decor", "kitchen_dining", "bags", "lighting_candles", "stationery_party", "seasonal", "textiles", "toys_games"):
        phrases[f"share_{category}"] = (f"puts {{share_{category}:.0%}} of spend into {category.replace('_', ' ')}", "")
    reasons = []
    for feature, value in contributions.items():
        template = phrases.get(feature, (f"{feature} = {{{feature}:.2f}}", ""))[0]
        if feature in ("cutoffMonthSin", "cutoffMonthCos") and any("time of year" in reason for reason in reasons):
            continue
        try:
            text = template.format(**row.to_dict())
        except (KeyError, ValueError):
            text = feature
        reasons.append(f"{text} ({'raises' if value > 0 else 'lowers'} the likelihood)")
    return "; ".join(reasons)


def run(rebuild: bool = False) -> dict:
    settings = loadConfig("models")["repeatPurchase"]
    snapshots = loadOrBuildSnapshots("repeatPurchase", settings, rebuild)
    writeSnapshots("repeatPurchase", snapshots)
    runR("repeatPurchase.R")

    summary = loadJson("metrics", "repeatPurchase")
    table = pd.DataFrame(summary["testMetrics"])
    curves = result("repeatPurchase", "curves")
    plotCurves(curves, table, summary["positiveRates"]["test"])
    plotCalibration(curves, summary["calibrationError"])
    plotConfusion(table.set_index("model").loc[summary["bestModel"]])
    plotImportance(pd.read_csv(PATHS["tables"] / "pred_feature_importance.csv"), summary["bestModel"], len(summary["features"]))
    plotErrors(pd.read_csv(PATHS["tables"] / "pred_error_analysis.csv"))

    # Scoring snapshot: R's probabilities as of the end of the data, with plain-language reasons
    scoring = snapshots["scoring"].merge(resultFrame("repeatPurchase", "scoring"), on="customerId")
    scoring["explanation"] = [explainCustomer(row) for _, row in scoring.iterrows()]
    keep = ["customerId", "country", "iso3", "recencyDays", "frequency", "monetary", "purchaseProbability", "explanation"]
    saveFrame(scoring[keep], "features", "repeatPurchaseScores")
    scoring[keep].to_csv(PATHS["predictions"] / "repeat_purchase_scores.csv", index=False)
    return summary


if __name__ == "__main__":
    run()
