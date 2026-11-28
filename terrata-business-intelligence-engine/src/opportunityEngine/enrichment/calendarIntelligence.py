# Calendar intelligence from 37 national public-holiday calendars: (1) an event study of ordering around holidays, pooled over export markets and for the UK; (2) each market's Christmas buying window, which turns into a "contact by" date.

from __future__ import annotations

import numpy as np
import pandas as pd

from opportunityEngine.config import saveJson, saveTable
from opportunityEngine.enrichment.common import HOME_MARKETS, holidays, percentileInterval, rng, sales
from opportunityEngine.visualization.style import BLUE, MUTED, ORANGE, newFigure, saveFigure

WINDOW = range(-7, 8)
BASELINE_WEEKS = 4
MIN_SEASON_ORDERS = 12
BOOTSTRAPS = 1000


def dailyOrders() -> pd.DataFrame:
    frame = sales()
    frame = frame.loc[frame["iso3"].notna()]
    counts = frame.groupby(["iso3", "invoiceDay"])["invoice"].nunique().rename("orders").reset_index()
    days = pd.date_range(frame["invoiceDay"].min(), frame["invoiceDay"].max(), freq="D")
    grid = pd.MultiIndex.from_product([counts["iso3"].unique(), days], names=["iso3", "invoiceDay"])
    return counts.set_index(["iso3", "invoiceDay"]).reindex(grid, fill_value=0)["orders"]


def eventWindows(orders: pd.Series, scope: str) -> pd.DataFrame:
    # One row per (holiday, offset): orders on that day and the same-weekday baseline from the surrounding weeks without holidays.
    calendar = holidays()
    first, last = orders.index.get_level_values(1).min(), orders.index.get_level_values(1).max()
    events = calendar.loc[(calendar["date"].dt.dayofweek < 5) & (calendar["date"] >= first + pd.Timedelta(days=40)) & (calendar["date"] <= last - pd.Timedelta(days=40))]
    # Christmas and New Year are the seasonal peak and trough, not ordinary holidays
    events = events.loc[~(((events["date"].dt.month == 12) & (events["date"].dt.day >= 20)) | ((events["date"].dt.month == 1) & (events["date"].dt.day <= 6)))]
    events = events.loc[events["iso3"].isin(["GBR"]) if scope == "uk" else ~events["iso3"].isin(HOME_MARKETS)]
    holidaySet = set(zip(calendar["iso3"], calendar["date"]))
    rows = []
    for event in events.itertuples():
        if event.iso3 not in orders.index.get_level_values(0):
            continue
        series = orders.loc[event.iso3]
        for offset in WINDOW:
            day = event.date + pd.Timedelta(days=offset)
            if day.dayofweek == 5:
                continue
            comparison = [day + pd.Timedelta(weeks=k) for k in range(-BASELINE_WEEKS, BASELINE_WEEKS + 1) if k != 0]
            comparison = [d for d in comparison if d in series.index and (event.iso3, d) not in holidaySet]
            rows.append({"iso3": event.iso3, "holiday": event.name, "eventDate": event.date, "offset": offset,
                         "orders": float(series.get(day, 0)), "baseline": float(series.loc[comparison].mean()) if comparison else np.nan})
    return pd.DataFrame(rows).dropna()


def eventStudy(windows: pd.DataFrame) -> list[dict]:
    # Ratio of pooled orders to pooled baseline per offset; intervals from resampling whole holiday events.
    windows = windows.assign(eventKey=windows["iso3"] + windows["eventDate"].astype(str))
    keys = windows["eventKey"].unique()
    pivotOrders = windows.pivot_table(index="eventKey", columns="offset", values="orders", aggfunc="sum").fillna(0)
    pivotBase = windows.pivot_table(index="eventKey", columns="offset", values="baseline", aggfunc="sum").fillna(0)
    generator = rng()
    draws = []
    for _ in range(BOOTSTRAPS):
        chosen = generator.choice(len(keys), size=len(keys), replace=True)
        draws.append(pivotOrders.iloc[chosen].sum() / pivotBase.iloc[chosen].sum())
    draws = pd.DataFrame(draws)
    point = pivotOrders.sum() / pivotBase.sum()
    return [{"offset": int(offset), "index": float(point[offset]), "ciLow": percentileInterval(draws[offset].to_numpy())[0],
             "ciHigh": percentileInterval(draws[offset].to_numpy())[1]} for offset in point.index]


