# Daily demand nowcast: does high-frequency context (holiday calendars, weather, exchange rates, consumer confidence) improve day-level order forecasts where annual World Bank data did not help? Python builds the daily feature frames; R/demandNowcast.R runs the rolling-origin evaluation (for each month of 2011 a Poisson gradient-boosting model is trained on all earlier days and predicts every day of that month), adding feature blocks one at a time.

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from opportunityEngine.config import loadJson
from opportunityEngine.enrichment.common import HOME_MARKETS, consumerConfidence, exportWeights, holidays, marketCurrency, sales, weather
from opportunityEngine.data.fxRates import currencyPerGbpDaily
from opportunityEngine.rModels import R_INPUTS, runR, writeInput
from opportunityEngine.visualization.style import BLUE, MUTED, ORANGE, newFigure, saveFigure

BLOCKS = {
    "calendar": ["dayOfWeek", "dayOfYearSin", "dayOfYearCos", "dayOfYearSin2", "dayOfYearCos2", "trend", "dayOfMonth", "daysToChristmas"],
    "holidays": ["isHomeHoliday", "daysToHomeHoliday", "daysSinceHomeHoliday", "exportHolidayShare", "exportHolidayShareNext3"],
    "weather": ["temperatureAnomaly", "precipitationMm", "sunshineHours", "exportTemperatureAnomaly"],
    "markets": ["poundIndexLag7", "homeConfidenceLag1", "exportConfidenceLag1"],
}
def daysTo(dates: pd.DatetimeIndex, events: pd.DatetimeIndex, forward: bool, cap: int = 14) -> np.ndarray:
    events = np.sort(events.values)
    positions = np.searchsorted(events, dates.values, side="left" if forward else "right")
    out = np.full(len(dates), cap, dtype=float)
    for index, (date, position) in enumerate(zip(dates.values, positions)):
        if forward and position < len(events):
            out[index] = min(cap, (events[position] - date) / np.timedelta64(1, "D"))
        if not forward and position > 0:
            out[index] = min(cap, (date - events[position - 1]) / np.timedelta64(1, "D"))
    return out


def featureFrame(scope: str) -> pd.DataFrame:
    frame = sales()
    lines = frame.loc[frame["iso3"] == "GBR"] if scope == "uk" else frame.loc[frame["iso3"].notna() & ~frame["iso3"].isin(HOME_MARKETS)]
    days = pd.date_range(frame["invoiceDay"].min(), frame["invoiceDay"].max(), freq="D")
    data = pd.DataFrame(index=days)
    data["orders"] = lines.groupby("invoiceDay")["invoice"].nunique().reindex(days, fill_value=0)
    dayOfYear = days.day_of_year.to_numpy()
    data["dayOfWeek"] = days.day_of_week
    data["dayOfYearSin"], data["dayOfYearCos"] = np.sin(2 * np.pi * dayOfYear / 365.25), np.cos(2 * np.pi * dayOfYear / 365.25)
    data["dayOfYearSin2"], data["dayOfYearCos2"] = np.sin(4 * np.pi * dayOfYear / 365.25), np.cos(4 * np.pi * dayOfYear / 365.25)
    data["trend"] = (days - days[0]).days
    data["dayOfMonth"] = days.day
    data["daysToChristmas"] = [(pd.Timestamp(f"{d.year}-12-25") - d).days % 365 for d in days]
    calendar = holidays()
    home = pd.DatetimeIndex(calendar.loc[calendar["iso3"] == "GBR", "date"])
    data["isHomeHoliday"] = days.isin(home).astype(int)
    data["daysToHomeHoliday"] = daysTo(days, home, forward=True)
    data["daysSinceHomeHoliday"] = daysTo(days, home, forward=False)
    weights = exportWeights()
    exportHoliday = calendar.loc[calendar["iso3"].isin(weights.index)].assign(weight=lambda c: c["iso3"].map(weights)).groupby("date")["weight"].sum()
    data["exportHolidayShare"] = exportHoliday.reindex(days, fill_value=0).to_numpy()
    data["exportHolidayShareNext3"] = exportHoliday.reindex(days + pd.Timedelta(days=1), fill_value=0).to_numpy() + exportHoliday.reindex(
        days + pd.Timedelta(days=2), fill_value=0).to_numpy() + exportHoliday.reindex(days + pd.Timedelta(days=3), fill_value=0).to_numpy()
    climate = weather()
    homeWeather = climate.loc[climate["iso3"] == "GBR"].set_index("date")
    for column in ("temperatureAnomaly", "precipitationMm", "sunshineHours"):
        data[column] = homeWeather[column].reindex(days).to_numpy()
    exportClimate = climate.loc[climate["iso3"].isin(weights.index)].assign(weight=lambda c: c["iso3"].map(weights))
    data["exportTemperatureAnomaly"] = (exportClimate.assign(w=lambda c: c["temperatureAnomaly"] * c["weight"]).groupby("date")["w"].sum()
                                        / exportClimate.groupby("date")["weight"].sum()).reindex(days).to_numpy()
    rates = currencyPerGbpDaily()
    currencies = {iso3: marketCurrency(iso3) for iso3 in weights.index if marketCurrency(iso3) in rates.columns}
    logIndex = sum(weights[iso3] * np.log(rates[currency] / rates[currency].mean()) for iso3, currency in currencies.items()) / sum(weights[iso3] for iso3 in currencies)
    data["poundIndexLag7"] = logIndex.shift(7).reindex(days).to_numpy()
    confidence = consumerConfidence().pivot_table(index="month", columns="iso3", values="consumerConfidence")
    lagged = confidence.shift(1)
    monthStart = days.to_period("M").to_timestamp()
    data["homeConfidenceLag1"] = lagged["GBR"].reindex(monthStart).to_numpy()
    covered = [iso3 for iso3 in weights.index if iso3 in lagged.columns]
    exportConfidence = (lagged[covered] * weights[covered]).sum(axis=1) / weights[covered].sum()
    data["exportConfidenceLag1"] = exportConfidence.reindex(monthStart).to_numpy()
    return data


def plotNowcast(results: dict) -> None:
    figure, axes = newFigure(12, 4, ncols=2)
    for axis, scope in zip(axes, ("uk", "exports")):
        rows = results[scope]["evaluation"]["rows"]
        axis.barh([row["label"] for row in rows], [row["mae"] for row in rows], color=[MUTED if row["key"] == "seasonalNaive" else ORANGE if row["key"] != "calendar" else BLUE for row in rows])
        axis.invert_yaxis()
        axis.set_xlabel("Mean absolute error, orders per day (Jan-Nov 2011)")
        axis.set_title("UK daily orders" if scope == "uk" else "Export daily orders")
    saveFigure(figure, "nowcast_feature_ablation", "Enrichment", "Daily demand nowcast: feature-block ablation",
               "Holiday calendars cut day-level error where annual country indicators could not; weather and market signals add little on top.",
               "High-frequency context earns its place when it moves at the speed of the decision.")


def run() -> dict:
    (R_INPUTS / "nowcast_blocks.json").write_text(json.dumps(BLOCKS, indent=2), encoding="utf-8")
    for scope in ("uk", "exports"):
        writeInput(featureFrame(scope).rename_axis("date").reset_index(), f"nowcast_{scope}.csv")
    runR("demandNowcast.R")
    results = loadJson("metrics", "enrichmentNowcast")
    plotNowcast(results)
    return results


if __name__ == "__main__":
    run()
