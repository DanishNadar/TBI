# Export adapter: writes the versioned JSON documents the REST API (and later Terrata) serves. The API layer only reads these files, so the dashboard and any future Terrata integration stay decoupled from the modeling pipeline. Customer-level documents use pseudonyms and spend bands, never raw customer IDs or exact lifetime spend.

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from opportunityEngine.config import ENGINE_VERSION, PATHS, loadConfig, loadFrame, loadJson, saveJson
from opportunityEngine.data.countries import countryReference
from opportunityEngine.explainability.evidence import pseudonymize
from opportunityEngine.export.schemas import SCHEMA_VERSION, MarketSummary
from opportunityEngine.models.opportunityRanking.opportunityEngine import DATA_FROM, DATA_TO, GENERATED_AT, SCORED_AS_OF

SPEND_BANDS = [(0, 250, "under £250"), (250, 1000, "£250-1k"), (1000, 5000, "£1k-5k"), (5000, 20000, "£5k-20k"), (20000, np.inf, "over £20k")]


def spendBand(value: float) -> str:
    for low, high, label in SPEND_BANDS:
        if low <= value < high:
            return label
    return "unknown"


def metaDocument() -> dict:
    datasets = loadConfig("datasets")
    return {
        "schemaVersion": SCHEMA_VERSION, "engineVersion": ENGINE_VERSION, "generatedAt": GENERATED_AT,
        "analysisPeriod": {"dataFrom": DATA_FROM, "dataTo": DATA_TO, "scoredAsOf": SCORED_AS_OF},
        "sources": [
            {"id": "online_retail_ii", "name": datasets["onlineRetail"]["name"], "version": datasets["onlineRetail"]["version"], "license": datasets["onlineRetail"]["license"],
             "url": datasets["onlineRetail"]["source"]},
            {"id": "world_bank_wdi", "name": datasets["worldBank"]["name"], "license": datasets["worldBank"]["license"], "url": datasets["worldBank"]["apiBase"],
             "indicators": list(datasets["worldBank"]["indicators"].values()), "publicationLagYears": datasets["worldBank"]["publicationLagYears"]},
            {"id": "un_comtrade", "name": datasets["comtrade"]["name"], "license": datasets["comtrade"]["license"], "url": datasets["comtrade"]["apiBase"],
             "hsChapters": datasets["comtrade"]["hsChapters"], "publicationLagYears": datasets["comtrade"]["publicationLagYears"]},
        ],
        "privacy": "Customer references are salted SHA-256 pseudonyms; spend is reported in bands. No names, addresses, or raw IDs exist in the source data or in these outputs.",
        "disclaimer": "Retrospective analysis of 2009-2011 data. Scores are relative priority indices, not probabilities. Predicted sales are not guaranteed or incremental.",
    }


