"""The Aruba integration."""

from contextlib import suppress
from functools import partial
import logging

from aioarubainstant import ArubaInstantError

from homeassistant.components.device_tracker import DOMAIN as DEVICE_TRACKER_DOMAIN
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from .const import CONF_TRACKED_CLIENTS, DOMAIN
from .coordinator import ArubaDataUpdateCoordinator
from .data import ArubaConfigEntry
from .utils.cluster import virtual_controller_name
from .utils.device_registry import remove_untracked_client_devices, update_devices

_LOGGER = logging.getLogger(__name__)

PLATFORMS = (
    Platform.BINARY_SENSOR,
    Platform.DEVICE_TRACKER,
    Platform.SENSOR,
)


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
    remove_untracked_client_devices(hass, entry, tracked_clients)
    if (
        entry.title == entry.unique_id
        and (title := virtual_controller_name(coordinator.data, entry.title)) != entry.title
    ):
        hass.config_entries.async_update_entry(entry, title=title)
    update_devices(hass, entry)
    entry.async_on_unload(coordinator.async_add_listener(partial(update_devices, hass, entry)))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    update_devices(hass, entry)


async def async_unload_entry(hass: HomeAssistant, entry: ArubaConfigEntry) -> None:
    """Unload an Aruba config entry."""
    await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)

    try:
        await entry.runtime_data.client.async_close()
    except ArubaInstantError:
        _LOGGER.debug("Error logging out from the Aruba controller")
