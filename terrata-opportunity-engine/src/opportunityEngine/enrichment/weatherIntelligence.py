# Weather intelligence for the home market: weekly UK category mix and individual products against ERA5 temperature anomalies (actual minus the seasonal normal), so seasonality is never mistaken for weather.

from __future__ import annotations

import numpy as np
import pandas as pd

from opportunityEngine.config import saveJson, saveTable
from opportunityEngine.enrichment.common import percentileInterval, rng, sales, weather
from opportunityEngine.visualization.style import BLUE, MUTED, ORANGE, newFigure, saveFigure

BLOCK_WEEKS = 4
BOOTSTRAPS = 1000
MIN_PRODUCT_WEEKS = 60
TOP_PRODUCTS = 600


def weeklyUk() -> tuple[pd.DataFrame, pd.DataFrame]:
    frame = sales()
    uk = frame.loc[frame["iso3"] == "GBR"].copy()
    uk["week"] = uk["invoiceDay"].dt.to_period("W-SUN").dt.start_time
    climate = weather().loc[lambda w: w["iso3"] == "GBR"].copy()
    climate["week"] = climate["date"].dt.to_period("W-SUN").dt.start_time
    weekly = climate.groupby("week").agg(temperatureAnomaly=("temperatureAnomaly", "mean"), precipitationMm=("precipitationMm", "sum"),
                                         sunshineHours=("sunshineHours", "sum"), temperatureC=("temperatureC", "mean"))
    # Full weeks only: the first and last weeks of the data are partial
    weeks = uk.groupby("week")["invoiceDay"].nunique()
    fullWeeks = weeks.index[(weeks >= 4) & (weeks.index > weeks.index.min()) & (weeks.index < weeks.index.max())]
    return uk.loc[uk["week"].isin(fullWeeks)], weekly.loc[weekly.index.isin(fullWeeks)]


