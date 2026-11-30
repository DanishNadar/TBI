# Survival analysis of time from a customer's first observed order to their second order. Event: a second order on a later calendar day. Time origin: the first observed order day. Censoring: customers without a second order by the study end are right-censored at that date. Customers first seen before the configured date are excluded because their true first order may predate the data (left truncation). Python builds the table; R/survival.R fits the Kaplan-Meier curves, log-rank tests, and Cox model.

from __future__ import annotations

import numpy as np
import pandas as pd

from opportunityEngine.config import loadConfig, loadFrame, loadJson, saveFrame
from opportunityEngine.rModels import result, runR, writeInput
from opportunityEngine.visualization.style import BLUE, CATEGORICAL, INK_SECONDARY, MUTED, ORANGE, newFigure, saveFigure

COVARIATE_LABELS = {
    "logFirstOrderValue": "log first-order value", "logFirstOrderItems": "log distinct items in first order", "isUk": "UK customer",
    "acquiredInAutumn": "first order Sep-Nov", "firstOrderSeasonalShare": "Christmas share of first order", "firstOrderAvgUnitPrice": "log average unit price",
}


def buildSurvivalTable(orders: pd.DataFrame, lines: pd.DataFrame, settings: dict) -> pd.DataFrame:
    studyEnd = pd.Timestamp(settings["studyEnd"])
    orderDays = orders.assign(day=orders["invoiceDate"].dt.normalize())
    firstDay = orderDays.groupby("customerId")["day"].min()
    eligible = firstDay.loc[firstDay >= pd.Timestamp(settings["firstOrderAfter"])].index
    orderDays = orderDays.loc[orderDays["customerId"].isin(eligible)]
    firstDay = firstDay.loc[eligible]

    later = orderDays.loc[orderDays["day"] > orderDays["customerId"].map(firstDay)]
    secondDay = later.groupby("customerId")["day"].min()
    table = pd.DataFrame({"firstOrderDay": firstDay})
    table["secondOrderDay"] = secondDay
    table["event"] = table["secondOrderDay"].notna().astype(int)
    table["durationDays"] = np.where(table["event"] == 1, (table["secondOrderDay"] - table["firstOrderDay"]).dt.days,
                                     (studyEnd - table["firstOrderDay"]).dt.days)
    table = table.loc[table["durationDays"] > 0]

    firstOrders = orderDays.loc[orderDays["day"] == orderDays["customerId"].map(firstDay)]
    firstStats = firstOrders.groupby("customerId").agg(firstOrderValue=("revenue", "sum"), firstOrderUnits=("units", "sum"), iso3=("iso3", "first"))
    firstLines = lines.loc[lines["hasCustomer"] & lines["customerId"].isin(table.index)]
    firstLines = firstLines.loc[firstLines["invoiceDay"] == firstLines["customerId"].map(firstDay)]
    items = firstLines.groupby("customerId")["stockCode"].nunique()
    seasonal = firstLines.loc[firstLines["category"] == "seasonal"].groupby("customerId")["revenue"].sum()
    table = table.join(firstStats)
    table["logFirstOrderValue"] = np.log(table["firstOrderValue"])
    table["logFirstOrderItems"] = np.log(items.reindex(table.index).fillna(1))
    table["isUk"] = (table["iso3"] == "GBR").astype(int)
    table["acquiredInAutumn"] = table["firstOrderDay"].dt.month.isin([9, 10, 11]).astype(int)
    table["firstOrderSeasonalShare"] = (seasonal.reindex(table.index).fillna(0) / table["firstOrderValue"]).clip(0, 1)
    table["firstOrderAvgUnitPrice"] = np.log(table["firstOrderValue"] / table["firstOrderUnits"].clip(lower=1))
    table["valueTercile"] = pd.qcut(table["firstOrderValue"], 3, labels=["Low first order", "Mid first order", "High first order"])
    return table.reset_index()


