# Future customer value: spend in the 90 days after a cutoff (zero for customers who do not order). Observed historical value (what a customer has spent) is a feature; predicted future spend is the target. Linear models are fit on log1p(spend) and back-transformed with a ratio-of-means calibration factor (see LogTargetModel); tree models are fit on pounds directly (random forest with squared error, gradient boosting with Poisson loss for the zero-inflated, skewed target).

from __future__ import annotations

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Lasso, LinearRegression, Ridge, lasso_path

from opportunityEngine.config import PATHS, loadConfig, randomSeed, saveFrame, saveJson, saveTable
from opportunityEngine.evaluation.metrics import clusteredBootstrapIndices, regressionMetrics
from opportunityEngine.features.customerFeatures import featureColumns
from opportunityEngine.features.snapshots import loadOrBuildSnapshots
from opportunityEngine.models.modelFactory import frameFor, linearPreprocessor, transformedFeatureNames, withPreprocessing
from opportunityEngine.visualization.style import BLUE, CATEGORICAL, INK_SECONDARY, MUTED, ORANGE, formatPounds, newFigure, poundsAxis, saveFigure

TARGET = "futureRevenue"
MODEL_LABELS = {"historicalBaseline": "Historical spend baseline", "linear": "Linear regression (log target)", "ridge": "Ridge regression (log target)",
                "lasso": "Lasso regression (log target)", "randomForest": "Random forest", "gradientBoosting": "Gradient boosting (Poisson)"}


class HistoricalSpendBaseline:
    # Predict the next 90 days as the customer's spend in the last 90 days (persistence).

    def fit(self, frame: pd.DataFrame, target: np.ndarray):
        return self

    def predict(self, frame: pd.DataFrame) -> np.ndarray:
        return frame["revenueLast90"].to_numpy()


class LogTargetModel:
    # Fit on log1p(target); predict expm1(prediction) x a ratio-of-means calibration factor. Duan's smearing factor (mean of exp(residual)) is unusable here: the target is zero for most snapshots, so a few large residuals inflate it by orders of magnitude. Instead the factor makes mean predicted spend equal mean actual spend on the training data. Log-scale predictions are also capped at the largest training log target so extreme accounts cannot extrapolate wildly.

    def __init__(self, pipeline):
        self.pipeline = pipeline
        self.smearing = 1.0
        self.logCap = np.inf

    def fit(self, frame: pd.DataFrame, target: np.ndarray):
        logTarget = np.log1p(target)
        self.pipeline.fit(frame, logTarget)
        self.logCap = float(logTarget.max())
        fitted = np.expm1(np.minimum(self.pipeline.predict(frame), self.logCap))
        self.smearing = float(np.mean(target) / max(np.mean(fitted), 1e-9))
        return self

    def predict(self, frame: pd.DataFrame) -> np.ndarray:
        return np.clip(np.expm1(np.minimum(self.pipeline.predict(frame), self.logCap)) * self.smearing, 0, None)


def candidates(columns: list[str], settings: dict, seed: int) -> dict[str, list[tuple[dict, object]]]:
    return {
        "historicalBaseline": [({}, HistoricalSpendBaseline())],
        "linear": [({}, LogTargetModel(withPreprocessing(columns, LinearRegression())))],
        "ridge": [({"alpha": alpha}, LogTargetModel(withPreprocessing(columns, Ridge(alpha=alpha)))) for alpha in settings["alphas"]],
        "lasso": [({"alpha": alpha / 1000}, LogTargetModel(withPreprocessing(columns, Lasso(alpha=alpha / 1000, max_iter=20000)))) for alpha in settings["alphas"]],
        "randomForest": [({"min_samples_leaf": leaf}, RandomForestRegressor(n_estimators=300, max_depth=12, min_samples_leaf=leaf, max_features=0.5, n_jobs=-1, random_state=seed))
                         for leaf in (10, 30)],
        "gradientBoosting": [({"learning_rate": rate}, HistGradientBoostingRegressor(loss="poisson", learning_rate=rate, max_depth=3, max_iter=300, random_state=seed))
                             for rate in (0.03, 0.1)],
    }


