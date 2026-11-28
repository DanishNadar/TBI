# REST API for the Terrata Business Intelligence Engine dashboard and future Terrata integration. Run: uvicorn app:app --app-dir dashboard/backend --port 8571 All responses use Terrata's envelope: {"data": ..., "meta": {...}} or {"error": {"code", "message"}}.
# Security: when OPPORTUNITY_API_KEY is set, every /api request must send it in X-Engine-Key, so the service is only reachable
# through a trusted server (Terrata's server-side integration). CORS origins come from OPPORTUNITY_CORS_ORIGINS.

from __future__ import annotations

import hmac
import os
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from dataStore import FIGURES_DIR, FRONTEND_DIST, MissingExport, document, meta, pipelineBundle, reportNames, reportText

API_KEY = os.environ.get("OPPORTUNITY_API_KEY") or None
CORS_ORIGINS = [origin.strip() for origin in os.environ.get("OPPORTUNITY_CORS_ORIGINS", "http://127.0.0.1:5571,http://localhost:5571").split(",") if origin.strip()]

app = FastAPI(title="Terrata Business Intelligence Engine API", version="1.0.0",
              description="Ranked, explainable business opportunities from Online Retail II with World Bank and UN Comtrade context.")
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["GET"], allow_headers=["*"])


@app.middleware("http")
async def requireApiKey(request: Request, callNext):
    # Health stays open so orchestration can probe the process; everything else needs the key when one is configured
    if API_KEY and request.url.path.startswith("/api/") and request.url.path != "/api/health":
        supplied = request.headers.get("x-engine-key", "")
        if not hmac.compare_digest(supplied, API_KEY):
            return JSONResponse(status_code=401, content={"error": {"code": "UNAUTHORIZED", "message": "A valid X-Engine-Key header is required"}})
    return await callNext(request)


def envelope(data, **extra) -> dict:
    return {"data": data, "meta": {**meta(), **extra}}


@app.exception_handler(HTTPException)
async def httpError(_: Request, error: HTTPException):
    code = {404: "NOT_FOUND", 400: "VALIDATION_ERROR", 503: "EXPORT_MISSING"}.get(error.status_code, "ERROR")
    return JSONResponse(status_code=error.status_code, content={"error": {"code": code, "message": str(error.detail)}})


@app.exception_handler(MissingExport)
async def missingExport(_: Request, error: MissingExport):
    return JSONResponse(status_code=503, content={"error": {"code": "EXPORT_MISSING", "message": str(error)}})


@app.get("/api/health")
def health():
    return {"data": {"status": "ok", "authRequired": API_KEY is not None}, "meta": {}}


@app.get("/api/meta")
def apiMeta():
    return envelope(document("meta"))


@app.get("/api/overview")
def overview():
    return envelope(document("overview"))


