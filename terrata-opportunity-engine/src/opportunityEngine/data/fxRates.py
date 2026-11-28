# Daily exchange rates: FRED DEXUSUK (US dollars per pound) converts every transaction to USD at its invoice date; ECB euro reference rates give each customer country's currency per pound.

from __future__ import annotations

import io
import zipfile
from functools import lru_cache

import pandas as pd
import requests

from opportunityEngine.config import loadConfig, repoPath

USER_AGENT = "terrata-business-intelligence-engine/1.0 (academic research)"

# Currency of each study market in 2009-2011 (Lithuania kept the litas, pegged to the euro, until 2015)
COUNTRY_CURRENCY = {
    "GBR": "GBP", "CHI": "GBP", "IRL": "EUR", "DEU": "EUR", "FRA": "EUR", "NLD": "EUR", "ESP": "EUR", "BEL": "EUR", "PRT": "EUR",
    "ITA": "EUR", "AUT": "EUR", "FIN": "EUR", "CYP": "EUR", "GRC": "EUR", "MLT": "EUR", "LTU": "LTL", "CHE": "CHF", "SWE": "SEK",
    "DNK": "DKK", "NOR": "NOK", "AUS": "AUD", "JPN": "JPY", "USA": "USD", "POL": "PLN", "ISR": "ILS", "SGP": "SGD", "HKG": "HKD",
    "CAN": "CAD", "ZAF": "ZAR", "BRA": "BRL", "THA": "THB", "KOR": "KRW", "CZE": "CZK", "ISL": "ISK", "ARE": "AED", "BHR": "BHD",
    "SAU": "SAR", "LBN": "LBP", "BMU": "BMD", "NGA": "NGN",
}
# Currencies with a hard US-dollar peg in 2009-2011, derived from the USD rate
USD_PEGS = {"AED": 3.6725, "BHD": 0.376, "SAR": 3.75, "LBP": 1507.5, "BMD": 1.0}


def fetchText(url: str) -> bytes:
    response = requests.get(url, timeout=120, headers={"User-Agent": USER_AGENT})
    response.raise_for_status()
    return response.content


def settings() -> dict:
    return loadConfig("datasets")["fx"]


def loadFred() -> pd.DataFrame:
    path = repoPath(settings()["fredPath"])
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(fetchText(settings()["fredUrl"]))
    frame = pd.read_csv(path)
    frame.columns = ["date", "usdPerGbp"]
    frame["date"] = pd.to_datetime(frame["date"])
    frame["usdPerGbp"] = pd.to_numeric(frame["usdPerGbp"], errors="coerce")
    return frame


def loadEcb() -> pd.DataFrame:
    # Long table (date, currency, perEur), cached as a trimmed CSV for the study years.
    path = repoPath(settings()["ecbPath"])
    if not path.exists():
        archive = zipfile.ZipFile(io.BytesIO(fetchText(settings()["ecbUrl"])))
        wide = pd.read_csv(archive.open(archive.namelist()[0]))
        wide["Date"] = pd.to_datetime(wide["Date"])
        wide = wide.loc[(wide["Date"] >= settings()["start"]) & (wide["Date"] <= settings()["end"])]
        wide = wide.dropna(axis=1, how="all").loc[:, lambda frame: [column for column in frame.columns if not column.startswith("Unnamed")]]
        path.parent.mkdir(parents=True, exist_ok=True)
        wide.to_csv(path, index=False)
    wide = pd.read_csv(path, parse_dates=["Date"])
    return wide.melt(id_vars="Date", var_name="currency", value_name="perEur").rename(columns={"Date": "date"}).dropna()


def calendarDays() -> pd.DatetimeIndex:
    return pd.date_range(settings()["start"], settings()["end"], freq="D")


@lru_cache(maxsize=1)
def usdPerGbpDaily() -> pd.Series:
    # Weekend and holiday gaps carry the last published rate forward (the rate a buyer would have been quoted).
    fred = loadFred().dropna().set_index("date")["usdPerGbp"]
    return fred.reindex(calendarDays()).ffill().bfill().rename("usdPerGbp")


@lru_cache(maxsize=1)
def currencyPerGbpDaily() -> pd.DataFrame:
    # Calendar-day frame: units of each currency per pound, from ECB euro cross rates.
    ecb = loadEcb().pivot_table(index="date", columns="currency", values="perEur").reindex(calendarDays()).ffill().bfill()
    perGbp = ecb.div(ecb["GBP"], axis=0)
    perGbp["EUR"] = 1.0 / ecb["GBP"]
    perGbp["GBP"] = 1.0
    for currency, peg in USD_PEGS.items():
        perGbp[currency] = perGbp["USD"] * peg
    return perGbp


def convertToUsd(frame: pd.DataFrame, priceColumn: str = "price") -> pd.DataFrame:
    # Keep the original sterling price and restate the price in USD at the invoice-day rate.
    frame = frame.copy()
    rates = usdPerGbpDaily()
    day = frame["invoiceDate"].dt.normalize()
    frame["priceGbp"] = frame[priceColumn]
    frame["usdPerGbp"] = day.map(rates).to_numpy()
    if frame["usdPerGbp"].isna().any():
        raise ValueError("Invoice dates outside the FX calendar; widen fx.start/fx.end in config/datasets.yaml")
    frame[priceColumn] = frame["priceGbp"] * frame["usdPerGbp"]
    return frame


def crossCheck() -> dict:
    # FRED and ECB-derived USD per GBP should agree; a large gap would mean a bad series.
    fred = usdPerGbpDaily()
    ecb = currencyPerGbpDaily()["USD"]
    gap = (fred - ecb).abs() / fred
    return {"meanAbsRelativeGap": round(float(gap.mean()), 5), "maxAbsRelativeGap": round(float(gap.max()), 5),
            "usdPerGbpMin": round(float(fred.min()), 4), "usdPerGbpMax": round(float(fred.max()), 4), "usdPerGbpMean": round(float(fred.mean()), 4)}
