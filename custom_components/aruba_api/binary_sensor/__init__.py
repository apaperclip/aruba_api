"""Binary sensor platform for aruba_api."""

from custom_components.aruba_api.const import SUBENTRY_INFRASTRUCTURE
from custom_components.aruba_api.data import ArubaConfigEntry
from custom_components.aruba_api.utils.subentries import group_subentry_id
from homeassistant.components.binary_sensor import DOMAIN as BINARY_SENSOR_DOMAIN, BinarySensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .access_point_connectivity import ArubaAccessPointConnectivityBinarySensor
from .access_point_master import ArubaAccessPointMasterBinarySensor
from .api_connectivity import ArubaApiConnectivityBinarySensor

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ArubaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Aruba connectivity sensors."""
    coordinator = entry.runtime_data
    subentry_id = group_subentry_id(entry, SUBENTRY_INFRASTRUCTURE)
    async_add_entities([ArubaApiConnectivityBinarySensor(coordinator, entry)], config_subentry_id=subentry_id)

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
            )
            for access_point_id in sorted(new_access_points)
        ]
        new_entities.extend(
            ArubaAccessPointMasterBinarySensor(
                coordinator,
                entry,
                access_point_id,
            )
            for access_point_id in sorted(new_master_access_points)
        )
        async_add_entities(new_entities, config_subentry_id=subentry_id)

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
                )
            )

    async_add_entities(restored, config_subentry_id=subentry_id)
