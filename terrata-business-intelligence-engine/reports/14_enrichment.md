# 14. Enrichment: high-frequency context and product semantics

The original external layer (World Bank, UN Comtrade) is annual and national, and it did not improve any model (report 9). This layer joins six sources that move at the speed of ordering: FRED and ECB daily exchange rates, Nager.Date public holidays, Open-Meteo daily weather, and OECD monthly consumer confidence, plus a semantic model of the product catalogue. Each joins on (country, day) or (country, month), not (country, year).

## 1. Currency: every number restated in US dollars

Every unit price is converted from sterling at the invoice-day FRED DEXUSUK rate (USD per GBP; weekends carry the last published rate). The ECB euro reference rates give each customer market's currency per pound, and the two sources agree to within 0.31% on average.

**Revenue bridge, Jan-Nov 2010 to Jan-Nov 2011 (USD).** Reported growth was 5.6%; at a constant exchange rate it was 2.2%. Products launched in 2011 (655) more than offset those that stopped selling (875), while volume on the 3,056 continuing products fell.

| label | value |
|---|---|
| Jan-Nov 2010 | 13,125,838 |
| Products not sold in 2011 | -1,021,706 |
| Products new in 2011 | 3,042,296 |
| Volume & mix (continuing) | -1,459,836 |
| Realised unit price | -269,623 |
| GBP→USD translation | 442,743 |
| Jan-Nov 2011 | 13,859,713 |

**FX elasticity of export demand.** A two-way fixed-effects panel (440 market-months, 20 export markets priced outside sterling) regresses log monthly revenue on the log value of the pound in the buyer's currency at lags 0-2, with a country cluster bootstrap. Long-run elasticity -2.91 (95% CI -15.72 to 8.90); placebo lead -9.24 (CI -25.45 to 5.74). Most markets share the euro, so after month effects only a handful of currencies identify the effect: the interval is too wide to act on.

| lagMonths | estimate | ciLow | ciHigh |
|---|---|---|---|
| 0 | 8.71 | -10.66 | 19.21 |
| 1 | -19.28 | -39.30 | 17.24 |
| 2 | 7.65 | -17.53 | 25.27 |

![Currency: USD revenue bridge and FX elasticity of export demand](../outputs/figures/fx_bridge_and_elasticity.png)

*Figure: Currency: USD revenue bridge and FX elasticity of export demand.* In USD, revenue moved from $13.13M to $13.86M; translation contributed $442.7k. Across 20 export markets, a 1% stronger pound in the buyer's currency is followed by a 2.9% change in revenue (95% CI -15.7 to 8.9). **Business relevance:** Separates what the business controls (range, volume, price) from what it doesn't (exchange rates), and shows when currency moves open export windows.


## 2. Calendars and weather

1,570 public holidays for 35 markets (Nager.Date). On UK bank holidays the order index is 0.00; on an export market's own holiday it is 0.45 (95% CI 0.27-0.66) relative to the same weekday in surrounding weeks (389 export holiday events).

