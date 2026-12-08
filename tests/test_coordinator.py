"""The entry's unique ID follows the cluster when its access point leaves for good."""

from collections.abc import Callable
from unittest.mock import MagicMock

from aioarubainstant import ArubaAccessPoint, ArubaInstantSnapshot
from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.aruba_api.const import DOMAIN, SCAN_INTERVAL, UNIQUE_ID_GRACE_POLLS
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

LOBBY_SERIAL = "CN0000001"
ANNEX_SERIAL = "CN0000009"


async def _poll(hass: HomeAssistant, freezer: FrozenDateTimeFactory, times: int = 1) -> None:
    for _ in range(times):
        freezer.tick(SCAN_INTERVAL)
        async_fire_time_changed(hass)
        await hass.async_block_till_done()


@pytest.fixture
def lobby_replaced(snapshot_factory: Callable[..., ArubaInstantSnapshot]) -> ArubaInstantSnapshot:
    """The cluster after the lobby access point was replaced by the annex, now master."""
    return snapshot_factory(
        access_points=(
            ArubaAccessPoint(name="hall", ip_address="192.0.2.11", serial="CN0000002"),
            ArubaAccessPoint(name="annex", ip_address="192.0.2.12*", serial=ANNEX_SERIAL),
        )
    )


async def test_unique_id_moves_after_the_grace_period(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_api: MagicMock,
    lobby_replaced: ArubaInstantSnapshot,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The ID stays while the access point may only be rebooting, then moves to the current master."""
    mock_api.async_get_snapshot.return_value = lobby_replaced

    await _poll(hass, freezer, UNIQUE_ID_GRACE_POLLS - 1)
    assert init_integration.unique_id == LOBBY_SERIAL

    await _poll(hass, freezer)
    assert init_integration.unique_id == ANNEX_SERIAL


async def test_returning_access_point_resets_the_count(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_api: MagicMock,
    lobby_replaced: ArubaInstantSnapshot,
    freezer: FrozenDateTimeFactory,
) -> None:
    """An access point that comes back before the grace period ends starts the count again."""
    original = mock_api.async_get_snapshot.return_value
    mock_api.async_get_snapshot.return_value = lobby_replaced
    await _poll(hass, freezer, UNIQUE_ID_GRACE_POLLS - 1)

    mock_api.async_get_snapshot.return_value = original
    await _poll(hass, freezer)
    mock_api.async_get_snapshot.return_value = lobby_replaced
    await _poll(hass, freezer, UNIQUE_ID_GRACE_POLLS - 1)

    assert init_integration.unique_id == LOBBY_SERIAL


async def test_conflict_with_another_entry_raises_a_repair(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_api: MagicMock,
    lobby_replaced: ArubaInstantSnapshot,
    freezer: FrozenDateTimeFactory,
    issue_registry: ir.IssueRegistry,
) -> None:
    """The ID never moves onto another entry's; a repair says so and clears once that entry is gone."""
    other = MockConfigEntry(domain=DOMAIN, title="Annex", unique_id=ANNEX_SERIAL, data=init_integration.data)
    other.add_to_hass(hass)
    issue_id = f"cluster_conflict_{init_integration.entry_id}"
    mock_api.async_get_snapshot.return_value = lobby_replaced

    await _poll(hass, freezer, UNIQUE_ID_GRACE_POLLS)

    assert init_integration.unique_id == LOBBY_SERIAL
    issue = issue_registry.async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert issue.translation_placeholders == {"title": "Office", "other_title": "Annex"}
    assert issue.learn_more_url is not None
    assert issue.learn_more_url.endswith("CONFIGURATION.md#two-aruba-setups-share-access-points")

    await hass.config_entries.async_remove(other.entry_id)
    await _poll(hass, freezer)

    assert init_integration.unique_id == ANNEX_SERIAL
    assert issue_registry.async_get_issue(DOMAIN, issue_id) is None


async def test_failed_polls_do_not_count(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_api: MagicMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A controller that cannot be reached says nothing about which access points it has."""
    mock_api.async_get_snapshot.side_effect = TimeoutError

    await _poll(hass, freezer, UNIQUE_ID_GRACE_POLLS + 1)

    assert init_integration.unique_id == LOBBY_SERIAL
