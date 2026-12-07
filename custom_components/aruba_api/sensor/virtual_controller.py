"""Cluster-wide statistics on the virtual controller device."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import override

from aioarubainstant import ArubaInstantSnapshot

from custom_components.aruba_api.coordinator import ArubaDataUpdateCoordinator
from custom_components.aruba_api.data import ArubaConfigEntry
from custom_components.aruba_api.entity import ArubaVirtualControllerEntity
from custom_components.aruba_api.utils.cluster import master_access_point, master_access_point_address
from homeassistant.components.sensor import SensorEntity, SensorEntityDescription, SensorStateClass
from homeassistant.const import EntityCategory
from homeassistant.helpers.typing import StateType


@dataclass(frozen=True, kw_only=True)
class ArubaSnapshotSensorEntityDescription(SensorEntityDescription):
    """Describe an Aruba snapshot sensor."""

    value_fn: Callable[[ArubaInstantSnapshot], StateType]


VIRTUAL_CONTROLLER_SENSORS: tuple[ArubaSnapshotSensorEntityDescription, ...] = (
    ArubaSnapshotSensorEntityDescription(
        key="connected_clients",
        translation_key="connected_clients",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda snapshot: snapshot.cluster.client_count,
    ),
    ArubaSnapshotSensorEntityDescription(
        key="master_access_point",
        translation_key="master_access_point",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=master_access_point_address,
    ),
    ArubaSnapshotSensorEntityDescription(
        key="master_access_point_name",
        translation_key="master_access_point_name",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda snapshot: master.name if (master := master_access_point(snapshot)) else None,
    ),
    ArubaSnapshotSensorEntityDescription(
        key="access_points",
        translation_key="access_points",
        entity_category=EntityCategory.DIAGNOSTIC,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda snapshot: snapshot.cluster.ap_count,
    ),
)


class ArubaVirtualControllerSensor(ArubaVirtualControllerEntity, SensorEntity):
    """Represent an Aruba virtual controller statistic."""

    entity_description: ArubaSnapshotSensorEntityDescription

    def __init__(
        self,
        coordinator: ArubaDataUpdateCoordinator,
        entry: ArubaConfigEntry,
        description: ArubaSnapshotSensorEntityDescription,
    ) -> None:
        """Initialize an Aruba virtual controller sensor."""
        super().__init__(coordinator, entry)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_virtual_controller_{description.key}"

    @property
    @override
    def available(self) -> bool:
        """Return whether the statistic is available."""
        return super().available and self.native_value is not None

    @property
    @override
    def native_value(self) -> StateType:
        """Return the statistic value."""
        return self.entity_description.value_fn(self.coordinator.data)
