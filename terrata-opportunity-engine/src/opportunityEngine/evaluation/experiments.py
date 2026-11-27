# Research experiments A-E: nested feature-set ablations on identical tasks, splits, and models. Experiments A-D add one block of information at a time to the customer-level repeat-purchase and customer-value tasks; Experiment E is the opportunity-ranking backtest. Each experiment's full configuration and results are written to experiments/<id>.json for reproducibility.

from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from opportunityEngine.config import PATHS, loadConfig, loadJson, randomSeed, saveJson, saveTable
from opportunityEngine.evaluation.metrics import clusteredBootstrapIndices, pairedBootstrapDifference, regressionMetrics
from opportunityEngine.features.customerFeatures import featureColumns
from opportunityEngine.features.snapshots import loadOrBuildSnapshots
from opportunityEngine.models.customerValue import customerValue
from opportunityEngine.models.modelFactory import frameFor
from opportunityEngine.models.repeatPurchase import repeatPurchase
from opportunityEngine.visualization.style import BLUE, CATEGORICAL, INK_SECONDARY, MUTED, newFigure, saveFigure


def repeatPurchaseExperiment(groups: list[str], models: list[str], snapshots: dict, settings: dict) -> dict:
    columns = featureColumns(*groups)
    results = repeatPurchase.selectAndFit(snapshots, columns, settings, modelNames=models)
    test = snapshots["test"]
    labels = test["purchased"].to_numpy()
    output = {}
    for name, result in results.items():
        probabilities = result["model"].predict_proba(frameFor(test, columns))[:, 1]
        output[name] = {"probabilities": probabilities, "rocAuc": float(roc_auc_score(labels, probabilities)),
                        "prAuc": float(average_precision_score(labels, probabilities)), "params": result["params"]}
    return output


def customerValueExperiment(groups: list[str], models: list[str], snapshots: dict, settings: dict) -> dict:
    columns = featureColumns(*groups)
    results = customerValue.fitModels(snapshots, columns, settings, modelNames=models)
    test = snapshots["test"]
    output = {}
    for name, result in results.items():
        predicted = result["model"].predict(frameFor(test, columns))
        output[name] = {"predictions": predicted, **regressionMetrics(test["futureRevenue"].to_numpy(), predicted), "params": result["params"]}
    return output


def maeDifference(actual: np.ndarray, first: np.ndarray, second: np.ndarray, groups: np.ndarray, draws: int) -> dict:
    observed = np.mean(np.abs(actual - second)) - np.mean(np.abs(actual - first))
    values = [np.mean(np.abs(actual[index] - second[index])) - np.mean(np.abs(actual[index] - first[index])) for index in clusteredBootstrapIndices(groups, draws, randomSeed())]
    return {"difference": float(observed), "ciLow": float(np.quantile(values, 0.025)), "ciHigh": float(np.quantile(values, 0.975)),
            "pValue": float(min(1.0, 2 * min(np.mean(np.asarray(values) <= 0), np.mean(np.asarray(values) >= 0))))}


def plotExperiments(table: pd.DataFrame) -> None:
    figure, (left, right) = newFigure(12, 4.4, ncols=2)
    experiments = ["A", "B", "C", "D"]
    for index, model in enumerate(table["model"].unique()):
        subset = table.loc[(table["task"] == "repeatPurchase") & (table["model"] == model)].set_index("experiment").reindex(experiments)
        if not subset["prAuc"].isna().all():
            left.plot(experiments, subset["prAuc"], color=CATEGORICAL[index], marker="o", markersize=6, label=model)
        subset = table.loc[(table["task"] == "customerValue") & (table["model"] == model)].set_index("experiment").reindex(experiments)
        if not subset["mae"].isna().all():
            right.plot(experiments, subset["mae"], color=CATEGORICAL[index], marker="o", markersize=6, label=model)
    left.set_xticks(range(4), ["A: RFM", "B: + behaviour", "C: + World Bank", "D: + Comtrade"])
    right.set_xticks(range(4), ["A: RFM", "B: + behaviour", "C: + World Bank", "D: + Comtrade"])
    left.set_ylabel("Test PR-AUC (higher is better)")
    right.set_ylabel("Test MAE, $ per customer (lower is better)")
    left.set_title("Repeat purchase within 60 days")
    right.set_title("Spend in the next 90 days")
    left.legend(fontsize=8)
    right.legend(fontsize=8)
    gainB = table.loc[(table["task"] == "repeatPurchase") & (table["experiment"] == "B"), "deltaPrimary"].mean()
    gainC = table.loc[(table["task"] == "repeatPurchase") & (table["experiment"] == "C"), "deltaPrimary"].mean()
    gainD = table.loc[(table["task"] == "repeatPurchase") & (table["experiment"] == "D"), "deltaPrimary"].mean()
    saveFigure(figure, "exp_feature_ablation", "Research", "Experiments A-D: what each information block adds",
               f"Behavioural features change repeat-purchase PR-AUC by {gainB:+.3f} on average over RFM; World Bank context adds {gainC:+.3f} and Comtrade {gainD:+.3f}. "
               "Every comparison uses the same customers, cutoffs, and model families, with customer-clustered bootstrap intervals in the experiment table.",
               "Customer behaviour carries the predictive signal; national context mostly duplicates what a customer's own history already reveals.")


