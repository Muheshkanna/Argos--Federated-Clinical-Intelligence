import json
import os
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
import httpx

from server import audit_client
from server.app import app


def test_load_local_env_reads_dotenv_without_overwriting_existing(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "# comment\n"
        "AUDIT_SERVICE_URL=http://localhost:8090\n"
        "AUDIT_API_KEY=dotenv-test-key\n",
        encoding="utf-8",
    )

    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("AUDIT_SERVICE_URL", raising=False)
    monkeypatch.setenv("AUDIT_API_KEY", "already-set-key")

    audit_client.load_local_env()

    assert os.environ["AUDIT_SERVICE_URL"] == "http://localhost:8090"
    assert os.environ["AUDIT_API_KEY"] == "already-set-key"


def test_send_round_audit_handles_timeout_gracefully(monkeypatch):
    monkeypatch.setenv("AUDIT_SERVICE_URL", "http://localhost:8090")
    monkeypatch.setenv("AUDIT_API_KEY", "test-key")

    def raise_timeout(*args, **kwargs):
        raise httpx.ConnectTimeout("timed out")

    with patch("server.audit_client.httpx.post", side_effect=raise_timeout) as mock_post:
        ok = audit_client.send_round_audit(
            run_id="run-timeout",
            round_number=1,
            participating_client_ids=["hospital_1", "hospital_2"],
            client_count=2,
            metrics={"global_accuracy": 0.86, "global_loss": 0.25},
        )

    assert ok is False
    assert mock_post.call_args.kwargs["timeout"] == 1.5
    assert mock_post.call_args.kwargs["headers"]["X-Api-Key"] == "test-key"


def test_send_round_audit_posts_expected_payload(monkeypatch):
    monkeypatch.setenv("AUDIT_SERVICE_URL", "http://localhost:8090")
    monkeypatch.setenv("AUDIT_API_KEY", "test-key")

    mock_response = httpx.Response(
        201,
        request=httpx.Request("POST", "http://localhost:8090/api/rounds"),
        content=json.dumps({"id": 1}).encode("utf-8"),
    )

    with patch("server.audit_client.httpx.post", return_value=mock_response) as mock_post:
        ok = audit_client.send_round_audit(
            run_id="run-ok",
            round_number=2,
            participating_client_ids=["hospital_1", "hospital_2", "hospital_3"],
            client_count=3,
            metrics={"global_accuracy": 0.87, "global_loss": 0.16},
        )

    assert ok is True
    sent_json = mock_post.call_args.kwargs["json"]
    assert sent_json["runId"] == "run-ok"
    assert sent_json["roundNumber"] == 2
    assert sent_json["clientCount"] == 3
    assert sent_json["participatingClientIds"] == ["hospital_1", "hospital_2", "hospital_3"]
    assert "weights" not in sent_json
    assert "patient" not in sent_json


def test_fastapi_audit_proxy_degrades_gracefully_when_offline(monkeypatch):
    monkeypatch.setenv("AUDIT_SERVICE_URL", "http://127.0.0.1:59999")
    client = TestClient(app)

    response = client.get("/audit/rounds")
    assert response.status_code == 200
    body = response.json()
    assert body["available"] is False
    assert body["rounds"] == []
    assert body["error"]


def test_fastapi_audit_proxy_returns_rounds_when_online(monkeypatch):
    monkeypatch.setenv("AUDIT_SERVICE_URL", "http://localhost:8090")
    sample_rounds = [
        {
            "id": 1,
            "runId": "run-proxy-1",
            "roundNumber": 1,
            "participatingClientIds": ["hospital_1", "hospital_2"],
            "clientCount": 2,
            "metrics": {"global_accuracy": 0.86, "global_loss": 0.25},
            "recordedAtUtc": "2026-12-11T10:00:00Z",
        }
    ]
    mock_response = httpx.Response(
        200,
        request=httpx.Request("GET", "http://localhost:8090/api/rounds"),
        content=json.dumps(sample_rounds).encode("utf-8"),
    )

    with patch("server.audit_client.httpx.get", return_value=mock_response):
        client = TestClient(app)
        response = client.get("/audit/rounds?runId=run-proxy-1")

    assert response.status_code == 200
    body = response.json()
    assert body["available"] is True
    assert len(body["rounds"]) == 1
    assert body["rounds"][0]["runId"] == "run-proxy-1"


def test_strategy_aggregate_fit_sends_single_audit_record(monkeypatch, tmp_path):
    import numpy as np
    import flwr as fl
    from flwr.common import FitRes, Status, Code
    from flwr.server.client_proxy import ClientProxy
    from server.strategy import GMISStrategy

    class DummyClientProxy(ClientProxy):
        def get_properties(self, ins, timeout): pass
        def get_parameters(self, ins, timeout): pass
        def fit(self, ins, timeout): pass
        def evaluate(self, ins, timeout): pass
        def reconnect(self, ins, timeout): pass

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("AUDIT_SERVICE_URL", "http://localhost:8090")
    monkeypatch.setenv("AUDIT_API_KEY", "test-key")

    strategy = GMISStrategy(min_fit_clients=2, min_available_clients=2, run_id="run-strategy-test")
    params = fl.common.ndarrays_to_parameters([np.ones((2, 2), dtype=np.float32)])
    results = [
        (
            DummyClientProxy("cid-1"),
            FitRes(
                status=Status(code=Code.OK, message="ok"),
                parameters=params,
                num_examples=10,
                metrics={"loss": 0.4, "hospital_id": "hospital_1"},
            ),
        ),
        (
            DummyClientProxy("cid-2"),
            FitRes(
                status=Status(code=Code.OK, message="ok"),
                parameters=params,
                num_examples=12,
                metrics={"loss": 0.35, "hospital_id": "hospital_2"},
            ),
        ),
    ]

    posted_urls = []

    def fake_post(url, *args, **kwargs):
        posted_urls.append((url, kwargs))
        return httpx.Response(
            201,
            request=httpx.Request("POST", url),
            content=b"{}",
        )

    with patch("httpx.post", side_effect=fake_post):
        agg_params, agg_metrics = strategy.aggregate_fit(1, results, [])

    assert agg_params is not None
    assert agg_metrics["n_clean"] == 2
    assert len(posted_urls) == 2
    assert posted_urls[0][0].endswith("/training_round")
    assert posted_urls[1][0] == "http://localhost:8090/api/rounds"
    sent = posted_urls[1][1]["json"]
    assert sent["runId"] == "run-strategy-test"
    assert sent["roundNumber"] == 1
    assert sent["participatingClientIds"] == ["hospital_1", "hospital_2"]
    assert sent["clientCount"] == 2
