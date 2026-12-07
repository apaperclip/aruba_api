"""Unknown versus unavailable, and the master's IP address."""

from collections.abc import Callable
from dataclasses import replace
from unittest.mock import MagicMock

from aioarubainstant import ArubaAccessPoint, ArubaClient, ArubaInstantSnapshot
from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.aruba_api.const import CONF_TRACKED_CLIENTS, SCAN_INTERVAL
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant

PHONE_MAC = "11:22:33:44:55:01"
LOBBY = ArubaAccessPoint(mac="aa:bb:cc:00:00:01", name="lobby", ip_address="192.0.2.10*", is_master=True)
HALL = ArubaAccessPoint(mac="aa:bb:cc:00:00:02", name="hall", ip_address="192.0.2.11", connected_clients=0)


async def _poll_with(
    hass: HomeAssistant, mock_api: MagicMock, freezer: FrozenDateTimeFactory, snapshot: ArubaInstantSnapshot
) -> None:
    mock_api.async_get_snapshot.return_value = snapshot
    freezer.tick(SCAN_INTERVAL)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


@pytest.mark.parametrize("config_entry", [{CONF_TRACKED_CLIENTS: [PHONE_MAC]}], indirect=True)
@pytest.mark.usefixtures("entity_registry_enabled_by_default", "init_integration")
async def test_missing_value_is_unknown(
    hass: HomeAssistant,
    mock_api: MagicMock,
    freezer: FrozenDateTimeFactory,
    snapshot_factory: Callable[..., ArubaInstantSnapshot],
) -> None:
    """A device that is present but did not report a value shows unknown, not unavailable."""
    snapshot = snapshot_factory(
        access_points=(LOBBY, HALL),
        clients=(ArubaClient(mac=PHONE_MAC, hostname="phone", ip_address=None, associated_ap="lobby"),),
    )
    await _poll_with(hass, mock_api, freezer, replace(snapshot, cluster=replace(snapshot.cluster, ap_count=None)))

    assert hass.states.get("sensor.lobby_connected_clients").state == STATE_UNKNOWN
    assert hass.states.get("sensor.office_lobby_connected_clients").state == STATE_UNKNOWN
    assert hass.states.get("sensor.office_access_points").state == STATE_UNKNOWN
    assert hass.states.get("sensor.phone_ip_address").state == STATE_UNKNOWN


@pytest.mark.parametrize("config_entry", [{CONF_TRACKED_CLIENTS: [PHONE_MAC]}], indirect=True)
@pytest.mark.usefixtures("entity_registry_enabled_by_default", "init_integration")
async def test_departed_device_is_unavailable(
    hass: HomeAssistant,
    mock_api: MagicMock,
    freezer: FrozenDateTimeFactory,
    snapshot_factory: Callable[..., ArubaInstantSnapshot],
) -> None:
    """An access point or client missing from the snapshot makes its sensors unavailable."""
    await _poll_with(hass, mock_api, freezer, snapshot_factory(access_points=(LOBBY,), clients=()))

    assert hass.states.get("sensor.hall_connected_clients").state == STATE_UNAVAILABLE
    assert hass.states.get("sensor.hall_ip_address").state == STATE_UNAVAILABLE
    assert hass.states.get("sensor.office_hall_connected_clients").state == STATE_UNAVAILABLE
    assert hass.states.get("sensor.phone_ip_address").state == STATE_UNAVAILABLE


@pytest.mark.parametrize(
    ("access_points", "master_ap", "expected"),
    [
        pytest.param((LOBBY, HALL), "lobby", "192.0.2.10", id="flagged-master-wins"),
        pytest.param(
            (replace(LOBBY, ip_address="192.0.2.10", is_master=False), HALL),
            "192.0.2.20",
            "192.0.2.20",
            id="summary-ip",
        ),
        pytest.param(
            (replace(LOBBY, ip_address="192.0.2.10", is_master=False), HALL),
            "lobby",
            STATE_UNKNOWN,
            id="summary-name-is-not-an-ip",
        ),
    ],
)
@pytest.mark.usefixtures("init_integration")
async def test_master_ip_address(
    hass: HomeAssistant,
    mock_api: MagicMock,
    freezer: FrozenDateTimeFactory,
    snapshot_factory: Callable[..., ArubaInstantSnapshot],
    access_points: tuple[ArubaAccessPoint, ...],
    master_ap: str,
    expected: str,
) -> None:
    """The master IP sensor shows the current master's IP, never its name or the virtual controller's address."""
    snapshot = snapshot_factory(access_points=access_points)
    await _poll_with(hass, mock_api, freezer, replace(snapshot, cluster=replace(snapshot.cluster, master_ap=master_ap)))

    assert hass.states.get("sensor.office_master_ip_address").state == expected