def plotKaplanMeier(curves: dict, summary: dict) -> None:
    figure, axes = newFigure(13, 4.5, ncols=3, sharey=True)
    groupings = [("valueTercile", "First-order value tercile"), ("isUk", "Market"), ("acquiredInAutumn", "Acquisition season")]
    levelNames = {"isUk": {"1": "UK", "0": "Export"}, "acquiredInAutumn": {"1": "Acquired Sep-Nov", "0": "Acquired Dec-Aug"}}
    for axis, (column, title) in zip(axes, groupings):
        for index, (level, curve) in enumerate(curves[column].items()):
            label = levelNames.get(column, {}).get(level, level)
            axis.step(curve["time"], curve["survival"], where="post", color=CATEGORICAL[index], linewidth=2, label=f"{label} (n={curve['n']:,})")
            axis.fill_between(curve["time"], curve["lower"], curve["upper"], step="post", color=CATEGORICAL[index], alpha=0.2, linewidth=0)
        axis.set_title(f"{title}\nlog-rank p = {summary[column]['pValue']:.2g}")
        axis.set_xlabel("Days since first order")
        axis.set_xlim(0, 600)
        axis.legend(loc="upper right", fontsize=8)
    axes[0].set_ylabel("Share still without a second order")
    median = summary["overallMedianDays"]
    names = {"valueTercile": "first-order value", "isUk": "market (UK vs export)", "acquiredInAutumn": "acquisition season"}
    significant = [names[column] for column, _ in groupings if summary[column]["pValue"] < 0.05]
    notSignificant = [names[column] for column, _ in groupings if summary[column]["pValue"] >= 0.05]
    saveFigure(figure, "surv_kaplan_meier", "Customers", "Kaplan-Meier curves: time to second order",
               f"Overall, {summary['secondOrderWithin90Days']:.0%} of new customers place a second order within 90 days; the median time to a second order is "
               f"{'not reached' if median is None else f'{median:.0f} days'}. Log-rank tests find a difference by {', '.join(significant) or 'none of the groupings'} "
               f"(p < 0.05) and no clear difference by {', '.join(notSignificant) or 'none'}; customers whose first order was large return sooner.",
               "The first 90 days after acquisition are the window in which a second order is most likely; onboarding offers belong there.")


def plotCox(cox: dict) -> None:
    summary = pd.DataFrame(cox["coefficients"]).set_index("covariate")
    figure, axis = newFigure(8, 4.2)
    ordered = summary.sort_values("hazardRatio")
    positions = np.arange(len(ordered))
    axis.errorbar(ordered["hazardRatio"], positions, xerr=[ordered["hazardRatio"] - ordered["hrLow"], ordered["hrHigh"] - ordered["hazardRatio"]],
                  fmt="o", color=BLUE, ecolor=MUTED, elinewidth=1.5, markersize=7, capsize=0)
    axis.axvline(1, color=ORANGE, linestyle="--", linewidth=1.5)
    axis.set_yticks(positions, [COVARIATE_LABELS[name] for name in ordered.index])
    axis.set_xscale("log")
    axis.set_xlabel("Hazard ratio per 1 SD (95% CI); >1 = second order sooner")
    axis.set_title("Cox proportional hazards: drivers of a faster second order")
    violated = [COVARIATE_LABELS[name] for name in cox["phViolations"]]
    saveFigure(figure, "surv_cox_hazard_ratios", "Customers", "Cox model hazard ratios",
               f"Holdout concordance (customers acquired in 2011) is {cox['holdoutConcordance']:.3f}. "
               + (f"The proportional-hazards assumption is questionable for {', '.join(violated)} (Schoenfeld test p < 0.05), so those ratios are time-averaged effects."
                  if violated else "No covariate fails the Schoenfeld proportional-hazards test at p < 0.05."),
               "First-order characteristics give an early, modest signal of which new customers will come back; they complement, not replace, behavioural models.")


def run() -> dict:
    settings = loadConfig("models")["survival"]
    orders, lines = loadFrame("processed", "customerOrders"), loadFrame("processed", "salesLines")
    table = buildSurvivalTable(orders, lines, settings)
    saveFrame(table, "features", "survivalTable")
    writeInput(table.assign(valueTercile=table["valueTercile"].astype(str)), "survival_table.csv")
    runR("survival.R")
    summary = loadJson("metrics", "survival")
    plotKaplanMeier(result("survival", "kaplanMeierCurves"), summary["kaplanMeier"])
    plotCox(summary["cox"])
    return summary


if __name__ == "__main__":
    run()
