"""The Aruba integration."""

from contextlib import suppress
from functools import partial
import logging

from aioarubainstant import ArubaInstantError
from yarl import URL

from homeassistant.components.device_tracker import DOMAIN as DEVICE_TRACKER_DOMAIN
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.device_registry import format_mac

from .const import CONF_TRACKED_CLIENTS, DOMAIN, MANUFACTURER
from .coordinator import ArubaDataUpdateCoordinator
from .helpers import (
    access_point_device_identifier,
    api_device_identifier,
    virtual_controller_device_identifier,
    virtual_controller_name,
)

_LOGGER = logging.getLogger(__name__)

PLATFORMS = (
    Platform.BINARY_SENSOR,
    Platform.DEVICE_TRACKER,
    Platform.SENSOR,
)

type ArubaConfigEntry = ConfigEntry[ArubaDataUpdateCoordinator]


@callback
def _tracked_client_macs(hass: HomeAssistant, entry: ArubaConfigEntry) -> set[str]:
    """Return selected clients, preserving previously enabled trackers on upgrade."""
    if CONF_TRACKED_CLIENTS in entry.options:
        return set(entry.options[CONF_TRACKED_CLIENTS])

    unique_id_prefix = f"{entry.unique_id}_"
    entity_registry = er.async_get(hass)
    tracked_clients = {
        entity_entry.unique_id.removeprefix(unique_id_prefix)
        for entity_entry in er.async_entries_for_config_entry(entity_registry, entry.entry_id)
        if entity_entry.platform == DOMAIN
        and entity_entry.domain == DEVICE_TRACKER_DOMAIN
        and entity_entry.unique_id.startswith(unique_id_prefix)
        and entity_entry.disabled_by is None
    }
    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, CONF_TRACKED_CLIENTS: sorted(tracked_clients)},
    )
    return tracked_clients


@callback
def _remove_untracked_client_devices(
    hass: HomeAssistant,
    entry: ArubaConfigEntry,
    tracked_clients: set[str],
) -> None:
    """Remove client device records that are no longer selected."""
    device_registry = dr.async_get(hass)
    entity_registry = er.async_get(hass)
    unique_id_prefix = f"{entry.unique_id}_"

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
def _update_devices(
    hass: HomeAssistant,
    entry: ArubaConfigEntry,
) -> None:
    """Update the Aruba device hierarchy."""
    coordinator = entry.runtime_data
    device_registry = dr.async_get(hass)
    host = entry.data[CONF_HOST]
    api_identifier = api_device_identifier(entry.entry_id)
    virtual_controller_identifier = virtual_controller_device_identifier(entry.entry_id)

    api_device = device_registry.async_get_device_by_identifier(api_identifier, entry.entry_id)
    virtual_controller = device_registry.async_get_device_by_identifier(virtual_controller_identifier, entry.entry_id)
    if api_device is not None and virtual_controller is not None and api_device.id != virtual_controller.id:
        entity_registry = er.async_get(hass)
        for entity in er.async_entries_for_device(entity_registry, api_device.id, include_disabled_entities=True):
            entity_registry.async_update_entity(entity.entity_id, device_id=virtual_controller.id)
        device_registry.async_remove_device(api_device.id)

    cluster = coordinator.data.cluster
    virtual_controller_device = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        configuration_url=URL.build(
            scheme="https",
            host=host,
            port=entry.data[CONF_PORT],
        ),
        identifiers={api_identifier, virtual_controller_identifier},
        manufacturer=MANUFACTURER,
        name=cluster.name or entry.title,
        sw_version=cluster.version,
        via_device_id=None,
    )

    access_point_device_ids: dict[str, str] = {}
    for access_point_id, access_point in coordinator.access_points.items():
        connections = {(dr.CONNECTION_NETWORK_MAC, format_mac(access_point.mac))} if access_point.mac else set()
        access_point_device = device_registry.async_get_or_create(
            config_entry_id=entry.entry_id,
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


async def async_setup_entry(hass: HomeAssistant, entry: ArubaConfigEntry) -> None:
    """Set up Aruba from a config entry."""
    coordinator = ArubaDataUpdateCoordinator(hass, entry)
    await coordinator.async_load_client_catalog()
    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception:
        with suppress(ArubaInstantError):
            await coordinator.client.async_close()
        raise

    entry.runtime_data = coordinator
    tracked_clients = _tracked_client_macs(hass, entry)
    _remove_untracked_client_devices(hass, entry, tracked_clients)
    if (
        entry.title == entry.unique_id
        and (title := virtual_controller_name(coordinator.data, entry.title)) != entry.title
    ):
        hass.config_entries.async_update_entry(entry, title=title)
    _update_devices(hass, entry)
    entry.async_on_unload(coordinator.async_add_listener(partial(_update_devices, hass, entry)))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _update_devices(hass, entry)


async def async_unload_entry(hass: HomeAssistant, entry: ArubaConfigEntry) -> None:
    """Unload an Aruba config entry."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return

    try:
        await entry.runtime_data.client.async_close()
    except ArubaInstantError:
        _LOGGER.debug("Error logging out from the Aruba controller")
