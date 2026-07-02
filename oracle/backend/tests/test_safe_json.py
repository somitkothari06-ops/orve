"""SafeJSONResponse tests — the structural fix for the Tata Capital
NaN-in-response crash. Any endpoint, present or future, gets this for free
via app.main's default_response_class, not by remembering to call a helper."""

import math

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.safe_json import SafeJSONResponse, sanitize_for_json


def test_sanitize_replaces_nan_and_inf_with_none():
    assert sanitize_for_json(float("nan")) is None
    assert sanitize_for_json(float("inf")) is None
    assert sanitize_for_json(float("-inf")) is None
    assert sanitize_for_json(1.5) == 1.5


def test_sanitize_recurses_through_dicts_and_lists():
    payload = {"a": float("nan"), "b": [1.0, float("inf"), {"c": float("-inf"), "d": "ok"}]}
    cleaned = sanitize_for_json(payload)
    assert cleaned == {"a": None, "b": [1.0, None, {"c": None, "d": "ok"}]}


def test_endpoint_with_nan_in_response_does_not_500():
    """End-to-end: an endpoint that returns a raw NaN (exactly what a
    rolling-window indicator on thin price history produces) must serialize
    cleanly via the app's default_response_class, not 500."""
    app = FastAPI(default_response_class=SafeJSONResponse)

    @app.get("/nan-test")
    def nan_test():
        return {"value": float("nan"), "ok_value": 42.0, "nested": {"x": float("inf")}}

    client = TestClient(app)
    response = client.get("/nan-test")
    assert response.status_code == 200
    body = response.json()
    assert body == {"value": None, "ok_value": 42.0, "nested": {"x": None}}
