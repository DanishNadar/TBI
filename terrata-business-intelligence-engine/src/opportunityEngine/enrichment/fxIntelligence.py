# Currency intelligence: (1) a USD revenue bridge that separates lost and new products, volume/mix, price, and FX translation; (2) a two-way fixed-effects panel estimating how export demand responds when the pound gets cheaper in a customer's own currency; (3) each market's current FX tailwind.

from __future__ import annotations

import numpy as np
import pandas as pd

from opportunityEngine.config import saveJson, saveTable
from opportunityEngine.data.fxRates import crossCheck
from opportunityEngine.enrichment.common import (HOME_MARKETS, currencyPerGbpMonthly, marketCurrency, olsCoefficients, percentileInterval,
                                                 rng, sales, twoWayDemean)
from opportunityEngine.visualization.style import BLUE, MUTED, ORANGE, formatUsd, newFigure, saveFigure, usdAxis

PERIODS = {"2010": ("2010-01-01", "2010-12-01"), "2011": ("2011-01-01", "2011-12-01")}
PANEL_START, PANEL_END = "2009-12-01", "2011-11-01"
LAGS = [0, 1, 2]
TOP_EXPORT_MARKETS = 20
BOOTSTRAPS = 1000


def periodLines(name: str) -> pd.DataFrame:
    start, end = PERIODS[name]
    frame = sales()
    return frame.loc[(frame["invoiceDate"] >= start) & (frame["invoiceDate"] < end)]


def revenueBridge() -> dict:
    # Jan-Nov 2010 -> Jan-Nov 2011 in USD. Products are matched by stock code; price = realised revenue per unit in GBP.
    before, after = periodLines("2010"), periodLines("2011")
    rateBefore = before["revenue"].sum() / before["revenueGbp"].sum()
    rateAfter = after["revenue"].sum() / after["revenueGbp"].sum()
    productsBefore = before.groupby("stockCode").agg(units=("quantity", "sum"), gbp=("revenueGbp", "sum"))
    productsAfter = after.groupby("stockCode").agg(units=("quantity", "sum"), gbp=("revenueGbp", "sum"))
    shared = productsBefore.index.intersection(productsAfter.index)
    priceBefore = productsBefore.loc[shared, "gbp"] / productsBefore.loc[shared, "units"]
    priceAfter = productsAfter.loc[shared, "gbp"] / productsAfter.loc[shared, "units"]
    priceEffect = float((productsAfter.loc[shared, "units"] * (priceAfter - priceBefore)).sum() * rateBefore)
    volumeEffect = float((productsAfter.loc[shared, "gbp"].sum() - productsBefore.loc[shared, "gbp"].sum()) * rateBefore - priceEffect)
    discontinued = -float(productsBefore.drop(shared)["gbp"].sum() * rateBefore)
    launched = float(productsAfter.drop(shared)["gbp"].sum() * rateBefore)
    translation = float(after["revenue"].sum() - after["revenueGbp"].sum() * rateBefore)
    start, end = float(before["revenue"].sum()), float(after["revenue"].sum())
    steps = [
        {"key": "start", "label": "Jan-Nov 2010", "value": start},
        {"key": "discontinued", "label": "Products not sold in 2011", "value": discontinued},
        {"key": "launched", "label": "Products new in 2011", "value": launched},
        {"key": "volumeMix", "label": "Volume & mix (continuing)", "value": volumeEffect},
        {"key": "price", "label": "Realised unit price", "value": priceEffect},
        {"key": "fxTranslation", "label": "GBP→USD translation", "value": translation},
        {"key": "end", "label": "Jan-Nov 2011", "value": end},
    ]
    residual = start + discontinued + launched + volumeEffect + priceEffect + translation - end
    return {"steps": steps, "reconciliationGap": round(residual, 6), "usdPerGbp2010": round(rateBefore, 4), "usdPerGbp2011": round(rateAfter, 4),
            "productsContinuing": int(len(shared)), "productsDiscontinued": int(len(productsBefore) - len(shared)),
            "productsLaunched": int(len(productsAfter) - len(shared)), "growthUsd": end / start - 1,
            "growthConstantCurrency": after["revenueGbp"].sum() * rateBefore / start - 1}


def monthlyCurrencySeries() -> pd.DataFrame:
    frame = sales()
    monthly = frame.groupby("invoiceMonth").agg(revenueUsd=("revenue", "sum"), revenueGbp=("revenueGbp", "sum")).reset_index()
    fixedRate = frame["revenue"].sum() / frame["revenueGbp"].sum()
    monthly["revenueConstantRate"] = monthly["revenueGbp"] * fixedRate
    monthly["usdPerGbp"] = monthly["revenueUsd"] / monthly["revenueGbp"]
    monthly["fixedRate"] = fixedRate
    return monthly


