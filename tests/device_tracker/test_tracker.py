"""Tracker identity, offline clients and deselection."""

from unittest.mock import MagicMock

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.aruba_api.const import CONF_TRACKED_CLIENTS, SCAN_INTERVAL
from homeassistant.const import STATE_HOME, STATE_NOT_HOME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

PHONE_MAC = "11:22:33:44:55:01"
LAPTOP_MAC = "11:22:33:44:55:02"
ENTRY_ID = "01JARUBATESTENTRY000000000"


def _tracker_entity_id(entity_registry: er.EntityRegistry) -> str | None:
    return entity_registry.async_get_entity_id(Platform.DEVICE_TRACKER, "aruba_api", f"{ENTRY_ID}_{PHONE_MAC}")


async def _reload(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()


@pytest.mark.parametrize("config_entry", [{CONF_TRACKED_CLIENTS: [PHONE_MAC]}], indirect=True)
@pytest.mark.usefixtures("entity_registry_enabled_by_default", "init_integration")
async def test_unique_id_is_scoped_to_the_entry(entity_registry: er.EntityRegistry) -> None:
    """The tracker's unique ID is the entry ID and the client MAC, nothing derived from the controller address."""
    assert _tracker_entity_id(entity_registry) == "device_tracker.phone"


@pytest.mark.parametrize("config_entry", [{CONF_TRACKED_CLIENTS: [PHONE_MAC]}], indirect=True)
@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_tracker_survives_a_new_entry_unique_id(
    hass: HomeAssistant, init_integration: MockConfigEntry, entity_registry: er.EntityRegistry
) -> None:
    """Changing the config entry's unique ID neither orphans nor duplicates the tracker."""
    hass.config_entries.async_update_entry(init_integration, unique_id="aa:bb:cc:00:00:01")
    await _reload(hass, init_integration)

    trackers = [
        entry
        for entry in er.async_entries_for_config_entry(entity_registry, init_integration.entry_id)
        if entry.domain == Platform.DEVICE_TRACKER
    ]
    assert [entry.entity_id for entry in trackers] == ["device_tracker.phone"]
    assert hass.states.get("device_tracker.phone").state == STATE_HOME


@pytest.mark.parametrize("config_entry", [{CONF_TRACKED_CLIENTS: [PHONE_MAC]}], indirect=True)
@pytest.mark.usefixtures("entity_registry_enabled_by_default", "init_integration")
async def test_client_leaving_goes_not_home(
    hass: HomeAssistant, mock_api: MagicMock, freezer: FrozenDateTimeFactory
) -> None:
    """A selected client missing from the next poll is away, not gone."""
    snapshot = mock_api.async_get_snapshot.return_value
    mock_api.async_get_snapshot.return_value = type(snapshot)(
        cluster=snapshot.cluster, access_points=snapshot.access_points, clients=(), _raw_output={}
    )

    freezer.tick(SCAN_INTERVAL)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert hass.states.get("device_tracker.phone").state == STATE_NOT_HOME


@pytest.mark.parametrize("config_entry", [{CONF_TRACKED_CLIENTS: [PHONE_MAC]}], indirect=True)
@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_offline_client_is_restored_with_its_name(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_api: MagicMock,
    device_registry: dr.DeviceRegistry,
) -> None:
    """A selected client offline at startup keeps its tracker and its device name."""
    snapshot = mock_api.async_get_snapshot.return_value
    mock_api.async_get_snapshot.return_value = type(snapshot)(
        cluster=snapshot.cluster, access_points=snapshot.access_points, clients=(), _raw_output={}
    )

    await _reload(hass, init_integration)

    assert hass.states.get("device_tracker.phone").state == STATE_NOT_HOME
    device = device_registry.async_get_device_by_connection(
        (dr.CONNECTION_NETWORK_MAC, PHONE_MAC), init_integration.entry_id
    )
    assert device is not None
    assert device.name == "phone"


@pytest.mark.parametrize("config_entry", [{CONF_TRACKED_CLIENTS: [PHONE_MAC]}], indirect=True)
@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_deselected_client_is_removed(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Removing a client from the selection removes its device and every entity on it."""
    result = await hass.config_entries.options.async_init(init_integration.entry_id)
    await hass.config_entries.options.async_configure(result["flow_id"], {CONF_TRACKED_CLIENTS: []})
    await hass.async_block_till_done()

    assert _tracker_entity_id(entity_registry) is None
    assert (
        device_registry.async_get_device_by_connection(
            (dr.CONNECTION_NETWORK_MAC, PHONE_MAC), init_integration.entry_id
        )
        is None
    )


@pytest.mark.parametrize("config_entry", [{CONF_TRACKED_CLIENTS: [LAPTOP_MAC]}], indirect=True)
@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_client_without_hostname_is_named_after_its_mac(
    init_integration: MockConfigEntry, device_registry: dr.DeviceRegistry
) -> None:
    """A new client that reports no hostname gets a device named after its MAC."""
    device = device_registry.async_get_device_by_connection(
        (dr.CONNECTION_NETWORK_MAC, LAPTOP_MAC), init_integration.entry_id
    )
    assert device is not None
    assert device.name == LAPTOP_MAC
