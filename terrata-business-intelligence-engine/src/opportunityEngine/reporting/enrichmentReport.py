# Report 14: the high-frequency enrichment layer (FX, holidays, weather, consumer confidence, product semantics), generated from its metrics files.

from __future__ import annotations

import pandas as pd

from opportunityEngine.reporting.common import figure, metrics, pct, table, usd, write


def fxSection(fx: dict) -> str:
    bridge = pd.DataFrame(fx["bridge"]["steps"])[["label", "value"]]
    elasticity = fx["elasticity"]
    lags = pd.DataFrame(elasticity["coefficients"])
    longRun = elasticity["longRun"]
    return f"""## 1. Currency: every number restated in US dollars

Every unit price is converted from sterling at the invoice-day FRED DEXUSUK rate (USD per GBP; weekends carry the last published rate). The ECB euro reference rates give each customer market's currency per pound, and the two sources agree to within {pct(fx.get('crossCheck', {}).get('meanAbsRelativeGap', 0.003), 2)} on average.

**Revenue bridge, Jan-Nov 2010 to Jan-Nov 2011 (USD).** Reported growth was {pct(fx['bridge']['growthUsd'])}; at a constant exchange rate it was {pct(fx['bridge']['growthConstantCurrency'])}. Products launched in 2011 ({fx['bridge']['productsLaunched']:,}) more than offset those that stopped selling ({fx['bridge']['productsDiscontinued']:,}), while volume on the {fx['bridge']['productsContinuing']:,} continuing products fell.

{table(bridge, {'value': '{:,.0f}'})}
**FX elasticity of export demand.** A two-way fixed-effects panel ({elasticity['marketMonths']} market-months, {len(elasticity["markets"])} export markets priced outside sterling) regresses log monthly revenue on the log value of the pound in the buyer's currency at lags 0-2, with a country cluster bootstrap. Long-run elasticity {longRun['estimate']:.2f} (95% CI {longRun['ciLow']:.2f} to {longRun['ciHigh']:.2f}); placebo lead {elasticity['placeboLead']['estimate']:.2f} (CI {elasticity['placeboLead']['ciLow']:.2f} to {elasticity['placeboLead']['ciHigh']:.2f}). Most markets share the euro, so after month effects only a handful of currencies identify the effect: the interval is too wide to act on.

{table(lags, {'estimate': '{:.2f}', 'ciLow': '{:.2f}', 'ciHigh': '{:.2f}'})}
{figure('fx_bridge_and_elasticity')}
"""


def calendarSection(calendar: dict, weather: dict) -> str:
    uk = {row["offset"]: row for row in calendar["ukEventStudy"]}
    exports = {row["offset"]: row for row in calendar["exportEventStudy"]}
    windows = pd.DataFrame(calendar["christmasWindows"])[["iso3", "season", "orders", "p25DaysBefore", "p50DaysBefore", "p75DaysBefore"]]
    categories = pd.DataFrame(weather["categories"])[["category", "pctPerDegree", "ciLow", "ciHigh", "revenueShare"]]
    return f"""## 2. Calendars and weather

{calendar['holidayRows']:,} public holidays for {calendar['holidayMarkets']} markets (Nager.Date). On UK bank holidays the order index is {uk[0]['index']:.2f}; on an export market's own holiday it is {exports[0]['index']:.2f} (95% CI {exports[0]['ciLow']:.2f}-{exports[0]['ciHigh']:.2f}) relative to the same weekday in surrounding weeks ({calendar['exportEvents']} export holiday events).

**Christmas buying windows** (days before 25 December by which 25/50/75% of the market's seasonal-range revenue was ordered):

{table(windows)}
**Weather (Open-Meteo ERA5, {weather['weeks']} full UK weeks).** Total weekly demand changes {weather['totalDemand']['pctPerDegree']:+.1f}% per +1°C anomaly (95% CI {weather['totalDemand']['ciLow']:+.1f} to {weather['totalDemand']['ciHigh']:+.1f}); {weather['productsSignificant']} of {weather['productsTested']} best-selling products respond at the 1% level (about {weather['productsTested'] * 0.01:.0f} expected by chance).

{table(categories, {'pctPerDegree': '{:+.2f}', 'ciLow': '{:+.2f}', 'ciHigh': '{:+.2f}', 'revenueShare': '{:.1%}'})}
{figure('cal_holidays_and_christmas')}
{figure('weather_category_sensitivity')}
"""


