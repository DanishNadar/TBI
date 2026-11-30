# Future customer value: spend in the 90 days after a cutoff (zero for customers who do not order). Python builds the snapshots; R/customerValue.R fits and evaluates the historical baseline, log-target linear, ridge, and lasso models, a random forest, and Poisson gradient boosting. This module draws the figures and saves the scored customers.

from __future__ import annotations

import numpy as np
import pandas as pd

from opportunityEngine.config import PATHS, loadConfig, loadJson, saveFrame
from opportunityEngine.features.snapshots import loadOrBuildSnapshots
from opportunityEngine.rModels import result, resultFrame, runR, writeSnapshots
from opportunityEngine.visualization.style import BLUE, CATEGORICAL, INK_SECONDARY, MUTED, ORANGE, formatUsd, newFigure, usdAxis, saveFigure

TARGET = "futureRevenue"
MODEL_LABELS = {"historicalBaseline": "Historical spend baseline", "linear": "Linear regression (log target)", "ridge": "Ridge regression (log target)",
                "lasso": "Lasso regression (log target)", "randomForest": "Random forest", "gradientBoosting": "Gradient boosting (Poisson)"}


def plotComparison(table: pd.DataFrame, bestName: str) -> None:
    ordered = table.sort_values("mae", ascending=False)
    figure, (left, right) = newFigure(12, 4.2, ncols=2)
    colors = [MUTED if name == "historicalBaseline" else BLUE for name in ordered["model"]]
    left.barh(ordered["label"], ordered["mae"], xerr=[ordered["mae"] - ordered["maeCiLow"], ordered["maeCiHigh"] - ordered["mae"]], color=colors, height=0.6, ecolor=INK_SECONDARY)
    usdAxis(left, "x")
    left.set_title("Mean absolute error per customer-snapshot (95% CI)")
    right.barh(ordered["label"], ordered["top10RevenueCapture"] * 100, color=colors, height=0.6)
    right.set_xlabel("Share of achievable top-decile revenue captured (%)")
    right.set_yticklabels([])
    right.set_title("Business-weighted: revenue found in predicted top 10%")
    best = table.set_index("model").loc[bestName]
    baseline = table.set_index("model").loc["historicalBaseline"]
    saveFigure(figure, "value_model_comparison", "Customers", "Future 90-day spend: model comparison",
               f"The last-90-day spend baseline has the lowest plain MAE ({formatUsd(baseline['mae'])}) because most customers spend nothing in a given quarter. "
               f"{best['label']} is better where revenue is: value-weighted MAE {formatUsd(best['valueWeightedMae'])} vs {formatUsd(baseline['valueWeightedMae'])}, "
               f"and its predicted top 10% hold {best['top10RevenueCapture']:.0%} of the revenue an oracle top 10% would hold (baseline {baseline['top10RevenueCapture']:.0%}).",
               "Ranking customers by predicted future spend, not past spend, focuses account management on where the next quarter's revenue will come from.")


def plotDeciles(actual: np.ndarray, predicted: np.ndarray, label: str) -> None:
    frame = pd.DataFrame({"actual": actual, "predicted": predicted})
    frame["decile"] = pd.qcut(frame["predicted"].rank(method="first"), 10, labels=False) + 1
    summary = frame.groupby("decile")[["actual", "predicted"]].mean()
    figure, axis = newFigure(8, 4.2)
    axis.plot(summary.index, summary["actual"], color=BLUE, marker="o", markersize=6, label="Actual mean spend")
    axis.plot(summary.index, summary["predicted"], color=ORANGE, marker="D", markersize=5, linestyle="--", label="Predicted mean spend")
    axis.set_xticks(range(1, 11))
    axis.set_xlabel("Predicted-spend decile (1 = lowest)")
    usdAxis(axis)
    axis.legend()
    axis.set_title(f"Predicted vs actual 90-day spend by decile: {label}")
    saveFigure(figure, "value_decile_calibration", "Customers", "Decile calibration of predicted spend",
               f"The top predicted decile spends {formatUsd(summary['actual'].iloc[-1])} on average in the next 90 days versus {formatUsd(summary['actual'].iloc[0])} "
               "in the bottom decile; predicted and actual means track each other across deciles.",
               "Predicted spend is usable as an expected-value input to opportunity scoring, with the caveat that individual predictions are noisy.")


def plotLassoPath(path: dict, table: pd.DataFrame) -> None:
    alphas = np.asarray(path["lambda"])
    names = list(path["coefficients"])
    coefficients = np.array([path["coefficients"][name] for name in names])
    figure, axis = newFigure(9, 5)
    final = pd.Series(coefficients[:, -1], index=names)
    highlight = final.abs().sort_values(ascending=False).index[:6]
    for index, name in enumerate(names):
        if name in highlight:
            axis.plot(alphas, coefficients[index], color=CATEGORICAL[list(highlight).index(name)], label=name, linewidth=2)
        else:
            axis.plot(alphas, coefficients[index], color=MUTED, linewidth=0.8, alpha=0.6)
    axis.set_xscale("log")
    axis.invert_xaxis()
    axis.set_xlabel("Penalty lambda (log scale, decreasing to the right)")
    axis.set_ylabel("Standardized coefficient (log spend)")
    axis.legend(loc="upper left", fontsize=8)
    axis.set_title("Lasso regularization path for log future spend")
    firstIn = list(table["feature"].head(3))
    saveFigure(figure, "value_lasso_path", "Customers", "Lasso coefficient path",
               f"As the penalty relaxes, {', '.join(firstIn)} enter first: they carry the most signal about next-quarter spend. Many features stay near zero until the penalty is small.",
               "Shrinkage shows that a handful of recent-activity measures explain most of future value, which keeps the scoring model explainable.")


def run(rebuild: bool = False) -> dict:
    settings = loadConfig("models")["customerValue"]
    snapshots = loadOrBuildSnapshots("customerValue", settings, rebuild)
    writeSnapshots("customerValue", snapshots)
    runR("customerValue.R")

    summary = loadJson("metrics", "customerValue")
    table = pd.DataFrame(summary["testMetrics"])
    bestName = summary["bestModel"]
    plotComparison(table, bestName)
    predictions = resultFrame("customerValue", "testPredictions")
    plotDeciles(predictions[TARGET].to_numpy(), predictions[bestName].to_numpy(), MODEL_LABELS[bestName])
    plotLassoPath(result("customerValue", "lassoPath"), pd.read_csv(PATHS["tables"] / "value_lasso_path.csv"))

    scoring = snapshots["scoring"].merge(resultFrame("customerValue", "scoring"), on="customerId")
    keep = ["customerId", "monetary", "revenueLast90", "frequency", "recencyDays", "predictedSpend90d"]
    saveFrame(scoring[keep], "features", "customerValueScores")
    scoring[keep].to_csv(PATHS["predictions"] / "customer_value_scores.csv", index=False)
    return summary


if __name__ == "__main__":
    run()
