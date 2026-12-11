"""The entry's unique ID follows the cluster when its access point leaves for good."""

from collections.abc import Callable
import logging
from unittest.mock import AsyncMock, MagicMock

from aioarubainstant import (
    ArubaAccessPoint,
    ArubaInstantCommandError,
    ArubaInstantConnectionError,
    ArubaInstantError,
    ArubaInstantParseError,
    ArubaInstantSessionError,
    ArubaInstantSnapshot,
)
from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.aruba_api.const import DOMAIN, RETRY_DELAY_SECONDS, SCAN_INTERVAL, UNIQUE_ID_GRACE_POLLS
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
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


@pytest.mark.usefixtures("init_integration")
async def test_failed_poll_is_retried_once(
    hass: HomeAssistant, mock_api: MagicMock, freezer: FrozenDateTimeFactory
) -> None:
    """A poll that fails on the connection is retried at once, and the retry's answer is used."""
    snapshot = mock_api.async_get_snapshot.return_value
    mock_api.async_get_snapshot.side_effect = [ArubaInstantConnectionError, snapshot]

    await _poll(hass, freezer)

    assert hass.states.get("binary_sensor.office_connected").state == STATE_ON
    assert mock_api.async_get_snapshot.await_count == 3  # setup, the failed attempt, the retry


@pytest.mark.parametrize(
    "logout_error",
    [pytest.param(None, id="logout-works"), pytest.param(ArubaInstantError, id="logout-fails")],
)
@pytest.mark.usefixtures("init_integration")
async def test_bad_answer_resets_the_session(
    hass: HomeAssistant,
    mock_api: MagicMock,
    freezer: FrozenDateTimeFactory,
    logout_error: type[Exception] | None,
) -> None:
    """An answer the library cannot parse logs out before retrying, and twice in a row fails the poll."""
    mock_api.async_get_snapshot.side_effect = ArubaInstantParseError
    mock_api.async_logout.side_effect = logout_error

    await _poll(hass, freezer)

    assert hass.states.get("binary_sensor.office_connected").state == STATE_OFF
    assert hass.states.get("sensor.office_connected_clients").state == STATE_UNAVAILABLE
    assert mock_api.async_logout.await_count == 2


@pytest.mark.usefixtures("init_integration")
async def test_other_library_error_fails_the_poll(
    hass: HomeAssistant, mock_api: MagicMock, freezer: FrozenDateTimeFactory
) -> None:
    """Any other library error makes the entities unavailable without a retry."""
    mock_api.async_get_snapshot.side_effect = ArubaInstantError

    await _poll(hass, freezer)

    assert hass.states.get("sensor.office_connected_clients").state == STATE_UNAVAILABLE
    assert mock_api.async_get_snapshot.await_count == 2  # setup, this poll


@pytest.mark.usefixtures("init_integration")
async def test_failures_log_the_controller_message(
    hass: HomeAssistant, mock_api: MagicMock, freezer: FrozenDateTimeFactory, caplog: pytest.LogCaptureFixture
) -> None:
    """Both attempts log what the controller said, so a rejected session can be told from a slow controller."""
    mock_api.async_get_snapshot.side_effect = [
        ArubaInstantCommandError("Invalid session id"),
        ArubaInstantConnectionError("Could not communicate with 192.0.2.1"),
    ]

    with caplog.at_level(logging.DEBUG, logger="custom_components.aruba_api"):
        await _poll(hass, freezer)

    assert "retrying: ArubaInstantCommandError: Invalid session id" in caplog.text
    assert "retry failed too: ArubaInstantConnectionError: Could not communicate with 192.0.2.1" in caplog.text


@pytest.mark.usefixtures("init_integration")
async def test_retry_waits_first(
    hass: HomeAssistant, mock_api: MagicMock, freezer: FrozenDateTimeFactory, retry_sleep: AsyncMock
) -> None:
    """The retry waits a few seconds, so a controller that is briefly slow has recovered by then."""
    snapshot = mock_api.async_get_snapshot.return_value
    calls: list[str] = []

    async def fetch() -> ArubaInstantSnapshot:
        calls.append("fetch")
        if calls.count("fetch") == 1:
            raise ArubaInstantConnectionError
        return snapshot

    async def wait(seconds: float) -> None:
        calls.append(f"wait {seconds}")

    mock_api.async_get_snapshot.side_effect = fetch
    retry_sleep.side_effect = wait

    await _poll(hass, freezer)

    assert calls == ["fetch", f"wait {RETRY_DELAY_SECONDS}", "fetch"]
    assert hass.states.get("binary_sensor.office_connected").state == STATE_ON


async def test_session_error_is_not_an_authentication_failure(
    hass: HomeAssistant, init_integration: MockConfigEntry, mock_api: MagicMock, freezer: FrozenDateTimeFactory
) -> None:
    """A session the controller keeps rejecting is retried and fails the poll; it never asks for new credentials."""
    mock_api.async_get_snapshot.side_effect = ArubaInstantSessionError("Invalid session id")

    await _poll(hass, freezer)

    assert hass.states.get("sensor.office_connected_clients").state == STATE_UNAVAILABLE
    assert init_integration.state is ConfigEntryState.LOADED
    assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert mock_api.async_get_snapshot.await_count > 2  # setup, then the first attempt and at least one retry
