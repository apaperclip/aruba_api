"""
Runtime data types for aruba_api.

Access pattern: entry.runtime_data.client / entry.runtime_data.coordinator
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.loader import Integration

    from .api import ArubaApiClient
    from .coordinator import ArubaDataUpdateCoordinator


type ArubaConfigEntry = ConfigEntry[ArubaData]


@dataclass
class ArubaData:
    """Runtime data stored on the config entry after a successful setup."""

    client: ArubaApiClient
    coordinator: ArubaDataUpdateCoordinator
    integration: Integration
