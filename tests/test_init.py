"""Setup, unload, setup failures and the device tree."""

from collections.abc import Callable
import logging
from unittest.mock import MagicMock

from aioarubainstant import (
    ArubaAccessPoint,
    ArubaInstantAuthenticationError,
    ArubaInstantConnectionError,
    ArubaInstantNotMasterError,
    ArubaInstantRestDisabledError,
    ArubaInstantSnapshot,
)
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.aruba_api.const import CONF_TRACKED_CLIENTS, DOMAIN
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

LOBBY_SERIAL = "CN0000001"
HALL_SERIAL = "CN0000002"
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

    lobby = device_registry.async_get_device_by_identifier((DOMAIN, f"{entry_id}_ap_serial:{LOBBY_SERIAL}"), entry_id)
    hall = device_registry.async_get_device_by_identifier((DOMAIN, f"{entry_id}_ap_serial:{HALL_SERIAL}"), entry_id)
    assert lobby is not None
    assert hall is not None
    assert (lobby.name, lobby.model, lobby.serial_number) == ("lobby", "315(indoor)", LOBBY_SERIAL)
    assert lobby.via_device_id == controller.id
    assert hall.via_device_id == controller.id
    assert lobby.connections == set()


@pytest.mark.parametrize("config_entry", [{CONF_TRACKED_CLIENTS: [PHONE_MAC, LAPTOP_MAC]}], indirect=True)
@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_selected_clients_sit_under_their_access_point(
    init_integration: MockConfigEntry, device_registry: dr.DeviceRegistry
) -> None:
    """A selected client's device is reached through the access point it is associated with."""
    entry_id = init_integration.entry_id
    lobby = device_registry.async_get_device_by_identifier((DOMAIN, f"{entry_id}_ap_serial:{LOBBY_SERIAL}"), entry_id)
    assert lobby is not None
    for mac in (PHONE_MAC, LAPTOP_MAC):
        client = device_registry.async_get_device_by_connection((dr.CONNECTION_NETWORK_MAC, mac), entry_id)
        assert client is not None
        assert client.via_device_id == lobby.id


async def test_reported_mac_becomes_a_connection_not_the_key(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_api: MagicMock,
    snapshot_factory: Callable[..., ArubaInstantSnapshot],
    device_registry: dr.DeviceRegistry,
) -> None:
    """A MAC the controller does report links the access point's device; the serial stays its identity."""
    mock_api.async_get_snapshot.return_value = snapshot_factory(
        access_points=(
            ArubaAccessPoint(mac="AA-BB-CC-00-00-01", name="lobby", ip_address="192.0.2.10*", serial=LOBBY_SERIAL),
        )
    )
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    lobby = device_registry.async_get_device_by_identifier(
        (DOMAIN, f"{config_entry.entry_id}_ap_serial:{LOBBY_SERIAL}"), config_entry.entry_id
    )
    assert lobby is not None
    assert lobby.connections == {(dr.CONNECTION_NETWORK_MAC, "aa:bb:cc:00:00:01")}


async def test_stopping_home_assistant_closes_the_session(
    hass: HomeAssistant, init_integration: MockConfigEntry, mock_api: MagicMock, caplog: pytest.LogCaptureFixture
) -> None:
    """Home Assistant does not unload entries when it stops, so the session is closed on the stop event."""
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STOP)
    await hass.async_block_till_done()

    mock_api.async_close.assert_awaited_once()

    await hass.config_entries.async_unload(init_integration.entry_id)
    await hass.async_block_till_done()
    assert not [record for record in caplog.records if record.levelno >= logging.ERROR]
