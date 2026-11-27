# Rule-based RFM scoring and segments: the traditional baseline every model is compared with.

from __future__ import annotations

import numpy as np
import pandas as pd

# Evaluated top to bottom; the first matching rule names the segment
RFM_RULES: list[tuple[str, str, str]] = [
    ("Champions", "R>=4 and F>=4 and M>=4", "Recent, frequent, high spenders."),
    ("Loyal", "R>=3 and F>=4", "Order often and still active."),
    ("At risk (high value)", "R<=2 and (F>=4 or M>=4)", "Valuable customers who have not ordered recently."),
    ("New", "R>=4 and F==1", "First order was recent."),
    ("Potential loyalists", "R>=4 and F>=2", "Recent customers with a few orders."),
    ("Needs attention", "R==3", "Average recency, below-average frequency."),
    ("Hibernating", "R<=2", "Low recency, frequency, and spend."),
]


def quintileScore(values: pd.Series, higherIsBetter: bool = True) -> pd.Series:
    # 1-5 score from rank quintiles (ranks break the many ties in frequency).
    ranks = values.rank(method="first", ascending=higherIsBetter)
    return pd.qcut(ranks, 5, labels=[1, 2, 3, 4, 5]).astype(int)


def scoreRfm(features: pd.DataFrame) -> pd.DataFrame:
    scored = features[["customerId", "recencyDays", "frequency", "monetary"]].copy()
    scored["R"] = quintileScore(scored["recencyDays"], higherIsBetter=False)
    scored["F"] = quintileScore(scored["frequency"])
    scored["M"] = quintileScore(scored["monetary"])
    scored["rfmScore"] = scored["R"] + scored["F"] + scored["M"]
    scored["rfmSegment"] = assignSegments(scored)
    return scored


def assignSegments(scored: pd.DataFrame) -> pd.Series:
    R, F, M = scored["R"], scored["F"], scored["M"]
    conditions = [
        (R >= 4) & (F >= 4) & (M >= 4),
        (R >= 3) & (F >= 4),
        (R <= 2) & ((F >= 4) | (M >= 4)),
        (R >= 4) & (F == 1),
        (R >= 4) & (F >= 2),
        R == 3,
        R <= 2,
    ]
    return pd.Series(np.select(conditions, [name for name, _, _ in RFM_RULES], default="Unclassified"), index=scored.index)


def rfmRulesTable() -> pd.DataFrame:
    return pd.DataFrame(RFM_RULES, columns=["segment", "rule", "meaning"])
