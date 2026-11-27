# Time EDA: weekly trend with anomaly flags, weekday/hour patterns, and daily order volume.

from __future__ import annotations

import numpy as np
import pandas as pd

from opportunityEngine.config import loadFrame, saveJson, saveTable
from opportunityEngine.visualization.style import BLUE, MUTED, ORANGE, blueRamp, newFigure, poundsAxis, saveFigure

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def weeklyAnomalies(sales: pd.DataFrame, window: int = 9, threshold: float = 3.0) -> pd.DataFrame:
    # Weeks whose revenue deviates from a centred rolling median by more than `threshold` robust z-scores.
    weekly = sales.set_index("invoiceDate")["revenue"].resample("W-SUN").sum().to_frame("revenue")
    weekly = weekly.iloc[1:-1]  # first and last weeks are partial
    baseline = weekly["revenue"].rolling(window, center=True, min_periods=3).median()
    residual = weekly["revenue"] - baseline
    mad = (residual - residual.median()).abs().median() * 1.4826
    weekly["baseline"] = baseline
    weekly["robustZ"] = residual / mad
    weekly["isAnomaly"] = weekly["robustZ"].abs() > threshold
    return weekly


def plotWeekly(weekly: pd.DataFrame) -> list[dict]:
    figure, axis = newFigure(11, 4.2)
    axis.plot(weekly.index, weekly["revenue"], color=BLUE, linewidth=1.5, label="Weekly revenue")
    axis.plot(weekly.index, weekly["baseline"], color=MUTED, linewidth=1.2, linestyle="--", label="Rolling 9-week median")
    anomalies = weekly.loc[weekly["isAnomaly"]]
    axis.scatter(anomalies.index, anomalies["revenue"], color=ORANGE, s=50, zorder=3, label="|robust z| > 3")
    poundsAxis(axis)
    axis.legend(loc="upper left")
    axis.set_title("Weekly revenue with anomaly flags")
    events = [{"week": str(index.date()), "revenue": float(row["revenue"]), "robustZ": float(row["robustZ"])} for index, row in anomalies.iterrows()]
    saveFigure(figure, "time_weekly_anomalies", "Time", "Weekly revenue and anomalies",
               f"{len(anomalies)} weeks deviate strongly from the rolling baseline: {int((anomalies['robustZ'] < 0).sum())} unusually low (mostly the Christmas-New Year shutdown) "
               f"and {int((anomalies['robustZ'] > 0).sum())} unusually high (short spikes driven by large wholesale orders). None marks a lasting change in demand.",
               "Anomaly flags separate one-off spikes from trend changes, the same idea as Terrata's change detection applied to sales.")
    return events


def plotWeekdayHour(orders: pd.DataFrame) -> dict:
    frame = orders.assign(weekday=orders["invoiceDate"].dt.day_of_week, hour=orders["invoiceDate"].dt.hour)
    grid = frame.pivot_table(index="weekday", columns="hour", values="invoice", aggfunc="count", fill_value=0).reindex(range(7), fill_value=0)
    figure, (left, right) = newFigure(12, 4, ncols=2, gridspec_kw={"width_ratios": [2.2, 1]})
    image = left.imshow(grid.to_numpy(), cmap=blueRamp, aspect="auto")
    left.set_yticks(range(7), WEEKDAYS)
    left.set_xticks(range(grid.shape[1]), [str(hour) for hour in grid.columns])
    left.set_xlabel("Hour of day")
    left.grid(False)
    figure.colorbar(image, ax=left, shrink=0.8).set_label("Orders")
    left.set_title("Orders by weekday and hour")
    byWeekday = frame.groupby("weekday")["revenue"].median().reindex(range(7))
    right.bar([WEEKDAYS[day] for day in range(7)], byWeekday.fillna(0).to_numpy(), color=BLUE, width=0.6)
    poundsAxis(right)
    right.set_title("Median order value by weekday")
    busiest = grid.stack().idxmax()
    saveFigure(figure, "time_weekday_hour", "Time", "Weekday and hour patterns",
               f"Orders cluster on weekdays between 10:00 and 15:00 (busiest: {WEEKDAYS[busiest[0]]} {busiest[1]}:00). Saturday has only {int(grid.loc[5].sum())} orders in two years, "
               "consistent with a business-to-business wholesaler that is effectively closed on Saturdays.",
               "Outreach timed for weekday late mornings reaches buyers when they are already ordering.")
    return {"saturdayOrders": int(grid.loc[5].sum()), "busiestWeekday": WEEKDAYS[busiest[0]], "busiestHour": int(busiest[1]),
            "medianOrderValueByWeekday": {WEEKDAYS[day]: (None if np.isnan(value) else float(value)) for day, value in byWeekday.items()}}


def run() -> dict:
    sales = loadFrame("processed", "salesLines")
    orders = loadFrame("processed", "customerOrders")
    weekly = weeklyAnomalies(sales)
    saveTable(weekly, "eda_weekly_revenue", index=True)
    findings = {"anomalousWeeks": plotWeekly(weekly)}
    findings.update(plotWeekdayHour(orders))
    daily = sales.groupby("invoiceDay")["invoice"].nunique()
    findings["tradingDays"] = int(len(daily))
    findings["medianInvoicesPerTradingDay"] = float(daily.median())
    saveJson(findings, "metrics", "edaTime")
    return findings


if __name__ == "__main__":
    # Run through the canonical module path so pickled objects reference it, not __main__
    import importlib

    importlib.import_module("opportunityEngine.analysis.edaTime").run()