**Christmas buying windows** (days before 25 December by which 25/50/75% of the market's seasonal-range revenue was ordered):

| iso3 | season | orders | p25DaysBefore | p50DaysBefore | p75DaysBefore |
|---|---|---|---|---|---|
| CHE | 2010 | 13 | 86 | 71 | 64 |
| DEU | 2010 | 43 | 82 | 64 | 43 |
| FRA | 2010 | 29 | 64 | 46 | 36 |
| GBR | 2010 | 3454 | 81 | 53 | 40 |
| IRL | 2010 | 65 | 88 | 72 | 54 |
| NLD | 2010 | 22 | 92 | 73 | 60 |
| SWE | 2010 | 12 | 82 | 74 | 53 |
| BEL | 2011 | 14 | 69 | 58 | 38 |
| DEU | 2011 | 86 | 93 | 69 | 40 |
| ESP | 2011 | 17 | 68 | 56 | 45 |
| FRA | 2011 | 65 | 75 | 45 | 38 |
| GBR | 2011 | 3771 | 83 | 54 | 39 |
| IRL | 2011 | 82 | 97 | 66 | 42 |
| NLD | 2011 | 18 | 121 | 66 | 59 |
| PRT | 2011 | 12 | 80 | 75 | 73 |

**Weather (Open-Meteo ERA5, 101 full UK weeks).** Total weekly demand changes +1.1% per +1°C anomaly (95% CI -1.1 to +3.5); 26 of 459 best-selling products respond at the 1% level (about 5 expected by chance).

| category | pctPerDegree | ciLow | ciHigh | revenueShare |
|---|---|---|---|---|
| jewellery | -2.14 | -6.62 | +1.10 | 1.0% |
| kitchen_dining | -0.81 | -1.56 | +0.24 | 22.1% |
| other | -0.39 | -1.81 | +0.96 | 9.9% |
| home_decor | -0.19 | -1.42 | +0.67 | 23.9% |
| textiles | -0.05 | -2.80 | +4.51 | 6.2% |
| lighting_candles | +0.10 | -2.73 | +1.82 | 8.7% |
| toys_games | +0.77 | -0.49 | +2.60 | 4.2% |
| bags | +1.53 | -0.91 | +3.69 | 10.0% |
| stationery_party | +1.57 | +0.01 | +3.14 | 7.8% |
| seasonal | +2.72 | -1.11 | +7.46 | 5.0% |
| garden_outdoor | +3.51 | -1.58 | +10.23 | 1.3% |

![Calendar: holiday event study and Christmas buying windows](../outputs/figures/cal_holidays_and_christmas.png)

*Figure: Calendar: holiday event study and Christmas buying windows.* Holiday calendars explain day-level demand that annual data cannot: orders stop on the holiday and the window for seasonal ranges differs by market. **Business relevance:** Plan outreach and stock around each market's own calendar, not the UK's.

![Weather: category sensitivity to temperature anomalies](../outputs/figures/weather_category_sensitivity.png)

*Figure: Weather: category sensitivity to temperature anomalies.* Total weekly demand barely moves with the weather, but the mix does: warm-weather and cold-weather ranges trade share. **Business relevance:** Shift featured ranges and stock with 10-day forecasts instead of the calendar alone.


## 3. Daily demand nowcast: does high-frequency context help?

Rolling origin over 2011-01-01 to 2011-11-30: for each month a Poisson gradient-boosting model (`gbm` in `R/demandNowcast.R`) trained on all earlier days predicts every day of the month. Feature blocks are added one at a time; intervals are paired bootstrap intervals over test days for the MAE difference from the calendar-only model. Weather uses the observed day's weather, so it is a nowcast (a forecast would use a weather forecast).

**UK** (334 test days, 46.8 orders/day on average)

| label | mae | wape | maeHolidayDays | diffVsCalendar | diffCiLow | diffCiHigh |
|---|---|---|---|---|---|---|
| Seasonal naive (same weekday last year) | 11.75 | 25.1% | 22.44 | +0.59 | -0.80 | +1.98 |
| Calendar only | 11.16 | 23.8% | 15.60 | +0.00 | +0.00 | +0.00 |
| + Holiday calendars | 9.12 | 19.5% | 6.28 | -2.03 | -2.83 | -1.17 |
| + Weather | 9.37 | 20.0% | 8.16 | -1.78 | -2.65 | -0.86 |
| + FX & consumer confidence | 9.56 | 20.4% | 9.22 | -1.60 | -2.49 | -0.67 |

**Exports** (334 test days, 4.9 orders/day on average)

| label | mae | wape | maeHolidayDays | diffVsCalendar | diffCiLow | diffCiHigh |
|---|---|---|---|---|---|---|
| Seasonal naive (same weekday last year) | 2.75 | 56.2% | 2.19 | +0.34 | +0.13 | +0.56 |
| Calendar only | 2.41 | 49.2% | 2.48 | +0.00 | +0.00 | +0.00 |
| + Holiday calendars | 2.28 | 46.4% | 1.31 | -0.14 | -0.25 | -0.03 |
| + Weather | 2.27 | 46.4% | 1.49 | -0.14 | -0.25 | -0.02 |
| + FX & consumer confidence | 2.28 | 46.4% | 1.48 | -0.13 | -0.27 | -0.01 |

![Daily demand nowcast: feature-block ablation](../outputs/figures/nowcast_feature_ablation.png)

*Figure: Daily demand nowcast: feature-block ablation.* Holiday calendars cut day-level error where annual country indicators could not; weather and market signals add little on top. **Business relevance:** High-frequency context earns its place when it moves at the speed of the decision.


## 4. Product semantics

4,193 products (bought by at least 5 customers) are embedded twice: by name (TF-IDF, variant words such as colours and sizes removed) and by basket (SVD of the product x invoice matrix). K-Means on both gives 14 product families labelled by their most over-represented words.

Strongly co-purchased pairs (lift ≥ 5, ≥ 30 shared baskets; 148,597 pairs) have name similarity 0.094 against 0.037 for random pairs. **Cold start:** for 480 products launched after March 2011, the 10 established products with the most similar names include 2.4% of their eventual top-10 basket partners (95% CI 1.8%-3.2%), against 0.4% for random picks and 0.1% for bestsellers.

| label | products | share | growth |
|---|---|---|---|
| glass · necklace · bracelet | 247 | 2.3% | -1.3% |
| wall · garden · frame | 752 | 17.3% | +19.4% |
| lights · card · cake | 1153 | 24.4% | +3.4% |
| vintage · doily · font | 177 | 4.7% | +43.8% |
| candle · holder · light | 242 | 5.7% | -7.2% |
| heart · wicker · decoration | 209 | 5.2% | +9.7% |
| box · trinket · tissue | 154 | 4.8% | -2.2% |
| paper · honeycomb · doilies | 148 | 5.2% | -12.1% |
| retrospot · polkadot · egg | 398 | 12.0% | -5.9% |
| christmas · wrap · tree | 206 | 2.9% | +0.3% |
| flower · artificial · art | 136 | 0.9% | -29.1% |
| bag · lunch · picnic | 168 | 9.8% | +28.1% |
| cover · cushion · stripe | 90 | 1.4% | -16.4% |
| metal · sign · french | 113 | 3.6% | -6.9% |

**Quantity-discount ladder** (median unit price relative to the product's small-order price):

| band | relativePrice | revenueShare | lines |
|---|---|---|---|
| 1-5 | 1.00 | 24.6% | 589,513 |
| 6-11 | 1.00 | 15.5% | 157,759 |
| 12-23 | 1.00 | 16.8% | 143,258 |
| 24-47 | 1.00 | 12.6% | 67,539 |
| 48-95 | 0.85 | 8.9% | 20,544 |
| 96-199 | 0.85 | 10.0% | 11,704 |
| 200-499 | 0.81 | 7.4% | 3,648 |
| 500+ | 0.64 | 4.2% | 961 |

![Semantic product map](../outputs/figures/sem_product_map.png)

*Figure: Semantic product map.* Families learned from product names and baskets; names alone recover a new product's basket partners far better than chance. **Business relevance:** Cold-start recommendations, range planning by family, and market-specific family preferences.


## 5. Market timing playbook

| countryName | marketScore | poundChangePct | confidenceMomentum | favouriteFamily | contactBy | action |
|---|---|---|---|---|---|---|
| Switzerland | 82.2 | -3.9% | -1.1 | retrospot · polkadot · egg | 09 Sep | Price in local currency now: the pound is 4% cheaper for buyers; lead with retrospot · polkadot · egg (1.6x the export average); start seasonal outreach by 09 Sep; expect cautious buyers (confidence falling). |
| Germany | 81.1 | -0.1% | -0.7 | box · trinket · tissue | 02 Sep | Lead with box · trinket · tissue (1.5x the export average); start seasonal outreach by 02 Sep. |
| Belgium | 74.3 | -0.1% | -0.6 | box · trinket · tissue | 26 Sep | Lead with box · trinket · tissue (2.1x the export average); start seasonal outreach by 26 Sep. |
| France | 72.8 | -0.1% | -0.7 | retrospot · polkadot · egg | 20 Sep | Lead with retrospot · polkadot · egg (1.5x the export average); start seasonal outreach by 20 Sep. |
| Netherlands | 68.7 | -0.1% | -2.4 | box · trinket · tissue | 05 Aug | Lead with box · trinket · tissue (1.8x the export average); start seasonal outreach by 05 Aug; expect cautious buyers (confidence falling). |
| Australia | 66.7 | -1.4% | -0.4 | vintage · doily · font | nan | Lead with vintage · doily · font (1.8x the export average). |
| Channel Islands | 62.6 | — | — | nan | nan | Monitor. |
| Finland | 60.9 | -0.1% | -2.6 | nan | nan | Expect cautious buyers (confidence falling). |
| Denmark | 59.7 | -0.3% | -1.6 | paper · honeycomb · doilies | nan | Lead with paper · honeycomb · doilies (1.8x the export average); expect cautious buyers (confidence falling). |
| Portugal | 58.9 | -0.1% | -1.2 | bag · lunch · picnic | 15 Sep | Lead with bag · lunch · picnic (2.4x the export average); start seasonal outreach by 15 Sep; expect cautious buyers (confidence falling). |
| Austria | 57.0 | -0.1% | -1.5 | nan | nan | Expect cautious buyers (confidence falling). |
| Ireland | 55.2 | -0.1% | +0.1 | metal · sign · french | 29 Aug | Lead with metal · sign · french (1.9x the export average); start seasonal outreach by 29 Aug. |
