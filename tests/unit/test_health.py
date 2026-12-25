from __future__ import annotations

import pytest

from allsearch.errors import AuthError, CircuitOpenError, TransportError
from allsearch.health import HealthRegistry
from allsearch.orchestrator import Orchestrator
from tests.conftest import FakeClock


def test_circuit_opens_and_half_open():
    clock = FakeClock(0.0)
    reg = HealthRegistry(failure_threshold=2, open_seconds=10, clock=clock)
    reg.register("xai", True)
    reg.record_failure("xai", "timeout", retryable=True)
    reg.record_failure("xai", "timeout", retryable=True)
    with pytest.raises(CircuitOpenError):
        reg.ensure_closed_or_raise("xai")
    clock.advance(11)
    reg.ensure_closed_or_raise("xai")  # half-open allowed
    assert reg.get("xai").state == "half_open"
    reg.record_success("xai", 12)
    assert reg.get("xai").state == "healthy"


@pytest.mark.asyncio
async def test_probe_collapse_and_cache():
    reg = HealthRegistry(probe_ttl_seconds=60)
    calls = {"n": 0}

    async def probe():
        calls["n"] += 1
        return {"ok": True}

    a = await reg.probe_once("tavily", probe)
    b = await reg.probe_once("tavily", probe)
    assert a == b == {"ok": True}
    assert calls["n"] == 1


class FakeProbeTransport:
    def __init__(self, *, payload=None, exc=None):
        self.payload = payload
        self.exc = exc
        self.calls = []

    async def request_json(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        if self.exc is not None:
            raise self.exc
        return self.payload


@pytest.mark.asyncio
async def test_health_probe_xai_models_healthy(base_config):
    transport = FakeProbeTransport(payload={"data": [{"id": "grok-4.20"}, {"id": "grok-other"}]})
    orch = Orchestrator(base_config, transport=transport)
    health = await orch.health(probe=True)
    assert health.status == "ok"
    xai = next(p for p in health.providers if p.name == "xai")
    assert xai.state == "healthy"
    assert xai.last_error_code is None
    assert len(transport.calls) == 1
    method, url, kwargs = transport.calls[0]
    assert method == "GET"
    assert url == f"{base_config.xai.base_url.rstrip('/')}/models"
    assert url.endswith("/models")
    assert kwargs["headers"]["Authorization"].startswith("Bearer ")
    assert kwargs["deadline_seconds"] <= 10.0
    assert "test-xai-key" not in str(health.model_dump())


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "exc,expected_code",
    [
        (AuthError("authentication failed (403)", provider="xai", status_code=403), "auth_error"),
        (TransportError("provider HTTP 404", retryable=False, status_code=404), "transport_error"),
    ],
)
async def test_health_probe_xai_auth_failure_degrades(base_config, exc, expected_code):
    transport = FakeProbeTransport(exc=exc)
    orch = Orchestrator(base_config, transport=transport)
    health = await orch.health(probe=True)
    assert health.status == "degraded"
    xai = next(p for p in health.providers if p.name == "xai")
    assert xai.state == "degraded"
    assert xai.last_error_code == expected_code
    assert any("xai_probe_failed" in w for w in health.warnings)


@pytest.mark.asyncio
async def test_health_probe_xai_model_not_listed_degrades(base_config):
    transport = FakeProbeTransport(payload={"data": [{"id": "some-other-model"}]})
    orch = Orchestrator(base_config, transport=transport)
    health = await orch.health(probe=True)
    assert health.status == "degraded"
    xai = next(p for p in health.providers if p.name == "xai")
    assert xai.state == "degraded"
    assert xai.last_error_code == "model_not_listed"
    assert "model_not_listed" in health.warnings


@pytest.mark.asyncio
async def test_health_passive_does_not_call_transport(base_config):
    transport = FakeProbeTransport(exc=AssertionError("offline probe must not make requests"))
    orch = Orchestrator(base_config, transport=transport)
    health = await orch.health(probe=False)
    assert health.status == "ok"
    assert transport.calls == []
