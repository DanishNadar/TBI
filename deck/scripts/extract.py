"""Build the presentation's data module from the Terrata Opportunity Engine outputs.

Usage: python3 -I extract.py <context_dir> <out_json>
Every number in the deck comes from this file; nothing is typed by hand except the
four verbatim opportunity examples, which are copied from reports/10_opportunity_engine.md.
"""
import csv, json, sys, os
from collections import defaultdict

ctx, out = sys.argv[1], sys.argv[2]
P = lambda *a: os.path.join(ctx, *a)
J = lambda *a: json.load(open(P(*a), encoding="utf-8"))
def C(*a):
    return list(csv.DictReader(open(P(*a), encoding="utf-8")))
def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None

overview = J("outputs/api/overview.json")
clean = J("outputs/metrics/cleaningSummary.json")
raw = J("outputs/metrics/rawProfile.json")
edaRev = J("outputs/metrics/edaRevenue.json")
edaCust = J("outputs/metrics/edaCustomers.json")
edaProd = J("outputs/metrics/edaProducts.json")
edaTime = J("outputs/metrics/edaTime.json")
perf = J("outputs/api/performance.json")
seg = J("outputs/metrics/segmentation.json")
opp = J("outputs/metrics/opportunityEngine.json")
surv = J("outputs/metrics/survival.json")
markets = J("outputs/api/markets.json")

data = {}
data["kpis"] = {
    "rawRows": raw["rows"], "rowsBySheet": raw["rowsBySheet"], "rawMissing": raw["missing"],
    "rawCustomerMissingPct": raw["missingPct"]["customerId"], "rawExactDuplicates": raw["exactDuplicateRows"],
    "salesLines": clean["salesLines"], "returnLines": clean["returnLines"], "orders": clean["orders"],
    "customers": clean["customers"], "products": clean["products"], "countries": clean["countries"],
    "netRevenue": clean["netSalesRevenue"], "identifiedRevenueShare": clean["identifiedCustomerRevenueShare"],
    "dateMin": clean["dateMin"], "dateMax": clean["dateMax"],
    "medianOrderValue": edaRev["medianOrderValue"], "meanOrderValue": edaRev["meanOrderValue"],
    "ukRevenueShare": edaRev["ukRevenueShare"], "exportRevenueShare": overview["kpis"]["exportRevenueShare"],
    "concentration": edaRev["concentration"],
    "repeatCustomerShare": edaCust["repeatCustomerShare"], "medianIntervalDays": edaCust["medianIntervalDays"],
    "p75IntervalDays": edaCust["p75IntervalDays"], "p90IntervalDays": edaCust["p90IntervalDays"],
    "shareWithin60Days": edaCust["shareWithin60Days"], "medianOrders": edaCust["medianOrders"],
    "medianSpend": edaCust["medianSpend"], "meanSpend": edaCust["meanSpend"],
    "medianMonth1Retention": edaCust["medianMonth1Retention"],
    "productsFor80Pct": edaProd["productsFor80PctRevenue"], "shareProductsFor80Pct": edaProd["shareOfProductsFor80PctRevenue"],
    "medianBasketItems": edaProd["medianBasketItems"], "tradingDays": edaTime["tradingDays"],
    "saturdayOrders": edaTime["saturdayOrders"], "quantityOutlierLines": clean["quantityOutlierLines"],
}

data["cleaning"] = [{"step": r["step"], "decision": r["decision"], "rowsAffected": int(r["rowsAffected"]),
                     "rowsRemaining": int(r["rowsRemaining"]), "revenue": f(r["lineRevenueAffected"])}
                    for r in C("outputs/tables/cleaning_log.csv")]
data["validation"] = J("outputs/metrics/dataValidation.json")

data["monthly"] = [{"month": r["invoiceMonth"][:7], "revenue": f(r["revenue"]), "orders": int(r["invoices"]),
                    "medianOrder": f(r["customerOrderValueMedian"]), "activeCustomers": int(r["activeCustomers"]),
                    "partial": r["isPartial"] == "True"} for r in C("outputs/tables/eda_monthly_revenue.csv")]
data["countryRevenue"] = [{"country": r["countryName"], "revenue": f(r["revenue"]), "share": f(r["share"])}
                          for r in C("outputs/tables/eda_revenue_by_country.csv")][:12]
data["categoryShares"] = edaProd["categoryShare"]
data["categoryPeakIndex"] = edaProd.get("categoryPeakIndex")
data["categoryPeakMonth"] = edaProd.get("categoryPeakMonth")
data["topProducts"] = [{"code": r["stockCode"], "description": r["description"], "category": r["category"],
                        "revenue": f(r["revenue"]), "customers": int(r["customers"])}
                       for r in C("outputs/tables/eda_product_summary_top500.csv")][:10]
data["weekday"] = edaTime["medianOrderValueByWeekday"]

