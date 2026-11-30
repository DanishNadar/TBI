# Research experiments A-E: nested feature-set ablations on identical tasks, splits, and models. R/experiments.R fits Experiments A-D, which add one block of information at a time to the customer-level repeat-purchase and customer-value tasks; Experiment E is the opportunity-ranking backtest. Each experiment's full configuration and results are written to experiments/<id>.json for reproducibility.

from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd

from opportunityEngine.config import PATHS, loadConfig, loadJson, randomSeed, saveJson
from opportunityEngine.features.customerFeatures import featureColumns
from opportunityEngine.rModels import runR
from opportunityEngine.visualization.style import CATEGORICAL, newFigure, saveFigure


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


def run() -> dict:
    config = loadConfig("experiments")
    models = loadConfig("models")
    runR("experiments.R")
    table = pd.read_csv(PATHS["tables"] / "exp_customer_ablation.csv")
    plotExperiments(table)

    engine = loadJson("metrics", "opportunityEngine")
    geographic = loadJson("metrics", "geographic")
    timestamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    summary = {"customerAblation": table.to_dict(orient="records"), "experimentE": {"rankingComparison": engine["rankingComparison"], "engineVsRfm": engine["engineVsRfm"]},
               "marketAblation": geographic["ablation"], "definitions": config["experiments"], "runAt": timestamp}
    for experimentId, spec in config["experiments"].items():
        record = {"id": experimentId, **spec, "runAt": timestamp, "randomSeed": randomSeed()}
        if experimentId in ("A", "B", "C", "D"):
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
    run()
