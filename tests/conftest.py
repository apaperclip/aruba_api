"""Shared fixtures for the aruba_api tests."""

from collections.abc import Callable, Generator
import logging
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

from aioarubainstant import ArubaAccessPoint, ArubaClient, ArubaCluster, ArubaInstantSnapshot
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.aruba_api.const import DOMAIN
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant

COORDINATOR_CLIENT = "custom_components.aruba_api.coordinator.base.ArubaInstantClient"
FLOW_CLIENT = "custom_components.aruba_api.config_flow_handler.validators.connection.ArubaInstantClient"
SETUP_ENTRY = "custom_components.aruba_api.async_setup_entry"

ENTRY_ID = "01JARUBATESTENTRY000000000"
VC_IP = "192.0.2.1"
LOBBY_SERIAL = "CN0000001"
HALL_SERIAL = "CN0000002"
PHONE_MAC = "11:22:33:44:55:01"
LAPTOP_MAC = "11:22:33:44:55:02"

ENTRY_DATA: dict[str, Any] = {
    CONF_HOST: VC_IP,
    CONF_PORT: 4343,
    CONF_USERNAME: "admin",
    CONF_PASSWORD: "test-password",
    CONF_VERIFY_SSL: True,
}


def make_snapshot(
    *,
    access_points: tuple[ArubaAccessPoint, ...] | None = None,
    clients: tuple[ArubaClient, ...] | None = None,
) -> ArubaInstantSnapshot:
    """Return a two-AP cluster with two clients; override either list per test."""
    if access_points is None:
        # The shape aioarubainstant parses from real `show aps` output (ArubaOS 8.6): no MAC, no firmware, no master
        # flag; the master is marked only by "*" after its IP address.
        access_points = (
            ArubaAccessPoint(
                name="lobby",
                ip_address="192.0.2.10*",
                model="315(indoor)",
                serial=LOBBY_SERIAL,
                connected_clients=2,
            ),
            ArubaAccessPoint(
                name="hall",
                ip_address="192.0.2.11",
                model="315(indoor)",
                serial=HALL_SERIAL,
                connected_clients=0,
            ),
        )
    if clients is None:
        clients = (
            ArubaClient(mac=PHONE_MAC, hostname="phone", ip_address="192.0.2.100", associated_ap="lobby"),
            ArubaClient(mac=LAPTOP_MAC, hostname=None, ip_address="192.0.2.101", associated_ap="lobby"),
        )
    return ArubaInstantSnapshot(
        cluster=ArubaCluster(
            name="Office",
            management_address=VC_IP,
            version="8.10.0.0",
            master_ap="192.0.2.10",
            ap_count=len(access_points),
            client_count=len(clients),
        ),
        access_points=access_points,
        clients=clients,
        _raw_output={},
    )


@pytest.fixture(autouse=True)
def fail_on_deprecation_report(caplog: pytest.LogCaptureFixture) -> Generator[None]:
    """Fail a test when Home Assistant logs a deprecation this integration caused."""
    yield
    reports = [
        message
        for record in [*caplog.get_records("setup"), *caplog.get_records("call")]
        if record.levelno >= logging.WARNING
        and DOMAIN in (message := record.getMessage())
        and message.startswith(("Detected that custom integration", "The deprecated"))
    ]
    assert not reports, "\n".join(reports)


@pytest.fixture(autouse=True)
def retry_sleep() -> Generator[AsyncMock]:
    """Skip the coordinator's wait before a retry; tests that care assert on it."""
    with patch("custom_components.aruba_api.coordinator.base.sleep", new_callable=AsyncMock) as sleep:
        yield sleep


@pytest.fixture
def mock_api() -> Generator[MagicMock]:
    """Replace the library client at each place the integration imports it; returns the client instance."""
    with (
        patch(COORDINATOR_CLIENT, autospec=True) as client_class,
        patch(FLOW_CLIENT, new=client_class),
    ):
        client = client_class.return_value
        client.async_get_snapshot.return_value = make_snapshot()
        yield client


@pytest.fixture
def snapshot_factory() -> Callable[..., ArubaInstantSnapshot]:
    """Return the snapshot builder, for tests that need other access points or clients."""
    return make_snapshot


@pytest.fixture
def mock_setup_entry() -> Generator[AsyncMock]:
    """Keep a config flow test from setting the created entry up."""
    with patch(SETUP_ENTRY, return_value=None) as setup_entry:
        yield setup_entry


@pytest.fixture
def config_entry(request: pytest.FixtureRequest) -> MockConfigEntry:
    """Return a config entry for this integration; parametrize it indirectly to set its options."""
    return MockConfigEntry(
        domain=DOMAIN,
        entry_id=ENTRY_ID,
        title="Office",
        unique_id=LOBBY_SERIAL,
        data=ENTRY_DATA,
        options=getattr(request, "param", {}),
    )


@pytest.fixture
async def init_integration(hass: HomeAssistant, mock_api: MagicMock, config_entry: MockConfigEntry) -> MockConfigEntry:
    """Set up the integration from the config entry and return it loaded."""
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return config_entry
