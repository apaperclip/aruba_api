"""Setup, unload, setup failures and the device tree."""

from unittest.mock import MagicMock

from aioarubainstant import (
    ArubaInstantAuthenticationError,
    ArubaInstantConnectionError,
    ArubaInstantNotMasterError,
    ArubaInstantRestDisabledError,
)
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.aruba_api.const import CONF_TRACKED_CLIENTS, DOMAIN
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

LOBBY_MAC = "aa:bb:cc:00:00:01"
HALL_MAC = "aa:bb:cc:00:00:02"
PHONE_MAC = "11:22:33:44:55:01"
LAPTOP_MAC = "11:22:33:44:55:02"


async def test_setup_and_unload(hass: HomeAssistant, init_integration: MockConfigEntry, mock_api: MagicMock) -> None:
    """The entry loads, and unloading it closes the controller session."""
    assert init_integration.state is ConfigEntryState.LOADED

    await hass.config_entries.async_unload(init_integration.entry_id)
    await hass.async_block_till_done()

    assert init_integration.state is ConfigEntryState.NOT_LOADED
    mock_api.async_close.assert_awaited_once()


@pytest.mark.parametrize(
    ("error", "expected_state"),
    [
        pytest.param(ArubaInstantConnectionError, ConfigEntryState.SETUP_RETRY, id="unreachable"),
        pytest.param(ArubaInstantRestDisabledError, ConfigEntryState.SETUP_RETRY, id="rest-disabled"),
        pytest.param(ArubaInstantNotMasterError, ConfigEntryState.SETUP_RETRY, id="not-master"),
        pytest.param(ArubaInstantAuthenticationError, ConfigEntryState.SETUP_ERROR, id="bad-credentials"),
    ],
)
async def test_setup_failures(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_api: MagicMock,
    error: type[Exception],
    expected_state: ConfigEntryState,
) -> None:
    """A failed first poll maps onto the right entry state and still closes the session."""
    mock_api.async_get_snapshot.side_effect = error
    config_entry.add_to_hass(hass)

    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert config_entry.state is expected_state
    mock_api.async_close.assert_awaited()


async def test_bad_credentials_start_reauth(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_api: MagicMock
) -> None:
    """Rejected credentials open a reauthentication flow for the entry."""
    mock_api.async_get_snapshot.side_effect = ArubaInstantAuthenticationError
    config_entry.add_to_hass(hass)

    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [flow["context"]["source"] for flow in flows] == [SOURCE_REAUTH]


async def test_device_tree(
    hass: HomeAssistant, init_integration: MockConfigEntry, device_registry: dr.DeviceRegistry
) -> None:
    """The controller is the parent of both access points, each described from the snapshot."""
    entry_id = init_integration.entry_id
    controller = device_registry.async_get_device_by_identifier((DOMAIN, f"{entry_id}_virtual_controller"), entry_id)
    assert controller is not None
    assert controller.name == "Office"
    assert controller.manufacturer == "Aruba"
    assert controller.sw_version == "8.10.0.0"

    lobby = device_registry.async_get_device_by_identifier((DOMAIN, f"{entry_id}_ap_mac:{LOBBY_MAC}"), entry_id)
    hall = device_registry.async_get_device_by_identifier((DOMAIN, f"{entry_id}_ap_mac:{HALL_MAC}"), entry_id)
    assert lobby is not None
    assert hall is not None
    assert (lobby.name, lobby.model, lobby.serial_number) == ("lobby", "AP-515", "CN0000001")
    assert lobby.via_device_id == controller.id
    assert hall.via_device_id == controller.id
    assert lobby.connections == {(dr.CONNECTION_NETWORK_MAC, LOBBY_MAC)}


@pytest.mark.parametrize("config_entry", [{CONF_TRACKED_CLIENTS: [PHONE_MAC, LAPTOP_MAC]}], indirect=True)
@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_selected_clients_sit_under_their_access_point(
    init_integration: MockConfigEntry, device_registry: dr.DeviceRegistry
) -> None:
    """A selected client's device is reached through the access point it is associated with."""
    entry_id = init_integration.entry_id
    lobby = device_registry.async_get_device_by_identifier((DOMAIN, f"{entry_id}_ap_mac:{LOBBY_MAC}"), entry_id)
    assert lobby is not None
    for mac in (PHONE_MAC, LAPTOP_MAC):
        client = device_registry.async_get_device_by_connection((dr.CONNECTION_NETWORK_MAC, mac), entry_id)
        assert client is not None
        assert client.via_device_id == lobby.id
