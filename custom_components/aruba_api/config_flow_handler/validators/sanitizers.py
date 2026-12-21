"""Normalise the host, port and TLS settings a user enters."""

from collections.abc import Mapping
from contextlib import suppress
from ipaddress import ip_address
from typing import Any
from urllib.parse import urlsplit

from custom_components.aruba_api.const import DEFAULT_PORT, DEFAULT_VERIFY_SSL
from homeassistant.const import CONF_HOST, CONF_PORT, CONF_VERIFY_SSL


def normalize_host(value: str) -> tuple[str, int | None]:
    """Normalize a host or HTTPS URL."""
    value = value.strip()
    if not value:
        raise ValueError

    if "://" not in value:
        with suppress(ValueError):
            return str(ip_address(value.strip("[]"))), None

    candidate = value if "://" in value else f"https://{value}"
    parsed = urlsplit(candidate)
    try:
        port = parsed.port
    except ValueError as err:
        raise ValueError from err

    if (
        parsed.scheme.casefold() != "https"
        or parsed.hostname is None
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in {"", "/"}
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError

    host = parsed.hostname.rstrip(".").encode("idna").decode().casefold()
    return host, port


def normalize_data(data: Mapping[str, Any]) -> dict[str, Any]:
    """Normalize config flow connection data."""
    normalized = dict(data)
    host, embedded_port = normalize_host(normalized[CONF_HOST])
    normalized[CONF_HOST] = host
    if embedded_port is not None:
        normalized[CONF_PORT] = embedded_port
    port = normalized.get(CONF_PORT, DEFAULT_PORT)
    if isinstance(port, bool) or not isinstance(port, int | float):
        raise TypeError
    normalized_port = int(port)
    if port != normalized_port or not 1 <= normalized_port <= 65535:
        raise ValueError
    normalized[CONF_PORT] = normalized_port
    normalized.setdefault(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL)
    return normalized
