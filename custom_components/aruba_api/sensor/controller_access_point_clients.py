"""Each access point's client count, repeated on the virtual controller device."""

from typing import override

from aioarubainstant import ArubaAccessPoint

from custom_components.aruba_api.coordinator import ArubaDataUpdateCoordinator
from custom_components.aruba_api.data import ArubaConfigEntry
from custom_components.aruba_api.entity import ArubaAccessPointEntity
from custom_components.aruba_api.entity_utils.device_info import (
    access_point_device_identifier,
    virtual_controller_device_identifier,
)
from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.typing import StateType


class ArubaControllerAccessPointClientsSensor(ArubaAccessPointEntity, SensorEntity):
    """Represent an access point client count on the virtual controller device."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_translation_key = "access_point_connected_clients"

    def __init__(
        self,
        coordinator: ArubaDataUpdateCoordinator,
        entry: ArubaConfigEntry,
        access_point_id: str,
    ) -> None:
        """Initialize an Aruba access point client count on the controller."""
        super().__init__(coordinator, entry, access_point_id)
        self._attr_device_info = DeviceInfo(identifiers={virtual_controller_device_identifier(entry.entry_id)})
        self._attr_translation_placeholders = {
            "access_point": _access_point_name(
                coordinator.hass, entry, access_point_id, coordinator.access_points.get(access_point_id)
            )
        }
        self._attr_unique_id = f"{entry.entry_id}_virtual_controller_ap_{access_point_id}_connected_clients"

    @property
    @override
    def available(self) -> bool:
        """Return whether the access point is in the latest snapshot."""
        return super().available and self.access_point is not None

    @property
    @override
    def native_value(self) -> StateType:
        """Return the access point connected client count."""
        if (access_point := self.access_point) is None:
            return None
        return access_point.connected_clients


def _access_point_name(
    hass: HomeAssistant, entry: ArubaConfigEntry, access_point_id: str, access_point: ArubaAccessPoint | None
) -> str:
    """Return the access point's name: from the poll, else the name its device last had, else its key."""
    if access_point is not None:
        return (
            access_point.name or access_point.mac or access_point.serial or access_point.ip_address or access_point_id
        )
    device = dr.async_get(hass).async_get_device_by_identifier(
        access_point_device_identifier(entry.entry_id, access_point_id), entry.entry_id
    )
    if device is not None and device.name:
        return device.name
    return access_point_id.split(":", 1)[-1]
