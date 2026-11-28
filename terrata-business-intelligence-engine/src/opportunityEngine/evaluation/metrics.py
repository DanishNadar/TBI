# Evaluation metrics shared by classification, regression, ranking, and recommendation models.

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import (average_precision_score, brier_score_loss, confusion_matrix, f1_score, mean_absolute_error,
                             mean_squared_error, precision_score, recall_score, roc_auc_score)


def precisionAtK(labels: np.ndarray, scores: np.ndarray, k: int) -> float:
    order = np.argsort(-scores, kind="stable")[:k]
    return float(np.mean(labels[order]))


def classificationMetrics(labels: np.ndarray, probabilities: np.ndarray, threshold: float, topK: list[int]) -> dict:
    predicted = (probabilities >= threshold).astype(int)
    matrix = confusion_matrix(labels, predicted, labels=[0, 1])
    metrics = {
        "rocAuc": roc_auc_score(labels, probabilities),
        "prAuc": average_precision_score(labels, probabilities),
        "precision": precision_score(labels, predicted, zero_division=0),
        "recall": recall_score(labels, predicted, zero_division=0),
        "f1": f1_score(labels, predicted, zero_division=0),
        "brier": brier_score_loss(labels, np.clip(probabilities, 0, 1)),
        "threshold": threshold,
        "positiveRate": float(np.mean(labels)),
        "confusionMatrix": {"tn": int(matrix[0, 0]), "fp": int(matrix[0, 1]), "fn": int(matrix[1, 0]), "tp": int(matrix[1, 1])},
    }
    for k in topK:
        metrics[f"precisionAt{k}"] = precisionAtK(labels, probabilities, k)
    return {key: (float(value) if isinstance(value, (np.floating, float)) else value) for key, value in metrics.items()}


def bestF1Threshold(labels: np.ndarray, probabilities: np.ndarray) -> float:
    # Threshold maximizing F1 on validation data (chosen there, then frozen for the test period).
    candidates = np.unique(np.quantile(probabilities, np.linspace(0.05, 0.95, 91)))
    scores = [f1_score(labels, probabilities >= threshold, zero_division=0) for threshold in candidates]
    return float(candidates[int(np.argmax(scores))])


def calibrationTable(labels: np.ndarray, probabilities: np.ndarray, bins: int = 10) -> pd.DataFrame:
    # Observed rate per probability decile (quantile bins keep each bin populated).
    frame = pd.DataFrame({"label": labels, "probability": probabilities})
    frame["bin"] = pd.qcut(frame["probability"].rank(method="first"), bins, labels=False)
    return frame.groupby("bin").agg(meanPredicted=("probability", "mean"), observedRate=("label", "mean"), count=("label", "size")).reset_index()


def clusteredBootstrapIndices(groups: np.ndarray, draws: int, seed: int) -> list[np.ndarray]:
    # Resample whole groups (customers) so repeated snapshots of one customer stay together.
    generator = np.random.default_rng(seed)
    unique, inverse = np.unique(groups, return_inverse=True)
    members = [np.flatnonzero(inverse == index) for index in range(len(unique))]
    samples = []
    for _ in range(draws):
        chosen = generator.integers(0, len(unique), len(unique))
        samples.append(np.concatenate([members[index] for index in chosen]))
    return samples


def bootstrapMetric(metric, labels: np.ndarray, scores: np.ndarray, groups: np.ndarray, draws: int = 500, seed: int = 571) -> tuple[float, float]:
    values = []
    for index in clusteredBootstrapIndices(groups, draws, seed):
        if len(np.unique(labels[index])) < 2:
            continue
        values.append(metric(labels[index], scores[index]))
    return float(np.quantile(values, 0.025)), float(np.quantile(values, 0.975))


