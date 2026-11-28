# Data sources

Only one course dataset is used for the main analysis (Online Retail II). The supplemental sources add country-level context; none of the other course datasets (Online Retail I, clickstream, Amazon/Google reviews) is used. Sections 11-15 list the sources used only by the generalization study (`src/opportunityEngine/generalization/`, report 15), which tests the models outside the retailer.

## 1. Online Retail II (primary)

| Item | Detail |
|---|---|
| Origin | UCI Machine Learning Repository, dataset #502, contributed by Daqing Chen. Supplied as `online+retail+ii.zip` (archive dated 2023-05-22) containing `online_retail_II.xlsx`. |
| Licence | CC BY 4.0 |
| Structure | Two sheets: `Year 2009-2010` (525,461 rows, 2009-12-01 to 2010-12-09) and `Year 2010-2011` (541,910 rows, 2010-12-01 to 2011-12-09). |
| Fields | `Invoice` (6 digits; prefix C = cancellation, A = accounting adjustment), `StockCode`, `Description`, `Quantity`, `InvoiceDate`, `Price` (GBP per unit), `Customer ID` (5-digit number, float in Excel), `Country` (43 labels). |
| Join keys | `Country` -> ISO 3166 alpha-3 via `data/countries.py` (manual table, unknown labels raise an error). |
| Missing values | Customer ID ~22.8% of rows; Description ~0.4%. |
| Cleaning | See report 2 (`reports/02_data_cleaning.md`). |
| Limitations | One retailer; mostly B2B buyers; country is the only geography; no costs, margins, or product hierarchy. |

## 2. World Bank World Development Indicators (supplemental)

| Item | Detail |
|---|---|
| Origin | World Bank API v2, `https://api.worldbank.org/v2/country/{codes}/indicator/{id}?date=2008:2011&format=json`. Raw response cached at `data/external/worldBankIndicators.json`. |
| Licence | CC BY 4.0 (attribution: The World Bank, World Development Indicators). |
| Variables | `NY.GDP.PCAP.CD` GDP per capita (current US$); `NY.GDP.PCAP.PP.CD` GDP per capita, PPP; `SP.POP.TOTL` population; `NE.CON.PRVT.PC.KD` household final consumption per capita (constant 2015 US$); `IT.NET.USER.ZS` internet users (% of population), relevant to an online retailer; `NY.GDP.MKTP.KD.ZG` GDP growth. |
| Coverage | 2008-2011 for all 40 study countries (Channel Islands as World Bank code CHI). Missing: Channel Islands lacks GDP, PPP, internet, growth; Bermuda, Nigeria, and Channel Islands lack household consumption. See `outputs/metrics/externalDataCoverage.json`. |
| Join keys | ISO alpha-3 + feature year. A snapshot or target period in calendar year t uses indicator year t - 1. |
| Cleaning | Log transforms for GDP per capita, population, consumption. Missing values filled with the same year's cross-country median. |
| Limitations | Annual and national: constant across all customers in a country and nearly constant over two years. Current published values may include revisions not available in 2010-2011 (retrospective assumption). |
| Hypothesized contribution | Purchasing power, market size, and online adoption could explain differences in demand and order size between countries. |

## 3. UN Comtrade (supplemental)

| Item | Detail |
|---|---|
| Origin | UN Comtrade public preview API, `https://comtradeapi.un.org/public/v1/preview/C/A/HS` (annual, commodities, HS). Reporter codes from `https://comtradeapi.un.org/files/v1/app/reference/Reporters.json` (Comtrade codes differ from ISO numeric for some countries, e.g. France 251, USA 842). Cached at `data/external/comtradeImports.json` (one entry per request batch, so interrupted runs resume). |
| Licence | UN Comtrade terms of use; free public preview, attribution required. |
| Request limits | One period per request, 500 rows per response, roughly one request per second, and a daily call quota (hit during development, hence batching ~21 reporters per request and resumable caching). |
| Variables | Import value (US$, `primaryValue`) by reporter, year, partner (826 = United Kingdom, 0 = World), and HS chapter: TOTAL, 39, 42, 48, 63, 69, 70, 71, 83, 94, 95. Derived features: log UK-sourced imports in mapped chapters per capita, UK share of the country's imports in those chapters, log total imports from the UK per capita, missing-data flag. |
| Coverage | 38 of 39 export reporters, 2008-2011 (3,343 tidy rows). Channel Islands are not a Comtrade reporter. The UK cannot import from itself, so UK trade features are missing by definition and flagged. |
| Join keys | Reporter ISO alpha-3 + year (lagged one year). |
| Cleaning | Keep customs code C00, mode of transport 0, partner2 0 (totals); sum duplicates. |
| Limitations | Trade flows describe national imports of broad product chapters, not demand for this retailer's designs. Mirror-data discrepancies and revisions are ignored. |
| Hypothesized contribution | Countries already importing many UK-made gift and homeware goods might be more receptive markets. |

### Product category to HS chapter mapping

Retail descriptions do not map directly to trade classifications. `data/productCategories.py` assigns each description to a category with ordered keyword rules, and links a category to HS chapters only where defensible, with a confidence grade:

| Category | HS chapters | Confidence | Rationale |
|---|---|---|---|
| seasonal | 95 | high | HS 9505: festive and Christmas articles |
| jewellery | 71 | high | HS 7117: imitation jewellery |
| toys_games | 95 | high | HS 9503-9504: toys and games |
| lighting_candles | 94 | medium | Lamps HS 9405; candles (HS 3406) not mapped |
| bags | 42 | medium | Handbags/shopping bags HS 4202; jute and cotton bags (HS 6305) not mapped |
| textiles | 63 | medium | Made-up textiles; rubber hot-water bottles (HS 40) not mapped |
| kitchen_dining | 69, 70 | medium | Ceramic (6911-6912) and glass (7013) tableware; metal/plastic kitchenware not mapped |
| stationery_party | 48 | medium | Paper articles; printed cards (HS 49) not mapped |
| home_decor | 94, 83 | low | Furnishings and base-metal ornaments cover part of a mixed group |
| garden_outdoor | none | none | Spans many chapters |
| other | none | none | No keyword matched (~10% of revenue) |

