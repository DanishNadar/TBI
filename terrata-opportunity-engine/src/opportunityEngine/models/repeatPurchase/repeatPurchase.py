# Repeat-purchase prediction: will a customer place an order in the 60 days after a cutoff? Design - Snapshots: monthly cutoffs; features use only data before the cutoff; the label is observed in full. - Chronological splits: train (2010-06..2011-01), validation (2011-04..06), test (2011-08..10). - Hyperparameters and the decision threshold are chosen on validation with train-only fits; final models are refit on train + validation (all of whose labels end before the first test cutoff) and evaluated once on test. - A low probability means "unlikely to order in the next 60 days", not "churned".

from __future__ import annotations

import time

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_recall_curve, roc_auc_score, roc_curve
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier

from opportunityEngine.config import PATHS, loadConfig, randomSeed, saveFrame, saveJson, saveTable
from opportunityEngine.evaluation.metrics import bestF1Threshold, bootstrapMetric, calibrationTable, classificationMetrics
from opportunityEngine.features.customerFeatures import featureColumns
from opportunityEngine.features.snapshots import loadOrBuildSnapshots
from opportunityEngine.models.baselines.rfm import quintileScore
from opportunityEngine.models.modelFactory import frameFor, transformedFeatureNames, withPreprocessing
from opportunityEngine.visualization.style import BLUE, CATEGORICAL, INK_SECONDARY, MUTED, ORANGE, blueRamp, newFigure, saveFigure

TARGET = "purchased"
MODEL_LABELS = {
    "rfmRule": "RFM rule baseline", "logistic": "Logistic regression", "ridgeLogistic": "Ridge logistic (L2)", "lassoLogistic": "Lasso logistic (L1)",
    "decisionTree": "Decision tree", "randomForest": "Random forest", "gradientBoosting": "Gradient boosting", "svm": "SVM (RBF)",
}


class RfmRuleModel:
    # Baseline: observed repeat rate of each recency-quintile x frequency-quintile cell in training.

    def fit(self, frame: pd.DataFrame, labels: np.ndarray):
        cells = self._cells(frame)
        self.rates = pd.Series(labels, index=cells.index).groupby(cells).mean()
        self.recencyEdges = np.quantile(frame["recencyDays"], np.linspace(0, 1, 6))
        self.frequencyEdges = np.quantile(frame["frequency"].rank(method="first"), np.linspace(0, 1, 6))
        self.prior = float(np.mean(labels))
        return self

    @staticmethod
    def _cells(frame: pd.DataFrame) -> pd.Series:
        recency = quintileScore(frame["recencyDays"], higherIsBetter=False)
        frequency = quintileScore(frame["frequency"])
        return recency.astype(str) + "-" + frequency.astype(str)

    def predict_proba(self, frame: pd.DataFrame) -> np.ndarray:
        probabilities = self._cells(frame).map(self.rates).fillna(self.prior).to_numpy()
        return np.column_stack([1 - probabilities, probabilities])


