# Business Opportunity Engine: combines validated model outputs into ranked, explainable opportunities. Scores are 0-100 priority indices: a weighted sum of percentile-normalized components. They rank opportunities within a type; they are not probabilities. Calibrated quantities (purchase probability, predicted spend, forecast revenue) are reported separately as predicted outcomes. The customer ranking is backtested at the 2011-09-01 cutoff against what customers actually spent in the following 90 days, and compared with RFM, historical-spend, and recency rankings.

from __future__ import annotations

import hashlib
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from opportunityEngine.config import ENGINE_VERSION, PATHS, loadConfig, loadFrame, loadJson, randomSeed, saveFrame, saveJson, saveTable
from opportunityEngine.data.countries import countryReference
from opportunityEngine.explainability.evidence import confidenceFrom, percentileRank, pseudonymize, usd, scoreComponents
from opportunityEngine.export.schemas import Opportunity
from opportunityEngine.models.baselines.rfm import quintileScore
from opportunityEngine.rModels import resultFrame
from opportunityEngine.visualization.style import BLUE, CATEGORICAL, INK_SECONDARY, MUTED, ORANGE, newFigure, saveFigure

BACKTEST_CUTOFF = pd.Timestamp("2011-09-01")
DATA_FROM, DATA_TO, SCORED_AS_OF = "2009-12-01", "2011-12-09", "2011-12-10"
GENERATED_AT = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

CUSTOMER_LIMITATIONS = [
    "Probabilities describe ordering within 60 days, not permanent churn or loyalty.",
    "Predicted spend is not guaranteed or incremental revenue; it assumes behaviour continues as in 2010-2011.",
    "Customers are businesses (mostly gift retailers) observed through one wholesaler; activity elsewhere is unseen.",
]
MARKET_LIMITATIONS = [
    "Country revenue depends on a small number of importing customers, so one account can move a market.",
    "National indicators describe the market, not individual buyers, and are lagged one year for publication delay.",
    "The data cover December 2009 to December 2011; this is a retrospective analysis, not a live forecast.",
]


def opportunityId(kind: str, *parts) -> str:
    return f"opp-{kind.replace('_', '-')}-" + hashlib.sha256("|".join(str(part) for part in parts).encode()).hexdigest()[:10]


def geometryFor(iso3: str | None, reference: pd.DataFrame) -> dict | None:
    if not iso3 or iso3 not in reference.index or pd.isna(reference.loc[iso3, "lng"]):
        return None
    return {"type": "Point", "coordinates": (float(reference.loc[iso3, "lng"]), float(reference.loc[iso3, "lat"]))}


def countryDisplayName(iso3, label, reference: pd.DataFrame) -> str:
    return reference.loc[iso3, "countryName"] if isinstance(iso3, str) and iso3 in reference.index else label


def analysisPeriod() -> dict:
    return {"dataFrom": DATA_FROM, "dataTo": DATA_TO, "scoredAsOf": SCORED_AS_OF}


def bestTestPredictions(task: str, column: str) -> pd.DataFrame:
    # Test-period predictions of the selected model, written by the R model script (trained only on labels before the test cutoffs)
    best = loadJson("metrics", task)["bestModel"]
    predictions = resultFrame(task, "testPredictions" if task == "customerValue" else "testProbabilities")
    return predictions[["customerId", "cutoff", best]].rename(columns={best: column})


# ---------------------------------------------------------------- customer ranking and backtest

def engineScore(frame: pd.DataFrame, weights: dict) -> pd.Series:
    # Weighted sum of percentile-normalized components, 0-100.
    components = {
        "predictedSpend": percentileRank(frame["predictedSpend"]),
        "purchaseProbability": frame["purchaseProbability"].clip(0, 1),
        "historicalValue": percentileRank(frame["monetary"]),
    }
    total = sum(weights.values())
    return 100 * sum(components[name] * weight / total for name, weight in weights.items())


def backtestFrame() -> pd.DataFrame:
    # Predictions at the 2011-09-01 cutoff (models trained only on earlier labels) joined to actual outcomes.
    repeat = loadFrame("features", "repeatPurchase_test")
    value = loadFrame("features", "customerValue_test")
    repeat = repeat.loc[repeat["cutoff"] == BACKTEST_CUTOFF].copy()
    value = value.loc[value["cutoff"] == BACKTEST_CUTOFF].copy()
    cutoff = str(pd.Timestamp(BACKTEST_CUTOFF).date())
    repeatPredictions = bestTestPredictions("repeatPurchase", "purchaseProbability")
    valuePredictions = bestTestPredictions("customerValue", "predictedSpend")
    repeat = repeat.merge(repeatPredictions.loc[repeatPredictions["cutoff"] == cutoff, ["customerId", "purchaseProbability"]], on="customerId")
    value = value.merge(valuePredictions.loc[valuePredictions["cutoff"] == cutoff, ["customerId", "predictedSpend"]], on="customerId")
    frame = value[["customerId", "recencyDays", "frequency", "monetary", "predictedSpend", "futureRevenue"]].merge(
        repeat[["customerId", "purchaseProbability", "purchased"]], on="customerId")
    frame["rfmScore"] = quintileScore(frame["recencyDays"], higherIsBetter=False) + quintileScore(frame["frequency"]) + quintileScore(frame["monetary"])
    return frame


def rankingMetrics(frame: pd.DataFrame, score: pd.Series, ks: list[int]) -> dict:
    order = np.argsort(-score.to_numpy(), kind="stable")
    actual = frame["futureRevenue"].to_numpy()[order]
    purchased = frame["purchased"].to_numpy()[order]
    result = {}
    for k in ks:
        result[f"revenueCaptureAt{k}"] = float(actual[:k].sum() / actual.sum())
        result[f"purchaseRateAt{k}"] = float(purchased[:k].mean())
    gains = actual / actual.max()
    discounts = 1 / np.log2(np.arange(2, len(actual) + 2))
    ideal = np.sort(gains)[::-1]
    result["revenueNdcg"] = float((gains * discounts).sum() / (ideal * discounts).sum())
    return result


