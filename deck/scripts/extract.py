# Build the presentation's data module from the Terrata Business Intelligence Engine outputs.
# Usage: <engine>/.venv python -I extract.py <engine_dir> <out_json>. Every number in the deck comes from this file.

import csv
import json
import os
import sys
from collections import defaultdict

import pandas as pd

ctx, out = sys.argv[1], sys.argv[2]
SEED = 571


def P(*parts):
    return os.path.join(ctx, *parts)


def J(*parts):
    return json.load(open(P(*parts), encoding="utf-8"))


def C(*parts):
    return list(csv.DictReader(open(P(*parts), encoding="utf-8")))


def f(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def frame(name):
    return pd.read_pickle(P("data", "features", f"{name}.pkl"))


overview = J("outputs/api/overview.json")
clean = J("outputs/metrics/cleaningSummary.json")
raw = J("outputs/metrics/rawProfile.json")
edaRev = J("outputs/metrics/edaRevenue.json")
edaCust = J("outputs/metrics/edaCustomers.json")
edaProd = J("outputs/metrics/edaProducts.json")
edaTime = J("outputs/metrics/edaTime.json")
edaGeo = J("outputs/metrics/edaGeography.json")
tests = J("outputs/metrics/statisticalTests.json")["tests"]
perf = J("outputs/api/performance.json")
seg = J("outputs/metrics/segmentation.json")
opp = J("outputs/metrics/opportunityEngine.json")
surv = J("outputs/metrics/survival.json")
markets = J("outputs/api/markets.json")
coverage = J("outputs/metrics/externalDataCoverage.json")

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
    "ukMedianOrderValue": edaGeo["ukMedianOrderValue"], "exportMedianOrderValue": edaGeo["exportMedianOrderValue"],
    "seasonalPeakIndex": edaProd["categoryPeakIndex"]["seasonal"],
    "comtradeReporters": coverage["comtrade"]["reportersWithData"],
}
data["tests"] = [{k: t[k] for k in ("id", "question", "test", "pHolm", "effect", "rejectAt05Holm")} for t in tests]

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
data["topProducts"] = [{"code": r["stockCode"], "description": r["description"], "category": r["category"],
                        "revenue": f(r["revenue"]), "customers": int(r["customers"])}
                       for r in C("outputs/tables/eda_product_summary_top500.csv")][:10]

# Segmentation
data["rfmSegments"] = [{"segment": r["rfmSegment"], "customers": int(r["customers"]), "revenue": f(r["revenue"]),
                        "medianRecency": f(r["medianRecency"]), "medianFrequency": f(r["medianFrequency"])}
                       for r in C("outputs/tables/seg_rfm_summary.csv")]
data["segProfiles"] = seg["profiles"]
data["segComparison"] = seg["comparison"]
data["pcaVariance"] = seg["pcaExplainedVariance"]
segments = frame("customerSegments").sample(300, random_state=SEED)
data["pcaSample"] = [{"pc1": round(float(r.pc1), 3), "pc2": round(float(r.pc2), 3), "cluster": int(r.cluster), "rfm": r.rfmSegment,
                      "monetary": round(float(r.monetary), 2), "frequency": float(r.frequency), "recency": round(float(r.recencyDays), 1),
                      "country": r.country} for r in segments.itertuples()]

# Repeat purchase
rp = perf["repeatPurchase"]
data["repeat"] = {"bestModel": rp["bestModel"], "splitSizes": rp["splitSizes"], "positiveRates": rp["positiveRates"],
                  "models": [{k: m[k] for k in ("model", "label", "rocAuc", "rocAucCiLow", "rocAucCiHigh", "prAuc",
                              "prAucCiLow", "prAucCiHigh", "precisionAt100", "precisionAt500", "brier", "f1")}
                             for m in rp["models"]],
                  "featureImportance": [{"feature": r["feature"], "importance": f(r["importance"]), "std": f(r["std"])}
                                        for r in C("outputs/tables/pred_feature_importance.csv")][:10]}
cv = perf["customerValue"]
data["value"] = {"bestModel": cv["bestModel"], "models": [{k: m[k] for k in ("model", "label", "mae", "maeCiLow", "maeCiHigh", "valueWeightedMae",
                                               "top10RevenueCapture", "spearman", "totalBias", "rmse")} for m in cv["models"]]}