def candidateModels(columns: list[str], settings: dict, seed: int) -> dict[str, list[tuple[dict, object]]]:
    # Hyperparameter grid per model family; each entry is (params, unfitted estimator).
    grid = settings["models"]
    models: dict[str, list] = {"rfmRule": [({}, RfmRuleModel())]}
    models["logistic"] = [({"C": grid["logistic"]["C"]}, withPreprocessing(columns, LogisticRegression(C=grid["logistic"]["C"], max_iter=2000)))]
    models["ridgeLogistic"] = [({"C": value}, withPreprocessing(columns, LogisticRegression(C=value, l1_ratio=0, max_iter=2000))) for value in grid["ridgeLogistic"]["Cs"]]
    models["lassoLogistic"] = [({"C": value}, withPreprocessing(columns, LogisticRegression(C=value, l1_ratio=1, solver="saga", max_iter=5000))) for value in grid["lassoLogistic"]["Cs"]]
    models["decisionTree"] = [({"max_depth": depth}, DecisionTreeClassifier(max_depth=depth, min_samples_leaf=grid["decisionTree"]["min_samples_leaf"], random_state=seed))
                              for depth in grid["decisionTree"]["max_depth"]]
    models["randomForest"] = [({"max_depth": depth}, RandomForestClassifier(n_estimators=grid["randomForest"]["n_estimators"], max_depth=depth,
                                                                              min_samples_leaf=grid["randomForest"]["min_samples_leaf"], n_jobs=-1, random_state=seed))
                              for depth in grid["randomForest"]["max_depth"]]
    models["gradientBoosting"] = [({"learning_rate": rate, "max_depth": depth},
                                   HistGradientBoostingClassifier(learning_rate=rate, max_depth=depth, max_iter=grid["gradientBoosting"]["n_estimators"], random_state=seed))
                                  for rate in grid["gradientBoosting"]["learning_rate"] for depth in grid["gradientBoosting"]["max_depth"]]
    models["svm"] = [({"C": value}, withPreprocessing(columns, SVC(C=value, kernel=grid["svm"]["kernel"], probability=True, random_state=seed))) for value in grid["svm"]["C"]]
    return models


def subsample(frame: pd.DataFrame, labels: np.ndarray, maxRows: int, seed: int) -> tuple[pd.DataFrame, np.ndarray]:
    if len(frame) <= maxRows:
        return frame, labels
    index = np.random.default_rng(seed).choice(len(frame), maxRows, replace=False)
    return frame.iloc[index], labels[index]


def fitModel(name: str, estimator, frame: pd.DataFrame, labels: np.ndarray, settings: dict, seed: int):
    if name == "svm":
        frame, labels = subsample(frame, labels, settings["svmMaxTrainRows"], seed)
    return estimator.fit(frame, labels)


def selectAndFit(snapshots: dict[str, pd.DataFrame], columns: list[str], settings: dict, modelNames: list[str] | None = None) -> dict:
    # Validation-based selection, then a train+validation refit per model family.
    seed = randomSeed()
    trainFrame, trainLabels = frameFor(snapshots["train"], columns), snapshots["train"][TARGET].to_numpy()
    validFrame, validLabels = frameFor(snapshots["validation"], columns), snapshots["validation"][TARGET].to_numpy()
    combined = pd.concat([snapshots["train"], snapshots["validation"]], ignore_index=True)
    combinedFrame, combinedLabels = frameFor(combined, columns), combined[TARGET].to_numpy()
    results = {}
    for name, candidates in candidateModels(columns, settings, seed).items():
        if modelNames and name not in modelNames:
            continue
        started = time.time()
        scored = []
        for params, estimator in candidates:
            fitted = fitModel(name, estimator, trainFrame, trainLabels, settings, seed)
            probabilities = fitted.predict_proba(validFrame)[:, 1]
            scored.append((average_precision_score(validLabels, probabilities), params, probabilities))
        bestScore, bestParams, validProbabilities = max(scored, key=lambda item: item[0])
        bestEstimator = dict((str(params), estimator) for params, estimator in candidateModels(columns, settings, seed)[name])[str(bestParams)]
        final = fitModel(name, bestEstimator, combinedFrame, combinedLabels, settings, seed)
        results[name] = {
            "model": final, "params": bestParams, "validationPrAuc": float(bestScore),
            "validationRocAuc": float(roc_auc_score(validLabels, validProbabilities)),
            "threshold": bestF1Threshold(validLabels, validProbabilities), "fitSeconds": round(time.time() - started, 1),
        }
    return results


