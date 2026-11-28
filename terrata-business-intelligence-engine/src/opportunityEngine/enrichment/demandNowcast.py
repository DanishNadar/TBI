# Daily demand nowcast: does high-frequency context (holiday calendars, weather, exchange rates, consumer confidence) improve day-level order forecasts where annual World Bank data did not help? Rolling-origin evaluation: for each month of 2011 a Poisson gradient-boosting model is trained on all earlier days and predicts every day of that month. Feature blocks are added one at a time.

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from opportunityEngine.config import randomSeed, saveJson, saveTable
from opportunityEngine.enrichment.common import (HOME_MARKETS, consumerConfidence, currencyPerGbpMonthly, exportWeights, holidays, marketCurrency,
                                                 percentileInterval, rng, sales, weather)
from opportunityEngine.data.fxRates import currencyPerGbpDaily
from opportunityEngine.visualization.style import BLUE, MUTED, ORANGE, newFigure, saveFigure

TEST_MONTHS = pd.date_range("2011-01-01", "2011-11-01", freq="MS")
BOOTSTRAPS = 2000
BLOCKS = {
    "calendar": ["dayOfWeek", "dayOfYearSin", "dayOfYearCos", "dayOfYearSin2", "dayOfYearCos2", "trend", "dayOfMonth", "daysToChristmas"],
    "holidays": ["isHomeHoliday", "daysToHomeHoliday", "daysSinceHomeHoliday", "exportHolidayShare", "exportHolidayShareNext3"],
    "weather": ["temperatureAnomaly", "precipitationMm", "sunshineHours", "exportTemperatureAnomaly"],
    "markets": ["poundIndexLag7", "homeConfidenceLag1", "exportConfidenceLag1"],
}
FEATURE_SETS = [
    ("calendar", ["calendar"], "Calendar only"),
    ("holidays", ["calendar", "holidays"], "+ Holiday calendars"),
    ("weather", ["calendar", "holidays", "weather"], "+ Weather"),
    ("markets", ["calendar", "holidays", "weather", "markets"], "+ FX & consumer confidence"),
]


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
    data["dayOfWeek"] = days.dayofweek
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


def rollingForecasts(data: pd.DataFrame) -> pd.DataFrame:
    predictions = pd.DataFrame(index=data.index[data.index >= TEST_MONTHS[0]])
    predictions["actual"] = data["orders"]
    # Seasonal naive: the same weekday 52 weeks earlier, the planner's default
    predictions["seasonalNaive"] = data["orders"].shift(364).reindex(predictions.index)
    for key, blocks, _ in FEATURE_SETS:
        columns = [column for block in blocks for column in BLOCKS[block]]
        values = pd.Series(index=predictions.index, dtype=float)
        for month in TEST_MONTHS:
            nextMonth = month + pd.offsets.MonthBegin(1)
            train = data.loc[data.index < month]
            test = data.loc[(data.index >= month) & (data.index < nextMonth)]
            model = HistGradientBoostingRegressor(loss="poisson", max_iter=400, learning_rate=0.04, max_leaf_nodes=15, min_samples_leaf=10,
                                                  l2_regularization=1.0, categorical_features=[columns.index("dayOfWeek")], random_state=randomSeed())
            model.fit(train[columns], train["orders"])
            values.loc[test.index] = model.predict(test[columns])
        predictions[key] = values
    return predictions.dropna()


def evaluate(predictions: pd.DataFrame, data: pd.DataFrame) -> dict:
    errors = {key: (predictions[key] - predictions["actual"]).abs() for key in ["seasonalNaive", *[k for k, _, _ in FEATURE_SETS]]}
    generator = rng()
    n = len(predictions)
    draws = generator.integers(0, n, size=(BOOTSTRAPS, n))
    total = predictions["actual"].sum()
    labels = {"seasonalNaive": "Seasonal naive (same weekday last year)", **{k: label for k, _, label in FEATURE_SETS}}
    rows = []
    baseline = errors["calendar"].to_numpy()
    holidayDays = predictions.index.isin(data.index[(data["isHomeHoliday"] == 1) | (data["exportHolidayShare"] > 0.2)])
    for key, error in errors.items():
        values = error.to_numpy()
        diff = values - baseline
        low, high = percentileInterval(np.array([diff[sample].mean() for sample in draws]))
        rows.append({"key": key, "label": labels[key], "mae": float(values.mean()), "wape": float(values.sum() / total),
                     "maeHolidayDays": float(values[holidayDays].mean()) if holidayDays.any() else None,
                     "diffVsCalendar": float(diff.mean()), "diffCiLow": low, "diffCiHigh": high})
    return {"rows": rows, "testDays": int(n), "holidayDays": int(holidayDays.sum()), "meanDailyOrders": float(predictions["actual"].mean())}


def importance(data: pd.DataFrame) -> list[dict]:
    # Permutation importance of the full model on the last three test months, from a model trained before them.
    from sklearn.inspection import permutation_importance
    columns = [column for block in FEATURE_SETS[-1][1] for column in BLOCKS[block]]
    cutoff = pd.Timestamp("2011-09-01")
    train, test = data.loc[data.index < cutoff], data.loc[(data.index >= cutoff) & (data.index < "2011-12-01")]
    model = HistGradientBoostingRegressor(loss="poisson", max_iter=400, learning_rate=0.04, max_leaf_nodes=15, min_samples_leaf=10, l2_regularization=1.0,
                                          categorical_features=[columns.index("dayOfWeek")], random_state=randomSeed()).fit(train[columns], train["orders"])
    result = permutation_importance(model, test[columns], test["orders"], scoring="neg_mean_absolute_error", n_repeats=20, random_state=randomSeed())
    blockOf = {column: block for block, columns_ in BLOCKS.items() for column in columns_}
    return sorted([{"feature": column, "block": blockOf[column], "importance": float(mean), "std": float(std)}
                   for column, mean, std in zip(columns, result.importances_mean, result.importances_std)], key=lambda row: -row["importance"])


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
    results = {}
    for scope in ("uk", "exports"):
        data = featureFrame(scope)
        predictions = rollingForecasts(data)
        saveTable(predictions.reset_index(names="date"), f"enrich_nowcast_{scope}")
        results[scope] = {"evaluation": evaluate(predictions, data), "importance": importance(data),
                          "sample": [{"date": date.strftime("%Y-%m-%d"), "actual": float(row.actual), "calendar": float(row.calendar), "full": float(row.markets),
                                      "holidays": float(row.holidays)} for date, row in predictions.loc["2011-03-15":"2011-06-15"].iterrows()]}
    results["featureBlocks"] = BLOCKS
    results["testWindow"] = [TEST_MONTHS[0].strftime("%Y-%m-%d"), "2011-11-30"]
    saveJson(results, "metrics", "enrichmentNowcast")
    plotNowcast(results)
    for scope in ("uk", "exports"):
        print(scope, [(row["key"], round(row["mae"], 3), round(row["diffCiLow"], 3), round(row["diffCiHigh"], 3)) for row in results[scope]["evaluation"]["rows"]])
    return results


if __name__ == "__main__":
    import importlib

    importlib.import_module("opportunityEngine.enrichment.demandNowcast").run()
