"""Regressions for the 0.3.1 audit. No external providers or credentials."""

import asyncio
import json
import os
from dataclasses import replace
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import httpx
import pytest
from mcp.server.fastmcp.exceptions import ToolError

from allsearch.cache import MemoryCache
from allsearch.compact import project_record
from allsearch.config import load_config
from allsearch.coverage import evaluate
from allsearch.errors import ConfigError, TimeoutError_, TransportError
from allsearch.health import HealthRegistry
from allsearch.intent import analyze
from allsearch.merge import dedupe_key
from allsearch.models import FetchRequest, FetchResponse, ResultItem, SearchRequest
from allsearch.records import RecordStore, RecordTooLarge
from allsearch.server import build_mcp
from allsearch.session import SessionLimits, SessionRegistry, fetch_key
from allsearch.transport import HttpTransport
from tests.conftest import FakeClock, make_orchestrator

URL = "https://example.org/item"


def test_record_limits_are_non_destructive(tmp_path):
    foreign = tmp_path / "settings.json"
    foreign.write_text("{}", encoding="utf8")
    mode = tmp_path.stat().st_mode
    store = RecordStore(tmp_path, max_bytes=8192, max_bytes_per_owner=4096)
    directory = tmp_path / ("a" * 16 + "_" + "b" * 24 + ".json")
    directory.mkdir()
    lookalike = tmp_path / ("e" * 16 + "_" + "d" * 24 + ".json")
    lookalike.write_text("{}", encoding="utf8")
    os.utime(lookalike, (1, 1))
    old = store.put("fetch", {"content": "a" * 2300}, owner="a")
    other = store.put("fetch", {"content": "b" * 2300}, owner="b")
    with pytest.raises(RecordTooLarge):
        store.put("fetch", {"content": "界" * 2000}, owner="a")
    assert lookalike.exists()
    assert store.get(old, owner="a")
    new = store.put("fetch", {"content": "c" * 2300}, owner="a")
    assert not store.get(old, owner="a")
    assert store.get(new, owner="a") and store.get(other, owner="b")
    assert foreign.read_text() == "{}" and directory.is_dir() and tmp_path.stat().st_mode == mode


def test_redaction_and_cache_bytes(tmp_path):
    store = RecordStore(tmp_path)
    cache = MemoryCache(max_bytes=512)
    obj = {
        "query": "api_key=syntheticSampleValue",
        "url": URL + "?token=hide-me&view=all",
        "metadata": {"access_token": "secret-data", "total_tokens": 99},
    }
    rid = store.put("search", obj)
    cache.set("key", obj, 30)
    for value in [cache.get("key"), store.get(rid)["response"]]:
        assert value["metadata"]["total_tokens"] == 99 and "view=all" in value["url"]
        for marker in ("syntheticSampleValue", "hide-me", "secret-data"):
            assert marker not in json.dumps(value)
            assert marker not in next(tmp_path.glob("*.json")).read_text()
    cache.set("a", "a" * 300, 30)
    cache.set("b", "b" * 300, 30)
    assert cache.get("a") is None
    cache.set("b", "z" * 600, 30)
    assert cache.get("b") == "b" * 300


@pytest.mark.parametrize(
    "field,key", [("results", "content"), ("comments", "text"), ("threads", "body")]
)
def test_item_full_text(field, key):
    text = '中😀"\\' * 1000
    record = {"kind": "search", "result_id": "a" * 24, "response": {field: [{key: text}]}}
    page = project_record(record, fields=[field], limit=1, offset=0, max_bytes=8192)
    assert page["truncated"] and page["next_offset"] is None
    offset = 0
    out = []
    while offset is not None:
        page = project_record(
            record, fields=[field], item_index=0, limit=10000, offset=offset, max_bytes=512
        )
        assert page["kind"] == "search"
        out.append(page["data"]["content"])
        offset = page["next_offset"]
    assert "".join(out) == text


@pytest.fixture
async def tools(base_config):
    orch, server = build_mcp(base_config)
    try:
        yield orch, {tool.name: tool.fn for tool in server._tool_manager.list_tools()}
    finally:
        await orch.aclose()