def regressOnAnomaly(target: pd.Series, weekly: pd.DataFrame) -> tuple[float, float, float]:
    # log(target) on temperature anomaly with month fixed effects; moving-block bootstrap over weeks for the interval.
    data = pd.DataFrame({"y": np.log(target), "x": weekly["temperatureAnomaly"]}).dropna()
    data = data.loc[np.isfinite(data["y"])]
    month = data.index.month
    demeaned = data - data.groupby(month).transform("mean")
    slope = float((demeaned["x"] * demeaned["y"]).sum() / (demeaned["x"] ** 2).sum())
    generator = rng()
    starts = np.arange(len(demeaned) - BLOCK_WEEKS + 1)
    draws = []
    for _ in range(BOOTSTRAPS):
        picks = np.concatenate([np.arange(s, s + BLOCK_WEEKS) for s in generator.choice(starts, size=len(demeaned) // BLOCK_WEEKS)])
        sample = demeaned.iloc[picks]
        draws.append((sample["x"] * sample["y"]).sum() / (sample["x"] ** 2).sum())
    low, high = percentileInterval(np.array(draws))
    return slope, low, high


def categorySensitivity(uk: pd.DataFrame, weekly: pd.DataFrame) -> pd.DataFrame:
    # Category share of the week's revenue, so the overall level of demand cancels out.
    revenue = uk.groupby(["week", "category"])["revenue"].sum().unstack(fill_value=0)
    share = revenue.div(revenue.sum(axis=1), axis=0)
    rows = []
    for category in share.columns:
        slope, low, high = regressOnAnomaly(share[category], weekly)
        rows.append({"category": category, "pctPerDegree": float(np.expm1(slope) * 100), "ciLow": float(np.expm1(low) * 100), "ciHigh": float(np.expm1(high) * 100),
                     "revenueShare": float(revenue[category].sum() / revenue.to_numpy().sum())})
    total, low, high = regressOnAnomaly(revenue.sum(axis=1), weekly)
    rows.append({"category": "_total", "pctPerDegree": float(np.expm1(total) * 100), "ciLow": float(np.expm1(low) * 100), "ciHigh": float(np.expm1(high) * 100), "revenueShare": 1.0})
    return pd.DataFrame(rows).sort_values("pctPerDegree")


def productSensitivity(uk: pd.DataFrame, weekly: pd.DataFrame) -> pd.DataFrame:
    # Weekly units of the best-selling products against the anomaly (month fixed effects); ranked by t-statistic, not size.
    leaders = uk.groupby("stockCode")["revenue"].sum().nlargest(TOP_PRODUCTS).index
    units = uk.loc[uk["stockCode"].isin(leaders)].groupby(["week", "stockCode"])["quantity"].sum().unstack()
    names = uk.drop_duplicates("stockCode").set_index("stockCode")["description"]
    x = weekly["temperatureAnomaly"].reindex(units.index)
    month = units.index.month
    rows = []
    for code in units.columns:
        y = np.log1p(units[code].fillna(0))
        if (units[code].fillna(0) > 0).sum() < MIN_PRODUCT_WEEKS:
            continue
        data = pd.DataFrame({"y": y, "x": x}).dropna()
        demeaned = data - data.groupby(data.index.month).transform("mean")
        sxx = (demeaned["x"] ** 2).sum()
        slope = (demeaned["x"] * demeaned["y"]).sum() / sxx
        residual = demeaned["y"] - slope * demeaned["x"]
        se = np.sqrt((residual ** 2).sum() / (len(demeaned) - 13) / sxx)
        rows.append({"stockCode": code, "description": names.get(code, code), "pctPerDegree": float(np.expm1(slope) * 100), "tStat": float(slope / se),
                     "revenue": float(uk.loc[uk["stockCode"] == code, "revenue"].sum())})
    return pd.DataFrame(rows).sort_values("tStat")


def plotWeather(categories: pd.DataFrame) -> None:
    figure, axis = newFigure(8, 4.4)
    data = categories.loc[categories["category"] != "_total"]
    colors = [BLUE if value < 0 else ORANGE for value in data["pctPerDegree"]]
    axis.barh(data["category"], data["pctPerDegree"], color=colors)
    axis.errorbar(data["pctPerDegree"], data["category"], xerr=[data["pctPerDegree"] - data["ciLow"], data["ciHigh"] - data["pctPerDegree"]], fmt="none", color=MUTED)
    axis.axvline(0, color=MUTED, linewidth=1)
    axis.set_xlabel("% change in weekly revenue share per +1°C warmer than normal")
    axis.set_title("UK category mix vs temperature anomaly")
    saveFigure(figure, "weather_category_sensitivity", "Enrichment", "Weather: category sensitivity to temperature anomalies",
               "Total weekly demand barely moves with the weather, but the mix does: warm-weather and cold-weather ranges trade share.",
               "Shift featured ranges and stock with 10-day forecasts instead of the calendar alone.")


def run() -> dict:
    uk, weekly = weeklyUk()
    categories = categorySensitivity(uk, weekly)
    products = productSensitivity(uk, weekly)
    saveTable(categories, "enrich_weather_categories")
    saveTable(products, "enrich_weather_products")
    total = categories.loc[categories["category"] == "_total"].iloc[0]
    result = {"weeks": int(len(weekly)), "anomalySd": float(weekly["temperatureAnomaly"].std()),
              "totalDemand": {k: float(total[k]) for k in ("pctPerDegree", "ciLow", "ciHigh")},
              "categories": categories.loc[categories["category"] != "_total"].to_dict(orient="records"),
              "coldProducts": products.head(8).to_dict(orient="records"), "warmProducts": products.tail(8).iloc[::-1].to_dict(orient="records"),
              "productsTested": int(len(products)), "productsSignificant": int((products["tStat"].abs() > 2.58).sum()),
              "weekly": [{"week": week.strftime("%Y-%m-%d"), "temperatureAnomaly": float(row.temperatureAnomaly), "temperatureC": float(row.temperatureC)} for week, row in weekly.iterrows()]}
    saveJson(result, "metrics", "enrichmentWeather")
    plotWeather(categories)
    print(f"Weather: total {result['totalDemand']}; {result['productsSignificant']} of {result['productsTested']} products |t| > 2.58")
    return result


if __name__ == "__main__":
    import importlib

    importlib.import_module("opportunityEngine.enrichment.weatherIntelligence").run()