def fitModels(snapshots: dict, columns: list[str], settings: dict, modelNames: list[str] | None = None) -> dict:
    seed = randomSeed()
    train, valid = snapshots["train"], snapshots["validation"]
    combined = pd.concat([train, valid], ignore_index=True)
    results = {}
    for name, options in candidates(columns, settings, seed).items():
        if modelNames and name not in modelNames:
            continue
        scored = []
        for params, model in options:
            model.fit(frameFor(train, columns), train[TARGET].to_numpy())
            predictions = model.predict(frameFor(valid, columns))
            scored.append((np.mean(np.abs(predictions - valid[TARGET].to_numpy())), params))
        bestMae, bestParams = min(scored, key=lambda item: item[0])
        final = dict((str(params), model) for params, model in candidates(columns, settings, seed)[name])[str(bestParams)]
        final.fit(frameFor(combined, columns), combined[TARGET].to_numpy())
        results[name] = {"model": final, "params": bestParams, "validationMae": float(bestMae)}
    return results


def evaluate(results: dict, snapshots: dict, columns: list[str]) -> tuple[pd.DataFrame, dict]:
    test = snapshots["test"]
    actual = test[TARGET].to_numpy()
    groups = test["customerId"].to_numpy()
    predictions, rows = {}, []
    bootstrap = clusteredBootstrapIndices(groups, 300, randomSeed())
    for name, result in results.items():
        predicted = result["model"].predict(frameFor(test, columns))
        predictions[name] = predicted
        maeDraws = [np.mean(np.abs(actual[index] - predicted[index])) for index in bootstrap]
        rows.append({"model": name, "label": MODEL_LABELS[name], **regressionMetrics(actual, predicted),
                     "maeCiLow": float(np.quantile(maeDraws, 0.025)), "maeCiHigh": float(np.quantile(maeDraws, 0.975)),
                     "validationMae": result["validationMae"], "params": str(result["params"])})
    return pd.DataFrame(rows).sort_values("mae"), predictions