async def test_errors_are_retried_and_never_echo_rejected_input(tools, monkeypatch):
    orch, api = tools
    bad = await api["fetch"](url="https://user:private@example.org")
    assert bad.isError and "private" not in bad.content[0].text
    fail = AsyncMock(return_value=FetchResponse(status="error", url=URL))
    monkeypatch.setattr(orch, "fetch", fail)
    for _ in range(2):
        assert (await api["fetch"](url=URL)).isError
    assert fail.await_count == 2


async def test_overflow_is_a_tool_error(base_config, monkeypatch):
    orch, server = build_mcp(replace(base_config, record_max_bytes=4096))
    try:
        fetch = next(t.fn for t in server._tool_manager.list_tools() if t.name == "fetch")
        monkeypatch.setattr(
            orch,
            "fetch",
            AsyncMock(return_value=FetchResponse(status="ok", url=URL, content="x" * 5000)),
        )
        with pytest.raises(ToolError, match="record_too_large"):
            await fetch(url=URL)
    finally:
        await orch.aclose()


@pytest.mark.parametrize("cap,n,q", [(512, 20000, 0), (8192, 6400, 1378), (16384, 13800, 2160)])
async def test_final_text_size_includes_session(tools, monkeypatch, cap, n, q):
    orch, api = tools
    original = "a" * (n - q) + '"' * q
    response = FetchResponse(status="ok", url=URL, content=original)
    monkeypatch.setattr(orch, "fetch", AsyncMock(return_value=response))
    rid = (await api["fetch"](url=URL)).structuredContent["result_id"]
    for offset in [0, 0, 1, 2, 3, 4]:
        result = await api["read_result"](
            result_id=rid, fields=["content"], limit=20000, max_bytes=cap, offset=offset
        )
        assert len(result.content[0].text.encode()) <= cap
        page = result.structuredContent
        assert page["data"]["content"] == original[offset : page["next_offset"]]


def test_site_and_time_require_same_result():
    intent = analyze("Hacker News discussion of SQLite from the past 3 days")
    now = datetime(2026, 1, 2, tzinfo=UTC)
    old = ResultItem(
        id="r1", url="https://news.ycombinator.com/item?id=1", published_at="2000-01-01"
    )
    recent = ResultItem(id="r2", url=URL, published_at="2026-01-01T00:00:00Z")
    assert evaluate(intent, [old, recent], [], [], now=now).status == "insufficient"
    old.published_at = recent.published_at
    assert evaluate(intent, [old], [], [], now=now).status == "sufficient"


async def test_native_refresh_isolated_and_refills(base_config, monkeypatch):
    orch = make_orchestrator(replace(base_config, native_sources=True))
    provider = AsyncMock(side_effect=[{"id": 1, "title": "old"}, {"id": 1, "title": "new"}])
    monkeypatch.setattr(orch.transport, "request_json", provider)
    url = "https://news.ycombinator.com/item?id=1"
    assert [
        (await orch.fetch(FetchRequest(url=url, fresh=f))).title for f in [False, True, False]
    ] == ["old", "new", "new"]
    assert provider.await_count == 2


async def test_news_ttl(base_config):
    orch = make_orchestrator(base_config)
    req = SearchRequest(query="updates", mode="news")
    for hit in [False, True]:
        result = await orch.search(req)
        assert result.cache.hit == hit
        assert result.cache.ttl_seconds == base_config.cache.news_ttl_seconds


def test_repeat_ttl_and_history_are_bounded():
    clock = FakeClock()
    sessions = SessionRegistry(SessionLimits(window_seconds=45, max_fetches=0), clock=clock)
    state = sessions.get("test")
    sessions.remember(state, "searches", "q", "rid", ttl=30)
    sessions.charge(state, "fetch")
    assert not state.fetch_times
    sessions.observe(state, "search", urls=[URL], content_urls=[URL])
    clock.advance(20)
    assert sessions.previous(state, "searches", "q")
    clock.advance(11)
    assert sessions.previous(state, "searches", "q") is None
    clock.advance(15)
    sessions.observe(state, "search")
    assert not state.urls and not state.read_content


def test_resource_identity():
    urls = [URL + s for s in ("", "/", "?ref=a", "?ref=b", "?x=1&x=2", "?x=2&x=1")]
    assert len({fetch_key(u, None, 100) for u in urls}) == len(urls)
    assert len({dedupe_key(u) for u in urls}) == len(urls)