def overviewDocument() -> dict:
    cleaning = loadJson("metrics", "cleaningSummary")
    revenue = loadJson("metrics", "edaRevenue")
    customers = loadJson("metrics", "edaCustomers")
    geography = loadJson("metrics", "edaGeography")
    repeat = loadJson("metrics", "repeatPurchase")
    engine = loadJson("metrics", "opportunityEngine")
    recommendations = loadJson("metrics", "recommendations")
    monthly = pd.read_csv(PATHS["tables"] / "eda_monthly_revenue.csv", parse_dates=["invoiceMonth"])
    bestRepeat = next(row for row in repeat["testMetrics"] if row["model"] == repeat["bestModel"])
    rfmRepeat = next(row for row in repeat["testMetrics"] if row["model"] == "rfmRule")
    reranker = next(row for row in recommendations["comparison"] if row["method"] == "reranker")
    popularity = next(row for row in recommendations["comparison"] if row["method"] == "popularity")
    engineRow, rfmRow = engine["rankingComparison"][0], engine["rankingComparison"][1]
    k = engine["engineVsRfm"]["k"]
    return {
        "kpis": {
            "netRevenue": cleaning["netSalesRevenue"], "orders": cleaning["invoicesAll"], "customers": cleaning["customers"], "products": cleaning["products"],
            "countries": cleaning["countries"], "dateFrom": cleaning["dateMin"], "dateTo": cleaning["dateMax"], "medianOrderValue": revenue["medianOrderValue"],
            "repeatCustomerShare": customers["repeatCustomerShare"], "exportRevenueShare": geography["exportRevenueShare"],
        },
        "monthlyRevenue": [{"month": row.invoiceMonth.strftime("%Y-%m"), "revenue": round(row.revenue, 2), "activeCustomers": int(row.activeCustomers),
                            "medianOrderValue": round(row.customerOrderValueMedian, 2), "isPartial": bool(row.isPartial)} for row in monthly.itertuples()],
        "headlineFindings": [
            {"title": "Predictive ranking beats RFM", "value": f"{engineRow[f'revenueCaptureAt{k}']:.1%} vs {rfmRow[f'revenueCaptureAt{k}']:.1%}",
             "detail": f"Share of next-90-day revenue held by the top {k} customers at the 2011-09-01 backtest: opportunity engine vs RFM score."},
            {"title": "Repeat-purchase model", "value": f"ROC-AUC {bestRepeat['rocAuc']:.3f}",
             "detail": f"{bestRepeat['label']} on Aug-Oct 2011 test snapshots vs {rfmRepeat['rocAuc']:.3f} for the RFM rule baseline."},
            {"title": "Cross-sell recommendations", "value": f"Hit rate@10 {reranker['hitRateAt10']:.0%}",
             "detail": f"Learned reranker vs {popularity['hitRateAt10']:.0%} for a bestseller list, on products new to each customer (Sep-Dec 2011)."},
            {"title": "Revenue concentration", "value": f"Top 10% = {revenue['concentration']['customerTop10Share']:.0%}",
             "detail": "Share of identified-customer revenue from the top 10% of customers."},
        ],
        "categoryShares": loadJson("metrics", "edaProducts")["categoryShare"],
    }