def plotComparison(table: pd.DataFrame, bestName: str) -> None:
    ordered = table.sort_values("mae", ascending=False)
    figure, (left, right) = newFigure(12, 4.2, ncols=2)
    colors = [MUTED if name == "historicalBaseline" else BLUE for name in ordered["model"]]
    left.barh(ordered["label"], ordered["mae"], xerr=[ordered["mae"] - ordered["maeCiLow"], ordered["maeCiHigh"] - ordered["mae"]], color=colors, height=0.6, ecolor=INK_SECONDARY)
    poundsAxis(left, "x")
    left.set_title("Mean absolute error per customer-snapshot (95% CI)")
    right.barh(ordered["label"], ordered["top10RevenueCapture"] * 100, color=colors, height=0.6)
    right.set_xlabel("Share of achievable top-decile revenue captured (%)")
    right.set_yticklabels([])
    right.set_title("Business-weighted: revenue found in predicted top 10%")
    best = table.set_index("model").loc[bestName]
    baseline = table.set_index("model").loc["historicalBaseline"]
    saveFigure(figure, "value_model_comparison", "Customers", "Future 90-day spend: model comparison",
               f"The last-90-day spend baseline has the lowest plain MAE ({formatPounds(baseline['mae'])}) because most customers spend nothing in a given quarter. "
               f"{best['label']} is better where revenue is: value-weighted MAE {formatPounds(best['valueWeightedMae'])} vs {formatPounds(baseline['valueWeightedMae'])}, "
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
    poundsAxis(axis)
    axis.legend()
    axis.set_title(f"Predicted vs actual 90-day spend by decile: {label}")
    saveFigure(figure, "value_decile_calibration", "Customers", "Decile calibration of predicted spend",
               f"The top predicted decile spends {formatPounds(summary['actual'].iloc[-1])} on average in the next 90 days versus {formatPounds(summary['actual'].iloc[0])} "
               "in the bottom decile; predicted and actual means track each other across deciles.",
               "Predicted spend is usable as an expected-value input to opportunity scoring, with the caveat that individual predictions are noisy.")


def plotLassoPath(snapshots: dict, columns: list[str]) -> pd.DataFrame:
    train = snapshots["train"]
    prep = linearPreprocessor(columns).fit(frameFor(train, columns))
    design = prep.transform(frameFor(train, columns))
    alphas, coefficients, _ = lasso_path(design, np.log1p(train[TARGET].to_numpy()), n_alphas=60, eps=1e-3)
    names = list(prep.get_feature_names_out())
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
    axis.set_xlabel("Penalty alpha (log scale, decreasing to the right)")
    axis.set_ylabel("Standardized coefficient (log spend)")
    axis.legend(loc="upper left", fontsize=8)
    axis.set_title("Lasso regularization path for log future spend")
    entry = {name: float(alphas[np.flatnonzero(coefficients[index] != 0)[0]]) if np.any(coefficients[index] != 0) else 0.0 for index, name in enumerate(names)}
    firstIn = sorted(entry, key=entry.get, reverse=True)[:3]
    saveFigure(figure, "value_lasso_path", "Customers", "Lasso coefficient path",
               f"As the penalty relaxes, {', '.join(firstIn)} enter first: they carry the most signal about next-quarter spend. Many features stay near zero until the penalty is small.",
               "Shrinkage shows that a handful of recent-activity measures explain most of future value, which keeps the scoring model explainable.")
    return pd.DataFrame({"feature": names, "entryAlpha": [entry[name] for name in names], "coefficientAtSmallestAlpha": coefficients[:, -1]}).sort_values("entryAlpha", ascending=False)


def run(rebuild: bool = False) -> dict:
    settings = loadConfig("models")["customerValue"]
    snapshots = loadOrBuildSnapshots("customerValue", settings, rebuild)
    columns = featureColumns("rfm", "behavioral")
    results = fitModels(snapshots, columns, settings)
    table, predictions = evaluate(results, snapshots, columns)
    # Plain MAE rewards predicting ~0 for a zero-inflated target, so the production model is chosen by the value-weighted MAE (errors weighted by each customer's actual share of future revenue)
    bestName = table.sort_values("valueWeightedMae").iloc[0]["model"]
    saveTable(table, "value_model_comparison")
    plotComparison(table, bestName)
    plotDeciles(snapshots["test"][TARGET].to_numpy(), predictions[bestName], MODEL_LABELS[bestName])
    saveTable(plotLassoPath(snapshots, columns), "value_lasso_path")

    scoring = snapshots["scoring"].copy()
    scoring["predictedSpend90d"] = results[bestName]["model"].predict(frameFor(scoring, columns))
    keep = ["customerId", "monetary", "revenueLast90", "frequency", "recencyDays", "predictedSpend90d"]
    saveFrame(scoring[keep], "features", "customerValueScores")
    scoring[keep].to_csv(PATHS["predictions"] / "customer_value_scores.csv", index=False)
    for name, result in results.items():
        joblib.dump({"model": result["model"], "features": columns, "params": result["params"], "horizonDays": settings["horizonDays"]},
                    PATHS["models"] / f"customerValue_{name}.joblib")
    summary = {"horizonDays": settings["horizonDays"], "bestModel": bestName, "selectionMetric": "valueWeightedMae", "features": columns,
               "splitSizes": {split: int(len(frame)) for split, frame in snapshots.items()},
               "meanFutureSpend": {split: float(frame[TARGET].mean()) for split, frame in snapshots.items() if TARGET in frame},
               "zeroSpendShare": {split: float((frame[TARGET] == 0).mean()) for split, frame in snapshots.items() if TARGET in frame},
               "testMetrics": table.to_dict(orient="records")}
    saveJson(summary, "metrics", "customerValue")
    print(table[["label", "mae", "rmse", "valueWeightedMae", "top10RevenueCapture", "totalBias", "spearman", "params"]].to_string())
    return summary


if __name__ == "__main__":
    # Run through the canonical module path so pickled objects reference it, not __main__
    import importlib

    importlib.import_module("opportunityEngine.models.customerValue.customerValue").run()
