"""Device tracker platform for aruba_api."""

from custom_components.aruba_api.const import CONF_TRACKED_CLIENTS, DOMAIN
from custom_components.aruba_api.data import ArubaConfigEntry
from homeassistant.components.device_tracker import DOMAIN as DEVICE_TRACKER_DOMAIN
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .scanner import ArubaScannerEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ArubaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Aruba client tracker entities."""
    coordinator = entry.runtime_data
    tracked_clients = set(entry.options.get(CONF_TRACKED_CLIENTS, []))
    tracked: set[str] = set()
    unique_id_prefix = f"{entry.unique_id}_"

    @callback
    def add_new_entities() -> None:
        new_macs = set(coordinator.clients) & tracked_clients - tracked
        if not new_macs:
            return
        tracked.update(new_macs)
        async_add_entities(
            ArubaScannerEntity(coordinator, entry, mac, coordinator.clients[mac]) for mac in sorted(new_macs)
        )

    add_new_entities()
    entry.async_on_unload(coordinator.async_add_listener(add_new_entities))

    entity_registry = er.async_get(hass)
    restored: list[ArubaScannerEntity] = []
    for entity_entry in entity_registry.entities.get_entries_for_config_entry_id(entry.entry_id):
        if (
            entity_entry.domain != DEVICE_TRACKER_DOMAIN
            or entity_entry.platform != DOMAIN
            or not entity_entry.unique_id.startswith(unique_id_prefix)
        ):
            continue
        mac = entity_entry.unique_id.removeprefix(unique_id_prefix)
        if mac not in tracked_clients or mac in tracked:
            continue
        tracked.add(mac)
        restored.append(ArubaScannerEntity(coordinator, entry, mac))

    async_add_entities(restored)
