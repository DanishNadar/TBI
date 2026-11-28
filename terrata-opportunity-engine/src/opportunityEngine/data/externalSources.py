# External context collectors: World Bank indicators and UN Comtrade imports. Modeled on Terrata's DataCollector contract (src/integrations/dataSources/DataCollector.ts): each source knows how to collect raw records (cached to data/external so runs are reproducible offline) and normalize them into a tidy (iso3, year, variable, value) table. Scheduling and retries live in one shared helper rather than in each collector.

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import requests

from opportunityEngine.config import loadConfig, repoPath, saveFrame, saveJson
from opportunityEngine.data.countries import countryReference

USER_AGENT = "terrata-business-intelligence-engine/1.0 (academic research)"


def fetchJson(url: str, params: dict | None = None, attempts: int = 3, pause: float = 2.0) -> object:
    for attempt in range(1, attempts + 1):
        try:
            response = requests.get(url, params=params, timeout=60, headers={"User-Agent": USER_AGENT})
            if response.status_code == 403:
                # Quota exhaustion: retrying only extends the lockout, so stop and let the caller resume later
                raise PermissionError(f"Quota exceeded at {url}: {response.text[:200]}")
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError):
            if attempt == attempts:
                raise
            time.sleep(pause * attempt)
    raise RuntimeError("unreachable")


def readCache(path: Path) -> object | None:
    if path.exists():
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    return None


def writeCache(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle)


def studyCountries() -> list[str]:
    reference = countryReference()
    return sorted(reference["iso3"].dropna().unique())


@dataclass
class WorldBankCollector:
    sourceId: str = "world_bank_wdi"
    displayName: str = "World Bank World Development Indicators"

    @property
    def settings(self) -> dict:
        return loadConfig("datasets")["worldBank"]

    def collect(self, refresh: bool = False) -> list[dict]:
        cachePath = repoPath(self.settings["rawPath"])
        cached = None if refresh else readCache(cachePath)
        if cached is not None:
            return cached
        years = self.settings["years"]
        countries = ";".join(studyCountries())
        records = []
        for indicator in self.settings["indicators"]:
            url = f"{self.settings['apiBase']}/country/{countries}/indicator/{indicator}"
            payload = fetchJson(url, {"date": f"{min(years)}:{max(years)}", "format": "json", "per_page": 2000})
            if not isinstance(payload, list) or len(payload) < 2 or payload[1] is None:
                raise ValueError(f"Unexpected World Bank response for {indicator}: {str(payload)[:200]}")
            records.extend(payload[1])
            time.sleep(0.3)
        writeCache(cachePath, records)
        return records

    def normalize(self, records: list[dict]) -> pd.DataFrame:
        names = self.settings["indicators"]
        rows = [{
            "iso3": record["countryiso3code"] or None,
            "year": int(record["date"]),
            "indicatorCode": record["indicator"]["id"],
            "variable": names[record["indicator"]["id"]],
            "value": record["value"],
        } for record in records]
        frame = pd.DataFrame(rows)
        if frame["iso3"].isna().any():
            raise ValueError("World Bank records without an ISO3 code; check the country list")
        return frame

    def healthCheck(self) -> bool:
        payload = fetchJson(f"{self.settings['apiBase']}/country/GBR/indicator/SP.POP.TOTL", {"date": "2010", "format": "json"})
        return isinstance(payload, list) and len(payload) == 2


