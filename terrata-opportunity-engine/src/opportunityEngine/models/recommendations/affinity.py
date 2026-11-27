# Invoice-basket product affinity: support, confidence, and lift for item pairs. Built from a sparse invoice x item matrix so every pair is counted exactly; rules below the minimum co-occurrence count are dropped because their confidence estimates are unstable.

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import sparse


class ItemIndex:
    # Consistent item <-> column mapping shared by every recommender.

    def __init__(self, items):
        self.items = np.asarray(sorted(set(items)))
        self.position = {item: index for index, item in enumerate(self.items)}

    def __len__(self) -> int:
        return len(self.items)


def basketMatrix(lines: pd.DataFrame, itemIndex: ItemIndex) -> sparse.csr_matrix:
    known = lines.loc[lines["stockCode"].isin(itemIndex.position)]
    invoices = known["invoice"].astype("category")
    rows = invoices.cat.codes.to_numpy()
    columns = known["stockCode"].map(itemIndex.position).to_numpy()
    matrix = sparse.csr_matrix((np.ones(len(rows), dtype=np.float32), (rows, columns)), shape=(len(invoices.cat.categories), len(itemIndex)))
    matrix.data[:] = 1.0  # an item counts once per basket
    return matrix


class AssociationRules:
    # Pairwise rules A -> B with support, confidence, and lift from invoice baskets.

    def __init__(self, minSupportCount: int):
        self.minSupportCount = minSupportCount

    def fit(self, lines: pd.DataFrame, itemIndex: ItemIndex):
        baskets = basketMatrix(lines, itemIndex)
        self.basketCount = baskets.shape[0]
        self.itemIndex = itemIndex
        coOccurrence = (baskets.T @ baskets).toarray().astype(np.float32)
        itemCounts = np.diag(coOccurrence).copy()
        np.fill_diagonal(coOccurrence, 0)
        coOccurrence[coOccurrence < self.minSupportCount] = 0
        self.pairCounts = coOccurrence
        self.itemCounts = itemCounts
        with np.errstate(divide="ignore", invalid="ignore"):
            # confidence[a, b] = P(b in basket | a in basket)
            self.confidence = np.nan_to_num(coOccurrence / itemCounts[:, None]).astype(np.float32)
            itemSupport = itemCounts / self.basketCount
            self.lift = np.nan_to_num(self.confidence / itemSupport[None, :]).astype(np.float32)
        return self

    def rulesTable(self, descriptions: pd.Series, top: int = 200) -> pd.DataFrame:
        rows, columns = np.nonzero(self.pairCounts)
        frame = pd.DataFrame({
            "antecedent": self.itemIndex.items[rows], "consequent": self.itemIndex.items[columns],
            "pairCount": self.pairCounts[rows, columns], "support": self.pairCounts[rows, columns] / self.basketCount,
            "confidence": self.confidence[rows, columns], "lift": self.lift[rows, columns],
        })
        frame["antecedentDescription"] = frame["antecedent"].map(descriptions)
        frame["consequentDescription"] = frame["consequent"].map(descriptions)
        return frame.sort_values(["lift", "pairCount"], ascending=False).head(top) if top else frame
