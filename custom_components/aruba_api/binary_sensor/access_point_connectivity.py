"""Whether an access point is present in the latest snapshot."""

from typing import override

from aioarubainstant import ArubaAccessPoint

from custom_components.aruba_api.coordinator import ArubaDataUpdateCoordinator
from custom_components.aruba_api.data import ArubaConfigEntry
from custom_components.aruba_api.entity import ArubaAccessPointEntity
from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory


class ArubaAccessPointConnectivityBinarySensor(ArubaAccessPointEntity, BinarySensorEntity):
    """Represent whether an access point is present in the latest snapshot."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "connected"

    def __init__(
        self,
        coordinator: ArubaDataUpdateCoordinator,
        entry: ArubaConfigEntry,
        access_point_id: str,
        access_point: ArubaAccessPoint | None = None,
    ) -> None:
        """Initialize access point connectivity."""
        super().__init__(coordinator, entry, access_point_id, access_point)
        self._attr_unique_id = f"{entry.entry_id}_ap_{access_point_id}_connected"

    @property
    @override
    def is_on(self) -> bool:
        """Return whether the access point is in the latest snapshot."""
        return self.access_point is not None
