"""Device tracker for a selected wireless client."""

from typing import override

from aioarubainstant import ArubaClient

from custom_components.aruba_api.coordinator import ArubaDataUpdateCoordinator
from custom_components.aruba_api.data import ArubaConfigEntry
from custom_components.aruba_api.entity_utils.device_info import client_device_info
from homeassistant.components.device_tracker import ScannerEntity
from homeassistant.core import callback
from homeassistant.helpers.update_coordinator import CoordinatorEntity


class ArubaScannerEntity(CoordinatorEntity[ArubaDataUpdateCoordinator], ScannerEntity):
    """Representation of a client connected to Aruba Instant."""

    _attr_entity_registry_enabled_default = False
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: ArubaDataUpdateCoordinator,
        entry: ArubaConfigEntry,
        mac: str,
        client: ArubaClient | None = None,
    ) -> None:
        """Initialize an Aruba client tracker."""
        super().__init__(coordinator)
        self._mac = mac
        self._unique_id = f"{entry.entry_id}_{mac}"
        self._attr_mac_address = mac
        self._attr_device_info = client_device_info(coordinator.hass, entry.entry_id, mac, client)
        self._update_client(client)

    @property
    @override
    def unique_id(self) -> str:
        """Return a unique ID scoped to the config entry; ScannerEntity would otherwise use the bare MAC."""
        return self._unique_id

    @property
    @override
    def is_connected(self) -> bool:
        """Return whether the client is in the latest successful snapshot."""
        return self._mac in self.coordinator.clients

    @callback
    def _update_client(self, client: ArubaClient | None) -> None:
        """Update the last known client details."""
        if client is None:
            self._attr_hostname = None
            self._attr_ip_address = None
            return
        self._attr_hostname = client.hostname
        self._attr_ip_address = client.ip_address

    @override
    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle an updated Aruba snapshot."""
        if client := self.coordinator.clients.get(self._mac):
            self._update_client(client)
        super()._handle_coordinator_update()