def exportPanel() -> pd.DataFrame:
    # Balanced market-month panel of export revenue (GBP list-price terms) and the pound's value in the buyer's currency.
    frame = sales()
    exports = frame.loc[frame["iso3"].notna() & ~frame["iso3"].isin(HOME_MARKETS)]
    monthly = exports.groupby(["iso3", "invoiceMonth"]).agg(revenueGbp=("revenueGbp", "sum"), orders=("invoice", "nunique")).reset_index()
    months = pd.date_range(PANEL_START, PANEL_END, freq="MS")
    leaders = monthly.groupby("iso3")["revenueGbp"].sum().nlargest(TOP_EXPORT_MARKETS * 2).index
    rates = currencyPerGbpMonthly()
    markets = [iso3 for iso3 in leaders if marketCurrency(iso3) in rates.columns and marketCurrency(iso3) != "GBP"][:TOP_EXPORT_MARKETS]
    grid = pd.MultiIndex.from_product([markets, months], names=["iso3", "invoiceMonth"])
    panel = monthly.set_index(["iso3", "invoiceMonth"]).reindex(grid, fill_value=0).reset_index()
    panel["currency"] = panel["iso3"].map(marketCurrency)
    panel["currencyPerGbp"] = [rates.at[month, currency] for month, currency in zip(panel["invoiceMonth"], panel["currency"])]
    panel["logFx"] = np.log(panel["currencyPerGbp"])
    panel["logRevenue"] = np.log1p(panel["revenueGbp"])
    for lag in [*LAGS, -1]:
        panel[f"logFxLag{lag}"] = panel.groupby("iso3")["logFx"].shift(lag)
    return panel


def fitDistributedLag(panel: pd.DataFrame, regressors: list[str]) -> np.ndarray:
    data = panel.dropna(subset=regressors)
    data = twoWayDemean(data, ["logRevenue", *regressors], "iso3", "invoiceMonth")
    return olsCoefficients(data[regressors].to_numpy(), data["logRevenue"].to_numpy())


def fxElasticity(panel: pd.DataFrame) -> dict:
    # Cluster bootstrap over markets: resample whole countries, refit, and read intervals from the draws.
    lagged = [f"logFxLag{lag}" for lag in LAGS]
    estimate = fitDistributedLag(panel, lagged)
    placebo = fitDistributedLag(panel, ["logFxLag-1", *lagged])[0]
    generator = rng()
    markets = panel["iso3"].unique()
    draws, placeboDraws = [], []
    for _ in range(BOOTSTRAPS):
        chosen = generator.choice(markets, size=len(markets), replace=True)
        sample = pd.concat([panel.loc[panel["iso3"] == iso3].assign(iso3=f"{iso3}#{index}") for index, iso3 in enumerate(chosen)])
        draws.append(fitDistributedLag(sample, lagged))
        placeboDraws.append(fitDistributedLag(sample, ["logFxLag-1", *lagged])[0])
    draws = np.array(draws)
    longRun = draws.sum(axis=1)
    coefficients = []
    for index, lag in enumerate(LAGS):
        low, high = percentileInterval(draws[:, index])
        coefficients.append({"lagMonths": lag, "estimate": float(estimate[index]), "ciLow": low, "ciHigh": high})
    low, high = percentileInterval(longRun)
    placeboLow, placeboHigh = percentileInterval(np.array(placeboDraws))
    return {"markets": sorted(markets.tolist()), "marketMonths": int(panel.dropna(subset=lagged).shape[0]), "coefficients": coefficients,
            "longRun": {"estimate": float(estimate.sum()), "ciLow": low, "ciHigh": high, "pNonNegative": float((longRun >= 0).mean())},
            "placeboLead": {"estimate": float(placebo), "ciLow": placeboLow, "ciHigh": placeboHigh},
            "interpretation": "Elasticity of monthly export revenue (GBP list-price terms) to the pound's value in the buyer's currency; negative = a cheaper pound sells more."}


def binnedScatter(panel: pd.DataFrame, bins: int = 12) -> list[dict]:
    # Residualized FX (sum of lags 0-2) against residualized log revenue, averaged in equal-count bins.
    data = panel.dropna(subset=[f"logFxLag{lag}" for lag in LAGS]).copy()
    data["fxIndex"] = data[[f"logFxLag{lag}" for lag in LAGS]].mean(axis=1)
    data = twoWayDemean(data, ["logRevenue", "fxIndex"], "iso3", "invoiceMonth")
    data["bin"] = pd.qcut(data["fxIndex"], bins, labels=False, duplicates="drop")
    grouped = data.groupby("bin").agg(fx=("fxIndex", "mean"), revenue=("logRevenue", "mean"), n=("logRevenue", "size")).reset_index()
    return [{"fxDeviationPct": float(np.expm1(row.fx) * 100), "revenueDeviationPct": float(np.expm1(row.revenue) * 100), "n": int(row.n)}
            for row in grouped.itertuples()]


