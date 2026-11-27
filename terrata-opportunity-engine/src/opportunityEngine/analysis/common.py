# Statistics shared by the EDA modules.

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

# December 2011 contains only 9 days of data; monthly trend charts mark it as partial
PARTIAL_MONTH = pd.Timestamp("2011-12-01")


def lorenzCurve(values: pd.Series) -> tuple[np.ndarray, np.ndarray]:
    # Cumulative share of entities (x) against cumulative share of value (y), largest first.
    ordered = np.sort(values.to_numpy())[::-1]
    cumulative = np.cumsum(ordered) / ordered.sum()
    share = np.arange(1, len(ordered) + 1) / len(ordered)
    return np.insert(share, 0, 0), np.insert(cumulative, 0, 0)


def giniCoefficient(values: pd.Series) -> float:
    ordered = np.sort(values.to_numpy())
    count = len(ordered)
    index = np.arange(1, count + 1)
    return float((2 * np.sum(index * ordered)) / (count * ordered.sum()) - (count + 1) / count)


def topShare(values: pd.Series, fraction: float) -> float:
    ordered = values.sort_values(ascending=False)
    return float(ordered.iloc[: max(1, int(round(len(ordered) * fraction)))].sum() / ordered.sum())


def wilsonInterval(successes: int, trials: int, confidence: float = 0.95) -> tuple[float, float]:
    if trials == 0:
        return (np.nan, np.nan)
    z = stats.norm.ppf(1 - (1 - confidence) / 2)
    proportion = successes / trials
    denominator = 1 + z**2 / trials
    centre = (proportion + z**2 / (2 * trials)) / denominator
    half = z * np.sqrt(proportion * (1 - proportion) / trials + z**2 / (4 * trials**2)) / denominator
    return (float(centre - half), float(centre + half))


def bootstrapInterval(values: np.ndarray, statistic=np.median, draws: int = 2000, seed: int = 571, confidence: float = 0.95) -> tuple[float, float]:
    generator = np.random.default_rng(seed)
    samples = generator.choice(values, size=(draws, len(values)), replace=True) if len(values) * draws <= 2e7 else None
    if samples is not None:
        estimates = statistic(samples, axis=1)
    else:
        estimates = np.array([statistic(generator.choice(values, size=len(values), replace=True)) for _ in range(draws)])
    tail = (1 - confidence) / 2
    return float(np.quantile(estimates, tail)), float(np.quantile(estimates, 1 - tail))
