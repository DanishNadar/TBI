# Can the retailer's country patterns plus World Bank context say anything about countries the models never saw? This module builds the world frame (2010 context, distance, proximity flags, and what the retailer saw in each country); R/generalization.R runs the four tests: which countries became markets at all (presence), leave-one-country-out market size and behaviour, scoring of countries outside the dataset checked against UK export flows, and whether a customer model trained on UK buyers works on foreign buyers.

from __future__ import annotations

import numpy as np
import pandas as pd

from opportunityEngine.config import loadFrame
from opportunityEngine.generalization import sources

# Each block adds one theory of why a country buys from a UK gift wholesaler
THEORY_BLOCKS: dict[str, list[str]] = {
    "distance": ["logDistanceKm"],
    "gravity": ["logGdpPerCapita", "logPopulation", "logDistanceKm"],
    "gravity + Linder": ["logGdpPerCapita", "logPopulation", "logDistanceKm", "incomeGapToUk"],
    "gravity + digital": ["logGdpPerCapita", "logPopulation", "logDistanceKm", "internetUsersPct"],
    "gravity + proximity": ["logGdpPerCapita", "logPopulation", "logDistanceKm", "euMember", "englishOfficial"],
    "all theories": ["logGdpPerCapita", "logPopulation", "logDistanceKm", "incomeGapToUk", "internetUsersPct", "euMember", "englishOfficial", "landlocked"],
}
THEORY_NOTES = {
    "distance": "trade falls with distance (the simplest gravity term)",
    "gravity": "Tinbergen gravity: market size (population), purchasing power (GDP per capita), and trade cost (distance)",
    "gravity + Linder": "Linder hypothesis: countries with income close to the UK's share its taste for this kind of product",
    "gravity + digital": "an online wholesaler needs online buyers: internet adoption",
    "gravity + proximity": "institutional and cultural proximity: EU single market and English as an official language",
    "all theories": "every block together",
}


def worldFrame() -> pd.DataFrame:
    # One row per World Bank country: 2010 context, distance from London, proximity flags, and what the retailer saw there
    countries = sources.worldCountries()
    indicators = sources.worldIndicators()
    wide = indicators.loc[indicators["year"] == 2010].pivot_table(index="iso3", columns="variable", values="value")
    frame = countries.merge(wide, left_on="iso3", right_index=True, how="left").merge(sources.countryFacts(), on="iso3", how="left")
    london = frame.loc[frame["iso3"] == "GBR"].iloc[0]
    frame["logDistanceKm"] = np.log(np.maximum(sources.haversineKm(london["capitalLng"], london["capitalLat"], frame["capitalLng"], frame["capitalLat"]), 50.0))
    frame["logGdpPerCapita"] = np.log(frame["gdpPerCapitaUsd"])
    frame["logPopulation"] = np.log(frame["population"])
    frame["incomeGapToUk"] = (frame["logGdpPerCapita"] - frame.loc[frame["iso3"] == "GBR", "logGdpPerCapita"].iloc[0]).abs()
    frame["euMember"] = frame["iso3"].isin(sources.EU_2010).astype(int)
    frame["englishOfficial"] = frame["english"].fillna(0).astype(int)
    frame["landlocked"] = frame["landlocked"].fillna(False).astype(int)
    # Internet adoption is missing for a few small economies; the regional median keeps them in the sample, and a flag records it
    frame["internetImputed"] = frame["internetUsersPct"].isna().astype(int)
    frame["internetUsersPct"] = frame["internetUsersPct"].fillna(frame.groupby("region")["internetUsersPct"].transform("median"))
    retailer = retailerByCountry()
    frame = frame.merge(retailer, on="iso3", how="left")
    # A market is any country with sales lines, identified customer or not (Hong Kong and Bermuda only have anonymous orders)
    sold = set(loadFrame("processed", "salesLines")["iso3"].dropna().unique())
    frame["present"] = frame["iso3"].isin(sold).astype(int)
    frame = frame.loc[frame["iso3"] != "GBR"]
    return frame.dropna(subset=["logGdpPerCapita", "logPopulation", "logDistanceKm"]).reset_index(drop=True)


def retailerByCountry() -> pd.DataFrame:
    orders = loadFrame("processed", "customerOrders")
    perCustomer = orders.groupby(["iso3", "customerId"]).agg(orders=("invoice", "nunique"))
    summary = orders.groupby("iso3").agg(revenue=("revenue", "sum"), customers=("customerId", "nunique"), orderCount=("invoice", "nunique"),
                                         medianOrderValue=("revenue", "median"))
    summary["repeatRate"] = perCustomer["orders"].gt(1).groupby("iso3").mean()
    summary["logRevenue"] = np.log(summary["revenue"])
    summary["logCustomers"] = np.log(summary["customers"])
    summary["logMedianOrderValue"] = np.log(summary["medianOrderValue"])
    return summary.reset_index()


def modelInput() -> pd.DataFrame:
    # The world frame with UK export flows attached, as R reads it
    return worldFrame().merge(sources.ukGiftExports(), on="iso3", how="left")
