# Survival analysis of time from a customer's first observed order to their second order. Event: a second order on a later calendar day. Time origin: the first observed order day. Censoring: customers without a second order by the study end are right-censored at that date. Customers first seen before the configured date are excluded because their true first order may predate the data (left truncation). This models time to the next purchase, not permanent churn.

from __future__ import annotations

import joblib
import numpy as np
import pandas as pd
from lifelines import CoxPHFitter, KaplanMeierFitter
from lifelines.statistics import multivariate_logrank_test, pairwise_logrank_test, proportional_hazard_test
from lifelines.utils import concordance_index

from opportunityEngine.config import PATHS, loadConfig, loadFrame, saveFrame, saveJson, saveTable
from opportunityEngine.visualization.style import BLUE, CATEGORICAL, INK_SECONDARY, MUTED, ORANGE, newFigure, saveFigure

COX_COVARIATES = ["logFirstOrderValue", "logFirstOrderItems", "isUk", "acquiredInAutumn", "firstOrderSeasonalShare", "firstOrderAvgUnitPrice"]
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


def plotKaplanMeier(table: pd.DataFrame) -> dict:
    results = {}
    figure, axes = newFigure(13, 4.5, ncols=3, sharey=True)
    groupings = [("valueTercile", "First-order value tercile"), ("isUk", "Market"), ("acquiredInAutumn", "Acquisition season")]
    levelNames = {"isUk": {1: "UK", 0: "Export"}, "acquiredInAutumn": {1: "Acquired Sep-Nov", 0: "Acquired Dec-Aug"}}
    for axis, (column, title) in zip(axes, groupings):
        levels = sorted(table[column].dropna().unique(), key=str)
        for index, level in enumerate(levels):
            group = table.loc[table[column] == level]
            label = levelNames.get(column, {}).get(level, str(level))
            fitter = KaplanMeierFitter(label=f"{label} (n={len(group):,})").fit(group["durationDays"], group["event"])
            fitter.plot_survival_function(ax=axis, ci_show=True, color=CATEGORICAL[index], linewidth=2)
        test = multivariate_logrank_test(table["durationDays"], table[column].astype(str), table["event"])
        results[column] = {"testStatistic": float(test.test_statistic), "pValue": float(test.p_value), "degreesOfFreedom": int(len(levels) - 1)}
        axis.set_title(f"{title}\nlog-rank p = {test.p_value:.2g}")
        axis.set_xlabel("Days since first order")
        axis.set_xlim(0, 600)
        axis.legend(loc="upper right", fontsize=8)
    axes[0].set_ylabel("Share still without a second order")
    overall = KaplanMeierFitter().fit(table["durationDays"], table["event"])
    median = overall.median_survival_time_
    at90 = float(overall.survival_function_at_times(90).iloc[0])
    names = {"valueTercile": "first-order value", "isUk": "market (UK vs export)", "acquiredInAutumn": "acquisition season"}
    significant = [names[column] for column, result in results.items() if result["pValue"] < 0.05]
    notSignificant = [names[column] for column, result in results.items() if result["pValue"] >= 0.05]
    saveFigure(figure, "surv_kaplan_meier", "Customers", "Kaplan-Meier curves: time to second order",
               f"Overall, {1 - at90:.0%} of new customers place a second order within 90 days; the median time to a second order is "
               f"{'not reached' if np.isinf(median) else f'{median:.0f} days'}. Log-rank tests find a difference by {', '.join(significant) or 'none of the groupings'} "
               f"(p < 0.05) and no clear difference by {', '.join(notSignificant) or 'none'}; customers whose first order was large return sooner.",
               "The first 90 days after acquisition are the window in which a second order is most likely; onboarding offers belong there.")
    results["overallMedianDays"] = None if np.isinf(median) else float(median)
    results["secondOrderWithin90Days"] = 1 - at90
    results["secondOrderWithin180Days"] = 1 - float(overall.survival_function_at_times(180).iloc[0])
    pairwise = pairwise_logrank_test(table["durationDays"], table["valueTercile"].astype(str), table["event"])
    results["valueTercilePairwise"] = {f"{a} vs {b}": float(p) for (a, b), p in pairwise.summary["p"].items()}
    return results


