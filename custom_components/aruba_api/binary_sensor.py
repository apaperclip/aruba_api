"""Binary sensors for Aruba Instant."""

from typing import override

from aioarubainstant import ArubaAccessPoint

from homeassistant.components.binary_sensor import (
    DOMAIN as BINARY_SENSOR_DOMAIN,
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import ArubaConfigEntry
from .coordinator import ArubaDataUpdateCoordinator
from .entity import ArubaAccessPointEntity, ArubaApiEntity
from .helpers import access_point_is_master

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ArubaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Aruba connectivity sensors."""
    coordinator = entry.runtime_data
    async_add_entities([ArubaApiConnectivityBinarySensor(coordinator, entry)])

    tracked: set[str] = set()
    master_tracked: set[str] = set()

    @callback
    def add_access_point_entities() -> None:
        new_access_points = coordinator.access_points.keys() - tracked
        new_master_access_points = coordinator.access_points.keys() - master_tracked
        if not new_access_points and not new_master_access_points:
            return
        tracked.update(new_access_points)
        master_tracked.update(new_master_access_points)
        new_entities: list[BinarySensorEntity] = [
            ArubaAccessPointConnectivityBinarySensor(
                coordinator,
                entry,
                access_point_id,
                coordinator.access_points[access_point_id],
            )
            for access_point_id in sorted(new_access_points)
        ]
        new_entities.extend(
            ArubaAccessPointMasterBinarySensor(
                coordinator,
                entry,
                access_point_id,
                coordinator.access_points[access_point_id],
            )
            for access_point_id in sorted(new_master_access_points)
        )
        async_add_entities(new_entities)

    add_access_point_entities()
    entry.async_on_unload(coordinator.async_add_listener(add_access_point_entities))

    unique_id_prefix = f"{entry.entry_id}_ap_"
    restored: list[BinarySensorEntity] = []
    for entity_entry in er.async_get(hass).entities.get_entries_for_config_entry_id(entry.entry_id):
        if (
            entity_entry.domain != BINARY_SENSOR_DOMAIN
            or entity_entry.platform != entry.domain
            or not entity_entry.unique_id.startswith(unique_id_prefix)
        ):
            continue
        if entity_entry.unique_id.endswith("_connected"):
            access_point_id = entity_entry.unique_id.removeprefix(unique_id_prefix).removesuffix("_connected")
            if not access_point_id or access_point_id in tracked:
                continue
            tracked.add(access_point_id)
            restored.append(
                ArubaAccessPointConnectivityBinarySensor(
                    coordinator,
                    entry,
                    access_point_id,
                    coordinator.access_points.get(access_point_id),
                )
            )
        elif entity_entry.unique_id.endswith("_is_master"):
            access_point_id = entity_entry.unique_id.removeprefix(unique_id_prefix).removesuffix("_is_master")
            if not access_point_id or access_point_id in master_tracked:
                continue
            master_tracked.add(access_point_id)
            restored.append(
                ArubaAccessPointMasterBinarySensor(
                    coordinator,
                    entry,
                    access_point_id,
                    coordinator.access_points.get(access_point_id),
                )
            )

    async_add_entities(restored)


class ArubaApiConnectivityBinarySensor(ArubaApiEntity, BinarySensorEntity):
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