@app.get("/api/opportunities")
def opportunities(
    type: str | None = Query(None, description="Opportunity type, e.g. customer_growth"),
    category: Literal["customer", "product", "market"] | None = None,
    countryCode: str | None = Query(None, min_length=3, max_length=3),
    confidence: Literal["HIGH", "MEDIUM", "LOW", "EMERGING"] | None = None,
    evidenceType: Literal["demonstrated", "predicted", "speculative"] | None = None,
    minScore: float = Query(0, ge=0, le=100),
    q: str | None = Query(None, max_length=80, description="Text search in title and explanation"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    items = document("opportunities")
    selected = [item for item in items
                if (type is None or item["type"] == type) and (category is None or item["category"] == category)
                and (countryCode is None or item["target"].get("countryCode") == countryCode.upper())
                and (confidence is None or item["confidence"]["label"] == confidence)
                and (evidenceType is None or item["evidenceType"] == evidenceType)
                and item["score"]["value"] >= minScore
                and (q is None or q.lower() in (item["title"] + " " + item["explanation"]).lower())]
    selected.sort(key=lambda item: (-item["score"]["value"], item["id"]))
    page = selected[offset:offset + limit]
    return {"data": page, "pagination": {"total": len(selected), "offset": offset, "limit": limit, "hasMore": offset + limit < len(selected)}, "meta": meta()}


@app.get("/api/opportunities/{opportunityId}")
def opportunity(opportunityId: str):
    for item in document("opportunities"):
        if item["id"] == opportunityId:
            return envelope(item)
    raise HTTPException(404, f"Opportunity {opportunityId} not found")


@app.get("/api/markets")
def markets(region: str | None = None, minCustomers: int = Query(0, ge=0)):
    items = [item for item in document("markets") if (region is None or item["region"] == region) and item["customers"] >= minCustomers]
    return envelope(items, count=len(items))


@app.get("/api/markets/geojson")
def marketsGeo():
    return envelope(document("marketsGeo"))


@app.get("/api/markets/{countryCode}")
def market(countryCode: str):
    details = document("marketDetails")
    code = countryCode.upper()
    if code not in details:
        alpha2 = {item["countryCodeAlpha2"]: item["countryCode"] for item in document("markets") if item.get("countryCodeAlpha2")}
        code = alpha2.get(code, code)
    if code not in details:
        raise HTTPException(404, f"Market {countryCode} not found")
    return envelope(details[code])


@app.get("/api/customers/{customerRef}/insights")
def customerInsights(customerRef: str):
    insights = document("customerInsights")
    if customerRef not in insights:
        raise HTTPException(404, "Unknown customer reference (use the pseudonymous CUST-... reference)")
    return envelope(insights[customerRef])


@app.get("/api/customers")
def customers(segment: str | None = None, countryCode: str | None = Query(None, min_length=3, max_length=3), limit: int = Query(25, ge=1, le=200)):
    # Top customers by priority score, pseudonymized (for dashboard browsing).
    insights = [value for value in document("customerInsights").values()
                if (segment is None or value["segment"] == segment) and (countryCode is None or value["countryCode"] == countryCode.upper())]
    insights.sort(key=lambda value: -value["priorityScore"])
    keep = ["customerRef", "countryCode", "countryName", "segment", "rfmSegment", "spendLast12mBand", "purchaseProbability60d", "predictedSpend90d", "priorityScore", "daysSinceLastOrder"]
    return envelope([{key: value[key] for key in keep} for value in insights[:limit]], total=len(insights))


@app.get("/api/products/{productId}/opportunities")
def productOpportunities(productId: str):
    products = document("products")
    if productId not in products:
        raise HTTPException(404, f"Product {productId} not found")
    product = products[productId]
    related = [item for item in document("opportunities") if item["id"] in set(product.get("opportunityIds", []))]
    return envelope({"product": product, "opportunities": related})


@app.get("/api/products")
def products(limit: int = Query(50, ge=1, le=500), category: str | None = None):
    items = [value for value in document("products").values() if "revenue" in value and (category is None or value.get("category") == category)]
    items.sort(key=lambda value: -value["revenue"])
    return envelope(items[:limit], total=len(items))


@app.get("/api/models/performance")
def performance():
    return envelope(document("performance"))


@app.get("/api/segments")
def segments():
    return envelope(document("segments"))


@app.get("/api/research")
def research():
    return envelope(document("research"))


@app.get("/api/figures")
def figures():
    return envelope(document("research")["figures"])


@app.get("/api/pipeline")
def pipeline():
    # Metadata of completed runs (cleaning log, validation checks, step order); read-only, never triggers a run
    return envelope(pipelineBundle())


@app.get("/api/reports")
def reports():
    return envelope(reportNames())


@app.get("/api/reports/{name}")
def report(name: str):
    if name not in reportNames():
        raise HTTPException(404, f"Report {name} not found")
    return envelope({"name": name, "markdown": reportText(name)})


@app.get("/api/{path:path}", include_in_schema=False)
def unknownApi(path: str):
    # Unknown API paths are JSON 404s, never the dashboard's index.html
    raise HTTPException(404, f"Unknown endpoint /api/{path}")


if FIGURES_DIR.exists():
    app.mount("/figures", StaticFiles(directory=FIGURES_DIR), name="figures")

if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        candidate = FRONTEND_DIST / path
        if path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
