# Runs every generalization experiment (models in R/generalization.R), saves its tables and metrics, and writes reports/15_generalization.md.

from __future__ import annotations

import json

import pandas as pd

from opportunityEngine.config import REPO_ROOT, saveJson, saveTable
from opportunityEngine.generalization import businessTransfer, countryTransfer
from opportunityEngine.rModels import R_INPUTS, result, resultFrame, runR, writeFeatureGroups, writeInput


def pct(value: float, digits: int = 1) -> str:
    return f"{100 * value:.{digits}f}%"


def bestRow(table: pd.DataFrame, target: str) -> pd.Series:
    return table.loc[(table["target"] == target) & (table["model"] != "naive mean")].sort_values("mae").iloc[0]


def summarize(country: dict, business: dict) -> dict:
    loco = country["loco"]
    naive = loco.loc[loco["model"] == "naive mean"].set_index("target")["mae"]
    locoSummary = {}
    for target in ["logRevenue", "logCustomers", "repeatRate", "logMedianOrderValue"]:
        best = bestRow(loco, target)
        locoSummary[target] = {"bestModel": best["model"], "bestTheory": best["theory"], "mae": best["mae"], "naiveMae": float(naive[target]),
                               "spearman": best["spearman"], "diff": best["maeDiffVsNaive"], "ciLow": best["diffCiLow"], "ciHigh": best["diffCiHigh"],
                               "beatsNaive": bool(best["beatsNaive"]), "countries": int(best["countries"])}
    presence = country["presence"]
    repeat = business["repeat"]
    return {
        "presence": {"best": presence.iloc[0].to_dict(), "distanceOnly": presence.loc[presence["theory"] == "distance"].iloc[0].to_dict(),
                     "table": presence.to_dict("records")},
        "loco": locoSummary,
        "gravity": country["gravity"],
        "world": country["worldSummary"],
        "customerTransfer": country["customerSummary"],
        "businessProfiles": business["profiles"],
        "repeatTransfer": repeat.to_dict("records"),
        "brazilGravity": business["brazilGravity"],
        "semantics": business["semantics"],
        "theories": countryTransfer.THEORY_NOTES,
    }


def auc(repeat: pd.DataFrame, business: str, method: str, variant: str = "raw features") -> float:
    row = repeat.loc[(repeat["business"] == business) & (repeat["method"] == method) & (repeat["variant"] == variant)]
    return float(row["rocAuc"].iloc[0])


