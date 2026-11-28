# Outside data for the generalization experiments: World Bank indicators and capitals for every country, country languages, UK exports by partner, the Olist Brazilian marketplace, the CDNOW music retailer, and IBGE state statistics. Raw downloads are cached under data/external (small) or data/raw (large, git-ignored) so reruns work offline.

from __future__ import annotations

import io
import time
import zipfile

import numpy as np
import pandas as pd
import requests

from opportunityEngine.config import loadConfig, repoPath
from opportunityEngine.data.externalSources import USER_AGENT, fetchJson, readCache, writeCache

WORLD_BANK = "https://api.worldbank.org/v2"
COUNTRY_FACTS_URL = "https://raw.githubusercontent.com/mledoze/countries/master/countries.json"
COMTRADE_PREVIEW = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"
OLIST_BASE = "https://raw.githubusercontent.com/olist/work-at-olist-data/master/datasets"
OLIST_FILES = ["olist_customers_dataset.csv", "olist_orders_dataset.csv", "olist_order_items_dataset.csv", "olist_products_dataset.csv",
               "olist_sellers_dataset.csv", "product_category_name_translation.csv", "olist_geolocation_dataset.csv"]
CDNOW_URL = "https://www.brucehardie.com/datasets/CDNOW_master.zip"
SIDRA = "https://apisidra.ibge.gov.br/values"

# EU-27 membership in 2010 (Croatia joined in 2013), the year the context features describe
EU_2010 = {"AUT", "BEL", "BGR", "CYP", "CZE", "DEU", "DNK", "ESP", "EST", "FIN", "FRA", "GRC", "HUN", "IRL", "ITA", "LTU", "LUX", "LVA",
           "MLT", "NLD", "POL", "PRT", "ROU", "SVK", "SVN", "SWE", "GBR"}
# HS chapters that hold the retailer's gift and homeware lines. Chapter 71 is fetched but left out of the sum: UK exports there are
# dominated by gold and precious stones, not the imitation jewellery the retailer sells
GIFT_CHAPTERS = ["39", "42", "48", "63", "69", "70", "71", "83", "94", "95"]
EXPORT_PROXY_CHAPTERS = [c for c in GIFT_CHAPTERS if c != "71"]


def download(url: str, path, attempts: int = 3) -> bytes:
    path = repoPath(path) if isinstance(path, str) else path
    if path.exists():
        return path.read_bytes()
    for attempt in range(1, attempts + 1):
        try:
            response = requests.get(url, timeout=180, headers={"User-Agent": USER_AGENT})
            response.raise_for_status()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(response.content)
            return response.content
        except requests.RequestException:
            if attempt == attempts:
                raise
            time.sleep(2 * attempt)
    raise RuntimeError("unreachable")


def worldCountries() -> pd.DataFrame:
    # Every World Bank economy that is a country (aggregates removed), with region, income group, and capital coordinates
    cache = repoPath("data/external/worldBankCountries.json")
    records = readCache(cache)
    if records is None:
        payload = fetchJson(f"{WORLD_BANK}/country", {"format": "json", "per_page": 400})
        records = payload[1]
        writeCache(cache, records)
    rows = [{"iso3": r["id"], "name": r["name"], "region": r["region"]["value"].strip(), "incomeLevel": r["incomeLevel"]["value"],
             "capitalLng": float(r["longitude"]) if r["longitude"] else np.nan, "capitalLat": float(r["latitude"]) if r["latitude"] else np.nan}
            for r in records if r["region"]["value"].strip() != "Aggregates"]
    return pd.DataFrame(rows)


def worldIndicators() -> pd.DataFrame:
    # The study's six indicators for every country, 2008-2011, tidy (iso3, year, variable, value)
    settings = loadConfig("datasets")["worldBank"]
    cache = repoPath("data/external/worldBankGlobal.json")
    records = readCache(cache)
    if records is None:
        records = []
        for indicator in settings["indicators"]:
            payload = fetchJson(f"{WORLD_BANK}/country/all/indicator/{indicator}", {"date": "2008:2011", "format": "json", "per_page": 20000})
            records.extend(payload[1])
            time.sleep(0.3)
        writeCache(cache, records)
    names = settings["indicators"]
    frame = pd.DataFrame([{"iso3": r["countryiso3code"], "year": int(r["date"]), "variable": names[r["indicator"]["id"]], "value": r["value"]}
                          for r in records if r["countryiso3code"]])
    return frame


def countryFacts() -> pd.DataFrame:
    # Official languages from the mledoze/countries dataset (ODbL); only the fields used are cached
    cache = repoPath("data/external/countryLanguages.json")
    facts = readCache(cache)
    if facts is None:
        raw = requests.get(COUNTRY_FACTS_URL, timeout=120, headers={"User-Agent": USER_AGENT}).json()
        facts = [{"iso3": c["cca3"], "languages": sorted((c.get("languages") or {}).keys()), "landlocked": bool(c.get("landlocked"))} for c in raw]
        writeCache(cache, facts)
    frame = pd.DataFrame(facts)
    frame["english"] = frame["languages"].map(lambda langs: int("eng" in langs))
    return frame[["iso3", "english", "landlocked"]]


