# Shared loaders and statistics for the enrichment analyses (FX, calendar, weather, semantics, nowcasting).

from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from opportunityEngine.config import loadFrame, randomSeed
from opportunityEngine.data import contextSources
from opportunityEngine.data.fxRates import COUNTRY_CURRENCY, currencyPerGbpDaily

HOME_MARKETS = {"GBR", "CHI"}


@lru_cache(maxsize=1)
def sales() -> pd.DataFrame:
    frame = loadFrame("processed", "salesLines")
    frame["revenueGbp"] = frame["quantity"] * frame["priceGbp"]
    return frame


@lru_cache(maxsize=1)
def holidays() -> pd.DataFrame:
    return contextSources.collectHolidays()


@lru_cache(maxsize=1)
def weather() -> pd.DataFrame:
    frame = contextSources.collectWeather()
    # Anomaly = temperature minus that market's smoothed day-of-year mean, so seasonality is not mistaken for weather
    frame["dayOfYear"] = frame["date"].dt.day_of_year
    climate = (frame.groupby(["iso3", "dayOfYear"])["temperatureC"].mean().groupby(level=0)
               .transform(lambda values: values.rolling(31, center=True, min_periods=1).mean()))
    frame["temperatureAnomaly"] = frame["temperatureC"] - pd.Series(climate.to_numpy(), index=climate.index).reindex(
        pd.MultiIndex.from_frame(frame[["iso3", "dayOfYear"]])).to_numpy()
    frame["sunshineHours"] = frame["sunshineSeconds"] / 3600.0
    return frame


@lru_cache(maxsize=1)
def consumerConfidence() -> pd.DataFrame:
    return contextSources.collectConsumerConfidence()


def currencyPerGbpMonthly() -> pd.DataFrame:
    return currencyPerGbpDaily().resample("MS").mean()


def marketCurrency(iso3: str) -> str | None:
    return COUNTRY_CURRENCY.get(iso3)


def exportWeights(year: int = 2010) -> pd.Series:
    # Each export market's share of that year's export revenue (fixed weights avoid look-ahead in daily features).
    frame = sales()
    frame = frame.loc[frame["iso3"].notna() & ~frame["iso3"].isin(HOME_MARKETS) & (frame["invoiceDate"].dt.year == year)]
    totals = frame.groupby("iso3")["revenue"].sum()
    return totals / totals.sum()


def rng() -> np.random.Generator:
    return np.random.default_rng(randomSeed())


def twoWayDemean(frame: pd.DataFrame, columns: list[str], unit: str, time: str) -> pd.DataFrame:
    # Within transformation for a balanced panel: removes unit and time fixed effects.
    out = frame.copy()
    for column in columns:
        out[column] = (frame[column] - frame.groupby(unit)[column].transform("mean") - frame.groupby(time)[column].transform("mean")
                       + frame[column].mean())
    return out


def olsCoefficients(design: np.ndarray, target: np.ndarray) -> np.ndarray:
    return np.linalg.lstsq(design, target, rcond=None)[0]


def percentileInterval(draws: np.ndarray, level: float = 0.95) -> tuple[float, float]:
    tail = (1 - level) / 2 * 100
    return float(np.nanpercentile(draws, tail)), float(np.nanpercentile(draws, 100 - tail))
