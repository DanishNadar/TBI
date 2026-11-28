# Market timing playbook: joins the engine's market score with the enrichment signals (Christmas buying window, the pound's move in the buyer's currency, consumer-confidence momentum, holiday-adjusted working days, and the product family a market over-indexes on) into one row of "when, what, and how hard to push" per export market.

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from opportunityEngine.config import PATHS, loadFrame, saveJson, saveTable
from opportunityEngine.enrichment.common import consumerConfidence, holidays

NEXT_QUARTER = ("2011-12-01", "2012-02-29")
CONTACT_LEAD_DAYS = 21
MIN_FAMILY_SHARE = 0.02


def readMetrics(name: str) -> dict:
    return json.loads((PATHS["metrics"] / f"{name}.json").read_text(encoding="utf-8"))


def workingDaysLost(iso3: str) -> int:
    calendar = holidays()
    days = calendar.loc[(calendar["iso3"] == iso3) & (calendar["date"] >= NEXT_QUARTER[0]) & (calendar["date"] <= NEXT_QUARTER[1]), "date"]
    return int((days.dt.dayofweek < 5).sum())


def confidenceMomentum(iso3: str) -> tuple[float | None, float | None]:
    series = consumerConfidence().loc[lambda c: c["iso3"] == iso3].set_index("month")["consumerConfidence"]
    if series.empty or pd.Timestamp("2011-11-01") not in series.index:
        return None, None
    return float(series.loc["2011-11-01"]), float(series.loc["2011-11-01"] - series.loc["2011-05-01"])


def favouriteFamily(iso3: str, semantics: dict) -> tuple[str | None, float | None]:
    lifts = semantics["marketLift"].get(iso3)
    if not lifts:
        return None, None
    shares = {str(row["theme"]): row["share"] for row in semantics["momentum"]}
    eligible = {theme: lift for theme, lift in lifts.items() if shares.get(theme, 0) >= MIN_FAMILY_SHARE}
    theme = max(eligible, key=eligible.get)
    label = next(info["label"] for info in semantics["themes"] if str(info["theme"]) == theme)
    return label, float(eligible[theme])


def christmasContact(iso3: str, calendar: dict) -> tuple[str | None, int | None]:
    # Most recent season with enough orders; contact three weeks before a quarter of the seasonal range is usually ordered.
    windows = [row for row in calendar["christmasWindows"] if row["iso3"] == iso3]
    if not windows:
        return None, None
    latest = max(windows, key=lambda row: row["season"])
    p25 = pd.Timestamp(latest["p25Date"]).replace(year=2012)
    return (p25 - pd.Timedelta(days=CONTACT_LEAD_DAYS)).strftime("%d %b"), int(latest["p50DaysBefore"])


def action(row: dict) -> str:
    parts = []
    if row["poundChangePct"] is not None and row["poundChangePct"] <= -3:
        parts.append(f"price in local currency now: the pound is {abs(row['poundChangePct']):.0f}% cheaper for buyers")
    elif row["poundChangePct"] is not None and row["poundChangePct"] >= 3:
        parts.append(f"protect margin: the pound is {row['poundChangePct']:.0f}% dearer for buyers")
    if row["favouriteFamily"]:
        parts.append(f"lead with {row['favouriteFamily']} ({row['familyLift']:.1f}x the export average)")
    if row["contactBy"]:
        parts.append(f"start seasonal outreach by {row['contactBy']}")
    if row["confidenceMomentum"] is not None and row["confidenceMomentum"] < -1:
        parts.append("expect cautious buyers (confidence falling)")
    sentence = "; ".join(parts)
    return sentence[:1].upper() + sentence[1:] + "." if parts else "Monitor."


def run() -> dict:
    scores = loadFrame("features", "marketScores")
    fx = {row["iso3"]: row for row in readMetrics("enrichmentFx")["tailwinds"]}
    calendar = readMetrics("enrichmentCalendar")
    semantics = readMetrics("enrichmentSemantics")
    rows = []
    for iso3, market in scores.sort_values("marketScore", ascending=False).iterrows():
        if pd.isna(market["marketScore"]):
            continue
        tail = fx.get(iso3)
        confidence, momentum = confidenceMomentum(iso3)
        family, lift = favouriteFamily(iso3, semantics)
        contact, medianDays = christmasContact(iso3, calendar)
        row = {"iso3": iso3, "countryName": market["countryName"], "marketScore": float(market["marketScore"]), "forecastRevenue": float(market["forecastRevenue"]),
               "customers": int(market["customers"]), "poundChangePct": tail["poundChangePct"] if tail else None, "currency": tail["currency"] if tail else "GBP",
               "impliedDemandPct": tail["impliedDemandPct"] if tail else None, "consumerConfidence": confidence, "confidenceMomentum": momentum,
               "favouriteFamily": family, "familyLift": lift, "contactBy": contact, "christmasMedianDaysBefore": medianDays,
               "workingDaysLostNextQuarter": workingDaysLost(iso3)}
        row["action"] = action(row)
        rows.append(row)
    table = pd.DataFrame(rows)
    saveTable(table, "enrich_market_playbook")
    result = {"nextQuarter": NEXT_QUARTER, "contactLeadDays": CONTACT_LEAD_DAYS, "markets": table.replace({np.nan: None}).to_dict(orient="records")}
    saveJson(result, "metrics", "enrichmentPlaybook")
    print(table[["iso3", "marketScore", "poundChangePct", "confidenceMomentum", "favouriteFamily", "contactBy"]].head(12).to_string())
    return result


if __name__ == "__main__":
    import importlib

    importlib.import_module("opportunityEngine.enrichment.marketPlaybook").run()
