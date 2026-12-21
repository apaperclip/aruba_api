"""An access point that is off when the entry loads keeps its entities."""

from collections.abc import Callable
from unittest.mock import MagicMock

from aioarubainstant import ArubaAccessPoint, ArubaInstantSnapshot
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.aruba_api.const import DOMAIN
from homeassistant.const import STATE_OFF, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

LOBBY = ArubaAccessPoint(name="lobby", ip_address="192.0.2.10*", serial="CN0000001", connected_clients=2)


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_offline_access_point_is_restored(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_api: MagicMock,
    snapshot_factory: Callable[..., ArubaInstantSnapshot],
) -> None:
    """After a restart without the hall, its entities exist again: disconnected, values unavailable."""
    mock_api.async_get_snapshot.return_value = snapshot_factory(access_points=(LOBBY,))

    await hass.config_entries.async_reload(init_integration.entry_id)
    await hass.async_block_till_done()

    assert hass.states.get("binary_sensor.hall_connected").state == STATE_OFF
    assert hass.states.get("binary_sensor.hall_master").state == STATE_UNAVAILABLE
    assert hass.states.get("sensor.hall_connected_clients").state == STATE_UNAVAILABLE
    assert hass.states.get("sensor.hall_ip_address").state == STATE_UNAVAILABLE
    controller_count = hass.states.get("sensor.office_hall_connected_clients")
    assert controller_count.state == STATE_UNAVAILABLE
    assert controller_count.attributes["friendly_name"] == "Office hall connected clients"


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_leftover_count_without_device_is_named_after_the_serial(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_api: MagicMock,
    entity_registry: er.EntityRegistry,
) -> None:
    """A controller-side count whose access point never had a device falls back to the serial in its key."""
    config_entry.add_to_hass(hass)
    entry = entity_registry.async_get_or_create(
        "sensor",
        DOMAIN,
        f"{config_entry.entry_id}_virtual_controller_ap_serial:CN0000077_connected_clients",
        config_entry=config_entry,
    )

    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert hass.states.get(entry.entity_id).attributes["friendly_name"] == "Office CN0000077 connected clients"