# Segmentation
data["rfmSegments"] = [{"segment": r["rfmSegment"], "customers": int(r["customers"]), "revenue": f(r["revenue"]),
                        "medianRecency": f(r["medianRecency"]), "medianFrequency": f(r["medianFrequency"])}
                       for r in C("outputs/tables/seg_rfm_summary.csv")]
data["kmeansSelection"] = [{k: f(v) for k, v in r.items()} for r in C("outputs/tables/seg_kmeans_selection.csv")]
data["segProfiles"] = seg["profiles"]
data["segComparison"] = seg["comparison"]
data["pcaVariance"] = seg["pcaExplainedVariance"]
pts = []
for r in C("data_samples/customer_segments_sample.csv"):
    pts.append({"pc1": round(f(r["pc1"]), 3), "pc2": round(f(r["pc2"]), 3), "cluster": int(r["cluster"]),
                "rfm": r["rfmSegment"], "monetary": round(f(r["monetary"]), 2), "frequency": f(r["frequency"]),
                "recency": round(f(r["recencyDays"]), 1), "country": r["country"]})
data["pcaSample"] = pts

# Repeat purchase
rp = perf["repeatPurchase"]
data["repeat"] = {"splitSizes": rp["splitSizes"], "positiveRates": rp["positiveRates"],
                  "models": [{k: m[k] for k in ("model", "label", "rocAuc", "rocAucCiLow", "rocAucCiHigh", "prAuc",
                              "prAucCiLow", "prAucCiHigh", "precisionAt100", "precisionAt500", "brier", "f1")}
                             for m in rp["models"]],
                  "confusion": {k: rp["models"][0][k] for k in ("cm_tn", "cm_fp", "cm_fn", "cm_tp", "threshold")},
                  "featureImportance": [{"feature": r["feature"], "importance": f(r["importance"]), "std": f(r["std"]),
                                         "lasso": f(r["lassoCoefficient"])}
                                        for r in C("outputs/tables/pred_feature_importance.csv")][:10]}
cv = perf["customerValue"]
data["value"] = {"models": [{k: m[k] for k in ("model", "label", "mae", "maeCiLow", "maeCiHigh", "valueWeightedMae",
                                               "top10RevenueCapture", "spearman", "totalBias", "rmse")} for m in cv["models"]]}
frame = C("data_samples/customer_opportunity_frame_sample.csv")
data["oppFrameSample"] = [{"id": f"S{i+1:03d}", "country": r["country"], "recency": round(f(r["recencyDays"]), 1),
                           "frequency": f(r["frequency"]), "monetary": round(f(r["monetary"]), 2),
                           "prob": round(f(r["purchaseProbability"]), 4), "predictedSpend": round(f(r["predictedSpend"]), 2),
                           "spendLow80": round(f(r["spendLow80"]), 2), "spendHigh80": round(f(r["spendHigh80"]), 2),
                           "pctSpend": round(f(r["pctSpend"]), 4), "pctHistorical": round(f(r["pctHistorical"]), 4),
                           "engineScore": round(f(r["engineScore"]), 2), "segment": r["segmentName"], "rfm": r["rfmSegment"],
                           "explanation": r["explanation"]} for i, r in enumerate(frame)]
data["survival"] = {"customers": surv["customers"], "events": surv["events"], "censored": surv["censored"],
                    "medianDays": surv["kaplanMeier"]["overallMedianDays"],
                    "within90": surv["kaplanMeier"]["secondOrderWithin90Days"],
                    "within180": surv["kaplanMeier"]["secondOrderWithin180Days"],
                    "logrank": {k: surv["kaplanMeier"][k] for k in ("valueTercile", "isUk", "acquiredInAutumn")},
                    "holdoutConcordance": surv["cox"]["holdoutConcordance"], "cox": surv["cox"]["coefficients"]}

# Products
rules = C("outputs/tables/rec_association_rules_top500.csv")
pairs = {}
for r in rules:
    key = tuple(sorted([r["antecedent"], r["consequent"]]))
    cur = pairs.get(key)
    rec = {"a": r["antecedent"], "b": r["consequent"], "aName": r["antecedentDescription"], "bName": r["consequentDescription"],
           "count": int(float(r["pairCount"])), "support": f(r["support"]), "confidence": f(r["confidence"]), "lift": f(r["lift"])}
    if cur is None:
        pairs[key] = {**rec, "reverseConfidence": None}
    else:
        cur["reverseConfidence"] = rec["confidence"]
edges = sorted(pairs.values(), key=lambda e: -e["count"])[:140]
names = {}
for e in edges:
    names[e["a"]] = e["aName"]; names[e["b"]] = e["bName"]
# connected components -> family id
parent = {k: k for k in names}
def find(x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]; x = parent[x]
    return x
for e in edges:
    parent[find(e["a"])] = find(e["b"])
comps = defaultdict(list)
for k in names:
    comps[find(k)].append(k)
