"""Base entities on the Aruba virtual controller device."""

from custom_components.aruba_api.coordinator import ArubaDataUpdateCoordinator
from custom_components.aruba_api.data import ArubaConfigEntry
from custom_components.aruba_api.entity_utils.device_info import virtual_controller_device_identifier
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity


class ArubaVirtualControllerEntity(CoordinatorEntity[ArubaDataUpdateCoordinator]):
    """Base entity for the Aruba virtual controller."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ArubaDataUpdateCoordinator,
        entry: ArubaConfigEntry,
    ) -> None:
        """Initialize an Aruba virtual controller entity."""
        super().__init__(coordinator)
        self._attr_device_info = DeviceInfo(identifiers={virtual_controller_device_identifier(entry.entry_id)})


class ArubaApiEntity(ArubaVirtualControllerEntity):
    """Base entity for the Aruba API endpoint, merged into the virtual controller."""
