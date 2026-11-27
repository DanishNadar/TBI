# Helpers that turn model outputs into explainable, privacy-safe evidence. Confidence mirrors Terrata's ConfidenceBreakdown: a 0-100 score from weighted factors mapped to HIGH / MEDIUM / LOW / EMERGING, so the same UI and alerting rules can consume it.

from __future__ import annotations

import hashlib
import os

import numpy as np
import pandas as pd

# The published case study (Online Retail II, public data) was exported with this salt, so its pseudonyms can be
# reproduced. Real business data must use a secret salt from OPPORTUNITY_PSEUDONYM_SALT; production refuses the default.
CASE_STUDY_SALT = "terrata-opportunity-engine-v1"


class PseudonymSaltError(RuntimeError):
    pass


def pseudonymSalt() -> str:
    salt = os.environ.get("OPPORTUNITY_PSEUDONYM_SALT")
    if salt:
        if len(salt) < 16:
            raise PseudonymSaltError("OPPORTUNITY_PSEUDONYM_SALT must be at least 16 characters")
        return salt
    if os.environ.get("OPPORTUNITY_ENV") == "production":
        raise PseudonymSaltError("Set OPPORTUNITY_PSEUDONYM_SALT (a secret) before processing business data in production")
    return CASE_STUDY_SALT


def pseudonymize(customerId) -> str:
    # Stable one-way reference for a customer; the raw ID is never exported.
    digest = hashlib.sha256(f"{pseudonymSalt()}:{int(customerId)}".encode()).hexdigest()
    return f"CUST-{digest[:10].upper()}"


def percentileRank(values: pd.Series) -> pd.Series:
    # Rank-based normalization to [0, 1] (robust to the heavy tails in spend).
    if len(values) <= 1:
        return pd.Series(1.0, index=values.index)
    return (values.rank(method="average") - 1) / (len(values) - 1)


def confidenceLabel(score: float) -> str:
    if score >= 70:
        return "HIGH"
    if score >= 45:
        return "MEDIUM"
    if score >= 25:
        return "LOW"
    return "EMERGING"


def confidenceFrom(factors: dict[str, tuple[float, float]]) -> dict:
    # factors: name -> (value in [0, 1], weight). Weights are normalized to sum to 1.
    totalWeight = sum(weight for _, weight in factors.values())
    items = []
    score = 0.0
    for name, (value, weight) in factors.items():
        contribution = 100 * float(np.clip(value, 0, 1)) * weight / totalWeight
        score += contribution
        items.append({"name": name, "value": round(float(np.clip(value, 0, 1)), 4), "weight": round(weight / totalWeight, 4), "contribution": round(contribution, 2)})
    return {"label": confidenceLabel(score), "score": round(score, 1), "factors": items}


def scoreComponents(weights: dict[str, float], normalized: dict[str, float], raw: dict[str, tuple[float, str]] | None = None) -> tuple[float, list[dict]]:
    raw = raw or {}
    components = []
    total = 0.0
    for name, weight in weights.items():
        value = float(np.clip(normalized[name], 0, 1))
        contribution = 100 * weight * value
        total += contribution
        rawValue, rawUnit = raw.get(name, (None, None))
        components.append({"name": name, "value": round(value, 4), "weight": weight, "contribution": round(contribution, 2),
                           "rawValue": None if rawValue is None else round(float(rawValue), 4), "rawUnit": rawUnit})
    return round(total, 2), components


def pounds(value: float) -> str:
    return f"£{value:,.0f}"
