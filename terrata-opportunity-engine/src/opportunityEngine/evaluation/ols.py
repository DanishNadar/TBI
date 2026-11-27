# Ordinary least squares with classical inference (statsmodels has no Windows-ARM64 wheel).

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats


def fitOls(frame: pd.DataFrame, target: str, predictors: list[str]) -> dict:
    # Coefficients, standard errors, t and p values, R^2, adjusted R^2, F test, and VIFs.
    data = frame[[target] + predictors].dropna()
    design = np.column_stack([np.ones(len(data)), data[predictors].to_numpy(dtype=float)])
    response = data[target].to_numpy(dtype=float)
    coefficients, *_ = np.linalg.lstsq(design, response, rcond=None)
    fitted = design @ coefficients
    residuals = response - fitted
    observations, parameters = design.shape
    dof = observations - parameters
    sigma2 = residuals @ residuals / dof
    covariance = sigma2 * np.linalg.pinv(design.T @ design)
    standardErrors = np.sqrt(np.diag(covariance))
    tValues = coefficients / standardErrors
    pValues = 2 * stats.t.sf(np.abs(tValues), dof)
    critical = stats.t.ppf(0.975, dof)
    totalSs = np.sum((response - response.mean()) ** 2)
    rSquared = 1 - residuals @ residuals / totalSs
    adjusted = 1 - (1 - rSquared) * (observations - 1) / dof
    fStatistic = (rSquared / (parameters - 1)) / ((1 - rSquared) / dof) if parameters > 1 else np.nan
    table = pd.DataFrame({
        "term": ["(Intercept)"] + predictors, "estimate": coefficients, "stdError": standardErrors, "tValue": tValues, "pValue": pValues,
        "ciLow": coefficients - critical * standardErrors, "ciHigh": coefficients + critical * standardErrors,
    })
    table["vif"] = [np.nan] + [varianceInflation(data[predictors], name) for name in predictors]
    return {
        "coefficients": table, "n": observations, "rSquared": float(rSquared), "adjRSquared": float(adjusted),
        "fStatistic": float(fStatistic), "fPValue": float(stats.f.sf(fStatistic, parameters - 1, dof)) if parameters > 1 else np.nan,
        "residualStd": float(np.sqrt(sigma2)), "residuals": residuals, "fitted": fitted, "index": data.index,
        "shapiroP": float(stats.shapiro(residuals).pvalue) if observations >= 3 else np.nan,
    }


def varianceInflation(predictors: pd.DataFrame, name: str) -> float:
    others = [column for column in predictors.columns if column != name]
    if not others:
        return 1.0
    design = np.column_stack([np.ones(len(predictors)), predictors[others].to_numpy(dtype=float)])
    response = predictors[name].to_numpy(dtype=float)
    coefficients, *_ = np.linalg.lstsq(design, response, rcond=None)
    residuals = response - design @ coefficients
    rSquared = 1 - residuals @ residuals / np.sum((response - response.mean()) ** 2)
    return float(1 / max(1 - rSquared, 1e-12))