def fitCox(table: pd.DataFrame, settings: dict) -> dict:
    # Penalized Cox model fit on earlier acquisitions, concordance checked on later ones.
    splitDate = pd.Timestamp("2011-01-01")
    train = table.loc[table["firstOrderDay"] < splitDate, COX_COVARIATES + ["durationDays", "event"]]
    holdout = table.loc[table["firstOrderDay"] >= splitDate, COX_COVARIATES + ["durationDays", "event"]]
    means, stds = train[COX_COVARIATES].mean(), train[COX_COVARIATES].std()
    standardize = lambda frame: frame.assign(**{column: (frame[column] - means[column]) / stds[column] for column in COX_COVARIATES})
    cox = CoxPHFitter(penalizer=settings.get("coxPenalizer", 0.01)).fit(standardize(train), duration_col="durationDays", event_col="event")
    holdoutRisk = cox.predict_partial_hazard(standardize(holdout))
    holdoutConcordance = concordance_index(holdout["durationDays"], -holdoutRisk, holdout["event"])
    phTest = proportional_hazard_test(cox, standardize(train), time_transform="rank")
    summary = cox.summary[["coef", "exp(coef)", "exp(coef) lower 95%", "exp(coef) upper 95%", "p"]].rename(columns={
        "exp(coef)": "hazardRatio", "exp(coef) lower 95%": "hrLow", "exp(coef) upper 95%": "hrHigh", "p": "pValue"})
    summary["phTestP"] = phTest.summary["p"].reindex(summary.index).to_numpy()
    summary.index.name = "covariate"
    joblib.dump({"model": cox, "means": means, "stds": stds, "covariates": COX_COVARIATES}, PATHS["models"] / "survival_cox.joblib")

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
    violated = [COVARIATE_LABELS[name] for name in summary.index[summary["phTestP"] < 0.05]]
    saveFigure(figure, "surv_cox_hazard_ratios", "Customers", "Cox model hazard ratios",
               f"Holdout concordance (customers acquired in 2011) is {holdoutConcordance:.3f}. "
               + (f"The proportional-hazards assumption is questionable for {', '.join(violated)} (Schoenfeld test p < 0.05), so those ratios are time-averaged effects."
                  if violated else "No covariate fails the Schoenfeld proportional-hazards test at p < 0.05."),
               "First-order characteristics give an early, modest signal of which new customers will come back; they complement, not replace, behavioural models.")
    return {"trainCustomers": len(train), "holdoutCustomers": len(holdout), "trainConcordance": float(cox.concordance_index_),
            "holdoutConcordance": float(holdoutConcordance), "penalizer": cox.penalizer, "coefficients": summary.reset_index().to_dict(orient="records"),
            "phViolations": violated}


def run() -> dict:
    settings = loadConfig("models")["survival"]
    orders, lines = loadFrame("processed", "customerOrders"), loadFrame("processed", "salesLines")
    table = buildSurvivalTable(orders, lines, settings)
    saveFrame(table, "features", "survivalTable")
    km = plotKaplanMeier(table)
    cox = fitCox(table, settings)
    saveTable(pd.DataFrame(cox["coefficients"]), "surv_cox_summary")
    summary = {"event": "second order on a later day", "origin": "first observed order day", "customers": len(table),
               "events": int(table["event"].sum()), "censored": int((table["event"] == 0).sum()), "kaplanMeier": km, "cox": cox,
               "firstOrderAfter": settings["firstOrderAfter"], "studyEnd": settings["studyEnd"]}
    saveJson(summary, "metrics", "survival")
    print({key: value for key, value in summary.items() if key not in ("cox",)})
    print(pd.DataFrame(cox["coefficients"]).to_string())
    return summary


if __name__ == "__main__":
    # Run through the canonical module path so pickled objects reference it, not __main__
    import importlib

    importlib.import_module("opportunityEngine.models.customerValue.survival").run()
