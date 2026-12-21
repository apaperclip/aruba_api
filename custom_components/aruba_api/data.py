"""Runtime data types for aruba_api."""

from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry

if TYPE_CHECKING:
    from custom_components.aruba_api.coordinator import ArubaDataUpdateCoordinator

type ArubaConfigEntry = ConfigEntry[ArubaDataUpdateCoordinator]