compOrder = sorted(comps, key=lambda c: -len(comps[c]))
fam = {k: i for i, c in enumerate(compOrder) for k in comps[c]}
data["network"] = {"nodes": [{"id": k, "name": names[k], "family": fam[k]} for k in names], "edges": edges,
                   "basketCount": round(edges[0]["count"] / edges[0]["support"]),
                   "note": "Strongest 140 product pairs by co-occurring basket count among the top-500 rules by lift (rules need >= 30 shared baskets)."}
data["topLiftPairsEda"] = edaProd["topLiftPairs"][:5]
rec = perf["recommendations"]
data["recs"] = {"models": [{k: m.get(k) for k in ("method", "label", "hitRateAt10", "hitRateAt10CiLow", "hitRateAt10CiHigh",
                                                  "ndcgAt10", "precisionAt10", "recallAt10", "catalogCoverage")} for m in rec["models"]],
                "catalogItems": rec["catalogItems"], "customersWithNewPurchases": rec["customersWithNewPurchases"],
                "candidateRecall": rec["candidateRecall"], "coldStart": rec["coldStart"], "testCutoff": rec["testCutoff"],
                "rerankerImportance": [{"feature": r["feature"], "importance": f(r["importance"])}
                                       for r in C("outputs/tables/rec_reranker_importance.csv")]}

# Markets
mk = []
for m in markets:
    mk.append({k: m.get(k) for k in ("countryCode", "countryName", "region", "geometry", "revenue", "revenueShare", "customers",
                                     "orders", "avgOrderValue", "repeatRate", "repeatRateInterval", "forecastNextQuarter",
                                     "forecastInterval", "marketScore", "marketCluster", "context", "topCategories", "dataQuality")})
    mk[-1]["geometry"] = m["geometry"]["coordinates"] if m.get("geometry") else None
    mk[-1]["opportunityCount"] = len(m.get("opportunityIds") or [])
fc = {r["countryName"]: r for r in C("data_samples/market_scores_full.csv")}
for m in mk:
    r = fc.get(m["countryName"])
    m["sameSeasonLastYear"] = f(r["sameSeasonLastYearRevenue"]) if r else None
    m["growthVsLastYear"] = f(r["growthVsLastYear"]) if r else None
data["markets"] = mk
details = J("outputs/api/marketDetails.json")
data["marketMonthly"] = {k: details[k]["monthlyRevenue"] for k in ("DEU", "FRA", "NLD", "CHE") if k in details}
data["marketCategoryIndex"] = {k: details[k]["categoryPreferenceIndex"] for k in ("DEU", "FRA", "NLD", "CHE") if k in details}

# Ablations
data["marketAblation"] = [{"label": r["label"], "maeLog": f(r["maeLog"]), "ciLow": f(r["maeLogCiLow"]), "ciHigh": f(r["maeLogCiHigh"]),
                           "maePounds": f(r.get("maePounds")), "diff": f(r.get("diffVsTransactionOnly")),
                           "diffLow": f(r.get("diffCiLow")), "diffHigh": f(r.get("diffCiHigh")),
                           "p": f(r.get("wilcoxonPVsTransactionOnly"))} for r in C("outputs/tables/geo_external_ablation.csv")]
data["customerAblation"] = [{"experiment": r["experiment"], "task": r["task"], "model": r["model"], "features": int(r["features"]),
                             "rocAuc": f(r["rocAuc"]), "prAuc": f(r["prAuc"]), "mae": f(r["mae"]), "delta": f(r["deltaPrimary"]),
                             "deltaLow": f(r["deltaCiLow"]), "deltaHigh": f(r["deltaCiHigh"]), "p": f(r["pValue"])}
                            for r in C("outputs/tables/exp_customer_ablation.csv")]
data["experimentDefs"] = perf["experiments"]["definitions"]

# Opportunity engine
data["engine"] = {k: opp[k] for k in ("backtestCutoff", "backtestCustomers", "weights", "rankingComparison", "engineVsRfm",
                                      "retentionBacktest", "sensitivity", "opportunityCounts", "confidenceCounts", "evidenceTypeCounts")}
data["sensitivityScenarios"] = [{"scenario": r["scenario"], "capture250": f(r["revenueCaptureAt250"]), "jaccard": f(r["top100Jaccard"])}
                                for r in C("outputs/tables/opp_sensitivity.csv")]
data["headlineFindings"] = overview["headlineFindings"]
data["meta"] = J("outputs/api/meta.json")
geo = J("outputs/api/marketsGeo.json")
data["geoFeatureCHE"] = next(f for f in geo["features"] if f["properties"]["countryCode"] == "CHE")
data["geoFeatureCount"] = len(geo["features"])
data["sampleLines"] = [{"invoice": r["invoice"], "date": r["invoiceDate"][:10], "description": r["description"], "quantity": int(r["quantity"]),
                        "price": f(r["price"]), "country": r["countryName"]} for r in C("data_samples/clean_sales_lines_sample.csv")[:16]]

json.dump(data, open(out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print("wrote", out, os.path.getsize(out), "bytes")
