# R model outputs, exported schemas, and the REST API contract.

import subprocess

import pandas as pd
import pytest

from opportunityEngine.config import PATHS, REPO_ROOT, loadFrame, loadJson
from opportunityEngine.export.schemas import SCHEMA_VERSION, MarketSummary, Opportunity
from opportunityEngine.rModels import R_RESULTS, rscriptPath
from tests.conftest import requiresOutputs

pytestmark = requiresOutputs("opportunities", "meta", "repeatPurchase", "customerValue")


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    from app import app
    return TestClient(app)


@pytest.mark.parametrize("task, name, column", [("repeatPurchase", "testProbabilities", "purchased"), ("customerValue", "testPredictions", "futureRevenue")])
def test_r_test_predictions_cover_the_best_model(task, name, column):
    best = loadJson("metrics", task)["bestModel"]
    predictions = pd.read_csv(R_RESULTS / task / f"{name}.csv")
    assert len(predictions) == len(pd.read_csv(PATHS["features"] / "r" / f"{task}_test.csv", usecols=[column]))
    assert (predictions[best] >= 0).all()
    if task == "repeatPurchase":
        assert (predictions[best] <= 1).all()


def test_r_unit_tests_pass():
    # The R model code has its own testthat suite, including loading every saved .rds model in a fresh session
    try:
        rscript = rscriptPath()
    except FileNotFoundError:
        pytest.skip("R is not installed")
    completed = subprocess.run([rscript, "R/tests/runTests.R"], cwd=REPO_ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               stdin=subprocess.DEVNULL)
    # testthat can crash while R shuts down under a captured pipe on Windows, so the verdict is read from its summary line
    assert "[ FAIL 0 |" in completed.stdout and "PASS" in completed.stdout, completed.stdout[-3000:] + completed.stderr[-3000:]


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
