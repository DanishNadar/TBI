# Service hardening used by the Terrata integration: API-key protection, pipeline metadata and report endpoints,
# and the environment-managed pseudonym salt.

import importlib

import pytest

from opportunityEngine.explainability import evidence
from tests.conftest import requiresOutputs


def _client(monkeypatch, apiKey=None):
    from fastapi.testclient import TestClient
    if apiKey:
        monkeypatch.setenv("OPPORTUNITY_API_KEY", apiKey)
    else:
        monkeypatch.delenv("OPPORTUNITY_API_KEY", raising=False)
    import app as appModule
    importlib.reload(appModule)
    return TestClient(appModule.app)


@requiresOutputs("meta")
def test_api_key_is_required_when_configured(monkeypatch):
    client = _client(monkeypatch, "test-engine-key-0123456789")
    assert client.get("/api/health").status_code == 200
    denied = client.get("/api/meta")
    assert denied.status_code == 401 and denied.json()["error"]["code"] == "UNAUTHORIZED"
    assert client.get("/api/meta", headers={"X-Engine-Key": "wrong"}).status_code == 401
    assert client.get("/api/meta", headers={"X-Engine-Key": "test-engine-key-0123456789"}).status_code == 200


@requiresOutputs("meta")
def test_pipeline_and_reports_are_read_only_metadata(monkeypatch):
    client = _client(monkeypatch)
    pipeline = client.get("/api/pipeline").json()["data"]
    assert pipeline["cleaningLog"][0]["step"] == "raw"
    assert all(check["passed"] in (True, False) for check in pipeline["validation"])
    names = client.get("/api/reports").json()["data"]
    assert "final_report" in names
    assert client.get("/api/reports/final_report").json()["data"]["markdown"].startswith("#")
    for name in ("..%2Fsecrets", "secrets", "..%2F..%2FREADME"):
        response = client.get(f"/api/reports/{name}")
        assert response.status_code == 404 and response.json()["error"]["code"] == "NOT_FOUND"


def test_pseudonym_salt_from_environment(monkeypatch):
    monkeypatch.delenv("OPPORTUNITY_PSEUDONYM_SALT", raising=False)
    monkeypatch.delenv("OPPORTUNITY_ENV", raising=False)
    caseStudy = evidence.pseudonymize(12346)
    monkeypatch.setenv("OPPORTUNITY_PSEUDONYM_SALT", "a-secret-salt-for-tenant-data")
    assert evidence.pseudonymize(12346) != caseStudy
    monkeypatch.setenv("OPPORTUNITY_PSEUDONYM_SALT", "short")
    with pytest.raises(evidence.PseudonymSaltError):
        evidence.pseudonymize(12346)
    monkeypatch.delenv("OPPORTUNITY_PSEUDONYM_SALT")
    monkeypatch.setenv("OPPORTUNITY_ENV", "production")
    with pytest.raises(evidence.PseudonymSaltError):
        evidence.pseudonymize(12346)
