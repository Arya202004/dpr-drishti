"""Gemini client failure paths: budget ceiling, retries, rejected key, bad answers, discovery (no network, no sleeping).

@module   tests.test_gemini_failures
@layer    llm
@stability stable
"""

from __future__ import annotations

import json

import pytest

from server import config
from server.llm import gemini as G


class Resp:
    def __init__(self, status=200, text="", body=None):
        self.status_code = status
        self.text = text or (json.dumps(body) if body is not None else "")
        self._body = body

    def json(self):
        if self._body is None:
            raise ValueError("no json")
        return self._body


def ok_body(obj):
    return {"candidates": [{"content": {"parts": [{"text": json.dumps(obj)}]}}]}


class Quota:
    def __init__(self):
        self.failures, self.successes = [], 0

    def allow(self):
        return True, ""

    def wait_for_token(self, max_wait=75.0):
        return True

    def record_call(self):
        pass

    def record_success(self):
        self.successes += 1

    def record_failure(self, reason="", quota=False):
        self.failures.append((reason, quota))

    def backoff(self, attempt, retry_after=None, base=2.0):
        return 0.0


class Cache(dict):
    def put(self, k, v):
        self[k] = v


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr(config, "MOCK_LLM", False)
    monkeypatch.setattr(G.time, "sleep", lambda s: None)
    g = G.Gemini(api_key="test-key", budget=5)
    g._quota, g.cache = Quota(), Cache()
    return g


def stub(monkeypatch, posts, gets=None):
    seen = {"post": 0, "get": 0}

    def post(url, **kw):
        seen["post"] += 1
        r = posts[min(seen["post"] - 1, len(posts) - 1)]
        if isinstance(r, Exception):
            raise r
        return r

    def get(url, **kw):
        seen["get"] += 1
        r = (gets or [Resp(200, body={"models": []})])[0]
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(G.requests, "post", post)
    monkeypatch.setattr(G.requests, "get", get)
    return seen


def test_success_is_parsed_cached_and_free_the_second_time(client, monkeypatch):
    seen = stub(monkeypatch, [Resp(200, body=ok_body({"ok": True}))])
    assert client.generate_json("t", "p") == {"ok": True}
    assert client.generate_json("t", "p") == {"ok": True}
    assert seen["post"] == 1 and client.cached == 1 and client._quota.successes == 1


def test_rate_limit_retries_never_exceed_the_budget_of_the_job(client, monkeypatch):
    """M-8: 3 attempts x 3 models + discovery used to send about 18 requests for a budget of 12."""
    seen = stub(monkeypatch, [Resp(429, text='{"error": "rate", "retryDelay": "1s"}')])
    assert client.generate_json("t", "p") is None
    assert client.calls == client.budget == 5
    assert seen["post"] + seen["get"] == 5
    assert "call budget exhausted" in client.errors
    # a second logical call on the exhausted client sends nothing
    before = seen["post"]
    assert client.generate_json("t", "other") is None and seen["post"] == before


def test_daily_quota_stops_at_once(client, monkeypatch):
    seen = stub(monkeypatch, [Resp(429, text="Quota exceeded: requests per day")])
    assert client.generate_json("t", "p") is None
    assert seen["post"] == 1 and "daily quota exhausted" in client.errors and client._quota.failures[0][1] is True


def test_a_rejected_key_returns_none_without_raising_and_is_not_retried(client, monkeypatch):
    for status, text in ((400, "API key not valid"), (401, "denied"), (403, "denied")):
        client.errors.clear()
        seen = stub(monkeypatch, [Resp(status, text=text)])
        assert client.generate_json("t" + str(status), "p") is None
        assert seen["post"] == 1 and "API key rejected" in client.errors


def test_a_missing_model_falls_through_to_the_next_model(client, monkeypatch):
    monkeypatch.setattr(config, "GEMINI_FALLBACK_MODELS", ["fallback-model"])
    seen = stub(monkeypatch, [Resp(404, text="model not found"), Resp(200, body=ok_body({"x": 1}))])
    assert client.generate_json("t", "p") == {"x": 1}
    assert seen["post"] == 2 and client.model == "fallback-model"


def test_server_errors_are_retried_within_the_budget_then_give_up(client, monkeypatch):
    seen = stub(monkeypatch, [Resp(503, text="down")])
    assert client.generate_json("t", "p") is None
    assert seen["post"] + seen["get"] <= client.budget
    assert client._quota.failures and client._quota.failures[0][0] == "HTTP 503"


def test_network_errors_and_garbage_answers_return_none(client, monkeypatch):
    stub(monkeypatch, [OSError("connection reset")])
    assert client.generate_json("t", "p") is None and any(e.startswith("network") for e in client.errors)
    client.errors.clear()
    client.calls = 0
    stub(monkeypatch, [Resp(200, body={"candidates": [{"content": {"parts": [{"text": "not json"}]}}]})])
    assert client.generate_json("t2", "p") is None and any(e.startswith("bad response") for e in client.errors)


def test_discovery_finds_flash_models_and_a_failed_listing_is_harmless(client, monkeypatch):
    names = {"models": [{"name": "models/gemini-9-flash", "supportedGenerationMethods": ["generateContent"]},
                        {"name": "models/gemini-9-flash-preview", "supportedGenerationMethods": ["generateContent"]},
                        {"name": "models/gemini-9-pro", "supportedGenerationMethods": ["generateContent"]},
                        {"name": "models/embed", "supportedGenerationMethods": ["embedContent"]}]}
    stub(monkeypatch, [Resp(200)], gets=[Resp(200, body=names)])
    assert client._discover(["skip"]) == ["gemini-9-flash"]
    stub(monkeypatch, [Resp(200)], gets=[OSError("offline")])
    assert client._discover([]) == [] and any(e.startswith("model list") for e in client.errors)


def test_images_stay_on_the_server_unless_the_operator_opts_in(client, monkeypatch):
    monkeypatch.setattr(config, "AI_SEND_IMAGES", False)
    seen = stub(monkeypatch, [Resp(200, body=ok_body({"a": 1}))])
    assert client.generate_json("t", "p", images=[b"png"]) is None and seen["post"] == 0
    assert any("images are not sent" in e for e in client.errors)


def test_ping_reports_the_last_error_when_nothing_answers(client, monkeypatch):
    stub(monkeypatch, [Resp(500, text="x")])
    out = client.ping()
    assert out["ok"] is False and out["error"]
