"""Keep the Aruba controller, access point and client devices in the device registry current."""

from yarl import URL

from custom_components.aruba_api.const import DOMAIN, MANUFACTURER, SUBENTRY_INFRASTRUCTURE
from custom_components.aruba_api.data import ArubaConfigEntry
from custom_components.aruba_api.entity_utils.device_info import (
    access_point_device_identifier,
    virtual_controller_device_identifier,
)
from custom_components.aruba_api.utils.subentries import group_subentry_id
from homeassistant.components.device_tracker import DOMAIN as DEVICE_TRACKER_DOMAIN
from homeassistant.components.sensor import DOMAIN as SENSOR_DOMAIN
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er


@callback
def remove_untracked_client_devices(
    hass: HomeAssistant,
    entry: ArubaConfigEntry,
    tracked_clients: set[str],
) -> None:
    """Remove client device records that are no longer selected."""
    device_registry = dr.async_get(hass)
    entity_registry = er.async_get(hass)
    unique_id_prefix = f"{entry.entry_id}_"

    for device in dr.async_entries_for_config_entry(device_registry, entry.entry_id):
        if device.identifiers or len(device.connections) != 1:
            continue
        connection_type, mac = next(iter(device.connections))
        if connection_type != dr.CONNECTION_NETWORK_MAC or mac in tracked_clients:
            continue
        entities = er.async_entries_for_device(entity_registry, device.id, include_disabled_entities=True)
        if not any(
            entity.platform == DOMAIN
            and entity.domain == DEVICE_TRACKER_DOMAIN
            and entity.unique_id.startswith(unique_id_prefix)
            for entity in entities
        ):
            continue
        for entity in entities:
            if entity.platform == DOMAIN:
                entity_registry.async_remove(entity.entity_id)
        device_registry.async_remove_device(device.id)


@callback
def update_devices(
    hass: HomeAssistant,
    entry: ArubaConfigEntry,
) -> None:
    """Update the Aruba device hierarchy."""
    coordinator = entry.runtime_data
    device_registry = dr.async_get(hass)
    host = entry.data[CONF_HOST]
    cluster = coordinator.data.cluster
    infrastructure_subentry_id = group_subentry_id(entry, SUBENTRY_INFRASTRUCTURE)
    virtual_controller_device = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        config_subentry_id=infrastructure_subentry_id,
        configuration_url=URL.build(
            scheme="https",
            host=host,
            port=entry.data[CONF_PORT],
        ),
        identifiers={virtual_controller_device_identifier(entry.entry_id)},
        manufacturer=MANUFACTURER,
        name=cluster.name or entry.title,
        sw_version=cluster.version,
        via_device_id=None,
    )

    access_point_device_ids: dict[str, str] = {}
    for access_point_id, access_point in coordinator.access_points.items():
        connections = {(dr.CONNECTION_NETWORK_MAC, access_point.mac)} if access_point.mac else set()
        access_point_device = device_registry.async_get_or_create(
            config_entry_id=entry.entry_id,
            config_subentry_id=infrastructure_subentry_id,
            connections=connections,
            identifiers={access_point_device_identifier(entry.entry_id, access_point_id)},
            manufacturer=MANUFACTURER,
            model=access_point.model,
            name=(access_point.name or access_point.mac or access_point.serial or "Aruba access point"),
            serial_number=access_point.serial,
            sw_version=access_point.firmware,
            via_device_id=virtual_controller_device.id,
        )
        for identifier in (
            access_point.name,
            access_point.ip_address,
            access_point.mac,
        ):
            if identifier:
                access_point_device_ids[identifier.strip().casefold()] = access_point_device.id

    for mac, client in coordinator.clients.items():
        client_device = device_registry.async_get_device_by_connection((dr.CONNECTION_NETWORK_MAC, mac), entry.entry_id)
        if client_device is None:
            continue
        via_device_id = (
            access_point_device_ids.get(client.associated_ap.strip().casefold(), virtual_controller_device.id)
            if client.associated_ap
            else virtual_controller_device.id
        )
        device_registry.async_update_device(client_device.id, via_device_id=via_device_id)


@callback
def async_remove_departed_access_point(hass: HomeAssistant, entry: ArubaConfigEntry, device: dr.DeviceEntry) -> bool:
    """Allow removing an access point device the cluster no longer reports, with its controller-side sensor."""
    if entry.state is not ConfigEntryState.LOADED:
        return False
    prefix = f"{entry.entry_id}_ap_"
    access_point_ids = [
        identifier.removeprefix(prefix)
        for domain, identifier in device.identifiers
        if domain == DOMAIN and identifier.startswith(prefix)
    ]
    if not access_point_ids or any(ap_id in entry.runtime_data.access_points for ap_id in access_point_ids):
        return False

    entity_registry = er.async_get(hass)
    for entity in er.async_entries_for_device(entity_registry, device.id, include_disabled_entities=True):
        entity_registry.async_remove(entity.entity_id)
    for access_point_id in access_point_ids:
        if entity_id := entity_registry.async_get_entity_id(
            SENSOR_DOMAIN, DOMAIN, f"{entry.entry_id}_virtual_controller_ap_{access_point_id}_connected_clients"
        ):
            entity_registry.async_remove(entity_id)
    # The platforms remember which access points have entities, and restore them from the registry on setup. With
    # the entities gone first, the reload — which starts at once — forgets this one, so it is re-created if it returns.
    hass.config_entries.async_schedule_reload(entry.entry_id)
    return True
