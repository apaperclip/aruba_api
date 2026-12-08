"""Removing devices by hand: only an access point the cluster no longer reports."""

from collections.abc import Callable
from typing import Any
from unittest.mock import MagicMock

from aioarubainstant import ArubaAccessPoint, ArubaClient, ArubaInstantSnapshot
from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.aruba_api.const import CONF_TRACKED_CLIENTS, DOMAIN, SCAN_INTERVAL
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.setup import async_setup_component

ENTRY_ID = "01JARUBATESTENTRY000000000"
LOBBY = ArubaAccessPoint(mac="aa:bb:cc:00:00:01", name="lobby", ip_address="192.0.2.10", is_master=True)
HALL = ArubaAccessPoint(mac="aa:bb:cc:00:00:02", name="hall", ip_address="192.0.2.11", connected_clients=1)
PHONE_MAC = "11:22:33:44:55:01"
HALL_ID = (DOMAIN, f"{ENTRY_ID}_ap_mac:aa:bb:cc:00:00:02")


async def _poll(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    freezer.tick(SCAN_INTERVAL)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def _remove(hass: HomeAssistant, hass_ws_client: WebSocketGenerator, device_id: str) -> dict[str, Any]:
    assert await async_setup_component(hass, "config", {})
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "config/device_registry/remove", "device_id": device_id})
    response = await client.receive_json()
    await hass.async_block_till_done()
    return response


@pytest.fixture
def phone_on_hall(snapshot_factory: Callable[..., ArubaInstantSnapshot]) -> ArubaInstantSnapshot:
    """Both access points, with the phone on the hall."""
    return snapshot_factory(
        access_points=(LOBBY, HALL),
        clients=(ArubaClient(mac=PHONE_MAC, hostname="phone", associated_ap="hall"),),
    )


@pytest.fixture
def hall_gone(snapshot_factory: Callable[..., ArubaInstantSnapshot]) -> ArubaInstantSnapshot:
    """The hall access point was decommissioned; the phone roamed to the lobby."""
    return snapshot_factory(
        access_points=(LOBBY,),
        clients=(ArubaClient(mac=PHONE_MAC, hostname="phone", associated_ap="lobby"),),
    )


@pytest.mark.parametrize("config_entry", [{CONF_TRACKED_CLIENTS: [PHONE_MAC]}], indirect=True)
@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_departed_access_point_can_be_removed(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
    mock_api: MagicMock,
    phone_on_hall: ArubaInstantSnapshot,
    hall_gone: ArubaInstantSnapshot,
    freezer: FrozenDateTimeFactory,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
) -> None:
    """The device, its entities and its controller-side count go; the phone stays and follows its new AP."""
    mock_api.async_get_snapshot.return_value = phone_on_hall
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    hall = device_registry.async_get_device_by_identifier(HALL_ID, ENTRY_ID)
    assert hall is not None

    mock_api.async_get_snapshot.return_value = hall_gone
    await _poll(hass, freezer)
    response = await _remove(hass, hass_ws_client, hall.id)

    assert response["success"]
    assert device_registry.async_get_device_by_identifier(HALL_ID, ENTRY_ID) is None
    assert er.async_entries_for_device(entity_registry, hall.id, include_disabled_entities=True) == []
    assert hass.states.get("sensor.office_hall_connected_clients") is None
    assert entity_registry.async_get("sensor.office_hall_connected_clients") is None
    phone = device_registry.async_get_device_by_connection((dr.CONNECTION_NETWORK_MAC, PHONE_MAC), ENTRY_ID)
    lobby = device_registry.async_get_device_by_identifier((DOMAIN, f"{ENTRY_ID}_ap_mac:aa:bb:cc:00:00:01"), ENTRY_ID)
    assert phone is not None
    assert lobby is not None
    assert phone.via_device_id == lobby.id
    assert hass.states.get("device_tracker.phone") is not None


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_removed_access_point_returns_with_entities(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    init_integration: MockConfigEntry,
    mock_api: MagicMock,
    snapshot_factory: Callable[..., ArubaInstantSnapshot],
    freezer: FrozenDateTimeFactory,
    device_registry: dr.DeviceRegistry,
) -> None:
    """An access point that comes back after being removed gets its device and entities again."""
    full = mock_api.async_get_snapshot.return_value
    mock_api.async_get_snapshot.return_value = snapshot_factory(access_points=(LOBBY,))
    await _poll(hass, freezer)
    hall = device_registry.async_get_device_by_identifier(HALL_ID, ENTRY_ID)
    assert hall is not None
    assert (await _remove(hass, hass_ws_client, hall.id))["success"]

    mock_api.async_get_snapshot.return_value = full
    await _poll(hass, freezer)

    assert device_registry.async_get_device_by_identifier(HALL_ID, ENTRY_ID) is not None
    assert hass.states.get("binary_sensor.hall_connected").state == "on"
    assert hass.states.get("sensor.hall_connected_clients") is not None
    assert hass.states.get("sensor.office_hall_connected_clients") is not None


@pytest.mark.parametrize("config_entry", [{CONF_TRACKED_CLIENTS: [PHONE_MAC]}], indirect=True)
@pytest.mark.parametrize(
    "lookup",
    [
        pytest.param(
            lambda reg: reg.async_get_device_by_identifier((DOMAIN, f"{ENTRY_ID}_virtual_controller"), ENTRY_ID),
            id="controller",
        ),
        pytest.param(lambda reg: reg.async_get_device_by_identifier(HALL_ID, ENTRY_ID), id="present-access-point"),
        pytest.param(
            lambda reg: reg.async_get_device_by_connection((dr.CONNECTION_NETWORK_MAC, PHONE_MAC), ENTRY_ID),
            id="client",
        ),
    ],
)
@pytest.mark.usefixtures("entity_registry_enabled_by_default", "init_integration")
async def test_other_devices_cannot_be_removed(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    device_registry: dr.DeviceRegistry,
    lookup: Callable[[dr.DeviceRegistry], dr.DeviceEntry | None],
) -> None:
    """The controller, an access point still in the cluster and a client follow the poll and the options."""
    device = lookup(device_registry)
    assert device is not None

    response = await _remove(hass, hass_ws_client, device.id)

    assert not response["success"]
    assert device_registry.async_get(device.id) is not None
