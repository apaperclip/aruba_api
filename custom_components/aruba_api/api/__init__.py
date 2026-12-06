"""
API package for aruba_api.

Exception hierarchy:
    ArubaApiClientError (base)
    ├── ArubaApiClientCommunicationError (network/timeout)
    │   └── ArubaApiClientRateLimitError (429, carries retry_after)
    └── ArubaApiClientAuthenticationError (401/403)

The coordinator maps them onto ConfigEntryAuthFailed and UpdateFailed; nothing else
in the integration imports this package.
"""

from .client import (
    FAN_SPEEDS,
    ArubaApiClient,
    ArubaApiClientAuthenticationError,
    ArubaApiClientCommunicationError,
    ArubaApiClientError,
    ArubaApiClientRateLimitError,
)

__all__ = [
    "FAN_SPEEDS",
    "ArubaApiClient",
    "ArubaApiClientAuthenticationError",
    "ArubaApiClientCommunicationError",
    "ArubaApiClientError",
    "ArubaApiClientRateLimitError",
]