# Two contrasting customers: a frequent recent buyer and a once-loyal account gone quiet
opportunityFrame = frame("customerOpportunityFrame")
active = opportunityFrame.loc[(opportunityFrame["recencyDays"] <= 10) & (opportunityFrame["frequency"].between(12, 25))].nlargest(1, "predictedSpend")
quiet = opportunityFrame.loc[(opportunityFrame["recencyDays"] >= 300) & (opportunityFrame["frequency"] >= 10)].nlargest(1, "monetary")
picks = opportunityFrame.loc[opportunityFrame["engineScore"].rank(pct=True).sub(0.5).abs().nsmallest(1).index]
low = opportunityFrame.loc[opportunityFrame["engineScore"].rank(pct=True).sub(0.15).abs().nsmallest(1).index]


def customerRow(label, row):
    return {"id": label, "country": row.country, "recency": round(float(row.recencyDays), 1), "frequency": float(row.frequency),
            "monetary": round(float(row.monetary), 2), "prob": round(float(row.purchaseProbability), 4), "predictedSpend": round(float(row.predictedSpend), 2),
            "spendLow80": round(float(row.spendLow80), 2), "spendHigh80": round(float(row.spendHigh80), 2), "pctSpend": round(float(row.pctSpend), 4),
            "pctHistorical": round(float(row.pctHistorical), 4), "engineScore": round(float(row.engineScore), 2), "segment": row.segmentName,
            "rfm": row.rfmSegment}


data["customers"] = {"active": customerRow("A", next(active.itertuples())), "quiet": customerRow("B", next(quiet.itertuples())),
                     "middle": customerRow("C", next(picks.itertuples())), "low": customerRow("D", next(low.itertuples()))}
data["survival"] = {"customers": surv["customers"], "events": surv["events"], "censored": surv["censored"],
                    "medianDays": surv["kaplanMeier"]["overallMedianDays"],
                    "within90": surv["kaplanMeier"]["secondOrderWithin90Days"],
                    "within180": surv["kaplanMeier"]["secondOrderWithin180Days"],
                    "logrank": {k: surv["kaplanMeier"][k] for k in ("valueTercile", "isUk", "acquiredInAutumn")},
                    "holdoutConcordance": surv["cox"]["holdoutConcordance"]}
km = surv["kaplanMeier"].get("curves")
if km:
    data["survival"]["curves"] = km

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
    names[e["a"]] = e["aName"]
    names[e["b"]] = e["bName"]
parent = {k: k for k in names}