def run(rebuild: bool = False) -> dict:
    config = loadConfig("experiments")
    models = loadConfig("models")
    draws = config["bootstrapDraws"]
    repeatSnapshots = loadOrBuildSnapshots("repeatPurchase", models["repeatPurchase"], rebuild)
    valueSnapshots = loadOrBuildSnapshots("customerValue", models["customerValue"], rebuild)
    repeatLabels, repeatGroups = repeatSnapshots["test"]["purchased"].to_numpy(), repeatSnapshots["test"]["customerId"].to_numpy()
    valueActual, valueGroups = valueSnapshots["test"]["futureRevenue"].to_numpy(), valueSnapshots["test"]["customerId"].to_numpy()

    outputs, rows = {}, []
    for experimentId in ["A", "B", "C", "D"]:
        spec = config["experiments"][experimentId]
        outputs[experimentId] = {
            "repeatPurchase": repeatPurchaseExperiment(spec["featureGroups"], config["tasks"]["repeatPurchase"]["models"], repeatSnapshots, models["repeatPurchase"]),
            "customerValue": customerValueExperiment(spec["featureGroups"], config["tasks"]["customerValue"]["models"], valueSnapshots, models["customerValue"]),
        }
        previous = spec.get("compareWith")
        for model, result in outputs[experimentId]["repeatPurchase"].items():
            comparison = pairedBootstrapDifference(average_precision_score, repeatLabels, outputs[previous]["repeatPurchase"][model]["probabilities"], result["probabilities"],
                                                   repeatGroups, draws) if previous else {}
            rows.append({"experiment": experimentId, "task": "repeatPurchase", "model": model, "features": len(featureColumns(*spec["featureGroups"])),
                         "rocAuc": result["rocAuc"], "prAuc": result["prAuc"], "mae": np.nan, "deltaPrimary": comparison.get("difference", np.nan),
                         "deltaCiLow": comparison.get("ciLow", np.nan), "deltaCiHigh": comparison.get("ciHigh", np.nan), "pValue": comparison.get("pValue", np.nan),
                         "params": str(result["params"])})
        for model, result in outputs[experimentId]["customerValue"].items():
            comparison = maeDifference(valueActual, outputs[previous]["customerValue"][model]["predictions"], result["predictions"], valueGroups, draws) if previous else {}
            rows.append({"experiment": experimentId, "task": "customerValue", "model": model, "features": len(featureColumns(*spec["featureGroups"])),
                         "rocAuc": np.nan, "prAuc": np.nan, "mae": result["mae"], "top10RevenueCapture": result["top10RevenueCapture"],
                         "deltaPrimary": comparison.get("difference", np.nan), "deltaCiLow": comparison.get("ciLow", np.nan), "deltaCiHigh": comparison.get("ciHigh", np.nan),
                         "pValue": comparison.get("pValue", np.nan), "params": str(result["params"])})
    table = pd.DataFrame(rows)
    saveTable(table, "exp_customer_ablation")
    plotExperiments(table)

    engine = loadJson("metrics", "opportunityEngine")
    geographic = loadJson("metrics", "geographic")
    timestamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    summary = {"customerAblation": table.to_dict(orient="records"), "experimentE": {"rankingComparison": engine["rankingComparison"], "engineVsRfm": engine["engineVsRfm"]},
               "marketAblation": geographic["ablation"], "definitions": config["experiments"], "runAt": timestamp}
    for experimentId, spec in config["experiments"].items():
        record = {"id": experimentId, **spec, "runAt": timestamp, "randomSeed": randomSeed()}
        if experimentId in outputs:
            task = models["repeatPurchase"], models["customerValue"]
            record.update({
                "features": featureColumns(*spec["featureGroups"]),
                "tasks": {"repeatPurchase": {"target": config["tasks"]["repeatPurchase"]["target"], "trainCutoffs": task[0]["trainCutoffs"], "validationCutoffs": task[0]["validationCutoffs"],
                                             "testCutoffs": task[0]["testCutoffs"], "horizonDays": task[0]["horizonDays"]},
                          "customerValue": {"target": config["tasks"]["customerValue"]["target"], "trainCutoffs": task[1]["trainCutoffs"], "validationCutoffs": task[1]["validationCutoffs"],
                                            "testCutoffs": task[1]["testCutoffs"], "horizonDays": task[1]["horizonDays"]}},
                "results": table.loc[table["experiment"] == experimentId].drop(columns=["experiment"]).to_dict(orient="records"),
            })
        else:
            record["results"] = summary["experimentE"]
        saveJson(record, "experiments", f"experiment_{experimentId}")
    saveJson(summary, "metrics", "experiments")
    print(table.to_string())
    return summary


if __name__ == "__main__":
    # Run through the canonical module path so pickled objects reference it, not __main__
    import importlib

    importlib.import_module("opportunityEngine.evaluation.experiments").run()
