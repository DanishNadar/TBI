# Country-year context from World Bank and UN Comtrade, with a publication lag. A snapshot dated in year t receives indicator values for year t - lag (default 1), because annual national statistics are published months after the year ends. These are national attributes: they describe the market a customer is in, not the customer.

from __future__ import annotations

import numpy as np
import pandas as pd

from opportunityEngine.config import loadConfig, loadFrame, saveFrame, saveTable
from opportunityEngine.data.countries import countryReference, distanceFromUkKm
from opportunityEngine.data.productCategories import categoryChapters

GEOGRAPHIC_COLUMNS = ["logGdpPerCapita", "logPopulation", "internetUsersPct", "logHouseholdConsumptionPc", "gdpGrowthPct", "logDistanceKm"]
TRADE_COLUMNS = ["logUkImportsMappedPc", "ukShareMappedImports", "logUkImportsTotalPc", "tradeMissing"]


def mappedChapters() -> list[str]:
    chapters = sorted({chapter for values in categoryChapters().values() for chapter in values})
    return chapters


def buildCountryYearContext() -> pd.DataFrame:
    # Indicator values by (iso3, indicatorYear), before lagging.
    worldBank = loadFrame("external", "worldBankTidy").pivot_table(index=["iso3", "year"], columns="variable", values="value").reset_index()
    context = pd.DataFrame({"iso3": worldBank["iso3"], "indicatorYear": worldBank["year"]})
    context["logGdpPerCapita"] = np.log(worldBank["gdpPerCapitaUsd"])
    context["logPopulation"] = np.log(worldBank["population"])
    context["internetUsersPct"] = worldBank["internetUsersPct"]
    context["logHouseholdConsumptionPc"] = np.log(worldBank["householdConsumptionPerCapitaUsd"])
    context["gdpGrowthPct"] = worldBank["gdpGrowthPct"]
    context["population"] = worldBank["population"]

    reference = countryReference().dropna(subset=["iso3"]).set_index("iso3")
    context["logDistanceKm"] = context["iso3"].map(lambda iso: np.log(max(distanceFromUkKm(reference.loc[iso, "lng"], reference.loc[iso, "lat"]), 50.0)))

    comtrade = loadFrame("external", "comtradeTidy")
    chapters = mappedChapters()
    mapped = comtrade.loc[comtrade["hsChapter"].isin(chapters)].pivot_table(index=["iso3", "year"], columns="partner", values="importsUsd", aggfunc="sum")
    total = comtrade.loc[comtrade["hsChapter"] == "TOTAL"].pivot_table(index=["iso3", "year"], columns="partner", values="importsUsd", aggfunc="sum")
    trade = pd.DataFrame({
        "ukImportsMapped": mapped.get("UK"),
        "worldImportsMapped": mapped.get("World"),
        "ukImportsTotal": total.get("UK"),
    }).reset_index().rename(columns={"year": "indicatorYear"})
    context = context.merge(trade, on=["iso3", "indicatorYear"], how="left")
    context["logUkImportsMappedPc"] = np.log1p(context["ukImportsMapped"] / context["population"])
    context["ukShareMappedImports"] = context["ukImportsMapped"] / context["worldImportsMapped"]
    context["logUkImportsTotalPc"] = np.log1p(context["ukImportsTotal"] / context["population"])
    context["tradeMissing"] = context[["logUkImportsMappedPc", "ukShareMappedImports", "logUkImportsTotalPc"]].isna().any(axis=1).astype(float)
    return context


def laggedContext(context: pd.DataFrame | None = None) -> pd.DataFrame:
    # Context keyed by the year it may be used in (indicatorYear + lag), with imputation flags. Missing values are filled with that year's cross-country median; tradeMissing records where trade data was absent (including the UK itself, which cannot import from itself).
    lag = loadConfig("datasets")["worldBank"]["publicationLagYears"]
    context = buildCountryYearContext() if context is None else context
    context = context.assign(featureYear=context["indicatorYear"] + lag)
    homeIso = loadConfig("datasets")["geography"]["homeCountryIso3"]
    tradeValues = ["logUkImportsMappedPc", "ukShareMappedImports", "logUkImportsTotalPc"]
    context.loc[context["iso3"] == homeIso, tradeValues] = np.nan
    context.loc[context["iso3"] == homeIso, "tradeMissing"] = 1.0
    filled = context.copy()
    for column in GEOGRAPHIC_COLUMNS + tradeValues:
        filled[column] = filled[column].fillna(filled.groupby("featureYear")[column].transform("median"))
    return filled[["iso3", "featureYear"] + GEOGRAPHIC_COLUMNS + TRADE_COLUMNS]


def attachCountryContext(frame: pd.DataFrame, dateColumn: str = "cutoff") -> pd.DataFrame:
    context = laggedContext()
    frame = frame.assign(featureYear=pd.to_datetime(frame[dateColumn]).dt.year)
    merged = frame.merge(context, on=["iso3", "featureYear"], how="left")
    # Customers whose country label is not a single country get the year's median context
    for column in GEOGRAPHIC_COLUMNS + TRADE_COLUMNS:
        merged[column] = merged[column].fillna(merged.groupby("featureYear")[column].transform("median"))
    merged["tradeMissing"] = merged["tradeMissing"].fillna(1.0)
    return merged.drop(columns="featureYear")


def run() -> pd.DataFrame:
    context = buildCountryYearContext()
    saveFrame(context, "features", "countryYearContext")
    saveTable(context, "country_year_context")
    return context


if __name__ == "__main__":
    # Run through the canonical module path so pickled objects reference it, not __main__
    import importlib

    importlib.import_module("opportunityEngine.features.countryContext").run()
