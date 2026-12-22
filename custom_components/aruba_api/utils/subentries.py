"""Group the integration's devices into two config subentries: the cluster with its access points, and the clients."""

from types import MappingProxyType

from custom_components.aruba_api.const import DOMAIN, SUBENTRY_CLIENTS, SUBENTRY_INFRASTRUCTURE, SUBENTRY_TITLES
from custom_components.aruba_api.data import ArubaConfigEntry
from homeassistant.config_entries import ConfigSubentry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr


@callback
def group_subentry_id(entry: ArubaConfigEntry, subentry_type: str) -> str | None:
    """Return the ID of the entry's subentry of this type, or None when the user deleted it."""
    for subentry in entry.subentries.values():
        if subentry.subentry_type == subentry_type:
            return subentry.subentry_id
    return None


@callback
def async_ensure_group_subentries(hass: HomeAssistant, entry: ArubaConfigEntry) -> None:
    """Create the two group subentries if missing, and move every device of the entry into its group."""
    for subentry_type, title in SUBENTRY_TITLES.items():
        if group_subentry_id(entry, subentry_type) is None:
            hass.config_entries.async_add_subentry(
                entry,
                ConfigSubentry(
                    data=MappingProxyType({}), subentry_type=subentry_type, title=title, unique_id=subentry_type
                ),
            )

    device_registry = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(device_registry, entry.entry_id):
        # The controller and the access points carry this integration's identifiers; clients only a MAC connection.
        is_infrastructure = any(domain == DOMAIN for domain, _ in device.identifiers)
        target = group_subentry_id(entry, SUBENTRY_INFRASTRUCTURE if is_infrastructure else SUBENTRY_CLIENTS)
        if device.config_subentry_id != target:
            device_registry.async_update_device(device.id, new_config_subentry_id=target)