def marketDocuments(opportunities: list[dict]) -> tuple[list[dict], dict]:
    profile = pd.read_csv(PATHS["tables"] / "eda_country_profile.csv").set_index("iso3")
    reference = countryReference().dropna(subset=["iso3"]).set_index("iso3")
    scores = loadFrame("features", "marketScores")
    context = loadFrame("features", "countryYearContext")
    context = context.loc[context["indicatorYear"] == 2010].set_index("iso3")
    categoryIndex = pd.read_csv(PATHS["tables"] / "eda_country_category_index.csv").set_index("countryName")
    sales = loadFrame("processed", "salesLines").dropna(subset=["iso3"])
    categoryRevenue = sales.groupby(["iso3", "category"])["revenue"].sum()
    monthly = sales.groupby(["iso3", "invoiceMonth"])["revenue"].sum()
    byCountry = {}
    for item in opportunities:
        code = item["target"].get("countryCode")
        if code:
            byCountry.setdefault(code, []).append(item["id"])
    markets, details = [], {}
    for iso3, row in profile.iterrows():
        scored = scores.loc[iso3] if iso3 in scores.index else None
        top = categoryRevenue.loc[iso3].sort_values(ascending=False).head(4) if iso3 in categoryRevenue.index.get_level_values(0) else pd.Series(dtype=float)
        contextRow = context.loc[iso3] if iso3 in context.index else None
        customers = int(row["customers"]) if pd.notna(row["customers"]) else 0
        summary = MarketSummary(
            countryCode=iso3, countryCodeAlpha2=reference.loc[iso3, "iso2"] if iso3 in reference.index else None, countryName=row["countryName"],
            region=reference.loc[iso3, "region"] if iso3 in reference.index else "Unknown",
            geometry={"type": "Point", "coordinates": (float(reference.loc[iso3, "lng"]), float(reference.loc[iso3, "lat"]))} if iso3 in reference.index else None,
            revenue=round(float(row["revenue"]), 2), revenueShare=round(float(row["revenueShare"]), 6), customers=customers, orders=int(row["invoices"]),
            avgOrderValue=None if pd.isna(row["avgOrderValue"]) else round(float(row["avgOrderValue"]), 2),
            repeatRate=None if pd.isna(row["repeatRate"]) else round(float(row["repeatRate"]), 4),
            repeatRateInterval=(None if pd.isna(row["repeatRateLow"]) else round(float(row["repeatRateLow"]), 4), None if pd.isna(row["repeatRateHigh"]) else round(float(row["repeatRateHigh"]), 4)),
            forecastNextQuarter=None if scored is None else round(float(scored["forecastRevenue"]), 2),
            forecastInterval=None if scored is None else (round(float(scored["forecastLow80"]), 2), round(float(scored["forecastHigh80"]), 2)),
            marketScore=None if scored is None else round(float(scored["marketScore"]), 2),
            marketCluster=None if scored is None or pd.isna(scored["cluster"]) else str(scored["cluster"]),
            context={} if contextRow is None else {
                "gdpPerCapitaUsd2010": None if pd.isna(contextRow["logGdpPerCapita"]) else round(float(np.exp(contextRow["logGdpPerCapita"])), 0),
                "population2010": None if pd.isna(contextRow["population"]) else float(contextRow["population"]),
                "internetUsersPct2010": None if pd.isna(contextRow["internetUsersPct"]) else round(float(contextRow["internetUsersPct"]), 1),
                "householdConsumptionPerCapitaUsd2010": None if pd.isna(contextRow["logHouseholdConsumptionPc"]) else round(float(np.exp(contextRow["logHouseholdConsumptionPc"])), 0),
                "ukImportsMappedChaptersUsd2010": None if pd.isna(contextRow.get("ukImportsMapped")) else round(float(contextRow["ukImportsMapped"]), 0),
                "distanceFromUkKm": round(float(np.exp(contextRow["logDistanceKm"])), 0),
            },
            topCategories=[{"category": category, "revenue": round(float(value), 2)} for category, value in top.items()],
            opportunityIds=byCountry.get(iso3, []),
            dataQuality="adequate" if customers >= 10 else ("thin" if customers >= 3 else "very thin"),
        ).model_dump(mode="json")
        markets.append(summary)
        series = monthly.loc[iso3] if iso3 in monthly.index.get_level_values(0) else pd.Series(dtype=float)
        preference = categoryIndex.loc[row["countryName"]].round(1).to_dict() if row["countryName"] in categoryIndex.index else {}
        details[iso3] = {**summary, "monthlyRevenue": [{"month": month.strftime("%Y-%m"), "revenue": round(float(value), 2)} for month, value in series.items()],
                         "categoryPreferenceIndex": preference}
    return sorted(markets, key=lambda item: -item["revenue"]), details


def customerInsights(opportunities: list[dict]) -> dict:
    frame = loadFrame("features", "customerOpportunityFrame")
    recommendations = loadFrame("features", "crossSellRecommendations")
    byCustomer = {}
    for item in opportunities:
        reference = item["target"].get("customerRef")
        if reference:
            byCustomer.setdefault(reference, []).append(item["id"])
    recs = recommendations.groupby("customerId").apply(lambda group: [{"rank": int(row.rank), "productId": row.stockCode, "description": row.description,
                                                                      "becauseBought": None if pd.isna(row.becauseBoughtDescription) else row.becauseBoughtDescription,
                                                                      "ruleConfidence": None if pd.isna(row.confidence) else round(float(row.confidence), 3)}
                                                                     for row in group.itertuples()], include_groups=False).to_dict()
    insights = {}
    for row in frame.itertuples():
        reference = pseudonymize(row.customerId)
        insights[reference] = {
            "schemaVersion": SCHEMA_VERSION, "customerRef": reference, "countryCode": row.iso3, "countryName": row.country,
            "segment": row.segmentName, "rfmSegment": row.rfmSegment,
            "spendToDateBand": spendBand(row.monetary), "spendLast12mBand": spendBand(row.spendLast12m),
            "ordersBand": "1" if row.frequency <= 1 else ("2-4" if row.frequency <= 4 else ("5-10" if row.frequency <= 10 else "11+")),
            "daysSinceLastOrder": int(row.recencyDays),
            "purchaseProbability60d": round(float(row.purchaseProbability), 4),
            "predictedSpend90d": round(float(row.predictedSpend), 2), "predictedSpend90dInterval80": [round(float(row.spendLow80), 2), round(float(row.spendHigh80), 2)],
            "priorityScore": round(float(row.engineScore), 2),
            "explanation": row.explanation,
            "recommendations": recs.get(row.customerId, []),
            "opportunityIds": byCustomer.get(reference, []),
            "analysisPeriod": {"dataFrom": DATA_FROM, "dataTo": DATA_TO, "scoredAsOf": SCORED_AS_OF},
            "limitations": ["Low probability means no order is expected soon, not that the customer has churned."],
        }
    return insights


