"""Whether an access point is the virtual controller master."""

from typing import override

from aioarubainstant import ArubaAccessPoint

from custom_components.aruba_api.coordinator import ArubaDataUpdateCoordinator
from custom_components.aruba_api.data import ArubaConfigEntry
from custom_components.aruba_api.entity import ArubaAccessPointEntity
from custom_components.aruba_api.utils.cluster import access_point_is_master
from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.const import EntityCategory


class ArubaAccessPointMasterBinarySensor(ArubaAccessPointEntity, BinarySensorEntity):
    """Represent whether an access point is the virtual controller master."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "is_master"

    def __init__(
        self,
        coordinator: ArubaDataUpdateCoordinator,
        entry: ArubaConfigEntry,
        access_point_id: str,
        access_point: ArubaAccessPoint | None = None,
    ) -> None:
        """Initialize access point master status."""
        super().__init__(coordinator, entry, access_point_id, access_point)
        self._attr_unique_id = f"{entry.entry_id}_ap_{access_point_id}_is_master"

    @property
    @override
    def available(self) -> bool:
        """Return whether the access point is in the latest snapshot."""
        return super().available and self.access_point is not None

    @property
    @override
    def is_on(self) -> bool:
        """Return whether the access point is the master."""
        access_point = self.access_point
        return access_point is not None and access_point_is_master(access_point) is True