@pytest.mark.parametrize("cancel_leader", [True, False])
async def test_probe_cancellation(cancel_leader):
    reg = HealthRegistry()
    gate = asyncio.Event()
    lead = asyncio.create_task(reg.probe_once("p", gate.wait))
    await asyncio.sleep(0)
    waiter = asyncio.create_task(reg.probe_once("p", gate.wait))
    await asyncio.sleep(0)
    if cancel_leader:
        lead.cancel()
    else:
        waiter.cancel()
        await asyncio.sleep(0)
        gate.set()
    await asyncio.wait_for(asyncio.gather(lead, waiter, return_exceptions=True), 1)
    assert waiter.cancelled()
    assert lead.cancelled() if cancel_leader else lead.result() is True
    assert not reg._inflight_probes


async def test_search_cancellation_joins_jobs(base_config, monkeypatch):
    orch = make_orchestrator(base_config)
    jobs = []
    ready = asyncio.Event()

    async def block(*args, **kwargs):
        jobs.append(asyncio.current_task())
        if len(jobs) == 2:
            ready.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(orch, "_site_discovery", block)
    monkeypatch.setattr(orch.xai, "search", block)
    task = asyncio.create_task(orch.search(SearchRequest(query="sample")))
    await asyncio.wait_for(ready.wait(), 2)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert all(j.done() for j in jobs)


async def test_response_limit_stops_stream():
    class Chunks(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b"123"
            yield b"456"
            pytest.fail("read past cap")

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda req: httpx.Response(200, stream=Chunks()))
    ) as client:
        transport = HttpTransport(client=client, max_response_bytes=5)
        with pytest.raises(TransportError, match="max_response_bytes"):
            await transport.request_json("GET", URL)


async def test_shared_slots_and_deadline():
    active = peak = 0

    async def handle(request):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        try:
            await asyncio.sleep(0.02)
            return httpx.Response(200, json={})
        finally:
            active -= 1

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        transport = HttpTransport(client=client, max_concurrency=2)
        await asyncio.gather(*(transport.request_json("GET", URL) for _ in range(6)))
        assert peak == 2
        with pytest.raises(TimeoutError_):
            await transport.request_json("GET", URL, deadline_seconds=0.001)
        assert active == 0


def test_bad_cache_backend(clean_env, tmp_path):
    clean_env.setenv("ALLSEARCH_CACHE_BACKEND", "unknown")
    with pytest.raises(ConfigError, match="CACHE_BACKEND"):
        load_config(env_file=tmp_path / "absent")


async def test_fetch_deadline_and_dns_outside_loop(base_config, monkeypatch):
    import threading

    import allsearch.orchestrator as module

    loop_thread = threading.get_ident()
    resolver = []

    def resolve(url, **kwargs):
        resolver.append(threading.get_ident())
        return url

    async def stall(*args, **kwargs):
        await asyncio.Event().wait()

    config = replace(
        base_config,
        fetch_dns_check="always",
        reliability=replace(base_config.reliability, timeout_seconds=0.2),
    )
    orch = make_orchestrator(config)
    monkeypatch.setattr(module, "validate_public_http_url", resolve)
    monkeypatch.setattr(orch.firecrawl, "scrape", stall)
    result = await asyncio.wait_for(orch.fetch(FetchRequest(url=URL)), 2)
    assert result.errors[0].code == "timeout"
    assert resolver and resolver[0] != loop_thread


def test_debug_logging_suppresses_transport_data(monkeypatch, caplog):
    import logging

    from allsearch.__main__ import _configure_logging

    for name in (
        "httpx",
        "httpcore",
        "mcp",
        "mcp.server.lowlevel.server",
        "mcp.server.streamable_http_manager",
    ):
        monkeypatch.setattr(logging.getLogger(name), "level", logging.DEBUG)
    with caplog.at_level(logging.DEBUG):
        _configure_logging("DEBUG")
        logging.getLogger("httpx").info("GET https://example.org/?key=synthetic-code")
        logging.getLogger("httpcore.http11").debug("synthetic-code")
    assert "synthetic-code" not in caplog.text
