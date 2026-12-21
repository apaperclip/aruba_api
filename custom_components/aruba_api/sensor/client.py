"""Statistics on each selected wireless client device."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import override

from aioarubainstant import ArubaClient

from custom_components.aruba_api.coordinator import ArubaDataUpdateCoordinator
from custom_components.aruba_api.data import ArubaConfigEntry
from custom_components.aruba_api.entity_utils.device_info import client_device_info
from homeassistant.components.sensor import SensorEntity, SensorEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.helpers.typing import StateType
from homeassistant.helpers.update_coordinator import CoordinatorEntity


@dataclass(frozen=True, kw_only=True)
class ArubaClientSensorEntityDescription(SensorEntityDescription):
    """Describe an Aruba client sensor."""

    value_fn: Callable[[ArubaClient], StateType]


CLIENT_SENSORS: tuple[ArubaClientSensorEntityDescription, ...] = (
    ArubaClientSensorEntityDescription(
        key="ip_address",
        translation_key="client_ip_address",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda client: client.ip_address,
    ),
    ArubaClientSensorEntityDescription(
        key="associated_ap",
        translation_key="client_associated_ap",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda client: client.associated_ap,
    ),
)


class ArubaClientSensor(CoordinatorEntity[ArubaDataUpdateCoordinator], SensorEntity):
    """Represent a client statistic."""

    _attr_has_entity_name = True

    entity_description: ArubaClientSensorEntityDescription

    def __init__(
        self,
        coordinator: ArubaDataUpdateCoordinator,
        entry: ArubaConfigEntry,
        mac: str,
        description: ArubaClientSensorEntityDescription,
        client: ArubaClient | None,
    ) -> None:
        """Initialize an Aruba client sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._mac = mac
        self._attr_unique_id = f"{entry.entry_id}_client_{mac}_{description.key}"
        self._attr_device_info = client_device_info(coordinator.hass, entry.entry_id, mac, client)

    @property
    @override
    def available(self) -> bool:
        """Return whether the client is in the latest snapshot."""
        return super().available and self._mac in self.coordinator.clients

    @property
    @override
    def native_value(self) -> StateType:
        """Return the client statistic."""
        if (client := self.coordinator.clients.get(self._mac)) is None:
            return None
        return self.entity_description.value_fn(client)
