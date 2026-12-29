"""Shared bounded async HTTP client with retries and redaction."""

from __future__ import annotations

import asyncio
from random import SystemRandom
from typing import Any

import httpx

from allsearch import __version__
from allsearch.errors import (
    AuthError,
    ProviderContractError,
    TimeoutError_,
    TransportError,
    redact_text,
)

_jitter = SystemRandom()


class HttpTransport:
    def __init__(
        self,
        *,
        timeout_seconds: float = 30.0,
        max_response_bytes: int = 33_554_432,
        max_retries: int = 2,
        client: httpx.AsyncClient | None = None,
        max_concurrency: int = 4,
    ) -> None:
        self.timeout_seconds = timeout_seconds
        self.max_response_bytes = max_response_bytes
        self.max_retries = max_retries
        self._slots = asyncio.Semaphore(max_concurrency)
        self._client = client
        self._owned_client = client is None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.timeout_seconds),
                follow_redirects=False,
                headers={"User-Agent": f"AllSearch/{__version__}"},
            )
        return self._client

    async def aclose(self) -> None:
        if self._client is not None and self._owned_client:
            await self._client.aclose()
            self._client = None

    async def request_json(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        json: dict[str, Any] | None = None,
        deadline_seconds: float | None = None,
        provider: str | None = None,
        allow_list: bool = False,
        form: dict[str, str] | None = None,
        retries: int | None = None,
        no_retry_statuses: frozenset[int] = frozenset(),
    ) -> Any:
        """One JSON request with bounded retries.

        The root must be an object unless ``allow_list`` is set. ``form`` sends
        an urlencoded body instead of JSON (OAuth token endpoints).
        """
        remaining = deadline_seconds if deadline_seconds is not None else self.timeout_seconds
        try:
            async with asyncio.timeout(remaining):
                return await self._attempts(
                    method,
                    url,
                    headers,
                    json,
                    remaining,
                    provider,
                    allow_list,
                    form,
                    retries,
                    no_retry_statuses,
                )
        except TimeoutError as exc:
            raise TimeoutError_("request deadline exceeded") from exc

    async def _attempts(
        self,
        method: str,
        url: str,
        headers: dict[str, str] | None,
        json: dict[str, Any] | None,
        remaining: float,
        provider: str | None,
        allow_list: bool,
        form: dict[str, str] | None,
        retries: int | None,
        no_retry_statuses: frozenset[int],
    ) -> Any:
        max_retries = self.max_retries if retries is None else max(0, retries)
        attempt = 0
        last_exc: BaseException | None = None

        while attempt <= max_retries:
            attempt += 1
            if remaining <= 0:
                raise TimeoutError_("request deadline exceeded")
            timeout = min(self.timeout_seconds, remaining)
            started = asyncio.get_event_loop().time()
            try:
                client = await self._get_client()
                async with (
                    self._slots,
                    client.stream(
                        method.upper(),
                        url,
                        headers=headers,
                        json=json if form is None else None,
                        data=form,
                        timeout=timeout,
                    ) as stream,
                ):
                    content = bytearray()
                    async for chunk in stream.aiter_bytes():
                        if len(content) + len(chunk) > self.max_response_bytes:
                            raise TransportError(
                                f"response exceeds max_response_bytes ({self.max_response_bytes})",
                                retryable=False,
                                status_code=stream.status_code,
                            )
                        content.extend(chunk)
                    # aiter_bytes already decoded Content-Encoding.
                    response = httpx.Response(
                        stream.status_code,
                        content=bytes(content),
                        headers={
                            k: v
                            for k, v in stream.headers.items()
                            if k in ("content-type", "retry-after")
                        },
                    )

                if response.status_code in {401, 403}:
                    raise AuthError(
                        f"authentication failed ({response.status_code}): "
                        f"{redact_text(response.text[:200])}",
                        provider=provider,
                        status_code=response.status_code,
                    )

                if response.status_code == 400:
                    raise ProviderContractError(
                        f"bad request from provider: {redact_text(response.text[:300])}",
                        provider=provider,
                    )

                if response.status_code in {408, 429} or response.status_code >= 500:
                    retryable = True
                    retry_after = response.headers.get("Retry-After")
                    delay = 0.2 * attempt + _jitter.uniform(0, 0.2)
                    if retry_after:
                        try:
                            delay = min(5.0, float(retry_after))
                        except ValueError:
                            pass
                    last_exc = TransportError(
                        f"provider HTTP {response.status_code}: {redact_text(response.text[:200])}",
                        retryable=retryable,
                        status_code=response.status_code,
                    )
                    if (
                        response.status_code not in no_retry_statuses
                        and attempt <= max_retries
                        and remaining - (asyncio.get_event_loop().time() - started) > delay
                    ):
                        await asyncio.sleep(delay)
                        remaining -= asyncio.get_event_loop().time() - started
                        continue
                    raise last_exc

                if response.status_code >= 400:
                    raise TransportError(
                        f"provider HTTP {response.status_code}: {redact_text(response.text[:300])}",
                        retryable=False,
                        status_code=response.status_code,
                    )

                try:
                    data = response.json()
                except ValueError as exc:
                    raise ProviderContractError(
                        "provider returned non-JSON response",
                        provider=provider,
                    ) from exc
                if not isinstance(data, dict) and not (allow_list and isinstance(data, list)):
                    raise ProviderContractError(
                        "provider JSON root must be an object",
                        provider=provider,
                    )
                return data
            except (TimeoutError, httpx.TimeoutException) as exc:
                last_exc = TimeoutError_(str(exc) or "http timeout")
            except (httpx.TransportError, httpx.NetworkError) as exc:
                last_exc = TransportError(redact_text(str(exc)), retryable=True)
            except (AuthError, ProviderContractError, TransportError, TimeoutError_):
                raise
            except Exception as exc:  # pragma: no cover
                last_exc = TransportError(redact_text(str(exc)), retryable=False)

            elapsed = asyncio.get_event_loop().time() - started
            remaining -= elapsed
            if attempt <= max_retries and remaining > 0.05:
                await asyncio.sleep(0.15 * attempt + _jitter.uniform(0, 0.1))
                continue
            break

        if last_exc is None:
            raise TransportError("request not attempted", retryable=False)
        raise last_exc

    async def request_form(
        self,
        url: str,
        form: dict[str, str],
        *,
        headers: dict[str, str] | None = None,
        deadline_seconds: float | None = None,
        provider: str | None = None,
    ) -> dict[str, Any]:
        return await self.request_json(
            "POST",
            url,
            headers=headers,
            form=form,
            deadline_seconds=deadline_seconds,
            provider=provider,
        )
