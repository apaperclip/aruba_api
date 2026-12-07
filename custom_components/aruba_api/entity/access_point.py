"""Base entity on an Aruba access point device."""

from aioarubainstant import ArubaAccessPoint

from custom_components.aruba_api.coordinator import ArubaDataUpdateCoordinator
from custom_components.aruba_api.data import ArubaConfigEntry
from custom_components.aruba_api.entity_utils.device_info import access_point_device_identifier
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity


class ArubaAccessPointEntity(CoordinatorEntity[ArubaDataUpdateCoordinator]):
    """Base entity for an Aruba access point."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ArubaDataUpdateCoordinator,
        entry: ArubaConfigEntry,
        access_point_id: str,
        access_point: ArubaAccessPoint | None = None,
    ) -> None:
        """Initialize an Aruba access point entity."""
        super().__init__(coordinator)
        self._access_point_id = access_point_id
        self._attr_device_info = DeviceInfo(
            identifiers={access_point_device_identifier(entry.entry_id, access_point_id)}
        )

    @property
    def access_point(self) -> ArubaAccessPoint | None:
        """Return current information for this access point."""
        return self.coordinator.access_points.get(self._access_point_id)