@dataclass
class ComtradeCollector:
    sourceId: str = "un_comtrade"
    displayName: str = "UN Comtrade (public preview)"

    @property
    def settings(self) -> dict:
        return loadConfig("datasets")["comtrade"]

    def reporterCodes(self) -> dict[str, int]:
        # ISO3 -> Comtrade reporter code (Comtrade codes differ from ISO numeric for some countries).
        cachePath = repoPath(self.settings["reportersPath"])
        reference = readCache(cachePath)
        if reference is None:
            reference = fetchJson(self.settings["referenceUrl"])
            writeCache(cachePath, reference)
        mapping = {}
        for entry in reference["results"]:
            iso3 = entry.get("reporterCodeIsoAlpha3")
            if iso3 and not entry.get("isGroup") and entry.get("entryExpiredDate") in (None, ""):
                mapping[iso3] = entry["reporterCode"]
        return mapping

    def collect(self, refresh: bool = False) -> list[dict]:
        # Fetch imports in batches of reporters, one period per request (a preview-API limit). Each batch is cached as soon as it arrives, so a quota interruption loses nothing and a rerun resumes where it stopped. Batches are sized to stay under the 500-row preview cap.
        cachePath = repoPath(self.settings["rawPath"])
        batches: dict = {} if refresh else (readCache(cachePath) or {})
        if isinstance(batches, list):  # older single-list cache format
            batches = {}
        codes = self.reporterCodes()
        homeIso = loadConfig("datasets")["geography"]["homeCountryIso3"]
        reporters = [iso3 for iso3 in studyCountries() if iso3 != homeIso and iso3 in codes]
        rowsPerReporter = len(self.settings["partnerCodes"]) * len(self.settings["hsChapters"])
        batchSize = max(1, 480 // rowsPerReporter)
        isoByCode = {codes[iso3]: iso3 for iso3 in reporters}
        for year in self.settings["years"]:
            for start in range(0, len(reporters), batchSize):
                group = reporters[start:start + batchSize]
                key = f"{year}:{','.join(group)}"
                if key in batches:
                    continue
                params = {
                    "reporterCode": ",".join(str(codes[iso3]) for iso3 in group),
                    "period": year,
                    "partnerCode": ",".join(str(code) for code in self.settings["partnerCodes"]),
                    "flowCode": self.settings["flowCode"],
                    "cmdCode": ",".join(self.settings["hsChapters"]),
                }
                payload = fetchJson(self.settings["apiBase"], params, attempts=6, pause=3.0)
                rows = payload.get("data") or []
                if len(rows) >= 500:
                    raise ValueError(f"Comtrade batch {key} hit the 500-row preview cap; reduce the batch size")
                for row in rows:
                    row["requestedIso3"] = isoByCode.get(row["reporterCode"])
                batches[key] = rows
                writeCache(cachePath, batches)
                time.sleep(self.settings["requestPauseSeconds"])
        return [row for rows in batches.values() for row in rows]

    def normalize(self, records: list[dict]) -> pd.DataFrame:
        frame = pd.DataFrame(records)
        if frame.empty:
            return pd.DataFrame(columns=["iso3", "year", "partner", "hsChapter", "importsUsd"])
        frame = frame.loc[(frame["customsCode"] == "C00") & (frame["motCode"] == 0) & (frame["partner2Code"] == 0) & frame["requestedIso3"].notna()]
        tidy = pd.DataFrame({
            "iso3": frame["requestedIso3"],
            "year": frame["refYear"].astype(int),
            "partner": frame["partnerCode"].map({826: "UK", 0: "World"}),
            "hsChapter": frame["cmdCode"].astype(str),
            "importsUsd": frame["primaryValue"].astype(float),
        })
        return tidy.groupby(["iso3", "year", "partner", "hsChapter"], as_index=False)["importsUsd"].sum()

    def healthCheck(self) -> bool:
        payload = fetchJson(self.settings["apiBase"], {"reporterCode": 276, "period": 2010, "partnerCode": 0, "flowCode": "M", "cmdCode": "TOTAL"})
        return bool(payload.get("data"))


COLLECTORS = [WorldBankCollector(), ComtradeCollector()]


def coverageReport(worldBank: pd.DataFrame, comtrade: pd.DataFrame) -> dict:
    countries = studyCountries()
    wbCoverage = (worldBank.dropna(subset=["value"]).groupby("variable")["iso3"].nunique() / len(countries)).round(3).to_dict()
    wbMissing = worldBank.loc[worldBank["value"].isna()].groupby("variable")["iso3"].apply(lambda values: sorted(set(values))).to_dict()
    ctCountries = sorted(comtrade["iso3"].unique()) if not comtrade.empty else []
    return {
        "studyCountries": len(countries),
        "worldBank": {"coverageShareByVariable": wbCoverage, "missingCountryYearsByVariable": wbMissing, "rows": len(worldBank)},
        "comtrade": {
            "reportersWithData": len(ctCountries),
            "missingReporters": sorted(set(countries) - set(ctCountries) - {"GBR"}),
            "rows": len(comtrade),
            "yearsByReporter": comtrade.groupby("iso3")["year"].apply(lambda years: sorted(set(int(year) for year in years))).to_dict() if not comtrade.empty else {},
        },
    }


def run(refresh: bool = False) -> dict:
    worldBank = WorldBankCollector()
    comtrade = ComtradeCollector()
    wbFrame = worldBank.normalize(worldBank.collect(refresh))
    ctFrame = comtrade.normalize(comtrade.collect(refresh))
    saveFrame(wbFrame, "external", "worldBankTidy")
    saveFrame(ctFrame, "external", "comtradeTidy")
    report = coverageReport(wbFrame, ctFrame)
    saveJson(report, "metrics", "externalDataCoverage")
    print(json.dumps(report, indent=1, default=str)[:3000])
    return report


if __name__ == "__main__":
    # Run through the canonical module path so pickled objects reference it, not __main__
    import importlib

    importlib.import_module("opportunityEngine.data.externalSources").run()
