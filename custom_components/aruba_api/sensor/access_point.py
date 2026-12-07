"""Statistics on each access point device."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import override

from aioarubainstant import ArubaAccessPoint

from custom_components.aruba_api.coordinator import ArubaDataUpdateCoordinator
from custom_components.aruba_api.data import ArubaConfigEntry
from custom_components.aruba_api.entity import ArubaAccessPointEntity
from custom_components.aruba_api.utils.cluster import access_point_ip_address
from homeassistant.components.sensor import SensorEntity, SensorEntityDescription, SensorStateClass
from homeassistant.const import EntityCategory
from homeassistant.helpers.typing import StateType


@dataclass(frozen=True, kw_only=True)
class ArubaAccessPointSensorEntityDescription(SensorEntityDescription):
    """Describe an Aruba access point sensor."""

    value_fn: Callable[[ArubaAccessPoint], StateType]


ACCESS_POINT_SENSORS: tuple[ArubaAccessPointSensorEntityDescription, ...] = (
    ArubaAccessPointSensorEntityDescription(
        key="connected_clients",
        translation_key="connected_clients",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda access_point: access_point.connected_clients,
    ),
    ArubaAccessPointSensorEntityDescription(
        key="ip_address",
        translation_key="ip_address",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=access_point_ip_address,
    ),
)


class ArubaAccessPointSensor(ArubaAccessPointEntity, SensorEntity):
    """Represent an Aruba access point statistic."""

    entity_description: ArubaAccessPointSensorEntityDescription

    def __init__(
        self,
        coordinator: ArubaDataUpdateCoordinator,
        entry: ArubaConfigEntry,
        access_point_id: str,
        description: ArubaAccessPointSensorEntityDescription,
        access_point: ArubaAccessPoint | None = None,
    ) -> None:
        """Initialize an Aruba access point sensor."""
        super().__init__(coordinator, entry, access_point_id, access_point)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_ap_{access_point_id}_{description.key}"

    @property
    @override
    def available(self) -> bool:
        """Return whether the access point statistic is available."""
        return super().available and self.native_value is not None

    @property
    @override
    def native_value(self) -> StateType:
        """Return the access point statistic."""
        if (access_point := self.access_point) is None:
            return None
        return self.entity_description.value_fn(access_point)
