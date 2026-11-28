# Country normalization: dataset labels -> ISO codes, display names, and label coordinates. Coordinates are approximate label points (lng, lat) for map markers, the same convention Terrata uses for GeoJSON ([lng, lat]). Labels that do not identify a single country map to None.

from __future__ import annotations

import math

import pandas as pd

# datasetLabel: (iso2, iso3, displayName, lng, lat, region)
COUNTRY_TABLE: dict[str, tuple[str, str, str, float, float, str] | None] = {
    "United Kingdom": ("GB", "GBR", "United Kingdom", -2.0, 53.0, "Europe"),
    "EIRE": ("IE", "IRL", "Ireland", -8.0, 53.2, "Europe"),
    "Germany": ("DE", "DEU", "Germany", 10.4, 51.1, "Europe"),
    "France": ("FR", "FRA", "France", 2.4, 46.6, "Europe"),
    "Netherlands": ("NL", "NLD", "Netherlands", 5.6, 52.2, "Europe"),
    "Spain": ("ES", "ESP", "Spain", -3.7, 40.3, "Europe"),
    "Switzerland": ("CH", "CHE", "Switzerland", 8.2, 46.8, "Europe"),
    "Belgium": ("BE", "BEL", "Belgium", 4.6, 50.6, "Europe"),
    "Portugal": ("PT", "PRT", "Portugal", -8.2, 39.6, "Europe"),
    "Australia": ("AU", "AUS", "Australia", 134.0, -25.0, "Oceania"),
    # Jersey and Guernsey; the World Bank publishes them jointly as CHI
    "Channel Islands": ("XC", "CHI", "Channel Islands", -2.3, 49.3, "Europe"),
    "Italy": ("IT", "ITA", "Italy", 12.5, 42.8, "Europe"),
    "Norway": ("NO", "NOR", "Norway", 9.0, 61.0, "Europe"),
    "Sweden": ("SE", "SWE", "Sweden", 15.0, 62.0, "Europe"),
    "Cyprus": ("CY", "CYP", "Cyprus", 33.2, 35.0, "Europe"),
    "Finland": ("FI", "FIN", "Finland", 26.0, 63.0, "Europe"),
    "Austria": ("AT", "AUT", "Austria", 14.5, 47.5, "Europe"),
    "Denmark": ("DK", "DNK", "Denmark", 9.5, 56.0, "Europe"),
    "Greece": ("GR", "GRC", "Greece", 22.0, 39.3, "Europe"),
    "Japan": ("JP", "JPN", "Japan", 138.0, 36.5, "Asia"),
    "USA": ("US", "USA", "United States", -98.0, 39.5, "Americas"),
    "Poland": ("PL", "POL", "Poland", 19.4, 52.1, "Europe"),
    "United Arab Emirates": ("AE", "ARE", "United Arab Emirates", 54.3, 24.0, "Middle East"),
    "Israel": ("IL", "ISR", "Israel", 35.0, 31.4, "Middle East"),
    "Hong Kong": ("HK", "HKG", "Hong Kong SAR, China", 114.2, 22.3, "Asia"),
    "Singapore": ("SG", "SGP", "Singapore", 103.8, 1.35, "Asia"),
    "Malta": ("MT", "MLT", "Malta", 14.4, 35.9, "Europe"),
    "Iceland": ("IS", "ISL", "Iceland", -18.6, 64.9, "Europe"),
    "Canada": ("CA", "CAN", "Canada", -100.0, 58.0, "Americas"),
    "Lithuania": ("LT", "LTU", "Lithuania", 23.9, 55.3, "Europe"),
    "RSA": ("ZA", "ZAF", "South Africa", 24.7, -29.0, "Africa"),
    "Bahrain": ("BH", "BHR", "Bahrain", 50.55, 26.05, "Middle East"),
    "Brazil": ("BR", "BRA", "Brazil", -51.0, -10.0, "Americas"),
    "Thailand": ("TH", "THA", "Thailand", 101.0, 15.5, "Asia"),
    "Korea": ("KR", "KOR", "Korea, Rep.", 127.8, 36.4, "Asia"),
    "Lebanon": ("LB", "LBN", "Lebanon", 35.9, 33.9, "Middle East"),
    "Bermuda": ("BM", "BMU", "Bermuda", -64.75, 32.3, "Americas"),
    "Nigeria": ("NG", "NGA", "Nigeria", 8.1, 9.6, "Africa"),
    "Czech Republic": ("CZ", "CZE", "Czechia", 15.3, 49.8, "Europe"),
    "Saudi Arabia": ("SA", "SAU", "Saudi Arabia", 44.6, 24.0, "Middle East"),
    # Not a single country: kept in transaction totals, excluded from country-level models
    "Unspecified": None,
    "European Community": None,
    "West Indies": None,
}


def countryReference() -> pd.DataFrame:
    # One row per dataset country label with its ISO identifiers (None when not a country).
    rows = []
    for label, entry in COUNTRY_TABLE.items():
        if entry is None:
            rows.append({"countryLabel": label, "iso2": None, "iso3": None, "countryName": label, "lng": None, "lat": None, "region": "Unknown"})
        else:
            iso2, iso3, name, lng, lat, region = entry
            rows.append({"countryLabel": label, "iso2": iso2, "iso3": iso3, "countryName": name, "lng": lng, "lat": lat, "region": region})
    return pd.DataFrame(rows)


def normalizeCountries(labels: pd.Series) -> pd.DataFrame:
    # Map raw labels (whitespace-trimmed) to ISO codes; unknown labels raise so new data is reviewed.
    trimmed = labels.str.strip()
    unknown = sorted(set(trimmed.unique()) - set(COUNTRY_TABLE))
    if unknown:
        raise ValueError(f"Unmapped country labels: {unknown}. Add them to COUNTRY_TABLE.")
    reference = countryReference().set_index("countryLabel")
    return reference.loc[trimmed, ["iso2", "iso3", "countryName"]].reset_index(drop=True)


def distanceFromUkKm(lng: float, lat: float) -> float:
    # Great-circle distance from the UK label point (a gravity-model style trade-cost proxy).
    ukLng, ukLat = COUNTRY_TABLE["United Kingdom"][3], COUNTRY_TABLE["United Kingdom"][4]
    lam1, phi1, lam2, phi2 = map(math.radians, (ukLng, ukLat, lng, lat))
    central = math.acos(min(1.0, math.sin(phi1) * math.sin(phi2) + math.cos(phi1) * math.cos(phi2) * math.cos(lam2 - lam1)))
    return 6371.0 * central