def ukGiftExports(year: int = 2010) -> pd.DataFrame:
    # UK exports to every partner in the gift and homeware chapters (UN Comtrade public preview), summed per partner
    cache = repoPath(f"data/external/comtradeUkExports{year}.json")
    records = readCache(cache)
    if records is None:
        records = []
        for chapter in ["TOTAL", *GIFT_CHAPTERS]:
            payload = fetchJson(COMTRADE_PREVIEW, {"reporterCode": 826, "period": year, "flowCode": "X", "cmdCode": chapter})
            records.extend(payload.get("data") or [])
            time.sleep(1.5)
        writeCache(cache, records)
    reporters = pd.DataFrame(readCache(repoPath("data/external/comtradeReporters.json"))["results"])
    codeToIso = dict(zip(reporters["reporterCode"], reporters["reporterCodeIsoAlpha3"]))
    frame = pd.DataFrame([{"partnerCode": r["partnerCode"], "chapter": r["cmdCode"], "value": r["primaryValue"]} for r in records
                          if r["partnerCode"] not in (0,) and r.get("customsCode", "C00") == "C00" and r.get("motCode", 0) == 0 and r.get("partner2Code", 0) == 0])
    frame["iso3"] = frame["partnerCode"].map(codeToIso)
    frame = frame.dropna(subset=["iso3"])
    gift = frame.loc[frame["chapter"].isin(EXPORT_PROXY_CHAPTERS)].groupby("iso3")["value"].sum().rename("ukGiftExports")
    total = frame.loc[frame["chapter"] == "TOTAL"].groupby("iso3")["value"].sum().rename("ukTotalExports")
    return pd.concat([gift, total], axis=1).reset_index()


def haversineKm(lng1, lat1, lng2, lat2):
    lam1, phi1, lam2, phi2 = map(np.radians, (lng1, lat1, lng2, lat2))
    central = np.arccos(np.clip(np.sin(phi1) * np.sin(phi2) + np.cos(phi1) * np.cos(phi2) * np.cos(lam2 - lam1), -1, 1))
    return 6371.0 * central


def olistTables() -> dict[str, pd.DataFrame]:
    tables = {}
    for name in OLIST_FILES:
        content = download(f"{OLIST_BASE}/{name}", f"data/raw/olist/{name}")
        tables[name.replace("olist_", "").replace("_dataset.csv", "").replace(".csv", "")] = pd.read_csv(io.BytesIO(content))
    return tables


def cdnowTransactions() -> pd.DataFrame:
    content = download(CDNOW_URL, "data/raw/cdnow/CDNOW_master.zip")
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        name = next(n for n in archive.namelist() if n.lower().endswith(".txt"))
        text = archive.read(name).decode("ascii")
    frame = pd.read_csv(io.StringIO(text), sep=r"\s+", header=None, names=["customerId", "date", "units", "revenue"])
    frame["invoiceDate"] = pd.to_datetime(frame["date"].astype(str), format="%Y%m%d")
    return frame


def sidraTable(table: int, variable: int, period: int) -> pd.DataFrame:
    cache = repoPath(f"data/external/ibge_{table}_{variable}_{period}.json")
    records = readCache(cache)
    if records is None:
        response = requests.get(f"{SIDRA}/t/{table}/n3/all/v/{variable}/p/{period}", timeout=120, headers={"User-Agent": USER_AGENT})
        response.raise_for_status()
        records = response.json()
        writeCache(cache, records)
    rows = [{"stateCode": r["D1C"], "stateName": r["D1N"], "value": float(r["V"])} for r in records[1:] if r["V"] not in ("-", "...", "X")]
    return pd.DataFrame(rows)


# IBGE state codes to the two-letter abbreviations Olist uses
IBGE_UF = {"11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP", "17": "TO", "21": "MA", "22": "PI", "23": "CE", "24": "RN",
           "25": "PB", "26": "PE", "27": "AL", "28": "SE", "29": "BA", "31": "MG", "32": "ES", "33": "RJ", "35": "SP", "41": "PR", "42": "SC",
           "43": "RS", "50": "MS", "51": "MT", "52": "GO", "53": "DF"}


def brazilStates() -> pd.DataFrame:
    # 2017 resident population (SIDRA 6579) and GDP (SIDRA 5938, thousand reais) per state
    population = sidraTable(6579, 9324, 2017).rename(columns={"value": "population"})
    gdp = sidraTable(5938, 37, 2017).rename(columns={"value": "gdpThousandBrl"})
    states = population.merge(gdp[["stateCode", "gdpThousandBrl"]], on="stateCode")
    states["state"] = states["stateCode"].map(IBGE_UF)
    states["gdpPerCapitaBrl"] = states["gdpThousandBrl"] * 1000 / states["population"]
    return states[["state", "stateName", "population", "gdpPerCapitaBrl"]]


def brazilStateCentroids(geolocation: pd.DataFrame) -> pd.DataFrame:
    # Median zip-prefix coordinate per state; a few geolocation rows fall outside Brazil and are dropped first
    inside = geolocation.loc[geolocation["geolocation_lat"].between(-34, 6) & geolocation["geolocation_lng"].between(-74, -34)]
    return inside.groupby("geolocation_state")[["geolocation_lat", "geolocation_lng"]].median().rename(
        columns={"geolocation_lat": "lat", "geolocation_lng": "lng"}).rename_axis("state").reset_index()