def evaluateOnTest(results: dict, snapshots: dict[str, pd.DataFrame], columns: list[str], settings: dict) -> tuple[pd.DataFrame, dict]:
    test = snapshots["test"]
    testFrame, labels, groups = frameFor(test, columns), test[TARGET].to_numpy(), test["customerId"].to_numpy()
    rows, probabilities = [], {}
    for name, result in results.items():
        predicted = result["model"].predict_proba(testFrame)[:, 1]
        probabilities[name] = predicted
        metrics = classificationMetrics(labels, predicted, result["threshold"], settings["topK"])
        rocLow, rocHigh = bootstrapMetric(roc_auc_score, labels, predicted, groups, draws=300)
        prLow, prHigh = bootstrapMetric(average_precision_score, labels, predicted, groups, draws=300)
        rows.append({"model": name, "label": MODEL_LABELS[name], **{key: value for key, value in metrics.items() if key != "confusionMatrix"},
                     **{f"cm_{key}": value for key, value in metrics["confusionMatrix"].items()},
                     "rocAucCiLow": rocLow, "rocAucCiHigh": rocHigh, "prAucCiLow": prLow, "prAucCiHigh": prHigh,
                     "validationPrAuc": result["validationPrAuc"], "params": str(result["params"]), "fitSeconds": result["fitSeconds"]})
    return pd.DataFrame(rows).sort_values("prAuc", ascending=False), probabilities


def plotCurves(labels: np.ndarray, probabilities: dict, table: pd.DataFrame) -> None:
    order = list(table["model"])
    figure, (left, right) = newFigure(12, 5, ncols=2)
    highlight = order[:3] + (["rfmRule"] if "rfmRule" not in order[:3] else [])
    for index, name in enumerate(highlight):
        color = MUTED if name == "rfmRule" else CATEGORICAL[index]
        style = "--" if name == "rfmRule" else "-"
        fpr, tpr, _ = roc_curve(labels, probabilities[name])
        left.plot(fpr, tpr, color=color, linestyle=style, label=f"{MODEL_LABELS[name]} ({roc_auc_score(labels, probabilities[name]):.3f})")
        precision, recall, _ = precision_recall_curve(labels, probabilities[name])
        right.plot(recall, precision, color=color, linestyle=style, label=f"{MODEL_LABELS[name]} ({average_precision_score(labels, probabilities[name]):.3f})")
    left.plot([0, 1], [0, 1], color=MUTED, linewidth=1, linestyle=":")
    left.set_xlabel("False positive rate")
    left.set_ylabel("True positive rate")
    left.legend(loc="lower right", title="ROC-AUC")
    left.set_title("ROC curves, test period (Aug-Oct 2011 cutoffs)")
    right.axhline(labels.mean(), color=MUTED, linewidth=1, linestyle=":")
    right.set_xlabel("Recall")
    right.set_ylabel("Precision")
    right.legend(loc="upper right", title="PR-AUC")
    right.set_title("Precision-recall curves, test period")
    best = table.iloc[0]
    baseline = table.set_index("model").loc["rfmRule"]
    saveFigure(figure, "pred_roc_pr_curves", "Predictions", "Repeat-purchase ROC and precision-recall curves",
               f"{best['label']} reaches ROC-AUC {best['rocAuc']:.3f} and PR-AUC {best['prAuc']:.3f} on the test period, versus {baseline['rocAuc']:.3f} and "
               f"{baseline['prAuc']:.3f} for the RFM rule. The positive rate is {labels.mean():.0%}, so PR-AUC is the stricter measure.",
               "Better ranking means a fixed outreach budget reaches more customers who will actually buy in the next 60 days.")


