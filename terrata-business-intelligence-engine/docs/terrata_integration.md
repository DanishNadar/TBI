# Terrata integration guide

The Terrata Business Intelligence Engine is deliberately independent of Terrata: it shares no database, authentication, subscription logic, or frontend code, and no Terrata file was modified. Integration happens through **versioned JSON contracts** served by a small REST API. This document records what was learned from the Terrata snapshot (`C:\Users\Danis\Documents\Development\Terrata`) and how Terrata can consume the engine later.

## 1. What exists in the Terrata snapshot

Every path named in the project brief was verified to exist:

| Path | What it does | Principle reused here |
|---|---|---|
| `src/app/api/locations/brief/route.ts` | `GET /api/locations/brief?locationId=` or `?lng&lat&radiusKm`. Validates input with zod, rate-limits per user, returns `{ data: brief }`. | Query validation, `{data}` envelope, coded errors (`apiError(404, 'NOT_FOUND', …)`). |
| `src/features/world/WorldExperience.tsx` | MapLibre/Three.js world view with HUD panels. | Map-first market page; country profile side panel. |
| `src/features/world/hud/LayerDock.tsx` | Toggleable map layers from `LAYER_DEFINITIONS`, each with color variable, glyph, and per-layer counts. | Opportunity markets exported as a GeoJSON layer with `category: "economic"` so it can join the existing `economic` layer. |
| `src/features/world/hud/TimelineBar.tsx` | Weekly histogram with a two-thumb range slider and plan-limited history. | Every output carries `analysisPeriod` (`dataFrom`, `dataTo`, `scoredAsOf`) so a timeline can filter it. |
| `src/integrations/dataSources/DataCollector.ts` + `registry.ts` | Interface: `sourceId`, `displayName`, `schedule`, `collect()`, `normalize()`, `healthCheck()`; a registry lists collectors. | `data/externalSources.py` implements `WorldBankCollector` and `ComtradeCollector` with the same `collect / normalize / healthCheck` split and cached raw records. |
| `src/domains/intelligence/prioritization.ts` | Deterministic, documented weights (`PRIORITIZATION_WEIGHTS`); score = priority + salience + corroboration, then diversity-aware selection. | Opportunity scores are documented weighted sums with every component exposed (`score.components`). |
| `src/domains/intelligence/freshness.ts` | Category-specific half-lives; `priorityScore = importance × (0.3 + 0.7 × recency)`. | Recency enters customer scoring through the purchase-probability model rather than a fixed decay. |
| `src/domains/notifications/relevanceScoring.ts` | Weighted relevance factors, logged for auditability. | Confidence uses weighted factors (`confidence.factors`) in the same shape as `ConfidenceFactor`. |
| `src/types/api.ts`, `src/types/events.ts`, `src/types/domain.ts`, `src/types/map.ts` | `ApiSuccess {data, meta}`, `ApiError {error:{code,message}}`, `PaginatedResponse`, `EventEvidenceItem`, `ConfidenceBreakdown` (`HIGH/MEDIUM/LOW/EMERGING`), GeoJSON `[lng, lat]`. | `export/schemas.py` mirrors these: `{data, meta}`, `{error:{code,message}}`, `pagination`, `EvidenceItem`, `Confidence {label, score, factors}`, `GeoPoint` with `[lng, lat]`. |
| `src/server/liveWorld/`, `src/server/worldEvents/` | Live event building and viewport filtering (`findInViewport({bounds, categories, from, to})`). | Markets expose label-point geometry so viewport filtering works without polygons. |
| `src/features/ask-terrata/`, `src/server/knowledge/groundedAsk.ts` | Retrieve passages → generate → keep only sentences with valid citations. | Every opportunity has an `explanation` built only from its own `evidence` list, so an LLM answer can cite evidence items rather than invent reasons. |
| `src/domains/subscriptions/` (`entitlements.ts`, `gates.ts`, `planCatalog.ts`), `src/domains/notifications/` | Plan gates and location alerts. | Not used directly; section 4 shows where opportunity alerts would plug in. |

Terrata's theme (`src/app/theme.css`) uses `--color-primary: #c2501c` (orange) and `--color-secondary: #285a83` (blue) on a warm `#f6f5f1` page; the dashboard reuses these tokens.

## 2. API contract (schema v1.0.0)

Base: `uvicorn app:app --app-dir dashboard/backend --port 8571`. All responses are `{"data": …, "meta": {schemaVersion, engineVersion, generatedAt, analysisPeriod}}`; errors are `{"error": {"code", "message"}}` with Terrata's codes (`NOT_FOUND`, `VALIDATION_ERROR`, `EXPORT_MISSING`).

