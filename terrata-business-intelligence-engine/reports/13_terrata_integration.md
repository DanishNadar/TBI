# 13. Terrata integration

The full guide is in [`docs/terrata_integration.md`](../docs/terrata_integration.md). This report summarizes what was built and verified.

## Built
- **Versioned contracts** (`src/opportunityEngine/export/schemas.py`, schema 1.0.0): `Opportunity`, `MarketSummary`, evidence, confidence, and score components, modelled on Terrata's `ApiSuccess`, `ConfidenceBreakdown`, `EventEvidenceItem`, and GeoJSON `[lng, lat]` conventions.
- **Export adapter** (`export/apiExport.py`) writing `outputs/api/*.json`: 674 opportunities, 40 markets, customer insights (pseudonymized), product documents, model performance, research findings, and a market GeoJSON layer.
- **REST API** (`dashboard/backend/app.py`, FastAPI): `/api/opportunities` (filters, pagination), `/api/opportunities/{id}`, `/api/markets`, `/api/markets/{countryCode}` (alpha-3 or alpha-2), `/api/markets/geojson`, `/api/customers/{customerRef}/insights`, `/api/products/{productId}/opportunities`, `/api/models/performance`, plus dashboard documents. Errors use Terrata's `{error: {code, message}}` shape.
- **Tests** (`tests/test_models_and_api.py`) validate every exported opportunity against the schema, check score decomposition sums, check that no raw customer IDs are exported, and exercise each endpoint, including error envelopes.

## Provenance in every document
`meta` carries schema and engine versions, generation time, and the analysis period (2009-12-01 to 2011-12-09, scored as of 2011-12-10); each opportunity names its models, evidence sources, and limitations.

## Not done (by design)
No Terrata file was modified and nothing depends on Terrata's database, auth, subscriptions, or frontend. The integration steps in the guide (a `DataCollector` for the market layer, brief sections, Ask Terrata passages, alerts, plan gating) are proposals for later.