def compareRankings(frame: pd.DataFrame, weights: dict, ks: list[int]) -> tuple[pd.DataFrame, dict]:
    strategies = {
        "Opportunity engine (combined)": engineScore(frame, weights),
        "RFM score (R+F+M quintiles)": frame["rfmScore"].astype(float) + frame["monetary"].rank(pct=True) * 1e-6,
        "Historical spend": frame["monetary"],
        "Recency (most recent first)": -frame["recencyDays"],
        "Purchase probability only": frame["purchaseProbability"],
        "Predicted spend only": frame["predictedSpend"],
    }
    rows = [{"strategy": name, **rankingMetrics(frame, score, ks)} for name, score in strategies.items()]
    table = pd.DataFrame(rows)
    # Paired bootstrap over customers: engine vs RFM revenue capture at the middle K
    k = ks[len(ks) // 2]
    generator = np.random.default_rng(randomSeed())
    differences = []
    for _ in range(500):
        sample = frame.iloc[generator.integers(0, len(frame), len(frame))].reset_index(drop=True)
        engine = rankingMetrics(sample, engineScore(sample, weights), [k])[f"revenueCaptureAt{k}"]
        rfm = rankingMetrics(sample, sample["rfmScore"].astype(float) + sample["monetary"].rank(pct=True) * 1e-6, [k])[f"revenueCaptureAt{k}"]
        differences.append(engine - rfm)
    differences = np.asarray(differences)
    test = {"k": k, "difference": float(table.iloc[0][f"revenueCaptureAt{k}"] - table.iloc[1][f"revenueCaptureAt{k}"]),
            "ciLow": float(np.quantile(differences, 0.025)), "ciHigh": float(np.quantile(differences, 0.975)),
            "pValue": float(min(1.0, 2 * min((differences <= 0).mean(), (differences >= 0).mean())))}
    return table, test


def sensitivityAnalysis(frame: pd.DataFrame, weights: dict, perturbation: float, k: int) -> pd.DataFrame:
    # One-at-a-time +/- perturbations plus random Dirichlet weights around the base weights.
    base = engineScore(frame, weights)
    baseTop = set(frame["customerId"].to_numpy()[np.argsort(-base.to_numpy(), kind="stable")[:100]])
    scenarios = [("base", weights)]
    for name in weights:
        for sign in (1, -1):
            changed = dict(weights)
            changed[name] = max(0.0, weights[name] * (1 + sign * perturbation))
            total = sum(changed.values())
            scenarios.append((f"{name} {'+' if sign > 0 else '-'}{perturbation:.0%}", {key: value / total for key, value in changed.items()}))
    generator = np.random.default_rng(randomSeed())
    for draw in range(100):
        sample = generator.dirichlet(np.array(list(weights.values())) * 30)
        scenarios.append((f"dirichlet_{draw}", dict(zip(weights, sample))))
    rows = []
    for label, scenarioWeights in scenarios:
        score = engineScore(frame, scenarioWeights)
        top = set(frame["customerId"].to_numpy()[np.argsort(-score.to_numpy(), kind="stable")[:100]])
        rows.append({"scenario": label, **{f"w_{key}": value for key, value in scenarioWeights.items()},
                     f"revenueCaptureAt{k}": rankingMetrics(frame, score, [k])[f"revenueCaptureAt{k}"], "top100Jaccard": len(top & baseTop) / len(top | baseTop)})
    return pd.DataFrame(rows)


def retentionBacktest(frame: pd.DataFrame, settings: dict) -> dict:
    valueCut = frame["monetary"].quantile(settings["retentionValueQuantile"])
    highValue = frame.loc[frame["monetary"] >= valueCut]
    flagged = highValue.loc[highValue["purchaseProbability"] < settings["retentionMaxProbability"]]
    rfmAtRisk = frame.loc[(quintileScore(frame["recencyDays"], higherIsBetter=False) <= 2) &
                          ((quintileScore(frame["frequency"]) >= 4) | (quintileScore(frame["monetary"]) >= 4))]
    return {"highValueCustomers": len(highValue), "flagged": len(flagged),
            "flaggedNoOrderRate60d": float(1 - flagged["purchased"].mean()) if len(flagged) else None,
            "highValueNoOrderRate60d": float(1 - highValue["purchased"].mean()),
            "rfmAtRiskCustomers": len(rfmAtRisk), "rfmAtRiskNoOrderRate60d": float(1 - rfmAtRisk["purchased"].mean()) if len(rfmAtRisk) else None,
            "flaggedHistoricalSpend": float(flagged["monetary"].sum())}


def plotBacktest(table: pd.DataFrame, ks: list[int], test: dict) -> None:
    figure, (left, right) = newFigure(13, 4.8, ncols=2)
    for index, row in table.iterrows():
        color = ORANGE if index == 0 else (BLUE if "RFM" in row["strategy"] else MUTED)
        width = 2.5 if index <= 1 else 1.2
        left.plot(ks, [row[f"revenueCaptureAt{k}"] * 100 for k in ks], color=color, linewidth=width, marker="o", markersize=5, label=row["strategy"])
    left.set_xlabel("Customers contacted (top K of ranking)")
    left.set_ylabel("Share of next-90-day revenue captured (%)")
    left.legend(loc="lower right", fontsize=8)
    left.set_title("Backtest at 2011-09-01: revenue captured by each ranking")
    middle = ks[len(ks) // 2]
    ordered = table.sort_values(f"purchaseRateAt{middle}")
    colors = [ORANGE if name.startswith("Opportunity") else (BLUE if "RFM" in name else MUTED) for name in ordered["strategy"]]
    right.barh(ordered["strategy"], ordered[f"purchaseRateAt{middle}"] * 100, color=colors, height=0.6)
    right.set_xlabel(f"Customers in top {middle} who ordered within 60 days (%)")
    right.set_title(f"Precision of the top {middle}")
    engineRow, rfmRow = table.iloc[0], table.iloc[1]
    saveFigure(figure, "opp_backtest_rankings", "Opportunity Engine", "Opportunity ranking vs traditional rankings (backtest)",
               f"Contacting the engine's top {middle} customers at 2011-09-01 would have reached {engineRow[f'revenueCaptureAt{middle}']:.1%} of all revenue in the next 90 days, "
               f"versus {rfmRow[f'revenueCaptureAt{middle}']:.1%} for the RFM ranking (difference {test['difference'] * 100:+.1f} points, 95% CI "
               f"{test['ciLow'] * 100:+.1f} to {test['ciHigh'] * 100:+.1f}).",
               "This is the core test of the research question: the combined predictive ranking finds more future revenue per contact than descriptive segmentation.")


def plotSensitivity(sensitivity: pd.DataFrame, k: int) -> None:
    figure, (left, right) = newFigure(12, 4.2, ncols=2)
    oneAtATime = sensitivity.loc[~sensitivity["scenario"].str.startswith("dirichlet")]
    left.barh(oneAtATime["scenario"], oneAtATime[f"revenueCaptureAt{k}"] * 100, color=[ORANGE if name == "base" else BLUE for name in oneAtATime["scenario"]], height=0.6)
    low = oneAtATime[f"revenueCaptureAt{k}"].min() * 100
    left.set_xlim(low - 2, oneAtATime[f"revenueCaptureAt{k}"].max() * 100 + 1)
    left.set_xlabel(f"Revenue captured at top {k} (%)")
    left.set_title("One-at-a-time weight changes")
    random = sensitivity.loc[sensitivity["scenario"].str.startswith("dirichlet")]
    right.scatter(random["top100Jaccard"], random[f"revenueCaptureAt{k}"] * 100, color=BLUE, s=18, alpha=0.7)
    right.scatter([1.0], [sensitivity.iloc[0][f"revenueCaptureAt{k}"] * 100], color=ORANGE, s=60, marker="D", label="Base weights")
    right.set_xlabel("Overlap of top 100 with base ranking (Jaccard)")
    right.set_ylabel(f"Revenue captured at top {k} (%)")
    right.legend(loc="lower right")
    right.set_title("100 random weightings near the base")
    spread = random[f"revenueCaptureAt{k}"]
    saveFigure(figure, "opp_sensitivity", "Opportunity Engine", "Sensitivity of the ranking to its weights",
               f"Across 100 random weightings, revenue captured at top {k} stays between {spread.min():.1%} and {spread.max():.1%}, and the top-100 list keeps a median "
               f"Jaccard overlap of {random['top100Jaccard'].median():.2f} with the base list. Conclusions do not hinge on the exact weights.",
               "Stable rankings mean account teams receive consistent lists even if business priorities shift the weights slightly.")


# ---------------------------------------------------------------- opportunity builders

def customerOpportunities(settings: dict, reference: pd.DataFrame, intervalTable: pd.DataFrame) -> list[dict]:
    weights = settings["customerWeights"]
    repeat = loadFrame("features", "repeatPurchaseScores")
    value = loadFrame("features", "customerValueScores")
    segments = loadFrame("features", "customerSegments")[["customerId", "segmentName", "rfmSegment"]]
    orders = loadFrame("processed", "customerOrders")
    trailing = orders.loc[orders["invoiceDate"] >= pd.Timestamp(SCORED_AS_OF) - pd.Timedelta(days=365)].groupby("customerId")["revenue"].sum().rename("spendLast12m")
    frame = repeat.merge(value[["customerId", "predictedSpend90d", "revenueLast90"]], on="customerId").merge(segments, on="customerId", how="left")
    frame = frame.join(trailing, on="customerId").fillna({"spendLast12m": 0.0})
    frame = frame.rename(columns={"predictedSpend90d": "predictedSpend"})
    frame["country"] = [countryDisplayName(iso3, label, reference) for iso3, label in zip(frame["iso3"], frame["country"])]
    frame["engineScore"] = engineScore(frame, weights)
    frame["pctSpend"] = percentileRank(frame["predictedSpend"])
    frame["pctHistorical"] = percentileRank(frame["monetary"])
    edges = intervalTable["upperEdge"].to_numpy()
    decile = np.searchsorted(edges, frame["predictedSpend"].to_numpy(), side="left").clip(0, len(edges) - 1)
    frame["spendLow80"] = frame["predictedSpend"] * intervalTable["ratioP10"].to_numpy()[decile]
    frame["spendHigh80"] = frame["predictedSpend"] * intervalTable["ratioP90"].to_numpy()[decile]
    saveFrame(frame, "features", "customerOpportunityFrame")
    uplift, margin = settings["assumedCampaignUplift"], settings["assumedGrossMargin"]
    opportunities = []

    def confidenceFor(row) -> dict:
        return confidenceFrom({"orderHistory": (min(row["frequency"], 10) / 10, 0.5), "recentActivity": (1 - min(row["recencyDays"], 365) / 365, 0.3),
                               "probabilityCertainty": (abs(row["purchaseProbability"] - 0.5) * 2, 0.2)})

    growth = frame.sort_values("engineScore", ascending=False).head(settings["maxCustomerOpportunities"])
    for rank, row in enumerate(growth.itertuples(index=False), start=1):
        row = pd.Series(row._asdict())
        total, components = scoreComponents(weights, {"predictedSpend": row["pctSpend"], "purchaseProbability": row["purchaseProbability"], "historicalValue": row["pctHistorical"]},
                                            {"predictedSpend": (row["predictedSpend"], "USD per 90 days"), "purchaseProbability": (row["purchaseProbability"], "probability (60 days)"),
                                             "historicalValue": (row["monetary"], "USD to date")})
        reference_ = row["customerId"]
        opportunities.append({
            "id": opportunityId("customer_growth", reference_), "type": "customer_growth", "category": "customer", "rank": rank,
            "title": f"Grow a {row['segmentName'].split(' (')[0].lower()} account in {row['country']}",
            "target": {"kind": "customer", "customerRef": pseudonymize(reference_), "segment": row["segmentName"], "countryCode": row["iso3"],
                       "countryName": row["country"], "geometry": geometryFor(row["iso3"], reference)},
            "score": {"value": total, "definition": "100 x (0.45 x percentile of predicted 90-day spend + 0.35 x 60-day purchase probability + 0.20 x percentile of spend to date)",
                      "components": components},
            "predictedOutcome": {"metric": "predicted spend in the next 90 days", "value": round(float(row["predictedSpend"]), 2), "unit": "USD", "horizonDays": 90,
                                 "intervalLow": round(float(row["spendLow80"]), 2), "intervalHigh": round(float(row["spendHigh80"]), 2), "intervalLevel": 0.8},
            "evidence": [
                {"evidenceType": "model", "label": "Probability of an order within 60 days", "value": round(float(row["purchaseProbability"]), 3), "unit": "probability", "source": "repeat-purchase model"},
                {"evidenceType": "observed", "label": "Spend in the last 12 months", "value": round(float(row["spendLast12m"]), 2), "unit": "USD", "source": "Online Retail II"},
                {"evidenceType": "observed", "label": "Orders to date", "value": int(row["frequency"]), "unit": "orders", "source": "Online Retail II"},
                {"evidenceType": "observed", "label": "Days since last order", "value": int(row["recencyDays"]), "unit": "days", "source": "Online Retail II"},
                {"evidenceType": "observed", "label": "RFM baseline segment", "value": row["rfmSegment"], "source": "RFM rules"},
            ],
            "explanation": f"Predicted to spend about {usd(row['predictedSpend'])} in the next 90 days with a {row['purchaseProbability']:.0%} chance of ordering within 60 days. "
                           f"Main reasons: {row['explanation']}.",
            "confidence": confidenceFor(row),
            "uncertainty": f"In the 2011-09-01 backtest, 80% of customers with similar predictions spent between {usd(row['spendLow80'])} and {usd(row['spendHigh80'])} "
                           "when scaled to this prediction; individual spend is far less certain than the ranking.",
            "limitations": CUSTOMER_LIMITATIONS,
            "suggestedAction": "Assign to account management: share new seasonal ranges early and attach the top cross-sell suggestions for this customer.",
            "estimatedValue": {"value": round(float(row["predictedSpend"] * uplift * margin), 2),
                               "description": "Illustrative incremental gross profit from outreach",
                               "assumptions": [f"Outreach lifts spend by {uplift:.0%} of predicted 90-day spend (assumed, not measured)", f"Gross margin {margin:.0%} (assumed)",
                                               "Predicted spend is not itself incremental; only the assumed uplift is"]},
            "evidenceType": "predicted", "models": ["repeatPurchase", "customerValue"],
        })

    valueCut = frame["monetary"].quantile(settings["retentionValueQuantile"])
    retention = frame.loc[(frame["monetary"] >= valueCut) & (frame["purchaseProbability"] < settings["retentionMaxProbability"])].copy()
    retention["valueAtRisk"] = retention["spendLast12m"] * (1 - retention["purchaseProbability"])
    retention["pctRisk"] = percentileRank(retention["valueAtRisk"])
    retention = retention.sort_values("valueAtRisk", ascending=False).head(settings["maxCustomerOpportunities"] // 2)
    for rank, row in enumerate(retention.itertuples(index=False), start=1):
        row = pd.Series(row._asdict())
        total, components = scoreComponents({"valueAtRisk": 1.0}, {"valueAtRisk": row["pctRisk"]}, {"valueAtRisk": (row["valueAtRisk"], "USD (12-month spend x P(no order in 60 days))")})
        opportunities.append({
            "id": opportunityId("customer_retention", row["customerId"]), "type": "customer_retention", "category": "customer", "rank": rank,
            "title": f"Re-engage a high-value customer in {row['country']} who has gone quiet",
            "target": {"kind": "customer", "customerRef": pseudonymize(row["customerId"]), "segment": row["segmentName"], "countryCode": row["iso3"],
                       "countryName": row["country"], "geometry": geometryFor(row["iso3"], reference)},
            "score": {"value": total, "definition": "100 x percentile (among flagged customers) of value at risk = 12-month spend x (1 - 60-day purchase probability)",
                      "components": components},
            "predictedOutcome": {"metric": "probability of ordering within 60 days", "value": round(float(row["purchaseProbability"]), 3), "unit": "probability", "horizonDays": 60},
            "evidence": [
                {"evidenceType": "observed", "label": "Spend in the last 12 months", "value": round(float(row["spendLast12m"]), 2), "unit": "USD", "source": "Online Retail II"},
                {"evidenceType": "observed", "label": "Days since last order", "value": int(row["recencyDays"]), "unit": "days", "source": "Online Retail II"},
                {"evidenceType": "model", "label": "Probability of an order within 60 days", "value": round(float(row["purchaseProbability"]), 3), "unit": "probability", "source": "repeat-purchase model"},
                {"evidenceType": "observed", "label": "Spend to date (top 20% of customers)", "value": round(float(row["monetary"]), 2), "unit": "USD", "source": "Online Retail II"},
            ],
            "explanation": f"In the top 20% of customers by spend ({usd(row['monetary'])} to date) but only a {row['purchaseProbability']:.0%} chance of ordering in the next 60 days. "
                           f"Main reasons: {row['explanation']}.",
            "confidence": confidenceFor(row),
            "uncertainty": "A low probability means an order is unlikely soon, not that the customer has left; seasonal buyers often return in autumn.",
            "limitations": CUSTOMER_LIMITATIONS,
            "suggestedAction": "Personal check-in from the account manager with their previously bought ranges; ask about stock needs before the next season.",
            "estimatedValue": {"value": round(float(row["valueAtRisk"] * uplift * margin), 2), "description": "Illustrative gross profit protected by outreach",
                               "assumptions": [f"Outreach recovers {uplift:.0%} of value at risk (assumed)", f"Gross margin {margin:.0%} (assumed)"]},
            "evidenceType": "predicted", "models": ["repeatPurchase", "customerValue"],
        })
    return opportunities


def productOpportunities(settings: dict, reference: pd.DataFrame) -> list[dict]:
    frame = loadFrame("features", "customerOpportunityFrame")
    recommendations = loadFrame("features", "crossSellRecommendations")
    recMetrics = loadJson("metrics", "recommendations")
    reranker = next(row for row in recMetrics["comparison"] if row["method"] == "reranker")
    opportunities = []
    top = recommendations.loc[recommendations["rank"] == 1].merge(frame[["customerId", "engineScore", "predictedSpend", "segmentName", "country", "iso3", "purchaseProbability"]], on="customerId")
    top["pctRec"] = percentileRank(top["rerankerScore"])
    top["pctCustomer"] = percentileRank(top["engineScore"])
    top["priority"] = 0.5 * top["pctRec"] + 0.5 * top["pctCustomer"]
    top = top.sort_values("priority", ascending=False).head(settings["maxProductOpportunities"] // 2)
    for rank, row in enumerate(top.itertuples(index=False), start=1):
        row = pd.Series(row._asdict())
        total, components = scoreComponents({"recommendationStrength": 0.5, "customerPriority": 0.5}, {"recommendationStrength": row["pctRec"], "customerPriority": row["pctCustomer"]},
                                            {"recommendationStrength": (row["rerankerScore"], "reranker score"), "customerPriority": (row["engineScore"], "customer engine score")})
        evidence = [{"evidenceType": "model", "label": "Reranker score (relative likelihood of adding this product)", "value": round(float(row["rerankerScore"]), 4), "source": "recommendation reranker"}]
        because = ""
        if isinstance(row.get("becauseBoughtDescription"), str) and row.get("confidence", 0) > 0:
            evidence.append({"evidenceType": "association", "label": f"Customers who bought {row['becauseBoughtDescription'].title()} also bought it",
                             "value": round(float(row["confidence"]), 3), "unit": "confidence", "source": "association rules (invoice baskets)"})
            evidence.append({"evidenceType": "association", "label": "Lift of that rule", "value": round(float(row["lift"]), 2), "unit": "x chance", "source": "association rules"})
            because = f" Customers who bought {row['becauseBoughtDescription'].title()} (which this customer buys) also bought it in {row['confidence']:.0%} of cases (lift {row['lift']:.1f})."
        evidence.append({"evidenceType": "observed", "label": "Distinct customers who bought this product", "value": int(row["itemCustomers"]), "unit": "customers", "source": "Online Retail II"})
        opportunities.append({
            "id": opportunityId("cross_sell", row["customerId"], row["stockCode"]), "type": "cross_sell", "category": "product", "rank": rank,
            "title": f"Offer {row['description'].title()} to a {row['segmentName'].split(' (')[0].lower()} customer",
            "target": {"kind": "customer", "customerRef": pseudonymize(row["customerId"]), "productId": row["stockCode"], "productDescription": row["description"],
                       "segment": row["segmentName"], "countryCode": row["iso3"], "countryName": row["country"], "geometry": geometryFor(row["iso3"], reference)},
            "score": {"value": total, "definition": "100 x (0.5 x percentile of reranker score + 0.5 x percentile of the customer's engine score)", "components": components},
            "predictedOutcome": None,
            "evidence": evidence,
            "explanation": f"New to this customer and ranked first among candidate products by the learned reranker.{because}",
            "confidence": confidenceFrom({"recommenderHitRate": (reranker["hitRateAt10"], 0.5), "ruleConfidence": (float(row.get("confidence") or 0), 0.3),
                                          "customerActivity": (float(row["purchaseProbability"]), 0.2)}),
            "uncertainty": f"In the Sep-Dec 2011 backtest, {reranker['hitRateAt10']:.0%} of customers bought at least one of their top-10 recommended new products; a single suggestion succeeds less often.",
            "limitations": ["Co-purchase is not causation: some pairs reflect seasonal timing.", "Margins and stock are not modelled; check availability before offering."],
            "suggestedAction": "Include in the customer's next order confirmation or account-manager call as a suggested add-on.",
            "estimatedValue": None, "evidenceType": "predicted", "models": ["recommendations"],
        })

    rules = pd.read_csv(PATHS["tables"] / "rec_association_rules_top500.csv")
    rules["pairKey"] = [tuple(sorted((a, b))) for a, b in zip(rules["antecedent"], rules["consequent"])]
    rules = rules.loc[rules["pairCount"] >= 50].sort_values("confidence", ascending=False).drop_duplicates("pairKey").head(30).copy()
    rules["pctLift"], rules["pctCount"] = percentileRank(rules["lift"]), percentileRank(rules["pairCount"])
    rules = rules.assign(priority=0.5 * rules["pctLift"] + 0.5 * rules["pctCount"]).sort_values("priority", ascending=False)
    for rank, row in enumerate(rules.itertuples(index=False), start=1):
        row = pd.Series(row._asdict())
        total, components = scoreComponents({"lift": 0.5, "basketCount": 0.5}, {"lift": row["pctLift"], "basketCount": row["pctCount"]},
                                            {"lift": (row["lift"], "x chance"), "basketCount": (row["pairCount"], "baskets")})
        opportunities.append({
            "id": opportunityId("product_bundle", *row["pairKey"]), "type": "product_bundle", "category": "product", "rank": rank,
            "title": f"Bundle {row['antecedentDescription'].title()} with {row['consequentDescription'].title()}",
            "target": {"kind": "product_pair", "productId": row["antecedent"], "productDescription": row["antecedentDescription"],
                       "relatedProductId": row["consequent"], "relatedProductDescription": row["consequentDescription"]},
            "score": {"value": total, "definition": "100 x (0.5 x percentile of lift + 0.5 x percentile of co-purchase basket count), among the 30 strongest frequent pairs", "components": components},
            "predictedOutcome": None,
            "evidence": [
                {"evidenceType": "association", "label": "Baskets containing both", "value": int(row["pairCount"]), "unit": "invoices", "source": "association rules"},
                {"evidenceType": "association", "label": "Confidence", "value": round(float(row["confidence"]), 3), "unit": "share", "source": "association rules"},
                {"evidenceType": "association", "label": "Lift", "value": round(float(row["lift"]), 2), "unit": "x chance", "source": "association rules"},
            ],
            "explanation": f"{row['confidence']:.0%} of baskets with {row['antecedentDescription'].title()} also contain {row['consequentDescription'].title()} "
                           f"({row['lift']:.0f}x more than chance, {int(row['pairCount'])} baskets before Sep 2011).",
            "confidence": confidenceFrom({"basketSupport": (min(row["pairCount"], 500) / 500, 0.6), "ruleConfidence": (float(row["confidence"]), 0.4)}),
            "uncertainty": "Rules describe past baskets; bundle pricing may change behaviour.",
            "limitations": ["Pairs are often colour or size variants of one design; bundles may cannibalize rather than add revenue."],
            "suggestedAction": "Offer as a pre-packed set or 'complete the set' prompt on the order form.",
            "estimatedValue": None, "evidenceType": "demonstrated", "models": ["associationRules"],
        })

    # Segment-level product demand: products gaining buyers within each behavioural segment
    sales = loadFrame("processed", "salesLines")
    segments = loadFrame("features", "customerSegments")[["customerId", "segmentName"]]
    end = pd.Timestamp(SCORED_AS_OF)
    recent = sales.loc[(sales["invoiceDate"] >= end - pd.Timedelta(days=90)) & sales["hasCustomer"]].merge(segments, on="customerId")
    prior = sales.loc[(sales["invoiceDate"] >= end - pd.Timedelta(days=455)) & (sales["invoiceDate"] < end - pd.Timedelta(days=365)) & sales["hasCustomer"]].merge(segments, on="customerId")
    recentBuyers = recent.groupby(["segmentName", "stockCode"])["customerId"].nunique().rename("recentBuyers")
    priorBuyers = prior.groupby(["segmentName", "stockCode"])["customerId"].nunique().rename("sameSeasonLastYearBuyers")
    demand = pd.concat([recentBuyers, priorBuyers], axis=1).fillna(0).reset_index()
    # Products with fewer than 5 buyers a year earlier are new launches; their "growth" is not comparable
    demand = demand.loc[(demand["recentBuyers"] >= 15) & (demand["sameSeasonLastYearBuyers"] >= 5)]
    demand["growth"] = np.log1p(demand["recentBuyers"]) - np.log1p(demand["sameSeasonLastYearBuyers"])
    demand["description"] = demand["stockCode"].map(sales.drop_duplicates("stockCode").set_index("stockCode")["description"])
    picks = demand.sort_values("growth", ascending=False).groupby("segmentName").head(5)
    picks = picks.assign(pctGrowth=percentileRank(picks["growth"]), pctBuyers=percentileRank(picks["recentBuyers"]))
    picks = picks.assign(priority=0.6 * picks["pctGrowth"] + 0.4 * picks["pctBuyers"]).sort_values("priority", ascending=False)
    for rank, row in enumerate(picks.itertuples(index=False), start=1):
        row = pd.Series(row._asdict())
        total, components = scoreComponents({"buyerGrowth": 0.6, "recentBuyers": 0.4}, {"buyerGrowth": row["pctGrowth"], "recentBuyers": row["pctBuyers"]},
                                            {"buyerGrowth": (row["growth"], "log ratio vs same season last year"), "recentBuyers": (row["recentBuyers"], "customers")})
        opportunities.append({
            "id": opportunityId("segment_product_demand", row["segmentName"], row["stockCode"]), "type": "segment_product_demand", "category": "product", "rank": rank,
            "title": f"Promote {row['description'].title()} to {row['segmentName'].split(' (')[0].lower()}",
            "target": {"kind": "segment", "segment": row["segmentName"], "productId": row["stockCode"], "productDescription": row["description"]},
            "score": {"value": total, "definition": "100 x (0.6 x percentile of buyer growth vs the same 90 days a year earlier + 0.4 x percentile of recent buyers)", "components": components},
            "predictedOutcome": None,
            "evidence": [
                {"evidenceType": "observed", "label": "Segment customers buying it in the last 90 days", "value": int(row["recentBuyers"]), "unit": "customers", "source": "Online Retail II"},
                {"evidenceType": "observed", "label": "Same 90 days one year earlier", "value": int(row["sameSeasonLastYearBuyers"]), "unit": "customers", "source": "Online Retail II"},
            ],
            "explanation": f"{int(row['recentBuyers'])} customers in this segment bought it in the last 90 days, versus {int(row['sameSeasonLastYearBuyers'])} in the same season a year earlier.",
            "confidence": confidenceFrom({"buyerCount": (min(row["recentBuyers"], 60) / 60, 0.7), "seasonComparable": (1.0, 0.3)}),
            "uncertainty": "Year-over-year comparison controls for season but not for range changes (new products have no prior-year buyers).",
            "limitations": ["Only products with at least 5 buyers a year earlier are compared; new launches are excluded.", "Growth in buyers is not growth in revenue."],
            "suggestedAction": "Feature in this segment's next newsletter or catalogue page.",
            "estimatedValue": None, "evidenceType": "demonstrated", "models": ["segmentation"],
        })
    return opportunities


def marketOpportunities(settings: dict, reference: pd.DataFrame) -> tuple[list[dict], pd.DataFrame]:
    weights = settings["marketWeights"]
    forecast = loadFrame("features", "marketForecast").set_index("iso3")
    profile = pd.read_csv(PATHS["tables"] / "eda_country_profile.csv").set_index("iso3")
    context = loadFrame("features", "countryYearContext")
    context = context.loc[context["indicatorYear"] == 2010].set_index("iso3")
    clusters = pd.read_csv(PATHS["tables"] / "geo_market_clusters.csv", index_col=0)
    clusterLabels = pd.read_csv(PATHS["tables"] / "geo_market_cluster_profiles.csv", index_col=0)["label"]
    markets = forecast[["forecastRevenue", "forecastLow80", "forecastHigh80", "sameSeasonLastYearRevenue", "forecastModel"]].join(
        profile[["countryName", "revenue", "customers", "repeatRate", "repeatRateLow", "repeatRateHigh", "avgOrderValue", "revenueShare"]], how="left")
    markets = markets.join(context[["logHouseholdConsumptionPc", "internetUsersPct", "logGdpPerCapita", "logUkImportsMappedPc"]], how="left")
    markets["growthVsLastYear"] = np.log1p(markets["forecastRevenue"]) - np.log1p(markets["sameSeasonLastYearRevenue"].fillna(0))
    normalized = {
        "forecastRevenue": percentileRank(markets["forecastRevenue"]),
        "growth": percentileRank(markets["growthVsLastYear"]),
        # Shrink repeat rates toward the overall rate so tiny markets cannot score 100% on 2 customers
        "repeatRate": percentileRank((markets["repeatRate"] * markets["customers"] + 0.7 * 10) / (markets["customers"] + 10)),
        "customerBase": percentileRank(np.log1p(markets["customers"])),
        "marketContext": percentileRank(markets["logHouseholdConsumptionPc"].fillna(markets["logHouseholdConsumptionPc"].median())),
    }
    markets["marketScore"] = 100 * sum(normalized[name] * weight for name, weight in weights.items()) / sum(weights.values())
    markets["cluster"] = clusters["cluster"].reindex(markets.index).map(clusterLabels)
    markets = markets.sort_values("marketScore", ascending=False)
    saveFrame(markets, "features", "marketScores")
    opportunities = []
    for rank, (iso3, row) in enumerate(markets.iterrows(), start=1):
        total, components = scoreComponents(weights, {name: normalized[name][iso3] for name in weights}, {
            "forecastRevenue": (row["forecastRevenue"], "USD next quarter"), "growth": (row["growthVsLastYear"], "log ratio vs same quarter last year"),
            "repeatRate": (row["repeatRate"], "share of customers with 2+ orders"), "customerBase": (row["customers"], "customers"),
            "marketContext": (np.exp(row["logHouseholdConsumptionPc"]) if pd.notna(row["logHouseholdConsumptionPc"]) else None, "USD household consumption per capita (2010)")})
        isEstablished = row["customers"] >= 5
        kind = "market_growth" if isEstablished else "market_investigate"
        widthRatio = (row["forecastHigh80"] + 1) / (row["forecastLow80"] + 1)
        opportunities.append({
            "id": opportunityId(kind, iso3), "type": kind, "category": "market", "rank": rank,
            "title": (f"Expand in {row['countryName']}" if isEstablished else f"Investigate demand in {row['countryName']}"),
            "target": {"kind": "market", "countryCode": iso3, "countryCodeAlpha2": reference.loc[iso3, "iso2"] if iso3 in reference.index else None,
                       "countryName": row["countryName"], "geometry": geometryFor(iso3, reference)},
            "score": {"value": total, "definition": "100 x weighted percentiles: 0.35 forecast revenue, 0.20 forecast growth vs last year, 0.20 shrunken repeat rate, "
                                                    "0.15 customer base, 0.10 household consumption per capita (context)", "components": components},
            "predictedOutcome": {"metric": "forecast revenue Dec 2011 - Feb 2012", "value": round(float(row["forecastRevenue"]), 2), "unit": "USD", "horizonDays": 90,
                                 "intervalLow": round(float(row["forecastLow80"]), 2), "intervalHigh": round(float(row["forecastHigh80"]), 2), "intervalLevel": 0.8},
            "evidence": [
                {"evidenceType": "observed", "label": "Revenue Dec 2009 - Dec 2011", "value": round(float(row["revenue"]), 2), "unit": "USD", "source": "Online Retail II"},
                {"evidenceType": "observed", "label": "Customers", "value": int(row["customers"]), "unit": "customers", "source": "Online Retail II"},
                {"evidenceType": "observed", "label": "Repeat-customer rate", "value": round(float(row["repeatRate"]), 3), "unit": "share", "source": "Online Retail II"},
                {"evidenceType": "observed", "label": "Same quarter last year", "value": round(float(row["sameSeasonLastYearRevenue"] or 0), 2), "unit": "USD", "source": "Online Retail II"},
                {"evidenceType": "context", "label": "GDP per capita 2010", "value": round(float(np.exp(row["logGdpPerCapita"])), 0) if pd.notna(row["logGdpPerCapita"]) else None,
                 "unit": "USD", "source": "World Bank WDI"},
                {"evidenceType": "context", "label": "Internet users 2010", "value": round(float(row["internetUsersPct"]), 1) if pd.notna(row["internetUsersPct"]) else None,
                 "unit": "% of population", "source": "World Bank WDI"},
            ],
            "explanation": f"{row['countryName']} has {int(row['customers'])} customers ({row['repeatRate']:.0%} ordered more than once) and is forecast at "
                           f"{usd(row['forecastRevenue'])} next quarter (80% range {usd(row['forecastLow80'])}-{usd(row['forecastHigh80'])}), "
                           f"against {usd(row['sameSeasonLastYearRevenue'] or 0)} in the same quarter last year. Market cluster: {row['cluster']}.",
            "confidence": confidenceFrom({"customerBase": (row["customers"] / (row["customers"] + 10), 0.6), "forecastPrecision": (1 / max(widthRatio, 1) ** 0.5, 0.4)}),
            "uncertainty": f"The 80% forecast interval spans a factor of {widthRatio:.1f}; small markets swing with single accounts.",
            "limitations": MARKET_LIMITATIONS,
            "suggestedAction": ("Prioritize account development and localized seasonal catalogues." if isEstablished
                                else "Treat as a test market: validate demand with existing buyers before investing."),
            "estimatedValue": None, "evidenceType": "predicted" if isEstablished else "speculative", "models": ["marketDemandForecast"],
        })

    screen = loadFrame("features", "countryCategoryScreen")
    screen = screen.loc[screen["category"] != "other"].copy()
    demonstrated = screen.loc[screen["evidenceType"] == "demonstrated"].copy()
    demonstrated = demonstrated.assign(pctRevenue=percentileRank(demonstrated["revenue2011"]), pctGrowth=percentileRank(demonstrated["growthLog"]),
                                       pctIndex=percentileRank(demonstrated["shareIndex"]))
    demonstrated["priority"] = 0.4 * demonstrated["pctRevenue"] + 0.3 * demonstrated["pctGrowth"] + 0.3 * demonstrated["pctIndex"]
    speculative = screen.loc[(screen["evidenceType"] == "speculative") & screen["hsMappingConfidence"].isin(["high", "medium"]) & screen["ukImportsMappedUsd2010"].gt(0)].copy()
    speculative = speculative.assign(pctImports=percentileRank(speculative["ukImportsMappedUsd2010"]), pctCustomers=percentileRank(speculative["countryCustomers"].fillna(0)))
    speculative["priority"] = 0.7 * speculative["pctImports"] + 0.3 * speculative["pctCustomers"]
    rank = 0
    for evidenceKind, subset in [("demonstrated", demonstrated.sort_values("priority", ascending=False).head(40)), ("speculative", speculative.sort_values("priority", ascending=False).head(20))]:
        for row in subset.itertuples(index=False):
            row = pd.Series(row._asdict())
            rank += 1
            name = reference.loc[row["iso3"], "countryName"] if row["iso3"] in reference.index else row["iso3"]
            categoryName = row["category"].replace("_", " ")
            if evidenceKind == "demonstrated":
                total, components = scoreComponents({"revenue2011": 0.4, "growth": 0.3, "preferenceIndex": 0.3},
                                                    {"revenue2011": row["pctRevenue"], "growth": row["pctGrowth"], "preferenceIndex": row["pctIndex"]},
                                                    {"revenue2011": (row["revenue2011"], "USD Jan-Nov 2011"), "growth": (row["growthLog"], "log ratio vs Jan-Nov 2010"),
                                                     "preferenceIndex": (row["shareIndex"], "100 = average share")})
                definition = "100 x (0.4 revenue + 0.3 growth + 0.3 preference index percentiles) among demonstrated country-category pairs"
                explanation = (f"{int(row['buyers2011'])} customers in {name} bought {categoryName} in 2011 ({usd(row['revenue2011'])}, "
                               f"{'up' if row['growthLog'] > 0 else 'down'} from {usd(row['revenue2010'])} in 2010); the category's share is {row['shareIndex']:.0f}% of its average share.")
                action = f"Lead with {categoryName} in {name} catalogues and outreach."
            else:
                total, components = scoreComponents({"ukImportMarket": 0.7, "existingCustomers": 0.3}, {"ukImportMarket": row["pctImports"], "existingCustomers": row["pctCustomers"]},
                                                    {"ukImportMarket": (row["ukImportsMappedUsd2010"], "USD imports from UK, mapped HS chapters, 2010"),
                                                     "existingCustomers": (row["countryCustomers"], "retailer customers in the country")})
                definition = "100 x (0.7 UK-import market size + 0.3 existing customer base percentiles) among categories with little or no retailer sales"
                explanation = (f"{name} imported US${row['ukImportsMappedUsd2010'] / 1e6:,.1f}M of goods from the UK in HS chapters mapped to {categoryName} in 2010 "
                               f"(mapping confidence: {row['hsMappingConfidence']}), but the retailer sold only {usd(row['revenue2011'])} of {categoryName} there in 2011.")
                action = f"Speculative: ask existing {name} customers whether they source {categoryName} elsewhere before investing."
            opportunities.append({
                "id": opportunityId("market_category", row["iso3"], row["category"], evidenceKind), "type": "market_category", "category": "market", "rank": rank,
                "title": f"{categoryName.title()} in {name}" + (" (unproven)" if evidenceKind == "speculative" else ""),
                "target": {"kind": "market_category", "countryCode": row["iso3"], "countryName": name, "category": row["category"], "geometry": geometryFor(row["iso3"], reference)},
                "score": {"value": total, "definition": definition, "components": components},
                "predictedOutcome": None,
                "evidence": [
                    {"evidenceType": "observed", "label": "Retailer revenue Jan-Nov 2011", "value": round(float(row["revenue2011"]), 2), "unit": "USD", "source": "Online Retail II"},
                    {"evidenceType": "observed", "label": "Customers buying the category in 2011", "value": int(row["buyers2011"]), "unit": "customers", "source": "Online Retail II"},
                    {"evidenceType": "context", "label": "Imports from UK in mapped HS chapters (2010)",
                     "value": None if pd.isna(row["ukImportsMappedUsd2010"]) else round(float(row["ukImportsMappedUsd2010"]), 0), "unit": "USD", "source": "UN Comtrade"},
                ],
                "explanation": explanation,
                "confidence": confidenceFrom({"buyers": (min(row["buyers2011"], 10) / 10, 0.6), "hsMapping": ({"high": 1.0, "medium": 0.6, "low": 0.3}.get(row["hsMappingConfidence"], 0.0), 0.4)}),
                "uncertainty": "Category labels come from keyword rules; HS-chapter links are approximate (see productCategories.py).",
                "limitations": MARKET_LIMITATIONS + (["Trade flows show national demand for broad product chapters, not demand for this retailer's designs."] if evidenceKind == "speculative" else []),
                "suggestedAction": action, "estimatedValue": None,
                "evidenceType": evidenceKind, "models": ["countryCategoryScreen"],
            })
    return opportunities, markets


def spendIntervals(frame: pd.DataFrame) -> pd.DataFrame:
    # Empirical 80% ranges of actual/predicted spend within each predicted-spend decile (backtest). Ratios rather than absolute amounts, so each customer's interval scales with its own prediction (an absolute decile range would sit below the prediction for the very largest accounts).
    frame = frame.assign(decile=pd.qcut(frame["predictedSpend"].rank(method="first"), 10, labels=False),
                         ratio=frame["futureRevenue"] / frame["predictedSpend"].clip(lower=1.0))
    table = frame.groupby("decile").agg(upperEdge=("predictedSpend", "max"), ratioP10=("ratio", lambda values: values.quantile(0.1)),
                                        ratioP90=("ratio", lambda values: values.quantile(0.9)), meanActual=("futureRevenue", "mean"),
                                        meanPredicted=("predictedSpend", "mean"))
    return table.reset_index()


def plotScoreDecomposition(opportunities: list[dict]) -> None:
    growth = [item for item in opportunities if item["type"] == "customer_growth"][:15]
    figure, axis = newFigure(10, 5.5)
    names = [component["name"] for component in growth[0]["score"]["components"]]
    left = np.zeros(len(growth))
    labels = [f"#{item['rank']} {item['target']['customerRef']} ({item['target']['countryName']})" for item in growth][::-1]
    for index, name in enumerate(names):
        values = np.array([item["score"]["components"][index]["contribution"] for item in growth])[::-1]
        axis.barh(labels, values, left=left, color=CATEGORICAL[index], height=0.6, label=name, edgecolor="#fcfcfb", linewidth=2)
        left += values
    axis.set_xlabel("Score points (0-100 priority index)")
    axis.legend(loc="lower right")
    axis.set_title("Top 15 customer growth opportunities: score decomposition")
    saveFigure(figure, "opp_score_decomposition", "Opportunity Engine", "Score decomposition of top customer opportunities",
               "Each bar shows how much predicted spend, purchase probability, and historical value contribute to a customer's priority score; customer references are pseudonyms.",
               "Decomposed scores let an account manager see why a customer is on the list and challenge the ranking when local knowledge disagrees.")


def plotOpportunityMix(opportunities: list[dict], markets: pd.DataFrame) -> None:
    frame = pd.DataFrame([{"type": item["type"], "evidenceType": item["evidenceType"], "confidence": item["confidence"]["label"], "score": item["score"]["value"]} for item in opportunities])
    figure, (left, right) = newFigure(13, 4.6, ncols=2)
    counts = frame.groupby(["type", "confidence"]).size().unstack(fill_value=0).reindex(columns=["HIGH", "MEDIUM", "LOW", "EMERGING"], fill_value=0)
    bottom = np.zeros(len(counts))
    for index, label in enumerate(counts.columns):
        left.barh(counts.index.str.replace("_", " "), counts[label], left=bottom, color=[BLUE, CATEGORICAL[2], ORANGE, MUTED][index], height=0.6, label=label,
                  edgecolor="#fcfcfb", linewidth=2)
        bottom += counts[label].to_numpy()
    left.set_xlabel("Opportunities")
    left.legend(title="Confidence", loc="lower right")
    left.set_title("Opportunities by type and confidence")
    top = markets.head(12).iloc[::-1]
    right.errorbar(top["marketScore"], np.arange(len(top)), fmt="o", color=BLUE, markersize=8)
    right.set_yticks(np.arange(len(top)), top["countryName"])
    right.set_xlabel("Market priority score (0-100)")
    right.set_title("Top 12 export markets by priority score")
    saveFigure(figure, "opp_mix_and_markets", "Opportunity Engine", "Opportunity portfolio and market ranking",
               f"The engine produced {len(opportunities)} opportunities across customers, products, and markets; confidence labels flag where evidence is thin "
               f"(for example small markets). {top['countryName'].iloc[-1]} leads the market ranking.",
               "A single ranked, evidence-backed list replaces separate descriptive reports, so teams can act on the strongest opportunities first.")


def run() -> dict:
    settings = loadConfig("models")["opportunities"]
    reference = countryReference().dropna(subset=["iso3"]).set_index("iso3")

    frame = backtestFrame()
    ks = [100, 250, 500, 1000]
    comparison, test = compareRankings(frame, settings["customerWeights"], ks)
    sensitivity = sensitivityAnalysis(frame, settings["customerWeights"], settings["sensitivityPerturbation"], 250)
    retention = retentionBacktest(frame, settings)
    intervals = spendIntervals(frame)
    saveTable(comparison, "opp_backtest_rankings")
    saveTable(sensitivity, "opp_sensitivity")
    saveTable(intervals, "opp_spend_intervals")
    plotBacktest(comparison, ks, test)
    plotSensitivity(sensitivity, 250)

    opportunities = customerOpportunities(settings, reference, intervals)
    opportunities += productOpportunities(settings, reference)
    marketItems, markets = marketOpportunities(settings, reference)
    opportunities += marketItems
    validated = []
    for item in opportunities:
        item.update({"modelVersion": ENGINE_VERSION, "analysisPeriod": analysisPeriod(), "generatedAt": GENERATED_AT})
        validated.append(Opportunity.model_validate(item).model_dump(mode="json"))
    plotScoreDecomposition(validated)
    plotOpportunityMix(validated, markets)
    saveJson(validated, "recommendations", "opportunities")
    flat = pd.DataFrame([{"id": item["id"], "type": item["type"], "rank": item["rank"], "title": item["title"], "score": item["score"]["value"],
                          "confidence": item["confidence"]["label"], "evidenceType": item["evidenceType"], "country": item["target"].get("countryName"),
                          "customerRef": item["target"].get("customerRef"), "product": item["target"].get("productDescription"),
                          "predicted": (item["predictedOutcome"] or {}).get("value"), "explanation": item["explanation"]} for item in validated])
    flat.to_csv(PATHS["recommendations"] / "opportunities.csv", index=False)
    summary = {
        "backtestCutoff": str(BACKTEST_CUTOFF.date()), "backtestCustomers": len(frame), "weights": settings["customerWeights"],
        "rankingComparison": comparison.to_dict(orient="records"), "engineVsRfm": test, "retentionBacktest": retention,
        "sensitivity": {"captureMin": float(sensitivity["revenueCaptureAt250"].min()), "captureMax": float(sensitivity["revenueCaptureAt250"].max()),
                        "medianTop100Jaccard": float(sensitivity.loc[sensitivity["scenario"].str.startswith("dirichlet"), "top100Jaccard"].median())},
        "opportunityCounts": flat.groupby("type").size().to_dict(), "confidenceCounts": flat.groupby("confidence").size().to_dict(),
        "evidenceTypeCounts": flat.groupby("evidenceType").size().to_dict(),
    }
    saveJson(summary, "metrics", "opportunityEngine")
    print(comparison.to_string())
    print(test, retention)
    print(flat.groupby(["type", "confidence"]).size())
    return summary


if __name__ == "__main__":
    # Run through the canonical module path so pickled objects reference it, not __main__
    import importlib

    importlib.import_module("opportunityEngine.models.opportunityRanking.opportunityEngine").run()