def find(x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


for e in edges:
    parent[find(e["a"])] = find(e["b"])
comps = defaultdict(list)
for k in names:
    comps[find(k)].append(k)
compOrder = sorted(comps, key=lambda c: -len(comps[c]))
fam = {k: i for i, c in enumerate(compOrder) for k in comps[c]}
data["network"] = {"nodes": [{"id": k, "name": names[k], "family": fam[k]} for k in names], "edges": edges,
                   "basketCount": round(edges[0]["count"] / edges[0]["support"])}
data["topLiftPairsEda"] = edaProd["topLiftPairs"][:5]
rec = perf["recommendations"]
data["recs"] = {"models": [{k: m.get(k) for k in ("method", "label", "hitRateAt10", "hitRateAt10CiLow", "hitRateAt10CiHigh",
                                                  "ndcgAt10", "precisionAt10", "recallAt10", "catalogCoverage")} for m in rec["models"]],
                "catalogItems": rec["catalogItems"], "customersWithNewPurchases": rec["customersWithNewPurchases"],
                "candidateRecall": rec["candidateRecall"], "coldStart": rec["coldStart"], "testCutoff": rec["testCutoff"]}

# Markets
mk = []
for m in markets:
    mk.append({k: m.get(k) for k in ("countryCode", "countryName", "region", "revenue", "revenueShare", "customers",
                                     "orders", "avgOrderValue", "repeatRate", "repeatRateInterval", "forecastNextQuarter",
                                     "forecastInterval", "marketScore", "marketCluster", "context", "topCategories", "dataQuality")})
    mk[-1]["geometry"] = m["geometry"]["coordinates"] if m.get("geometry") else None
    mk[-1]["opportunityCount"] = len(m.get("opportunityIds") or [])
scores = frame("marketScores")
for m in mk:
    if m["countryCode"] in scores.index:
        row = scores.loc[m["countryCode"]]
        m["sameSeasonLastYear"] = f(row["sameSeasonLastYearRevenue"])
        m["growthVsLastYear"] = f(row["growthVsLastYear"])
    else:
        m["sameSeasonLastYear"] = m["growthVsLastYear"] = None
data["markets"] = mk

# Ablations
data["marketAblation"] = [{"label": r["label"], "maeLog": f(r["maeLog"]), "ciLow": f(r["maeLogCiLow"]), "ciHigh": f(r["maeLogCiHigh"]),
                           "diff": f(r.get("diffVsTransactionOnly")), "diffLow": f(r.get("diffCiLow")), "diffHigh": f(r.get("diffCiHigh")),
                           "p": f(r.get("wilcoxonPVsTransactionOnly"))} for r in C("outputs/tables/geo_external_ablation.csv")]
data["customerAblation"] = [{"experiment": r["experiment"], "task": r["task"], "model": r["model"], "features": int(r["features"]),
                             "rocAuc": f(r["rocAuc"]), "prAuc": f(r["prAuc"]), "mae": f(r["mae"]), "delta": f(r["deltaPrimary"]),
                             "deltaLow": f(r["deltaCiLow"]), "deltaHigh": f(r["deltaCiHigh"]), "p": f(r["pValue"])}
                            for r in C("outputs/tables/exp_customer_ablation.csv")]

# Opportunity engine
data["engine"] = {k: opp[k] for k in ("backtestCutoff", "backtestCustomers", "weights", "rankingComparison", "engineVsRfm",
                                      "retentionBacktest", "sensitivity", "opportunityCounts", "confidenceCounts", "evidenceTypeCounts")}
data["engine"]["sensitivityScenarios"] = len(C("outputs/tables/opp_sensitivity.csv"))
data["meta"] = J("outputs/api/meta.json")
geo = J("outputs/api/marketsGeo.json")
data["geoFeatureCHE"] = next(feat for feat in geo["features"] if feat["properties"]["countryCode"] == "CHE")
data["geoFeatureCount"] = len(geo["features"])
salesLines = pd.read_pickle(P("data", "processed", "salesLines.pkl"))
data["sampleLines"] = [{"invoice": r.invoice, "date": r.invoiceDate.strftime("%Y-%m-%d"), "description": r.description, "quantity": int(r.quantity),
                        "price": round(float(r.price), 2), "country": r.countryName}
                       for r in salesLines.sample(16, random_state=SEED).sort_values("invoiceDate").itertuples()]

# Four real opportunities, verbatim from the engine output
opportunities = J("outputs/api/opportunities.json")


def example(kind, title):
    o = next(x for x in opportunities if x["type"] == kind)
    return {"type": kind, "typeLabel": title, "title": o["title"], "score": o["score"]["value"], "confidence": o["confidence"]["label"],
            "evidenceType": o["evidenceType"], "explanation": o["explanation"], "action": o["suggestedAction"], "uncertainty": o["uncertainty"],
            "limits": " ".join(o["limitations"][:2]),
            "components": [{"name": c["name"], "weight": c["weight"], "value": c["value"], "contribution": c["contribution"], "raw": c.get("rawValue"),
                            "rawUnit": c.get("rawUnit")} for c in o["score"]["components"]],
            "evidence": [{"label": e["label"], "value": e["value"], "unit": e.get("unit")} for e in o["evidence"][:4]],
            "predicted": o["predictedOutcome"]}


data["examples"] = [example("customer_growth", "Customer growth"), example("customer_retention", "Customer retention"),
                    example("cross_sell", "Cross-sell"), example("market_growth", "Market expansion")]

# Enrichment layer
fx = J("outputs/metrics/enrichmentFx.json")
calendar = J("outputs/metrics/enrichmentCalendar.json")
weather = J("outputs/metrics/enrichmentWeather.json")
nowcast = J("outputs/metrics/enrichmentNowcast.json")
semantics = J("outputs/metrics/enrichmentSemantics.json")
playbook = J("outputs/metrics/enrichmentPlaybook.json")
fxDaily = pd.read_csv(P("data", "external", "fredDexusuk.csv"))
fxDaily.columns = ["date", "rate"]
fxDaily["rate"] = pd.to_numeric(fxDaily["rate"], errors="coerce")
fxDaily = fxDaily.dropna()
fxDaily = fxDaily.loc[(fxDaily["date"] >= "2009-12-01") & (fxDaily["date"] <= "2011-12-09")]
data["fx"] = {"bridge": fx["bridge"], "elasticity": fx["elasticity"], "binned": fx["binnedScatter"], "monthly": fx["monthly"],
              "fixedRate": fx["fixedRate"], "crossCheck": fx["crossCheck"],
              "tailwinds": [t for t in fx["tailwinds"]][:14],
              "daily": [{"date": r.date, "rate": round(float(r.rate), 4)} for r in fxDaily.iloc[::3].itertuples()]}
data["calendar"] = {k: calendar[k] for k in ("holidayRows", "holidayMarkets", "ukEvents", "exportEvents", "ukEventStudy", "exportEventStudy", "christmasWindows")}
holidayCache = J("data/external/publicHolidays.json")
data["calendar"]["ukHolidays"] = sorted({e["date"]: e["name"] for key in ("GBR:2010", "GBR:2011") for e in holidayCache.get(key, []) if e.get("global", True)}.items())
data["weather"] = {k: weather[k] for k in ("weeks", "anomalySd", "totalDemand", "categories", "productsTested", "productsSignificant", "coldProducts", "warmProducts", "weekly")}
data["nowcast"] = {scope: {"rows": nowcast[scope]["evaluation"]["rows"], "testDays": nowcast[scope]["evaluation"]["testDays"],
                           "holidayDays": nowcast[scope]["evaluation"]["holidayDays"], "meanDailyOrders": nowcast[scope]["evaluation"]["meanDailyOrders"],
                           "sample": nowcast[scope]["sample"]} for scope in ("uk", "exports")}
data["semantics"] = {k: semantics[k] for k in ("products", "themes", "coherence", "coldStart", "momentum", "marketLift", "discountLadder", "map")}
data["playbook"] = playbook["markets"][:12]
data["sources"] = {"holidayRows": calendar["holidayRows"], "holidayMarkets": calendar["holidayMarkets"], "weatherWeeks": weather["weeks"],
                   "fxDays": int(len(fxDaily)), "confidenceMarkets": int(pd.read_csv(P("data", "external", "oecdConsumerConfidence.csv"))["REF_AREA"].nunique()),
                   "semanticProducts": semantics["products"]}

# Analytical grains: what one row means at each stage
panel = frame("marketPanel")
snapshots = frame("repeatPurchase_train")
data["grains"] = {"rawRows": raw["rows"], "salesLines": clean["salesLines"], "orders": clean["orders"], "customers": clean["customers"],
                  "customerSnapshots": int(sum(perf["repeatPurchase"]["splitSizes"].values())), "snapshotSplits": perf["repeatPurchase"]["splitSizes"],
                  "rulePairs": len(rules), "products": clean["products"], "countryQuarters": int(len(panel)), "panelCountries": int(panel["iso3"].nunique()),
                  "panelPeriods": int(panel["period"].nunique()), "nowcastDays": nowcast["uk"]["evaluation"]["testDays"],
                  "customerFeatureColumns": [c for c in snapshots.columns if c not in ("customerId", "country", "iso3", "cutoff", "futureOrders", "futureRevenue", "purchased", "split")],
                  "panelColumns": [c for c in panel.columns if c not in ("iso3", "period", "periodStart", "targetPeriodStart")]}

# Generalization beyond the dataset: unseen countries, two other businesses, and catalogue semantics
gen = J("outputs/metrics/generalization.json")
worldScores = pd.read_csv(P("outputs", "tables", "gen_world_scores.csv"))
unseen = worldScores.loc[worldScores["present"] == 0].sort_values("presenceProbability", ascending=False)
data["gen"] = {k: gen[k] for k in ("presence", "loco", "gravity", "world", "customerTransfer", "businessProfiles", "repeatTransfer", "brazilGravity", "semantics", "theories")}
data["gen"]["unseenTop"] = [{"iso3": r.iso3, "name": r.name, "p": round(float(r.presenceProbability), 3), "extrapolation": bool(r.extrapolation),
                             "nearest": r.nearestMarket, "ukGiftExports": None if pd.isna(r.ukGiftExports) else float(r.ukGiftExports)} for r in unseen.head(12).itertuples()]
data["gen"]["customersByCountry"] = C("outputs", "tables", "gen_customer_transfer.csv")

json.dump(data, open(out, "w", encoding="utf-8"), indent=1, ensure_ascii=False, default=str)
print("wrote", out, os.path.getsize(out), "bytes")
