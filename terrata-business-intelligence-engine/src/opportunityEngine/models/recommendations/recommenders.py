# Candidate recommenders. Each scores every (customer, item) pair from history before a cutoff. All recommenders share the same customer and item index so their scores can be compared, combined, and evaluated identically. Items a customer already bought are masked, because the business goal is cross-selling products that are new to that customer.

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize

from opportunityEngine.models.recommendations.affinity import AssociationRules, ItemIndex


class InteractionData:
    # History before a cutoff: customer x item purchase counts plus lookup tables.

    def __init__(self, lines: pd.DataFrame, cutoff: pd.Timestamp, minItemCustomers: int):
        history = lines.loc[(lines["invoiceDate"] < cutoff) & lines["hasCustomer"]]
        itemCustomers = history.groupby("stockCode")["customerId"].nunique()
        self.cutoff = cutoff
        self.history = history.loc[history["stockCode"].isin(itemCustomers.index[itemCustomers >= minItemCustomers])]
        self.itemIndex = ItemIndex(self.history["stockCode"].unique())
        self.customers = np.asarray(sorted(self.history["customerId"].unique()))
        self.customerPosition = {customer: index for index, customer in enumerate(self.customers)}
        counts = self.history.groupby(["customerId", "stockCode"])["invoice"].nunique().reset_index()
        rows = counts["customerId"].map(self.customerPosition).to_numpy()
        columns = counts["stockCode"].map(self.itemIndex.position).to_numpy()
        self.counts = sparse.csr_matrix((counts["invoice"].to_numpy(dtype=np.float32), (rows, columns)), shape=(len(self.customers), len(self.itemIndex)))
        self.binary = self.counts.copy()
        self.binary.data[:] = 1.0

    def mask(self, scores: np.ndarray) -> np.ndarray:
        # Remove already-purchased items from a dense score matrix (in place).
        rows, columns = self.binary.nonzero()
        scores[rows, columns] = -np.inf
        return scores


class PopularityRecommender:
    # Items bought by the most distinct customers in the last `windowDays` before the cutoff.

    name = "popularity"

    def __init__(self, windowDays: int = 90):
        self.windowDays = windowDays

    def fit(self, data: InteractionData):
        recent = data.history.loc[data.history["invoiceDate"] >= data.cutoff - pd.Timedelta(days=self.windowDays)]
        reach = recent.groupby("stockCode")["customerId"].nunique()
        self.itemScores = np.zeros(len(data.itemIndex), dtype=np.float32)
        for item, value in reach.items():
            self.itemScores[data.itemIndex.position[item]] = value / len(data.customers)
        return self

    def score(self, data: InteractionData) -> np.ndarray:
        return data.mask(np.tile(self.itemScores, (len(data.customers), 1)))


class AssociationRuleRecommender:
    # Score(B) = highest confidence of any rule A -> B where A is in the customer's history.

    name = "associationRules"

    def __init__(self, minSupportCount: int):
        self.minSupportCount = minSupportCount

    def fit(self, data: InteractionData):
        self.rules = AssociationRules(self.minSupportCount).fit(data.history, data.itemIndex)
        return self

    def score(self, data: InteractionData) -> np.ndarray:
        scores = np.zeros((len(data.customers), len(data.itemIndex)), dtype=np.float32)
        binary = data.binary.tocsr()
        for row in range(binary.shape[0]):
            owned = binary.indices[binary.indptr[row]:binary.indptr[row + 1]]
            if len(owned):
                scores[row] = self.rules.confidence[owned].max(axis=0)
        return data.mask(scores)

    def evidence(self, data: InteractionData, customerRow: int, item: int) -> dict:
        owned = data.binary[customerRow].indices
        best = owned[np.argmax(self.rules.confidence[owned, item])]
        return {"becauseBought": data.itemIndex.items[best], "confidence": float(self.rules.confidence[best, item]),
                "lift": float(self.rules.lift[best, item]), "pairBaskets": int(self.rules.pairCounts[best, item])}


class ItemSimilarityRecommender:
    # Item-item collaborative filtering: cosine similarity of item purchase vectors across customers.

    name = "itemCF"

    def fit(self, data: InteractionData):
        # log-dampened counts so one bulk buyer does not dominate an item's vector
        weighted = data.counts.copy()
        weighted.data = np.log1p(weighted.data)
        itemVectors = normalize(weighted.T.tocsr(), norm="l2", axis=1)
        self.similarity = (itemVectors @ itemVectors.T).toarray().astype(np.float32)
        np.fill_diagonal(self.similarity, 0)
        return self

    def score(self, data: InteractionData) -> np.ndarray:
        owned = data.binary.sum(axis=1).A1.clip(min=1)
        scores = np.asarray(data.binary @ self.similarity) / owned[:, None]
        return data.mask(scores.astype(np.float32))

    def evidence(self, data: InteractionData, customerRow: int, item: int) -> dict:
        owned = data.binary[customerRow].indices
        best = owned[np.argmax(self.similarity[owned, item])]
        return {"mostSimilarOwned": data.itemIndex.items[best], "similarity": float(self.similarity[best, item])}


class ImplicitFactorRecommender:
    # Implicit-feedback matrix factorization: truncated SVD of the TF-IDF weighted purchase matrix.

    name = "matrixFactorization"

    def __init__(self, components: int, seed: int):
        self.components = components
        self.seed = seed

    def fit(self, data: InteractionData):
        weighted = data.counts.copy()
        weighted.data = np.log1p(weighted.data)
        # Down-weight items almost everyone buys (inverse customer frequency)
        idf = np.log(len(data.customers) / (1 + np.asarray(data.binary.sum(axis=0)).ravel()))
        weighted = weighted @ sparse.diags(idf.astype(np.float32))
        self.svd = TruncatedSVD(n_components=self.components, random_state=self.seed)
        self.customerFactors = self.svd.fit_transform(weighted)
        self.explainedVariance = float(self.svd.explained_variance_ratio_.sum())
        return self

    def score(self, data: InteractionData) -> np.ndarray:
        return data.mask((self.customerFactors @ self.svd.components_).astype(np.float32))


def topItems(scores: np.ndarray, k: int) -> np.ndarray:
    # Column indices of the k highest scores per row, best first (ties broken by index).
    k = min(k, scores.shape[1])
    candidates = np.argpartition(-scores, k - 1, axis=1)[:, :k]
    order = np.take_along_axis(scores, candidates, axis=1)
    return np.take_along_axis(candidates, np.argsort(-order, axis=1, kind="stable"), axis=1)
