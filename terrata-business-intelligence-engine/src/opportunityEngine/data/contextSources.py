# High-frequency context collectors: public holidays (Nager.Date), daily weather (Open-Meteo ERA5), and monthly consumer confidence (OECD). Unlike the annual World Bank and Comtrade tables, these move at the speed of ordering, so they can explain when and why demand shifts. Every response is cached in data/external so reruns work offline.

from __future__ import annotations

import io
import json
import time

import pandas as pd
import requests

from opportunityEngine.config import loadConfig, repoPath
from opportunityEngine.data.countries import countryReference

USER_AGENT = "terrata-business-intelligence-engine/1.0 (academic research)"
# Jersey stands in for the Channel Islands calendar; Nager.Date has no joint entry
HOLIDAY_CODE_OVERRIDES = {"XC": "JE"}


def getWithRetry(url: str, params: dict | None = None, attempts: int = 4) -> requests.Response:
    for attempt in range(1, attempts + 1):
        response = requests.get(url, params=params, timeout=90, headers={"User-Agent": USER_AGENT})
        if response.status_code in (429, 500, 502, 503) and attempt < attempts:
            time.sleep(3.0 * attempt)
            continue
        return response
    return response


def readJson(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def writeJson(path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def studyMarkets() -> pd.DataFrame:
    return countryReference().dropna(subset=["iso3"]).drop_duplicates("iso3").reset_index(drop=True)


def collectHolidays() -> pd.DataFrame:
    # One row per (iso3, date, holiday); countries Nager.Date does not cover are recorded as missing, not guessed.
    settings = loadConfig("datasets")["holidays"]
    path = repoPath(settings["rawPath"])
    cache = readJson(path) or {}
    for market in studyMarkets().itertuples():
        code = HOLIDAY_CODE_OVERRIDES.get(market.iso2, market.iso2)
        for year in settings["years"]:
            key = f"{market.iso3}:{year}"
            if key in cache:
                continue
            response = getWithRetry(f"{settings['apiBase']}/{year}/{code}")
            cache[key] = response.json() if response.status_code == 200 and response.content else []
            writeJson(path, cache)
            time.sleep(0.15)
    rows = []
    for key, entries in cache.items():
        iso3 = key.split(":")[0]
        for entry in entries:
            # Regional holidays (one German state, one Swiss canton) do not close a national wholesaler's customers
            if entry.get("global", True) and "Public" in (entry.get("types") or ["Public"]):
                rows.append({"iso3": iso3, "date": pd.Timestamp(entry["date"]), "name": entry["name"]})
    return pd.DataFrame(rows).drop_duplicates(["iso3", "date"])


def collectWeather() -> pd.DataFrame:
    # Daily ERA5 weather at each market's label point (for the UK: central England, where most customers are).
    settings = loadConfig("datasets")["weather"]
    path = repoPath(settings["rawPath"])
    cache = readJson(path) or {}
    for market in studyMarkets().itertuples():
        if market.iso3 in cache:
            continue
        lat, lng = (52.5, -1.5) if market.iso3 == "GBR" else (market.lat, market.lng)
        response = getWithRetry(settings["apiBase"], {"latitude": lat, "longitude": lng, "start_date": settings["start"], "end_date": settings["end"],
                                                      "daily": ",".join(settings["daily"]), "timezone": "GMT"})
        response.raise_for_status()
        cache[market.iso3] = response.json()["daily"]
        writeJson(path, cache)
        time.sleep(0.6)
    frames = []
    for iso3, daily in cache.items():
        frame = pd.DataFrame(daily).rename(columns={"time": "date", "temperature_2m_mean": "temperatureC", "precipitation_sum": "precipitationMm",
                                                    "sunshine_duration": "sunshineSeconds", "snowfall_sum": "snowfallCm"})
        frame["date"] = pd.to_datetime(frame["date"])
        frame["iso3"] = iso3
        frames.append(frame)
    return pd.concat(frames, ignore_index=True)


def collectConsumerConfidence() -> pd.DataFrame:
    # Monthly OECD consumer confidence (100 = long-run average) for every study market the OECD covers.
    settings = loadConfig("datasets")["consumerConfidence"]
    path = repoPath(settings["rawPath"])
    if not path.exists():
        countries = "+".join(studyMarkets()["iso3"])
        response = getWithRetry(settings["url"].format(countries=countries))
        response.raise_for_status()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(response.content)
    raw = pd.read_csv(path)
    frame = pd.DataFrame({"iso3": raw["REF_AREA"], "month": pd.to_datetime(raw["TIME_PERIOD"]), "consumerConfidence": pd.to_numeric(raw["OBS_VALUE"], errors="coerce")})
    return frame.dropna().sort_values(["iso3", "month"]).reset_index(drop=True)
