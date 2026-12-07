"""Sensor platform for aruba_api."""

from custom_components.aruba_api.const import CONF_TRACKED_CLIENTS
from custom_components.aruba_api.coordinator import ArubaDataUpdateCoordinator
from custom_components.aruba_api.data import ArubaConfigEntry
from homeassistant.components.sensor import DOMAIN as SENSOR_DOMAIN, SensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .access_point import ACCESS_POINT_SENSORS, ArubaAccessPointSensor
from .client import CLIENT_SENSORS, ArubaClientSensor
from .controller_access_point_clients import ArubaControllerAccessPointClientsSensor
from .virtual_controller import VIRTUAL_CONTROLLER_SENSORS, ArubaVirtualControllerSensor

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ArubaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Aruba sensors."""
    coordinator = entry.runtime_data
    entity_registry = er.async_get(hass)
    if obsolete_entity_id := entity_registry.async_get_entity_id(
        SENSOR_DOMAIN,
        entry.domain,
        f"{entry.entry_id}_virtual_controller_ip_address",
    ):
        entity_registry.async_remove(obsolete_entity_id)

    async_add_entities(
        ArubaVirtualControllerSensor(coordinator, entry, description) for description in VIRTUAL_CONTROLLER_SENSORS
    )

    tracked: set[tuple[str, str]] = set()
    controller_tracked: set[str] = set()

    @callback
    def add_access_point_entities() -> None:
        new_entities: list[SensorEntity] = []
        for access_point_id, access_point in coordinator.access_points.items():
            for description in ACCESS_POINT_SENSORS:
                if (access_point_id, description.key) in tracked:
                    continue
                tracked.add((access_point_id, description.key))
                new_entities.append(
                    ArubaAccessPointSensor(
                        coordinator,
                        entry,
                        access_point_id,
                        description,
                        access_point,
                    )
                )
            if access_point_id not in controller_tracked:
                controller_tracked.add(access_point_id)
                new_entities.append(
                    ArubaControllerAccessPointClientsSensor(
                        coordinator,
                        entry,
                        access_point_id,
                        access_point,
                    )
                )
        if not new_entities:
            return
        async_add_entities(new_entities)

    add_access_point_entities()
    entry.async_on_unload(coordinator.async_add_listener(add_access_point_entities))

    unique_id_prefix = f"{entry.entry_id}_ap_"
    restored: list[ArubaAccessPointSensor] = []
    for entity_entry in entity_registry.entities.get_entries_for_config_entry_id(entry.entry_id):
        if (
            entity_entry.domain != SENSOR_DOMAIN
            or entity_entry.platform != entry.domain
            or not entity_entry.unique_id.startswith(unique_id_prefix)
        ):
            continue
        for description in ACCESS_POINT_SENSORS:
            suffix = f"_{description.key}"
            if not entity_entry.unique_id.endswith(suffix):
                continue
            access_point_id = entity_entry.unique_id.removeprefix(unique_id_prefix).removesuffix(suffix)
            entity_key = (access_point_id, description.key)
            if not access_point_id or entity_key in tracked:
                break
            tracked.add(entity_key)
            restored.append(
                ArubaAccessPointSensor(
                    coordinator,
                    entry,
                    access_point_id,
                    description,
                    coordinator.access_points.get(access_point_id),
                )
            )
            break

    async_add_entities(restored)

    unique_id_prefix = f"{entry.entry_id}_virtual_controller_ap_"
    controller_restored: list[ArubaControllerAccessPointClientsSensor] = []
    for entity_entry in entity_registry.entities.get_entries_for_config_entry_id(entry.entry_id):
        if (
            entity_entry.domain != SENSOR_DOMAIN
            or entity_entry.platform != entry.domain
            or not entity_entry.unique_id.startswith(unique_id_prefix)
            or not entity_entry.unique_id.endswith("_connected_clients")
        ):
            continue
        access_point_id = entity_entry.unique_id.removeprefix(unique_id_prefix).removesuffix("_connected_clients")
        if not access_point_id or access_point_id in controller_tracked:
            continue
        controller_tracked.add(access_point_id)
        controller_restored.append(
            ArubaControllerAccessPointClientsSensor(
                coordinator,
                entry,
                access_point_id,
                coordinator.access_points.get(access_point_id),
            )
        )

    async_add_entities(controller_restored)
    _setup_client_sensors(coordinator, entry, entity_registry, async_add_entities)


def _setup_client_sensors(
    coordinator: ArubaDataUpdateCoordinator,
    entry: ArubaConfigEntry,
    entity_registry: er.EntityRegistry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up current and restored Aruba client sensors."""
    selected_clients = set(entry.options.get(CONF_TRACKED_CLIENTS, []))
    client_tracked: set[tuple[str, str]] = set()

    @callback
    def add_client_entities() -> None:
        new_entities: list[ArubaClientSensor] = []
        for mac, client in coordinator.clients.items():
            if mac not in selected_clients:
                continue
            for description in CLIENT_SENSORS:
                entity_key = (mac, description.key)
                if entity_key in client_tracked:
                    continue
                client_tracked.add(entity_key)
                new_entities.append(ArubaClientSensor(coordinator, entry, mac, description, client))
        if new_entities:
            async_add_entities(new_entities)

    add_client_entities()
    entry.async_on_unload(coordinator.async_add_listener(add_client_entities))

    unique_id_prefix = f"{entry.entry_id}_client_"
    client_restored: list[ArubaClientSensor] = []
    for entity_entry in entity_registry.entities.get_entries_for_config_entry_id(entry.entry_id):
        if (
            entity_entry.domain != SENSOR_DOMAIN
            or entity_entry.platform != entry.domain
            or not entity_entry.unique_id.startswith(unique_id_prefix)
        ):
            continue
        for description in CLIENT_SENSORS:
            suffix = f"_{description.key}"
            if not entity_entry.unique_id.endswith(suffix):
                continue
            mac = entity_entry.unique_id.removeprefix(unique_id_prefix).removesuffix(suffix)
            entity_key = (mac, description.key)
            if not mac or mac not in selected_clients or entity_key in client_tracked:
                break
            client_tracked.add(entity_key)
            client_restored.append(
                ArubaClientSensor(
                    coordinator,
                    entry,
                    mac,
                    description,
                    coordinator.clients.get(mac),
                )
            )
            break

    async_add_entities(client_restored)