def writeReport(summary: dict, business: dict) -> None:
    p, loco, world, cust = summary["presence"], summary["loco"], summary["world"], summary["customerTransfer"]
    rev, bg, sem = loco["logRevenue"], summary["brazilGravity"], summary["semantics"]
    repeat = business["repeat"]
    olist, cdnow = "Olist marketplace (Brazil)", "CDNOW music (US)"
    check = world["exportCheck"]
    lines = [
        "# 15 · Generalization: unseen countries, other businesses, other catalogues",
        "",
        "## What was hoped for",
        "",
        "The long-term aim is Terrata: business intelligence for any business, anywhere, built from its own sales plus public context. That needs models that work beyond the one UK wholesaler studied here: for countries it never sold to, for other businesses, and for other product catalogues. This report tests each of those directly. Every test is held out: a country, state, or business is scored only by a model that never saw it.",
        "",
        "## 1. Which countries become markets at all",
        "",
        f"All {p['best']['countries']} World Bank countries with complete 2010 context were labelled by whether the retailer ever sold there ({p['best']['positives']} did). Logistic models built on trade theories were scored with repeated stratified 5-fold cross-validation.",
        "",
        "| Theory | ROC-AUC | PR-AUC |",
        "|---|---|---|",
        *[f"| {r['model']} | {r['rocAuc']:.3f} (±{r['rocAucSd']:.3f}) | {r['prAuc']:.3f} |" for r in p["table"]],
        "",
        f"Base rate: {pct(p['best']['baseRate'])}. Distance alone reaches {p['distanceOnly']['rocAuc']:.3f}; adding market size and income (gravity) lifts it to about 0.95. Whether a country buys from a UK gift wholesaler is highly predictable from public statistics.",
        "",
        "## 2. Leave-one-country-out: how much, and how they buy",
        "",
        "Among countries that did buy, each was predicted from all the others (one fold per country), comparing five model families on six theory blocks against the mean of the other countries.",
        "",
        "| Target | Countries | Best model | MAE | Naive MAE | Difference (95% CI) | Spearman |",
        "|---|---|---|---|---|---|---|",
        *[f"| {t} | {v['countries']} | {v['bestModel']} · {v['bestTheory']} | {v['mae']:.3f} | {v['naiveMae']:.3f} | {v['diff']:+.3f} ({v['ciLow']:+.3f} to {v['ciHigh']:+.3f}) | {v['spearman']:.2f} |" for t, v in loco.items()],
        "",
        f"Market **size** generalizes: log revenue error falls from {rev['naiveMae']:.2f} to {rev['mae']:.2f}, an interval that excludes zero. Customer **behaviour** does not: repeat rate and median order value in an unseen country are predicted no better than the average of other countries. Context says where demand is, not how buyers there behave.",
        "",
        f"Gravity OLS on the {summary['gravity']['n']} markets: R² {summary['gravity']['rSquared']:.2f}.",
        "",
        "## 3. Countries outside the dataset",
        "",
        f"The best presence model ({world['presenceModel']}) and size model ({world['sizeModel']}) scored all {world['scoredCountries']} countries, {world['unseenCountries']} of which never appear in the transactions. {world['unseenInDomain']} of those lie within the range of the training markets; the rest are flagged as extrapolation (nearest training market farther than the 95th percentile of training-market spacing).",
        "",
        f"There is no ground truth for a market the retailer never served, so the scores were checked against an independent signal: the UK's actual 2010 exports of gift and homeware goods (UN Comtrade, HS chapters 39, 42, 48, 63, 69, 70, 83, 94, 95) to each unseen country. Spearman correlation with predicted presence: {check['spearmanPresence']:.2f}; with expected revenue: {check['spearmanExpectedRevenue']:.2f} ({check['countries']} countries); distance alone: {check['spearmanDistanceOnly']:.2f}. For markets the retailer did serve, its revenue and UK exports correlate at {check['seenCountriesRevenueVsExports']:.2f}, so the proxy is reasonable.",
        "",
        "Highest expected revenue among unseen countries (presence probability in brackets): " + ", ".join(f"{r['name']} ({r['presenceProbability']:.2f}{', extrapolation' if r['extrapolation'] else ''})" for r in world["topUnseen"][:8]) + ".",
        "",
        "These are hypotheses, not forecasts: a high score can mean an untapped market or a reason the retailer stayed out (regulation, shipping, language) that the features cannot see.",
        "",
        "## 4. Do customer models travel between countries?",
        "",
        f"A repeat-purchase model trained only on UK customers scored {cust['exportTestRows']} export customer snapshots in {cust['exportCountries']} countries: ROC-AUC {cust['aucUkOnlyOnExports']:.3f}, against {cust['aucUkOnlyOnUk']:.3f} on UK customers, {cust['aucPooledOnExports']:.3f} for a model that also saw export customers, and {cust['aucRfmOnExports']:.3f} for the RFM rule. Buying rhythm transfers across countries almost unchanged, but on foreign customers no learned model beats RFM.",
        "",
        "## 5. A second and third business",
        "",
        "The same eight portable features (recency, frequency, monetary, tenure, average order value, mean interval, recent orders, recent spend) were built for Olist, a Brazilian marketplace, and CDNOW, a US music retailer, with time-split train and test cutoffs and the same 60-day target.",
        "",
        "| Business | Customers | Repeat customers | Test base rate | UK model, zero-shot | UK model, percentile features | Own model | RFM rule |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name in [olist, cdnow]:
        prof = summary["businessProfiles"][name]
        base = repeat.loc[repeat["business"] == name, "baseRate"].iloc[0]
        lines.append(f"| {name} | {prof['customers']:,} | {pct(prof['repeatCustomerShare'])} | {pct(base, 2)} | {auc(repeat, name, 'UK-trained model (zero-shot)'):.3f} | "
                     f"{auc(repeat, name, 'UK-trained model (zero-shot)', 'within-business percentiles'):.3f} | {auc(repeat, name, 'model trained on this business'):.3f} | {auc(repeat, name, 'RFM rank rule'):.3f} |")
    lines += [
        "",
        "CDNOW: the UK model works on a different business, country, decade, and product type, and expressing features as within-business percentiles closes most of the gap to a model trained on CDNOW itself. Olist: almost nobody buys twice (3% of customers ever repeat), so there is little behaviour to predict and every method is weak. RFM is the most portable method of all.",
        "",
        "## 6. Gravity inside Brazil",
        "",
        f"Olist revenue by the {bg['states']} Brazilian states, against 2017 IBGE population and GDP per capita and distance from {bg['hubState']} (where {pct(bg['hubSellerRevenueShare'], 0)} of seller revenue originates): R² {bg['rSquared']:.2f}; leave-one-state-out MAE {bg['loso']['OLS gravity']['mae']:.2f} against {bg['loso']['naive mean']['mae']:.2f} for the mean. Distance decays demand here too. Applying the UK wholesaler's country elasticities unchanged ranks the states at Spearman {bg['ukElasticitiesSpearman']:.2f}, but population alone reaches {bg['populationOnlySpearman']:.2f}: the theory transfers, the fitted numbers do not add anything.",
        "",
        "## 7. Product semantics across businesses",
        "",
        f"The UK keyword taxonomy describes {pct(sem['ukMappedRevenueShare'], 0)} of the wholesaler's own revenue but only {sem['mappedCategories']} of {sem['olistCategories']} Olist categories ({pct(sem['mappedRevenueShare'], 0)} of revenue). A looser stem match over UK description words maps {sem['fuzzyMappedCategories']} categories ({pct(sem['fuzzyMappedRevenueShare'], 0)} of revenue), but most of those matches are wrong: against a hand audit of Olist's {sem['auditStem']['audited']} largest categories, keyword mappings are right {pct(sem['auditKeyword']['mappedPrecision'], 0)} of the time they map anything, stem mappings only {pct(sem['auditStem']['mappedPrecision'], 0)} (bed_bath_table becomes toys, health_beauty becomes stationery). Coverage and correctness trade off; neither method understands the products. Category preferences do not carry over (Spearman {sem['preferenceSpearman']:.2f} across {len(sem['sharedCategories'])} shared categories), and co-purchase patterns cannot be compared: {pct(sem['olistMultiCategoryOrderShare'])} of Olist orders span two categories against {pct(sem['ukMultiCategoryInvoiceShare'], 0)} of UK invoices. Unmapped Olist categories include " + ", ".join(sem["examplesUnmapped"]) + ".",
        "",
        "Semantic transfer failed with keyword and stem methods. It needs a shared product ontology or multilingual text embeddings, and catalogues that overlap; that is future work for Terrata.",
        "",
        "## What generalizes, and what does not",
        "",
        "| Generalizes | Does not (yet) |",
        "|---|---|",
        "| Where demand is: country presence and size from public statistics | How buyers in a new country behave (repeat rate, order value) |",
        "| Buying-rhythm models across countries and to another repeat-purchase business | Customer models for a marketplace where almost nobody repeats |",
        "| The gravity theory, from countries to Brazilian states | The fitted coefficients themselves |",
        "| RFM as a universal baseline | Product vocabulary, preferences, and co-purchase rules across catalogues |",
        "",
        "## Limits",
        "",
        "Thirty-six export markets is a small sample, and most are European. Unseen-country scores cannot be validated without selling there; UK export flows are a proxy, not ground truth. Olist and CDNOW differ from the wholesaler in era, currency, and business model, so a failure to transfer can come from any of those differences. Sources: World Bank WDI (CC BY 4.0), UN Comtrade public preview, mledoze/countries (ODbL), Olist public dataset (CC BY-NC-SA 4.0), CDNOW sample (Fader and Hardie), IBGE SIDRA tables 6579 and 5938.",
        "",
    ]
    (REPO_ROOT / "reports" / "15_generalization.md").write_text("\n".join(lines), encoding="utf-8")


def writeInputs() -> dict:
    writeFeatureGroups()
    writeInput(countryTransfer.modelInput(), "gen_world.csv")
    (R_INPUTS / "gen_theory_blocks.json").write_text(json.dumps(countryTransfer.THEORY_BLOCKS, indent=2), encoding="utf-8")
    orders = businessTransfer.businessOrders()
    profiles = businessTransfer.businessProfiles(orders)
    (R_INPUTS / "gen_business_profiles.json").write_text(json.dumps(profiles, indent=2, default=str), encoding="utf-8")
    writeInput(businessTransfer.businessSnapshots(orders), "gen_business_snapshots.csv")
    states, hub = businessTransfer.brazilStates()
    writeInput(states, "gen_brazil_states.csv")
    (R_INPUTS / "gen_brazil_hub.json").write_text(json.dumps(hub), encoding="utf-8")
    return profiles


def run() -> dict:
    profiles = writeInputs()
    runR("generalization.R")
    fitted = result("generalization", "summary")
    country = {"presence": resultFrame("generalization", "presence"), "loco": resultFrame("generalization", "loco"),
               "locoPredictions": resultFrame("generalization", "locoPredictions"), "scored": resultFrame("generalization", "scored"),
               "worldSummary": fitted["world"], "gravity": fitted["gravity"], "customers": resultFrame("generalization", "customers"),
               "customerSummary": fitted["customers"]}
    categories, semantics = businessTransfer.semanticTransfer()
    business = {"repeat": resultFrame("generalization", "repeatTransfer"), "states": resultFrame("generalization", "brazilStates"),
                "brazilGravity": fitted["brazil"], "categories": categories, "semantics": semantics, "profiles": profiles}
    saveTable(country["presence"], "gen_presence_models")
    saveTable(country["loco"], "gen_loco_models")
    saveTable(country["locoPredictions"], "gen_loco_predictions")
    saveTable(country["scored"], "gen_world_scores")
    saveTable(country["customers"], "gen_customer_transfer")
    saveTable(business["repeat"], "gen_business_repeat_transfer")
    saveTable(business["states"], "gen_brazil_states")
    saveTable(business["categories"], "gen_semantic_categories")
    summary = summarize(country, business)
    saveJson(summary, "metrics", "generalization")
    writeReport(summary, business)
    return summary


if __name__ == "__main__":
    run()
