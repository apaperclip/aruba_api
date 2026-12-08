"""Diagnostics are redacted."""

from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.components.diagnostics import get_diagnostics_for_config_entry
from pytest_homeassistant.typing import ClientSessionGenerator
from syrupy.assertion import SnapshotAssertion

from homeassistant.components.diagnostics import REDACTED
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant


async def test_diagnostics(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    init_integration: MockConfigEntry,
    snapshot: SnapshotAssertion,
) -> None:
    """Credentials, addresses, names, MACs and serials never leave the system."""
    diagnostics = await get_diagnostics_for_config_entry(hass, hass_client, init_integration)

    assert {diagnostics["config"][key] for key in (CONF_HOST, CONF_USERNAME, CONF_PASSWORD)} == {REDACTED}
    assert {diagnostics["cluster"][key] for key in ("management_address", "master_ap", "name")} == {REDACTED}
    assert {
        access_point[key] for access_point in diagnostics["access_points"] for key in ("ip_address", "name", "serial")
    } == {REDACTED}
    assert {access_point["mac"] for access_point in diagnostics["access_points"]} <= {REDACTED, None}
    assert diagnostics == snapshot