def christmasWindows() -> pd.DataFrame:
    # Day by which each market had placed 25/50/75% of its Aug-Dec seasonal-range revenue, per season.
    frame = sales()
    frame = frame.loc[frame["iso3"].notna() & (frame["category"] == "seasonal")]
    rows = []
    for season in (2010, 2011):
        window = frame.loc[(frame["invoiceDate"] >= f"{season}-08-01") & (frame["invoiceDate"] <= f"{season}-12-09")]
        for iso3, group in window.groupby("iso3"):
            if group["invoice"].nunique() < MIN_SEASON_ORDERS:
                continue
            daily = group.groupby("invoiceDay")["revenue"].sum().sort_index().cumsum()
            share = daily / daily.iloc[-1]
            christmas = pd.Timestamp(f"{season}-12-25")
            quantiles = {q: share.index[np.searchsorted(share.to_numpy(), q)] for q in (0.25, 0.5, 0.75)}
            rows.append({"iso3": iso3, "season": season, "orders": int(group["invoice"].nunique()), "revenue": float(group["revenue"].sum()),
                         "p25Date": quantiles[0.25], "p50Date": quantiles[0.5], "p75Date": quantiles[0.75],
                         "p25DaysBefore": int((christmas - quantiles[0.25]).days), "p50DaysBefore": int((christmas - quantiles[0.5]).days),
                         "p75DaysBefore": int((christmas - quantiles[0.75]).days)})
    return pd.DataFrame(rows)


def plotCalendar(uk: list[dict], exports: list[dict], windows: pd.DataFrame) -> None:
    figure, (left, right) = newFigure(12, 4.2, ncols=2)
    for series, color, label in ((uk, BLUE, "UK bank holidays"), (exports, ORANGE, "Export-market holidays")):
        offsets = [row["offset"] for row in series]
        left.plot(offsets, [row["index"] for row in series], color=color, marker="o", label=label)
        left.fill_between(offsets, [row["ciLow"] for row in series], [row["ciHigh"] for row in series], color=color, alpha=0.15)
    left.axhline(1, color=MUTED, linewidth=1)
    left.axvline(0, color=MUTED, linewidth=1, linestyle=":")
    left.set_xlabel("Days from the holiday")
    left.set_ylabel("Orders vs same weekday, nearby weeks")
    left.legend()
    left.set_title("Ordering around public holidays")
    season = windows.loc[windows["season"] == 2010].sort_values("p50DaysBefore", ascending=False)
    right.hlines(season["iso3"], season["p75DaysBefore"], season["p25DaysBefore"], color=BLUE, linewidth=3)
    right.scatter(season["p50DaysBefore"], season["iso3"], color=ORANGE, zorder=3)
    right.invert_xaxis()
    right.set_xlabel("Days before Christmas (25-75% of seasonal revenue, dot = median)")
    right.set_title("Christmas buying window by market, 2010")
    saveFigure(figure, "cal_holidays_and_christmas", "Enrichment", "Calendar: holiday event study and Christmas buying windows",
               "Holiday calendars explain day-level demand that annual data cannot: orders stop on the holiday and the window for seasonal ranges differs by market.",
               "Plan outreach and stock around each market's own calendar, not the UK's.")


def run() -> dict:
    orders = dailyOrders()
    ukWindows, exportWindows = eventWindows(orders, "uk"), eventWindows(orders, "exports")
    uk, exports = eventStudy(ukWindows), eventStudy(exportWindows)
    windows = christmasWindows()
    saveTable(windows, "enrich_christmas_windows")
    calendar = holidays()
    result = {"holidayRows": int(len(calendar)), "holidayMarkets": int(calendar["iso3"].nunique()),
              "ukEvents": int(ukWindows["eventDate"].nunique()), "exportEvents": int(exportWindows[["iso3", "eventDate"]].drop_duplicates().shape[0]),
              "ukEventStudy": uk, "exportEventStudy": exports,
              "christmasWindows": [{**row, "p25Date": row["p25Date"].strftime("%Y-%m-%d"), "p50Date": row["p50Date"].strftime("%Y-%m-%d"),
                                    "p75Date": row["p75Date"].strftime("%Y-%m-%d")} for row in windows.to_dict(orient="records")]}
    saveJson(result, "metrics", "enrichmentCalendar")
    plotCalendar(uk, exports, windows)
    day0 = {row["offset"]: row for row in uk}[0], {row["offset"]: row for row in exports}[0]
    print(f"Holiday-day orders index: UK {day0[0]['index']:.2f}, exports {day0[1]['index']:.2f}; {len(windows)} market-season Christmas windows")
    return result


if __name__ == "__main__":
    import importlib

    importlib.import_module("opportunityEngine.enrichment.calendarIntelligence").run()