| Endpoint | Returns |
|---|---|
| `GET /api/opportunities?type=&category=&countryCode=&confidence=&evidenceType=&minScore=&q=&limit=&offset=` | Ranked opportunities (paginated like `PaginatedResponse`). |
| `GET /api/opportunities/{id}` | One opportunity. |
| `GET /api/markets?region=&minCustomers=` | Market summaries for every country in the data. |
| `GET /api/markets/{countryCode}` | ISO alpha-3 or alpha-2; adds monthly revenue and category preference index. |
| `GET /api/markets/geojson` | FeatureCollection of market label points (Terrata map-layer ready). |
| `GET /api/customers/{customerRef}/insights` | Pseudonymous customer insight (`CUST-…`). |
| `GET /api/products/{productId}/opportunities` | Product profile, frequently-bought-with rules, linked opportunities. |
| `GET /api/models/performance` | Test metrics for every model, ablations, backtests. |
| Supporting: `/api/overview`, `/api/segments`, `/api/research`, `/api/figures`, `/api/meta`, `/api/health` | Dashboard documents. |

### Opportunity fields

`id`, `type` (`customer_growth`, `customer_retention`, `cross_sell`, `segment_product_demand`, `product_bundle`, `market_growth`, `market_category`, `market_investigate`), `category`, `title`, `rank`, `target` (customer pseudonym / product / segment / ISO country + `geometry`), `score` (`value`, `scale`, `definition`, `components[]`), `predictedOutcome` (metric, value, unit, horizon, 80% interval), `evidence[]` (`evidenceType`: observed/model/association/context, `source`), `explanation`, `confidence` (label, score, factors), `uncertainty`, `limitations[]`, `suggestedAction`, `estimatedValue` (with explicit `assumptions`), `evidenceType` (demonstrated / predicted / speculative), `modelVersion`, `models[]`, `analysisPeriod`, `generatedAt`.

### Mapping to Terrata types

| Engine field | Terrata type |
|---|---|
| `confidence.{label,score,factors}` | `ConfidenceBreakdown` / `ConfidenceFactor` (`src/types/domain.ts`, `events.ts`) |
| `evidence[]` | `EventEvidenceItem` (`evidenceType` → primary/corroborating; `source` → `sourceName`) |
| `target.geometry` | `GeoPoint` (`[lng, lat]`) |
| `score.value` (0–100) | `worldImportance` (0–100) for an `economic` `WorldEvent` |
| `analysisPeriod.scoredAsOf` | `firstDetectedAt` / `occurredAt` |
| `type` | `eventType` |

## 3. Privacy

- Raw customer IDs never leave the pipeline. `explainability/evidence.py` derives `CUST-` + the first 10 hex characters of a salted SHA-256 hash.
- Customer insight documents report spend in bands (`$1k-5k`), not exact lifetime value.
- The source data contain no names, addresses, or contact details; only a customer number and country.
- Country is the finest geography. No customer is ever placed on a map; market geometry is a country label point.
- Tests (`tests/test_models_and_api.py`) assert that exports contain no raw customer IDs.

## 4. How Terrata could use the outputs

1. **Map layer.** Add a collector `opportunityMarkets` implementing `DataCollector`: `collect()` calls `GET /api/markets/geojson`; `normalize()` emits one `NormalizedObservation` per market (`observationType: 'economic_signal'`, `geometry` from the feature, `attributes` = score, forecast, customers). Register it in `registry.ts`. Markets then appear in the existing `economic` layer of `LayerDock`, colored with `--color-category-economic`.
2. **Location-specific business briefs.** In `buildAreaBrief`, when the area's country matches a market, append a "Market opportunity" section from `GET /api/markets/{iso2}`: forecast with interval, top categories, and linked opportunity titles.
3. **AI explanations (Ask Terrata).** Index each opportunity's `explanation` and `evidence` items as knowledge passages in `src/server/knowledge/knowledgeBase.ts`. Because explanations are built only from the attached evidence, `groundedAsk` can cite them and drop unsupported sentences, as it already does for news.
4. **Business alerts.** A scheduled job compares successive exports (`generatedAt`) and raises an alert when a watched market's score crosses a threshold or a high-value customer enters `customer_retention`. Alerts reuse `relevanceScoring.ts` weights with `score.value` as `eventSeverity` and `confidence.score` as `confidence`.
5. **Customer analysis.** Business-plan users with their own transaction data would run the same pipeline on their data and view `GET /api/customers/{ref}/insights`.
6. **Subscription services.** Gate by plan in `entitlements.ts`: free plans see market-level opportunities; business plans see customer- and product-level opportunities and evidence (mirroring `isLocked` / `lockedEvidenceCount` in `EventDetail`).

## 5. Steps to integrate (when ready)

1. Deploy the engine API (or copy `outputs/api/*.json` to object storage).
2. Add a TypeScript type file generated from `export/schemas.py` (`Opportunity.model_json_schema()`), validated with zod at the boundary.
3. Implement the collector in section 4.1 and a `GET /api/opportunities` proxy route in Terrata that adds Terrata auth and rate limits.
4. Version handling: reject documents whose `schemaVersion` major version differs from the client's.

## 6. Limits that carry over

The data are 2009–2011 for one UK wholesaler, so a live integration requires retraining on current data. National indicators describe markets, not customers. Scores are relative priority indices, not probabilities; only `predictedOutcome` values are calibrated estimates, and predicted sales are not incremental sales.
