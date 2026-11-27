# Shared preprocessing and model construction for customer-level supervised models.

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

# Non-negative, right-skewed features are log1p-transformed before scaling for linear models and SVMs
SKEWED_FEATURES = {
    "recencyDays", "frequency", "monetary", "tenureDays", "avgOrderValue", "avgDistinctProducts", "avgUnitsPerOrder", "avgUnitPrice",
    "meanIntervalDays", "recencyToIntervalRatio", "productDiversity", "ordersLast30", "ordersLast90", "revenueLast90", "revenuePrev90", "returnOrders",
}


def clippedLog1p(values):
    # Module-level (not a lambda) so fitted pipelines can be serialized with joblib.
    return np.log1p(np.clip(values, 0, None))


def linearPreprocessor(columns: list[str]) -> ColumnTransformer:
    skewed = [column for column in columns if column in SKEWED_FEATURES]
    other = [column for column in columns if column not in SKEWED_FEATURES]
    transformers = []
    if skewed:
        transformers.append(("log", Pipeline([("log1p", FunctionTransformer(clippedLog1p, feature_names_out="one-to-one")),
                                              ("scale", StandardScaler())]), skewed))
    if other:
        transformers.append(("scale", StandardScaler(), other))
    return ColumnTransformer(transformers, verbose_feature_names_out=False)


def withPreprocessing(columns: list[str], estimator) -> Pipeline:
    return Pipeline([("prep", linearPreprocessor(columns)), ("model", estimator)])


def transformedFeatureNames(pipeline: Pipeline) -> list[str]:
    return list(pipeline.named_steps["prep"].get_feature_names_out())


def frameFor(snapshots: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    return snapshots[columns].astype(float)