def productDocuments(opportunities: list[dict]) -> dict:
    summary = pd.read_csv(PATHS["tables"] / "eda_product_summary_top500.csv", dtype={"stockCode": str})
    rules = pd.read_csv(PATHS["tables"] / "rec_association_rules_top500.csv", dtype={"antecedent": str, "consequent": str})
    byProduct = {}
    for item in opportunities:
        for key in ("productId", "relatedProductId"):
            code = item["target"].get(key)
            if code:
                byProduct.setdefault(code, []).append(item["id"])
    products = {}
    for row in summary.itertuples():
        related = rules.loc[rules["antecedent"] == row.stockCode].sort_values("lift", ascending=False).head(5)
        products[row.stockCode] = {
            "schemaVersion": SCHEMA_VERSION, "productId": row.stockCode, "description": row.description, "category": row.category,
            "revenue": round(float(row.revenue), 2), "units": int(row.units), "invoices": int(row.invoices), "customers": int(row.customers), "medianPrice": float(row.medianPrice),
            "frequentlyBoughtWith": [{"productId": rule.consequent, "description": rule.consequentDescription, "confidence": round(float(rule.confidence), 3),
                                      "lift": round(float(rule.lift), 2), "baskets": int(rule.pairCount)} for rule in related.itertuples()],
            "opportunityIds": byProduct.get(row.stockCode, []),
        }
    for code in byProduct:
        products.setdefault(code, {"schemaVersion": SCHEMA_VERSION, "productId": code, "opportunityIds": byProduct[code]})
    return products