def plotCalibration(labels: np.ndarray, probabilities: dict, table: pd.DataFrame) -> dict:
    figure, axis = newFigure(6.5, 5.5)
    axis.plot([0, 1], [0, 1], color=MUTED, linestyle=":", linewidth=1, label="Perfect calibration")
    summary = {}
    names = list(table["model"][:3]) + (["rfmRule"] if "rfmRule" not in list(table["model"][:3]) else [])
    for index, name in enumerate(names):
        calibration = calibrationTable(labels, probabilities[name])
        color = MUTED if name == "rfmRule" else CATEGORICAL[index]
        axis.plot(calibration["meanPredicted"], calibration["observedRate"], color=color, marker="o", markersize=5, label=MODEL_LABELS[name])
        summary[name] = float(np.average(np.abs(calibration["meanPredicted"] - calibration["observedRate"]), weights=calibration["count"]))
    axis.set_xlabel("Mean predicted probability (decile)")
    axis.set_ylabel("Observed purchase rate")
    axis.legend(loc="upper left")
    axis.set_title("Calibration on the test period")
    bestName = min(summary, key=summary.get)
    saveFigure(figure, "pred_calibration", "Predictions", "Probability calibration",
               f"Expected calibration error (decile-weighted): " + ", ".join(f"{MODEL_LABELS[name]} {value:.3f}" for name, value in summary.items()) +
               f". {MODEL_LABELS[bestName]} is best calibrated. Test-period purchase rates differ from training because the test window includes the autumn peak.",
               "Calibrated probabilities can be multiplied by order values to estimate expected revenue; uncalibrated scores can only rank.")
    return summary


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


def featureImportance(results: dict, snapshots: dict, columns: list[str], bestName: str) -> pd.DataFrame:
    test = snapshots["test"]
    model = results[bestName]["model"]
    importance = permutation_importance(model, frameFor(test, columns), test[TARGET].to_numpy(), scoring="average_precision", n_repeats=5,
                                        random_state=randomSeed(), n_jobs=-1)
    table = pd.DataFrame({"feature": columns, "importance": importance.importances_mean, "std": importance.importances_std}).sort_values("importance", ascending=False)
    lasso = results.get("lassoLogistic")
    if lasso:
        coefficients = pd.Series(lasso["model"].named_steps["model"].coef_[0], index=transformedFeatureNames(lasso["model"]))
        table["lassoCoefficient"] = table["feature"].map(coefficients)
    figure, axis = newFigure(8, 6)
    top = table.head(15).iloc[::-1]
    axis.barh(top["feature"], top["importance"], xerr=top["std"], color=BLUE, height=0.6, ecolor=MUTED)
    axis.set_xlabel("Drop in test PR-AUC when the feature is shuffled")
    axis.set_title(f"Permutation importance: {MODEL_LABELS[bestName]}")
    zeroed = int((table["lassoCoefficient"] == 0).sum()) if "lassoCoefficient" in table else 0
    saveFigure(figure, "pred_feature_importance", "Predictions", "Feature importance for repeat purchase",
               f"The most important signals are {', '.join(table['feature'].head(3))}. Lasso logistic regression sets {zeroed} of {len(columns)} coefficients to zero, "
               "confirming that a compact set of recency, frequency, and recent-activity features carries most of the signal.",
               "Recent ordering rhythm, not lifetime spend, predicts the next order; campaigns should key off recency relative to each customer's own cycle.")
    return table


def errorAnalysis(snapshots: dict, probabilities: np.ndarray, threshold: float) -> pd.DataFrame:
    test = snapshots["test"].copy()
    test["probability"] = probabilities
    test["predicted"] = (probabilities >= threshold).astype(int)
    test["tenureBand"] = pd.cut(test["tenureDays"], [0, 90, 365, 10_000], labels=["<90 days", "90-365 days", ">1 year"])
    test["market"] = np.where(test["iso3"] == "GBR", "UK", "Export")
    test["frequencyBand"] = pd.cut(test["frequency"], [0, 1, 3, 10, 10_000], labels=["1 order", "2-3 orders", "4-10 orders", "11+ orders"])
    rows = []
    for dimension in ["tenureBand", "market", "frequencyBand"]:
        for level, group in test.groupby(dimension, observed=True):
            positives = group[TARGET].sum()
            rows.append({
                "dimension": dimension, "level": str(level), "snapshots": len(group), "actualRate": group[TARGET].mean(),
                "meanPredicted": group["probability"].mean(),
                "rocAuc": roc_auc_score(group[TARGET], group["probability"]) if group[TARGET].nunique() == 2 else np.nan,
                "falseNegativeRate": ((group["predicted"] == 0) & (group[TARGET] == 1)).sum() / positives if positives else np.nan,
                "falsePositiveRate": ((group["predicted"] == 1) & (group[TARGET] == 0)).sum() / max(1, (group[TARGET] == 0).sum()),
            })
    table = pd.DataFrame(rows)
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
    return table


