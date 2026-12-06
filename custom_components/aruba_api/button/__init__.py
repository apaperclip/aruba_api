"""Button platform for aruba_api."""

from typing import TYPE_CHECKING

from .reset_filter import ENTITY_DESCRIPTIONS, ArubaButton

# Acts on the device: the coordinator does not limit outbound calls.
PARALLEL_UPDATES = 1

if TYPE_CHECKING:
    from custom_components.aruba_api.data import ArubaConfigEntry
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ArubaConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the button platform."""
    async_add_entities(ArubaButton(entry.runtime_data.coordinator, description) for description in ENTITY_DESCRIPTIONS)
