"""SSRF protection for custom AI provider endpoint URLs (Requirements §4).

Enforces HTTPS only and blocks loopback, private, link-local, multicast,
reserved, unspecified, and cloud metadata IP addresses (IPv4 & IPv6).
"""
from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

_BLOCKED_HOSTNAMES = frozenset({
    "localhost",
    "localhost.localdomain",
    "metadata.google.internal",
    "metadata.goog",
})


def _is_ip_blocked(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_external_https_url(url: str, resolve_dns: bool = True) -> str:
    """Validate that url is an HTTPS endpoint pointing only to public IPs.

    Raises ValueError if the URL is invalid or resolves to an internal address.
    """
    cleaned = url.strip()
    parsed = urlparse(cleaned)

    if parsed.scheme.lower() != "https":
        raise ValueError("Custom endpoint URL must use HTTPS")
    if parsed.username or parsed.password:
        raise ValueError("Custom endpoint URL must not embed credentials")
    hostname = (parsed.hostname or "").strip().lower()
    if not hostname:
        raise ValueError("Custom endpoint URL must include a valid hostname")
    if hostname in _BLOCKED_HOSTNAMES or hostname.endswith(".local") or hostname.endswith(".internal"):
        raise ValueError("Internal hostnames are not allowed")

    # Direct IP literal check
    try:
        ip = ipaddress.ip_address(hostname)
    except ValueError:
        ip = None

    if ip is not None:
        if _is_ip_blocked(ip):
            raise ValueError(f"Blocked internal/private IP address: {hostname}")
        return cleaned

    if resolve_dns:
        try:
            infos = socket.getaddrinfo(hostname, parsed.port or 443, type=socket.SOCK_STREAM)
        except socket.gaierror as exc:
            raise ValueError(f"Could not resolve hostname: {hostname}") from exc
        if not infos:
            raise ValueError(f"Hostname resolved to no addresses: {hostname}")
        for info in infos:
            addr_str = info[4][0]
            resolved_ip = ipaddress.ip_address(addr_str)
            if _is_ip_blocked(resolved_ip):
                raise ValueError(f"Hostname {hostname} resolves to blocked IP address")

    return cleaned