Speculative country-category opportunities use only high- or medium-confidence links.

## 4. Natural Earth (maps only)

1:110m Admin 0 countries GeoJSON, v5.1.2 (public domain), stored at `data/external/ne_110m_admin_0_countries.geojson` and `dashboard/frontend/public/countries.geojson`. Used for static and interactive choropleths; small countries absent at this scale (Malta, Singapore, Bahrain, Hong Kong, Bermuda, Channel Islands) are drawn as label points from `data/countries.py`.

## 5. Distance from the UK

Great-circle distance between country label points (`data/countries.py`), floored at 50 km. Not an external dataset; included with the World Bank block as a gravity-model trade-cost proxy.

## 6. Exchange rates (currency conversion and FX analysis)

- **FRED DEXUSUK**: US dollars per pound, daily noon buying rate (public domain), cached at `data/external/fredDexusuk.csv`. `data/fxRates.py` converts every unit price to USD at its invoice date during cleaning; weekends and holidays carry the last published rate forward. The original price is kept as `priceGbp`, so every amount in every output is USD.
- **ECB euro foreign exchange reference rates** (free reuse with attribution), trimmed to 2008-2012 at `data/external/ecbEurofxref.csv`. Cross rates give units of each market's currency per pound; Gulf and Bermudian currencies are derived from their US-dollar pegs. FRED and the ECB-derived USD rate agree to within 0.3% on average (`enrichmentFx.json`, `crossCheck`).
- Join key: invoice day (conversion) and (country currency, day or month) for the elasticity panel.

## 7. Public holidays (Nager.Date)

National public holidays for 2009-2012 from `https://date.nager.at/api/v3/PublicHolidays/{year}/{country}` (MIT), cached at `data/external/publicHolidays.json`. Only nationwide public holidays are used. Jersey stands in for the Channel Islands. Not covered: United Arab Emirates, Israel, Lebanon, Saudi Arabia, Thailand (recorded as missing, never guessed). Join key: (country, day).

## 8. Daily weather (Open-Meteo ERA5)

Daily mean temperature, precipitation, sunshine duration, and snowfall from the Open-Meteo historical API (ERA5 reanalysis, CC BY 4.0), November 2009 to December 2011, at each market's label point (UK: central England), cached at `data/external/weatherDaily.json`. Temperature enters analyses as an anomaly against that market's smoothed day-of-year mean. Join key: (country, day).

## 9. Consumer confidence (OECD)

Monthly consumer confidence index (amplitude adjusted, long-run average = 100) for the OECD members among the study markets, from the OECD SDMX API, cached at `data/external/oecdConsumerConfidence.csv`. Used with a one-month publication lag. Join key: (country, month).

## 10. Product names (derived, not external)

Stock-code descriptions are embedded with TF-IDF (colour, size, and pack words removed) and combined with a basket SVD to form product families (`enrichment/productSemantics.py`). Join key: stock code.

## 11. World Bank, every country (generalization)

The same six indicators as section 2, for every World Bank economy and 2008-2011 (`country/all/indicator/...`), cached at `data/external/worldBankGlobal.json`, plus the country list with region, income group, and capital coordinates (`data/external/worldBankCountries.json`). Aggregates are dropped, leaving 208 countries with complete 2010 GDP and population. Distances are great-circle from London to each capital. Licence: CC BY 4.0. Join key: ISO alpha-3. Used to score countries that never appear in the transactions.

## 12. Country languages (generalization)

Official languages and landlocked status from the mledoze/countries dataset on GitHub (ODbL), cached at `data/external/countryLanguages.json`; only `cca3`, languages, and landlocked are kept. EU-27 membership in 2010 is a documented list in `generalization/sources.py` (Croatia joined in 2013 and is excluded).

## 13. UK exports by partner (generalization)

UN Comtrade public preview, reporter 826 (United Kingdom), flow X, 2010, chapters TOTAL and 39, 42, 48, 63, 69, 70, 71, 83, 94, 95, cached at `data/external/comtradeUkExports2010.json`. Chapter 71 is excluded from the gift-goods sum because UK exports there are mostly gold and precious stones. Used only as an independent check on unseen-country scores: a market with no retailer sales still has a measured UK export flow.

## 14. Olist Brazilian marketplace and IBGE state statistics (generalization)

Olist's public e-commerce dataset (about 99,000 orders, 2016-2018; CC BY-NC-SA 4.0), downloaded from `github.com/olist/work-at-olist-data` to `data/raw/olist/` (git-ignored, about 100 MB). Customers are identified by `customer_unique_id`; order revenue is the sum of item prices; cancelled orders are dropped; state centroids are the median zip-prefix coordinates in the geolocation file. State population (SIDRA table 6579, 2017) and GDP (table 5938, 2017) come from IBGE's SIDRA API, cached as `data/external/ibge_*.json`. Join key: two-letter state code.

## 15. CDNOW music retailer (generalization)

The CDNOW master sample (23,570 customers, 1997-1998; Fader and Hardie) from `brucehardie.com/datasets/CDNOW_master.zip`, cached at `data/raw/cdnow/`. Columns: customer, date, units, dollar amount. Same-day transactions are combined into one order.