def fxTailwinds(longRun: dict) -> pd.DataFrame:
    # Pound in each buyer's currency: Sep-Nov 2011 versus the prior 12 months, and the demand change the elasticity implies.
    rates = currencyPerGbpMonthly()
    recent = rates.loc["2011-09-01":"2011-11-01"].mean()
    prior = rates.loc["2010-09-01":"2011-08-01"].mean()
    rows = []
    frame = sales()
    revenue2011 = frame.loc[frame["invoiceDate"].dt.year == 2011].groupby("iso3")["revenue"].sum()
    for iso3, revenue in revenue2011.items():
        currency = marketCurrency(iso3)
        if iso3 in HOME_MARKETS or currency not in rates.columns or currency == "GBP":
            continue
        change = float(np.log(recent[currency] / prior[currency]))
        bounds = sorted(float(np.expm1(bound * change) * 100) for bound in (longRun["ciLow"], longRun["ciHigh"]))
        rows.append({"iso3": iso3, "currency": currency, "poundChangePct": float(np.expm1(change) * 100), "revenue2011": float(revenue),
                     "impliedDemandPct": float(np.expm1(longRun["estimate"] * change) * 100), "impliedDemandLowPct": bounds[0], "impliedDemandHighPct": bounds[1]})
    table = pd.DataFrame(rows).sort_values("revenue2011", ascending=False)
    return table


def plotFx(bridge: dict, monthly: pd.DataFrame, elasticity: dict) -> None:
    figure, (left, right) = newFigure(12, 4.4, ncols=2)
    steps = bridge["steps"]
    running = 0.0
    for index, step in enumerate(steps):
        if step["key"] in ("start", "end"):
            left.bar(index, step["value"], color=BLUE)
            running = step["value"]
        else:
            bottom = running if step["value"] >= 0 else running + step["value"]
            left.bar(index, abs(step["value"]), bottom=bottom, color=ORANGE if step["value"] >= 0 else MUTED)
            running += step["value"]
    left.set_xticks(range(len(steps)), [step["label"] for step in steps], rotation=30, ha="right", fontsize=8)
    usdAxis(left)
    left.set_title("Revenue bridge in USD, Jan-Nov 2010 to Jan-Nov 2011")
    lags = elasticity["coefficients"]
    right.errorbar([c["lagMonths"] for c in lags], [c["estimate"] for c in lags], yerr=[[c["estimate"] - c["ciLow"] for c in lags], [c["ciHigh"] - c["estimate"] for c in lags]],
                   fmt="o", color=ORANGE, capsize=4)
    right.axhline(0, color=MUTED, linewidth=1)
    right.set_xticks(LAGS, [f"{lag} month lag" for lag in LAGS])
    right.set_title(f"Export demand vs the pound's value (long-run elasticity {elasticity['longRun']['estimate']:.1f})")
    saveFigure(figure, "fx_bridge_and_elasticity", "Enrichment", "Currency: USD revenue bridge and FX elasticity of export demand",
               f"In USD, revenue moved from {formatUsd(steps[0]['value'])} to {formatUsd(steps[-1]['value'])}; translation contributed {formatUsd(bridge['steps'][5]['value'])}. "
               f"Across {len(elasticity['markets'])} export markets, a 1% stronger pound in the buyer's currency is followed by a {abs(elasticity['longRun']['estimate']):.1f}% change in revenue "
               f"(95% CI {elasticity['longRun']['ciLow']:.1f} to {elasticity['longRun']['ciHigh']:.1f}).",
               "Separates what the business controls (range, volume, price) from what it doesn't (exchange rates), and shows when currency moves open export windows.")


def run() -> dict:
    bridge = revenueBridge()
    monthly = monthlyCurrencySeries()
    panel = exportPanel()
    elasticity = fxElasticity(panel)
    tailwinds = fxTailwinds(elasticity["longRun"])
    saveTable(monthly, "enrich_fx_monthly")
    saveTable(panel, "enrich_fx_panel")
    saveTable(tailwinds, "enrich_fx_tailwinds")
    result = {"bridge": bridge, "elasticity": elasticity, "binnedScatter": binnedScatter(panel),
              "monthly": [{"month": row.invoiceMonth.strftime("%Y-%m"), "revenueUsd": row.revenueUsd, "revenueConstantRate": row.revenueConstantRate, "usdPerGbp": row.usdPerGbp}
                          for row in monthly.itertuples()],
              "fixedRate": float(monthly["fixedRate"].iloc[0]), "tailwinds": tailwinds.to_dict(orient="records"), "crossCheck": crossCheck()}
    saveJson(result, "metrics", "enrichmentFx")
    plotFx(bridge, monthly, elasticity)
    print(f"FX bridge gap {bridge['reconciliationGap']:.4f}; long-run elasticity {elasticity['longRun']}")
    return result


if __name__ == "__main__":
    import importlib

    importlib.import_module("opportunityEngine.enrichment.fxIntelligence").run()