def performanceDocument() -> dict:
    repeat = loadJson("metrics", "repeatPurchase")
    value = loadJson("metrics", "customerValue")
    recommendations = loadJson("metrics", "recommendations")
    geographic = loadJson("metrics", "geographic")
    segmentation = loadJson("metrics", "segmentation")
    survival = loadJson("metrics", "survival")
    engine = loadJson("metrics", "opportunityEngine")
    experiments = loadJson("metrics", "experiments") if (PATHS["metrics"] / "experiments.json").exists() else None
    clean = lambda rows, keep: [{key: row.get(key) for key in keep} for row in rows]
    return {
        "repeatPurchase": {"horizonDays": repeat["horizonDays"], "bestModel": repeat["bestModel"], "splitSizes": repeat["splitSizes"], "positiveRates": repeat["positiveRates"],
                           "models": clean(repeat["testMetrics"], ["model", "label", "rocAuc", "rocAucCiLow", "rocAucCiHigh", "prAuc", "prAucCiLow", "prAucCiHigh", "precision",
                                                                   "recall", "f1", "brier", "precisionAt100", "precisionAt500", "threshold", "params",
                                                                   "cm_tn", "cm_fp", "cm_fn", "cm_tp"])},
        "customerValue": {"horizonDays": value["horizonDays"], "bestModel": value["bestModel"],
                          "models": clean(value["testMetrics"], ["model", "label", "mae", "maeCiLow", "maeCiHigh", "rmse", "valueWeightedMae", "top10RevenueCapture", "totalBias", "spearman", "params"])},
        "recommendations": {key: recommendations[key] for key in ("k", "testCutoff", "dataEnd", "catalogItems", "customersWithNewPurchases", "candidateRecall", "coldStart")}
                           | {"models": recommendations["comparison"]},
        "geographic": {"ablation": clean(geographic["ablation"], ["key", "featureSet", "family", "label", "maeLog", "maeLogCiLow", "maeLogCiHigh", "maePounds",
                                                                  "diffVsTransactionOnly", "diffCiLow", "diffCiHigh", "wilcoxonPVsTransactionOnly", "params"]),
                       "gravity": geographic["gravity"], "clusters": geographic["clusters"], "forecastModel": geographic["forecastModel"], "testPeriods": geographic["testPeriods"]},
        "segmentation": {key: segmentation[key] for key in ("chosenK", "chosenGmmByBic", "pcaExplainedVariance", "comparison", "profiles", "rfmSegmentCounts")},
        "survival": {key: survival[key] for key in ("event", "origin", "customers", "events", "censored", "kaplanMeier")} | {"cox": survival["cox"]},
        "opportunityEngine": engine,
        "experiments": experiments,
        "featureImportance": pd.read_csv(PATHS["tables"] / "pred_feature_importance.csv").head(20).to_dict(orient="records"),
    }


def researchDocument() -> dict:
    tests = loadJson("metrics", "statisticalTests")
    return {"hypothesisTests": tests["tests"], "medianOrderValueCi": tests["medianOrderValueCi"],
            "experiments": loadJson("metrics", "experiments") if (PATHS["metrics"] / "experiments.json").exists() else None,
            "figures": json.loads((PATHS["figures"] / "figureCatalog.json").read_text(encoding="utf-8"))}


def marketsGeoJson(markets: list[dict]) -> dict:
    # Point layer in Terrata's GeoJSON convention (FeatureCollection, [lng, lat]).
    features = [{"type": "Feature", "geometry": market["geometry"], "properties": {
        "countryCode": market["countryCode"], "countryName": market["countryName"], "revenue": market["revenue"], "customers": market["customers"],
        "marketScore": market["marketScore"], "forecastNextQuarter": market["forecastNextQuarter"], "category": "economic", "layer": "opportunity-markets"}}
        for market in markets if market["geometry"]]
    return {"type": "FeatureCollection", "features": features}


def run() -> dict:
    opportunities = loadJson("recommendations", "opportunities")
    markets, marketDetails = marketDocuments(opportunities)
    segments = {"kmeans": pd.read_csv(PATHS["tables"] / "seg_kmeans_profiles.csv").to_dict(orient="records"),
                "rfm": pd.read_csv(PATHS["tables"] / "seg_rfm_summary.csv").to_dict(orient="records"),
                "rfmRules": pd.read_csv(PATHS["tables"] / "seg_rfm_rules.csv").to_dict(orient="records"),
                "cohortRetention": pd.read_csv(PATHS["tables"] / "eda_cohort_retention.csv").to_dict(orient="records")}
    documents = {
        "meta": metaDocument(), "overview": overviewDocument(), "opportunities": opportunities, "markets": markets, "marketDetails": marketDetails,
        "customerInsights": customerInsights(opportunities), "products": productDocuments(opportunities), "performance": performanceDocument(),
        "research": researchDocument(), "segments": segments, "marketsGeo": marketsGeoJson(markets),
    }
    for name, payload in documents.items():
        saveJson(payload, "api", name)
    print({name: (len(payload) if hasattr(payload, "__len__") else 1) for name, payload in documents.items()})
    return {name: len(payload) if hasattr(payload, "__len__") else 1 for name, payload in documents.items()}


if __name__ == "__main__":
    # Run through the canonical module path so pickled objects reference it, not __main__
    import importlib

    importlib.import_module("opportunityEngine.export.apiExport").run()