def pairedBootstrapDifference(metric, labels: np.ndarray, first: np.ndarray, second: np.ndarray, groups: np.ndarray, draws: int = 500, seed: int = 571) -> dict:
    # Difference metric(second) - metric(first) with a customer-clustered bootstrap CI and two-sided p-value.
    differences = []
    for index in clusteredBootstrapIndices(groups, draws, seed):
        if len(np.unique(labels[index])) < 2:
            continue
        differences.append(metric(labels[index], second[index]) - metric(labels[index], first[index]))
    differences = np.asarray(differences)
    observed = metric(labels, second) - metric(labels, first)
    pValue = 2 * min(np.mean(differences <= 0), np.mean(differences >= 0))
    return {"difference": float(observed), "ciLow": float(np.quantile(differences, 0.025)), "ciHigh": float(np.quantile(differences, 0.975)), "pValue": float(min(1.0, pValue))}


def regressionMetrics(actual: np.ndarray, predicted: np.ndarray, topShare: float = 0.1) -> dict:
    # MAE/RMSE in US dollars plus business-weighted measures of whether value lands in the right customers.
    actual, predicted = np.asarray(actual, dtype=float), np.asarray(predicted, dtype=float)
    count = max(1, int(round(len(actual) * topShare)))
    topPredicted = np.argsort(-predicted, kind="stable")[:count]
    topActual = np.argsort(-actual, kind="stable")[:count]
    weights = actual / actual.sum() if actual.sum() > 0 else np.full(len(actual), 1 / len(actual))
    return {
        "mae": float(mean_absolute_error(actual, predicted)),
        "rmse": float(np.sqrt(mean_squared_error(actual, predicted))),
        "maeLog": float(mean_absolute_error(np.log1p(actual), np.log1p(np.clip(predicted, 0, None)))),
        "valueWeightedMae": float(np.sum(weights * np.abs(actual - predicted))),
        "totalBias": float((predicted.sum() - actual.sum()) / max(actual.sum(), 1e-9)),
        "top10RevenueCapture": float(actual[topPredicted].sum() / max(actual[topActual].sum(), 1e-9)),
        "spearman": float(pd.Series(actual).corr(pd.Series(predicted), method="spearman")),
    }


def ndcgAtK(recommended: list, relevant: set, k: int) -> float:
    gains = [1.0 / np.log2(position + 2) for position, item in enumerate(recommended[:k]) if item in relevant]
    ideal = sum(1.0 / np.log2(position + 2) for position in range(min(len(relevant), k)))
    return float(sum(gains) / ideal) if ideal > 0 else 0.0


def recommendationMetrics(recommendations: dict, truth: dict, k: int, catalogSize: int, bootstrapDraws: int = 0, seed: int = 571) -> dict:
    # Precision/Recall/HitRate/NDCG@K averaged over customers with at least one relevant future item. With bootstrapDraws > 0, adds 95% intervals from resampling customers.
    perCustomer = {"precision": [], "recall": [], "hitRate": [], "ndcg": []}
    recommendedItems = set()
    for customer, relevant in truth.items():
        if not relevant:
            continue
        recommended = recommendations.get(customer, [])[:k]
        recommendedItems.update(recommended)
        hitCount = len(set(recommended) & relevant)
        perCustomer["precision"].append(hitCount / k)
        perCustomer["recall"].append(hitCount / len(relevant))
        perCustomer["hitRate"].append(float(hitCount > 0))
        perCustomer["ndcg"].append(ndcgAtK(recommended, relevant, k))
    result = {f"{name}At{k}": float(np.mean(values)) for name, values in perCustomer.items()}
    result.update({"catalogCoverage": len(recommendedItems) / catalogSize, "evaluatedCustomers": len(perCustomer["precision"])})
    if bootstrapDraws:
        generator = np.random.default_rng(seed)
        count = len(perCustomer["precision"])
        draws = generator.integers(0, count, size=(bootstrapDraws, count))
        for name, values in perCustomer.items():
            means = np.asarray(values)[draws].mean(axis=1)
            result[f"{name}At{k}CiLow"], result[f"{name}At{k}CiHigh"] = float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))
    return result
