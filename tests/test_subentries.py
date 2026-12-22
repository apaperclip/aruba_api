"""The two config subentries that group the cluster with its access points, and the tracked clients."""

from unittest.mock import MagicMock

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.aruba_api.const import CONF_TRACKED_CLIENTS, DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

ENTRY_ID = "01JARUBATESTENTRY000000000"
PHONE_MAC = "11:22:33:44:55:01"
TRACKED = {CONF_TRACKED_CLIENTS: [PHONE_MAC]}


def _subentry_ids(entry: MockConfigEntry) -> dict[str, str]:
    return {subentry.subentry_type: subentry_id for subentry_id, subentry in entry.subentries.items()}


@pytest.mark.parametrize("config_entry", [TRACKED], indirect=True)
@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_devices_and_entities_are_grouped(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
) -> None:
    """Setup creates both groups; the controller and access points go in one, the client in the other."""
    ids = _subentry_ids(init_integration)
    assert ids.keys() == {"infrastructure", "clients"}

    devices = dr.async_entries_for_config_entry(device_registry, ENTRY_ID)
    phone = device_registry.async_get_device_by_connection((dr.CONNECTION_NETWORK_MAC, PHONE_MAC), ENTRY_ID)
    assert phone is not None
    assert phone.config_subentry_id == ids["clients"]
    assert {device.config_subentry_id for device in devices if device.id != phone.id} == {ids["infrastructure"]}

    for entity in er.async_entries_for_config_entry(entity_registry, ENTRY_ID):
        device = device_registry.async_get(entity.device_id)
        assert device is not None
        assert entity.config_subentry_id == device.config_subentry_id, entity.entity_id


@pytest.mark.parametrize("config_entry", [TRACKED], indirect=True)
async def test_existing_devices_move_without_a_warning(
    hass: HomeAssistant,
    mock_api: MagicMock,
    config_entry: MockConfigEntry,
    device_registry: dr.DeviceRegistry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Devices registered before the groups existed move into them explicitly, not through a silent re-assignment."""
    config_entry.add_to_hass(hass)
    controller = device_registry.async_get_or_create(
        config_entry_id=ENTRY_ID, identifiers={(DOMAIN, f"{ENTRY_ID}_virtual_controller")}
    )
    phone = device_registry.async_get_or_create(
        config_entry_id=ENTRY_ID, connections={(dr.CONNECTION_NETWORK_MAC, PHONE_MAC)}
    )

    await hass.config_entries.async_setup(ENTRY_ID)
    await hass.async_block_till_done()

    ids = _subentry_ids(config_entry)
    assert device_registry.async_get(controller.id).config_subentry_id == ids["infrastructure"]
    assert device_registry.async_get(phone.id).config_subentry_id == ids["clients"]
    assert "silently moves the device" not in caplog.text


@pytest.mark.parametrize("config_entry", [TRACKED], indirect=True)
async def test_deleted_group_comes_back(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Deleting a group removes its devices; the next setup creates the group again and the devices with it."""
    clients_id = _subentry_ids(init_integration)["clients"]

    hass.config_entries.async_remove_subentry(init_integration, clients_id)
    await hass.async_block_till_done()
    assert device_registry.async_get_device_by_connection((dr.CONNECTION_NETWORK_MAC, PHONE_MAC), ENTRY_ID) is None

    await hass.config_entries.async_reload(ENTRY_ID)
    await hass.async_block_till_done()

    new_clients_id = _subentry_ids(init_integration)["clients"]
    assert new_clients_id != clients_id
    phone = device_registry.async_get_device_by_connection((dr.CONNECTION_NETWORK_MAC, PHONE_MAC), ENTRY_ID)
    assert phone is not None
    assert phone.config_subentry_id == new_clients_id