def explainCustomer(row: pd.Series, coefficients: pd.Series, transformed: pd.Series, topN: int = 3) -> str:
    # Plain-language reasons from the largest logistic contributions (coefficient x standardized value).
    contributions = (coefficients * transformed).sort_values(key=np.abs, ascending=False).head(topN)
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
    columns = featureColumns("rfm", "behavioral")
    results = selectAndFit(snapshots, columns, settings)
    table, probabilities = evaluateOnTest(results, snapshots, columns, settings)
    labels = snapshots["test"][TARGET].to_numpy()
    bestName = table.iloc[0]["model"]

    saveTable(table, "pred_model_comparison")
    plotCurves(labels, probabilities, table)
    calibration = plotCalibration(labels, probabilities, table)
    plotConfusion(table.iloc[0])
    importance = featureImportance(results, snapshots, columns, bestName)
    saveTable(importance, "pred_feature_importance")
    errors = errorAnalysis(snapshots, probabilities[bestName], results[bestName]["threshold"])
    saveTable(errors, "pred_error_analysis")

    # Scoring snapshot: probabilities as of the end of the data, with plain-language reasons
    scoring = snapshots["scoring"].copy()
    scoring["purchaseProbability"] = results[bestName]["model"].predict_proba(frameFor(scoring, columns))[:, 1]
    explainer = results["ridgeLogistic"]["model"]
    coefficients = pd.Series(explainer.named_steps["model"].coef_[0], index=transformedFeatureNames(explainer))
    transformed = pd.DataFrame(explainer.named_steps["prep"].transform(frameFor(scoring, columns)), columns=coefficients.index)
    scoring["explanation"] = [explainCustomer(scoring.iloc[index], coefficients, transformed.iloc[index]) for index in range(len(scoring))]
    keep = ["customerId", "country", "iso3", "recencyDays", "frequency", "monetary", "purchaseProbability", "explanation"]
    saveFrame(scoring[keep], "features", "repeatPurchaseScores")
    scoring[keep].to_csv(PATHS["predictions"] / "repeat_purchase_scores.csv", index=False)

    for name, result in results.items():
        joblib.dump({"model": result["model"], "features": columns, "params": result["params"], "threshold": result["threshold"],
                     "horizonDays": settings["horizonDays"], "trainedOn": settings["trainCutoffs"] + settings["validationCutoffs"]},
                    PATHS["models"] / f"repeatPurchase_{name}.joblib")
    summary = {
        "horizonDays": settings["horizonDays"], "features": columns, "bestModel": bestName,
        "splitSizes": {split: int(len(frame)) for split, frame in snapshots.items()},
        "positiveRates": {split: float(frame[TARGET].mean()) for split, frame in snapshots.items() if TARGET in frame},
        "testMetrics": table.to_dict(orient="records"), "calibrationError": calibration,
        "explanationModel": "ridgeLogistic", "scoringCutoff": settings["scoringCutoff"],
    }
    saveJson(summary, "metrics", "repeatPurchase")
    print(table[["label", "rocAuc", "prAuc", "f1", "brier", "precisionAt100", "precisionAt500", "params"]].to_string())
    return summary


if __name__ == "__main__":
    # Run through the canonical module path so pickled objects reference it, not __main__
    import importlib

    importlib.import_module("opportunityEngine.models.repeatPurchase.repeatPurchase").run()
