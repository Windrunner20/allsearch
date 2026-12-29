"""URL canonicalization and SSRF destination validation."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from allsearch.errors import UnsafeURLError

TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "utm_id",
    "gclid",
    "fbclid",
    "mc_cid",
    "mc_eid",
    "ref",
    "ref_src",
}


def resource_url(url: str) -> str:
    """Keep path and query ordering, excluding only explicit campaign tags."""
    raw = url.strip().split("#", 1)[0]
    path, mark, query = raw.partition("?")
    if not mark:
        return raw
    parts = [
        part for part in query.split("&") if not part.partition("=")[0].lower().startswith("utm_")
    ]
    return path + ("?" + "&".join(parts) if parts else "")


def canonicalize_url(url: str) -> str:
    """Normalize URL for dedupe without erasing material query parameters.

    Never raises: malformed ports/hosts degrade to returning the trimmed raw
    string so callers (e.g. merge) can skip instead of crashing.
    """
    raw = (url or "").strip()
    if not raw:
        return ""
    try:
        parsed = urlparse(raw)
    except Exception:
        return raw
    scheme = (parsed.scheme or "http").lower()
    host = (parsed.hostname or "").lower()
    if not host:
        return raw

    # parsed.port raises ValueError on malformed ports; guard it.
    try:
        port = parsed.port
    except ValueError:
        # Malformed URL (e.g. bad port). Keep a usable key but mark it unmergeable
        # by returning the raw string untouched, so distinct malformed URLs stay
        # distinct rather than silently colliding.
        return raw
    if (scheme == "http" and port == 80) or (scheme == "https" and port == 443):
        netloc = host
    elif port:
        netloc = f"{host}:{port}"
    else:
        netloc = host

    # Drop fragment
    fragment = ""
    # Filter tracking params; sort remaining params for order-independent dedupe
    query_items = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if k.lower() not in TRACKING_PARAMS
    ]
    query_items.sort()
    query = urlencode(query_items, doseq=True)

    path = parsed.path or ""
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")

    try:
        return urlunparse((scheme, netloc, path, "", query, fragment))
    except Exception:
        return raw


_CGNAT = ipaddress.ip_network("100.64.0.0/10")


def _is_blocked_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if ip.version == 6:
        mapped = ip.ipv4_mapped or ip.sixtofour
        if mapped is not None:
            return _is_blocked_ip(mapped)
        if ip.teredo is not None:
            return _is_blocked_ip(ip.teredo[1])
    return bool(
        (ip.version == 4 and ip in _CGNAT)
        or ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
        or (ip.version == 4 and ip in ipaddress.ip_network("0.0.0.0/8"))
    )


def validate_public_http_url(url: str, *, resolve_dns: bool = True) -> str:
    """Validate absolute HTTP(S) public URL; reject SSRF targets.

    Returns the original URL if valid (not rewritten).
    """
    raw = (url or "").strip()
    if not raw:
        raise UnsafeURLError("URL is empty")

    parsed = urlparse(raw)
    if parsed.scheme not in {"http", "https"}:
        raise UnsafeURLError("only http/https URLs are allowed")
    if not parsed.hostname:
        raise UnsafeURLError("URL hostname is required")
    if parsed.username or parsed.password:
        raise UnsafeURLError("URLs with embedded credentials are not allowed")

    host = parsed.hostname
    lowered = host.lower()
    if lowered in {"localhost", "localhost.localdomain"} or lowered.endswith(".localhost"):
        raise UnsafeURLError("localhost destinations are not allowed")

    # Literal IP host
    try:
        ip = ipaddress.ip_address(host)
        if _is_blocked_ip(ip):
            raise UnsafeURLError("private/reserved IP destinations are not allowed")
        return raw
    except ValueError:
        pass

    if not resolve_dns:
        return raw

    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise UnsafeURLError(f"DNS resolution failed for host: {host}") from exc

    if not infos:
        raise UnsafeURLError(f"DNS resolution returned no addresses for host: {host}")

    for info in infos:
        sockaddr = info[4]
        ip_str = sockaddr[0]
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError:
            continue
        if _is_blocked_ip(ip):
            raise UnsafeURLError("resolved destination is private/reserved and not allowed")

    return raw


def host_is_internal(url: str) -> bool:
    """True for loopback/private literal IPs, localhost, and single-label or
    .local/.internal/.lan names. Does not touch DNS."""
    host = hostname_of(url)
    if not host:
        return False
    if host in {"localhost", "localhost.localdomain"} or host.endswith(".localhost"):
        return True
    try:
        return _is_blocked_ip(ipaddress.ip_address(host))
    except ValueError:
        pass
    return "." not in host or host.rsplit(".", 1)[-1] in {
        "local",
        "internal",
        "lan",
        "home",
        "corp",
    }


def hostname_of(url: str) -> str:
    try:
        return (urlparse(url).hostname or "").lower()
    except Exception:
        return ""


def _normalize_domain(domain: str) -> str:
    return (domain or "").strip().lower().lstrip(".").rstrip(".")


def matches_domain_filter(
    hostname: str,
    *,
    include_domains: list[str] | None = None,
    exclude_domains: list[str] | None = None,
) -> bool:
    """Case-insensitive real-subdomain filter for final structured results.

    Rules:
      * ``exclude`` wins over ``include`` (a host matching both is dropped).
      * ``include`` matches exact host or any real subdomain (``www.example.com``
        matches ``example.com`` but ``notexample.com`` does not).
      * A URL with no hostname is dropped when ``include_domains`` is set and
        kept otherwise (even when only ``exclude_domains`` is configured).
    """
    host = (hostname or "").strip().lower().rstrip(".")

    if host and exclude_domains:
        for raw in exclude_domains:
            domain = _normalize_domain(raw)
            if domain and (host == domain or host.endswith("." + domain)):
                return False

    if not host:
        return not include_domains

    if include_domains:
        for raw in include_domains:
            domain = _normalize_domain(raw)
            if domain and (host == domain or host.endswith("." + domain)):
                return True
        return False
    return True
