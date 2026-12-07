"""Each access point's client count, repeated on the virtual controller device."""

from typing import override

from aioarubainstant import ArubaAccessPoint

from custom_components.aruba_api.coordinator import ArubaDataUpdateCoordinator
from custom_components.aruba_api.data import ArubaConfigEntry
from custom_components.aruba_api.entity import ArubaAccessPointEntity
from custom_components.aruba_api.entity_utils.device_info import virtual_controller_device_identifier
from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.typing import StateType


class ArubaControllerAccessPointClientsSensor(ArubaAccessPointEntity, SensorEntity):
    """Represent an access point client count on the virtual controller device."""

    _attr_icon = "mdi:account-multiple"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: ArubaDataUpdateCoordinator,
        entry: ArubaConfigEntry,
        access_point_id: str,
        access_point: ArubaAccessPoint | None = None,
    ) -> None:
        """Initialize an Aruba access point client count on the controller."""
        super().__init__(coordinator, entry, access_point_id, access_point)
        self._attr_device_info = DeviceInfo(identifiers={virtual_controller_device_identifier(entry.entry_id)})
        self._attr_has_entity_name = False
        self._attr_unique_id = f"{entry.entry_id}_virtual_controller_ap_{access_point_id}_connected_clients"

    @property
    @override
    def name(self) -> str:
        """Return the access point client count sensor name."""
        return f"{_access_point_name(self._access_point_id, self.access_point)} connected clients"

    @property
    @override
    def available(self) -> bool:
        """Return whether the access point statistic is available."""
        return super().available and self.native_value is not None

    @property
    @override
    def native_value(self) -> StateType:
        """Return the access point connected client count."""
        if (access_point := self.access_point) is None:
            return None
        return access_point.connected_clients


def _access_point_name(access_point_id: str, access_point: ArubaAccessPoint | None) -> str:
    """Return the best available access point name."""
    if access_point is None:
        if ":" in access_point_id:
            return access_point_id.split(":", 1)[1]
        return access_point_id
    return access_point.name or access_point.mac or access_point.serial or access_point.ip_address or access_point_id
