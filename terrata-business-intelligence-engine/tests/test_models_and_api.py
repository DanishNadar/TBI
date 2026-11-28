# Serialized model loading, exported schemas, and the REST API contract.

import joblib
import pytest

from opportunityEngine.config import PATHS, loadFrame, loadJson
from opportunityEngine.export.schemas import SCHEMA_VERSION, MarketSummary, Opportunity
from opportunityEngine.models.modelFactory import frameFor
from tests.conftest import requiresOutputs

pytestmark = requiresOutputs("opportunities", "meta", "repeatPurchase", "customerValue")


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    from app import app
    return TestClient(app)


@pytest.mark.parametrize("prefix, metrics", [("repeatPurchase", "repeatPurchase"), ("customerValue", "customerValue")])
def test_best_models_load_and_predict(prefix, metrics):
    best = loadJson("metrics", metrics)["bestModel"]
    bundle = joblib.load(PATHS["models"] / f"{prefix}_{best}.joblib")
    sample = loadFrame("features", f"{prefix}_test").head(50)
    frame = frameFor(sample, bundle["features"])
    predictions = bundle["model"].predict_proba(frame)[:, 1] if prefix == "repeatPurchase" else bundle["model"].predict(frame)
    assert len(predictions) == 50
    assert (predictions >= 0).all()


def test_every_serialized_model_loads():
    # Bundles must unpickle outside the process that trained them (no __main__ references).
    bundles = sorted(PATHS["models"].glob("*.joblib"))
    assert len(bundles) >= 15
    for path in bundles:
        assert joblib.load(path), path.name


def test_exported_opportunities_match_schema():
    items = loadJson("api", "opportunities")
    assert items, "no opportunities exported"
    for item in items:
        Opportunity.model_validate(item)
    assert len({item["id"] for item in items}) == len(items)
    for item in items:
        assert 0 <= item["score"]["value"] <= 100
        assert item["score"]["value"] == pytest.approx(sum(component["contribution"] for component in item["score"]["components"]), abs=0.05)


def test_exports_contain_no_raw_customer_ids():
    insights = loadJson("api", "customerInsights")
    raw = {str(int(value)) for value in loadFrame("processed", "customerOrders")["customerId"].unique()[:200]}
    for reference, insight in list(insights.items())[:200]:
        assert reference.startswith("CUST-")
        assert "customerId" not in insight
    text = (PATHS["api"] / "opportunities.json").read_text(encoding="utf-8")
    assert '"customerId"' not in text
    assert not any(f'"customerRef": "{value}"' in text for value in raw)


def test_markets_match_schema():
    for market in loadJson("api", "markets"):
        MarketSummary.model_validate(market)


def test_api_envelope_and_filters(client):
    response = client.get("/api/opportunities", params={"category": "market", "limit": 5})
    assert response.status_code == 200
    body = response.json()
    assert set(body) >= {"data", "meta", "pagination"}
    assert body["meta"]["schemaVersion"] == SCHEMA_VERSION
    assert all(item["category"] == "market" for item in body["data"])
    scores = [item["score"]["value"] for item in body["data"]]
    assert scores == sorted(scores, reverse=True)


def test_api_single_resources(client):
    first = client.get("/api/opportunities", params={"limit": 1}).json()["data"][0]
    assert client.get(f"/api/opportunities/{first['id']}").json()["data"]["id"] == first["id"]
    market = client.get("/api/markets/DEU").json()["data"]
    assert market["countryCode"] == "DEU" and market["monthlyRevenue"]
    assert client.get("/api/markets/DE").json()["data"]["countryCode"] == "DEU"
    reference = next(iter(loadJson("api", "customerInsights")))
    assert client.get(f"/api/customers/{reference}/insights").json()["data"]["customerRef"] == reference
    product = client.get("/api/products", params={"limit": 1}).json()["data"][0]["productId"]
    assert client.get(f"/api/products/{product}/opportunities").status_code == 200
    performance = client.get("/api/models/performance").json()["data"]
    assert {"repeatPurchase", "customerValue", "recommendations", "geographic"} <= set(performance)


def test_api_errors_use_envelope(client):
    response = client.get("/api/opportunities/opp-missing")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
    assert client.get("/api/customers/12346/insights").status_code == 404
    assert client.get("/api/opportunities", params={"limit": 0}).status_code == 422
