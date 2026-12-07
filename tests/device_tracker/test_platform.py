"""Trackers exist only for selected clients."""

from unittest.mock import patch

import pytest
from pytest_homeassistant.common import MockConfigEntry, snapshot_platform
from syrupy.assertion import SnapshotAssertion

from custom_components.aruba_api.const import CONF_TRACKED_CLIENTS
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

PHONE_MAC = "11:22:33:44:55:01"


@pytest.mark.parametrize("config_entry", [{CONF_TRACKED_CLIENTS: [PHONE_MAC]}], indirect=True)
@pytest.mark.usefixtures("entity_registry_enabled_by_default", "mock_api")
async def test_device_trackers(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    snapshot: SnapshotAssertion,
    config_entry: MockConfigEntry,
) -> None:
    """Only the selected client gets a tracker, and it matches its recording."""
    with patch("custom_components.aruba_api.PLATFORMS", [Platform.DEVICE_TRACKER]):
        config_entry.add_to_hass(hass)
        await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

    await snapshot_platform(hass, entity_registry, snapshot, config_entry.entry_id)


@pytest.mark.parametrize("config_entry", [{CONF_TRACKED_CLIENTS: [PHONE_MAC]}], indirect=True)
@pytest.mark.usefixtures("init_integration")
async def test_tracker_disabled_by_default(entity_registry: er.EntityRegistry, config_entry: MockConfigEntry) -> None:
    """A selected client's tracker is created disabled; the user enables it deliberately."""
    entries = er.async_entries_for_config_entry(entity_registry, config_entry.entry_id)
    trackers = [entry for entry in entries if entry.domain == Platform.DEVICE_TRACKER]
    assert [entry.disabled_by for entry in trackers] == [er.RegistryEntryDisabler.INTEGRATION]
