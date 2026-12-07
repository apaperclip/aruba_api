"""Connectivity of the Aruba API endpoint."""

from typing import override

from custom_components.aruba_api.coordinator import ArubaDataUpdateCoordinator
from custom_components.aruba_api.data import ArubaConfigEntry
from custom_components.aruba_api.entity import ArubaVirtualControllerEntity
from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory


class ArubaApiConnectivityBinarySensor(ArubaVirtualControllerEntity, BinarySensorEntity):
    """Represent connectivity to the Aruba API endpoint."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "connected"

    def __init__(
        self,
        coordinator: ArubaDataUpdateCoordinator,
        entry: ArubaConfigEntry,
    ) -> None:
        """Initialize Aruba API connectivity."""
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_api_connected"

    @property
    @override
    def available(self) -> bool:
        """Keep reporting API connectivity after a failed poll."""
        return True

    @property
    @override
    def is_on(self) -> bool:
        """Return whether the latest API update succeeded."""
        return self.coordinator.last_update_success