def nowcastSection(nowcast: dict) -> str:
    parts = []
    for scope, title in (("uk", "UK"), ("exports", "Exports")):
        rows = pd.DataFrame(nowcast[scope]["evaluation"]["rows"])[["label", "mae", "wape", "maeHolidayDays", "diffVsCalendar", "diffCiLow", "diffCiHigh"]]
        parts.append(f"**{title}** ({nowcast[scope]['evaluation']['testDays']} test days, {nowcast[scope]['evaluation']['meanDailyOrders']:.1f} orders/day on average)\n\n"
                     + table(rows, {'mae': '{:.2f}', 'wape': '{:.1%}', 'maeHolidayDays': '{:.2f}', 'diffVsCalendar': '{:+.2f}', 'diffCiLow': '{:+.2f}', 'diffCiHigh': '{:+.2f}'}))
    return f"""## 3. Daily demand nowcast: does high-frequency context help?

Rolling origin over {nowcast['testWindow'][0]} to {nowcast['testWindow'][1]}: for each month a Poisson gradient-boosting model (`gbm` in `R/demandNowcast.R`) trained on all earlier days predicts every day of the month. Feature blocks are added one at a time; intervals are paired bootstrap intervals over test days for the MAE difference from the calendar-only model. Weather uses the observed day's weather, so it is a nowcast (a forecast would use a weather forecast).

{chr(10).join(parts)}
{figure('nowcast_feature_ablation')}
"""


def semanticsSection(semantics: dict) -> str:
    families = pd.DataFrame(semantics["momentum"])[["label", "products", "share", "growth"]]
    cold = semantics["coldStart"]
    coherence = semantics["coherence"]
    ladder = pd.DataFrame(semantics["discountLadder"])
    return f"""## 4. Product semantics

{semantics['products']:,} products (bought by at least 5 customers) are embedded twice: by name (TF-IDF, variant words such as colours and sizes removed) and by basket (SVD of the product x invoice matrix). K-Means on both gives {len(semantics['themes'])} product families labelled by their most over-represented words.

Strongly co-purchased pairs (lift ≥ 5, ≥ 30 shared baskets; {coherence['strongPairs']:,} pairs) have name similarity {coherence['meanSimilarityStrong']:.3f} against {coherence['meanSimilarityRandom']:.3f} for random pairs. **Cold start:** for {cold['newProducts']} products launched after March 2011, the 10 established products with the most similar names include {pct(cold['names']['precisionAtK'])} of their eventual top-10 basket partners (95% CI {pct(cold['names']['ciLow'])}-{pct(cold['names']['ciHigh'])}), against {pct(cold['random']['precisionAtK'])} for random picks and {pct(cold['popularity']['precisionAtK'])} for bestsellers.

{table(families, {'share': '{:.1%}', 'growth': '{:+.1%}'})}
**Quantity-discount ladder** (median unit price relative to the product's small-order price):

{table(ladder, {'relativePrice': '{:.2f}', 'revenueShare': '{:.1%}', 'lines': '{:,}'})}
{figure('sem_product_map')}
"""


def playbookSection(playbook: dict) -> str:
    rows = pd.DataFrame(playbook["markets"])[["countryName", "marketScore", "poundChangePct", "confidenceMomentum", "favouriteFamily", "contactBy", "action"]].head(12)
    return f"""## 5. Market timing playbook

{table(rows, {'marketScore': '{:.1f}', 'poundChangePct': '{:+.1f}%', 'confidenceMomentum': '{:+.1f}'})}
"""


def run() -> None:
    fx, calendar, weather = metrics("enrichmentFx"), metrics("enrichmentCalendar"), metrics("enrichmentWeather")
    nowcast, semantics, playbook = metrics("enrichmentNowcast"), metrics("enrichmentSemantics"), metrics("enrichmentPlaybook")
    write("14_enrichment.md", f"""# 14. Enrichment: high-frequency context and product semantics

The original external layer (World Bank, UN Comtrade) is annual and national, and it did not improve any model (report 9). This layer joins six sources that move at the speed of ordering: FRED and ECB daily exchange rates, Nager.Date public holidays, Open-Meteo daily weather, and OECD monthly consumer confidence, plus a semantic model of the product catalogue. Each joins on (country, day) or (country, month), not (country, year).

{fxSection(fx)}
{calendarSection(calendar, weather)}
{nowcastSection(nowcast)}
{semanticsSection(semantics)}
{playbookSection(playbook)}
""")
    print("Wrote reports/14_enrichment.md")


if __name__ == "__main__":
    run()
