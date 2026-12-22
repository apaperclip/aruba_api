"""The Aruba integration."""

from contextlib import suppress
from functools import partial
import logging

from aioarubainstant import ArubaInstantError

from homeassistant.const import EVENT_HOMEASSISTANT_STOP, Platform
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers import device_registry as dr

from .const import CONF_TRACKED_CLIENTS
from .coordinator import ArubaDataUpdateCoordinator
from .data import ArubaConfigEntry
from .utils.device_registry import async_remove_departed_access_point, remove_untracked_client_devices, update_devices
from .utils.subentries import async_ensure_group_subentries

_LOGGER = logging.getLogger(__name__)

PLATFORMS = (
    Platform.BINARY_SENSOR,
    Platform.DEVICE_TRACKER,
    Platform.SENSOR,
)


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

    async def _async_close_client(_: Event) -> None:
        with suppress(ArubaInstantError):
            await coordinator.client.async_close()

    # Home Assistant does not unload entries when it stops; log out of the controller and close the session here.
    entry.async_on_unload(hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, _async_close_client))
    tracked_clients = set(entry.options.get(CONF_TRACKED_CLIENTS, []))
    remove_untracked_client_devices(hass, entry, tracked_clients)
    async_ensure_group_subentries(hass, entry)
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


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: ArubaConfigEntry, device_entry: dr.DeviceEntry
) -> bool:
    """Let the user remove an access point the cluster no longer reports; everything else follows the poll."""
    return async_remove_departed_access_point(hass, entry, device_entry)
