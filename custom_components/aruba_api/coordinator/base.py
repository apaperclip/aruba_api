"""Data update coordinator for Aruba Instant."""

import logging
from typing import TYPE_CHECKING, override

from aioarubainstant import (
    ArubaAccessPoint,
    ArubaClient,
    ArubaInstantAuthenticationError,
    ArubaInstantClient,
    ArubaInstantCommandError,
    ArubaInstantConnectionError,
    ArubaInstantError,
    ArubaInstantNotMasterError,
    ArubaInstantParseError,
    ArubaInstantRestDisabledError,
    ArubaInstantSnapshot,
)

from custom_components.aruba_api.const import DOMAIN, SCAN_INTERVAL
from custom_components.aruba_api.utils.cluster import access_point_key
from custom_components.aruba_api.utils.ssl import get_ssl_context
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.device_registry import format_mac
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

if TYPE_CHECKING:
    from custom_components.aruba_api.data import ArubaConfigEntry

_LOGGER = logging.getLogger(__name__)


class ArubaDataUpdateCoordinator(DataUpdateCoordinator[ArubaInstantSnapshot]):
    """Coordinate Aruba Instant snapshots."""

    access_points: dict[str, ArubaAccessPoint]
    clients: dict[str, ArubaClient]

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: ArubaConfigEntry,
    ) -> None:
        """Initialize the Aruba coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
            always_update=False,
        )
        self.client = ArubaInstantClient(
            config_entry.data[CONF_HOST],
            config_entry.data[CONF_USERNAME],
            config_entry.data[CONF_PASSWORD],
            port=config_entry.data[CONF_PORT],
            verify_ssl=get_ssl_context(config_entry.data[CONF_VERIFY_SSL]),
        )
        self.access_points = {}
        self.clients = {}
        self.discovered_clients: dict[str, str] = {}
        self._client_catalog_store: Store[dict[str, str]] = Store(hass, 1, f"{DOMAIN}_{config_entry.entry_id}_clients")

    async def async_load_client_catalog(self) -> None:
        """Load previously discovered client names for the selection flow."""
        if client_catalog := await self._client_catalog_store.async_load():
            self.discovered_clients = client_catalog

    @override
    async def _async_update_data(self) -> ArubaInstantSnapshot:
        """Fetch one complete snapshot from the controller."""
        try:
            snapshot = await self._async_get_snapshot()
        except ArubaInstantAuthenticationError as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN,
                translation_key="authentication_error",
            ) from err
        except ArubaInstantConnectionError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="connection_error",
            ) from err
        except ArubaInstantRestDisabledError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="rest_disabled",
            ) from err
        except ArubaInstantNotMasterError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="not_master",
            ) from err
        except (ArubaInstantCommandError, ArubaInstantParseError) as err:
            _LOGGER.debug(
                "Invalid response from Aruba controller: %s",
                err,
                exc_info=True,
            )
            try:
                await self.client.async_logout()
            except ArubaInstantError:
                _LOGGER.debug("Error resetting the Aruba controller session")
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="invalid_response",
            ) from err
        except ArubaInstantError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_error",
            ) from err
        except Exception as err:
            _LOGGER.debug("Unexpected error while updating Aruba Instant data", exc_info=True)
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_error",
            ) from err

        self.access_points = {
            key: access_point
            for access_point in snapshot.access_points
            if (key := access_point_key(access_point)) is not None
        }
        self.clients = {format_mac(client.mac): client for client in snapshot.clients}
        catalog_changed = False
        for mac, client in self.clients.items():
            name = client.hostname or self.discovered_clients.get(mac) or mac
            if self.discovered_clients.get(mac) != name:
                self.discovered_clients[mac] = name
                catalog_changed = True
        if catalog_changed:
            self._client_catalog_store.async_delay_save(lambda: self.discovered_clients, 5)
        return snapshot

    async def _async_get_snapshot(self) -> ArubaInstantSnapshot:
        """Fetch a snapshot, retrying once after a transient failure."""
        try:
            return await self.client.async_get_snapshot()
        except (
            ArubaInstantCommandError,
            ArubaInstantConnectionError,
            ArubaInstantParseError,
        ) as err:
            _LOGGER.debug("Aruba update failed, retrying: %s", type(err).__name__)
            if isinstance(err, (ArubaInstantCommandError, ArubaInstantParseError)):
                try:
                    await self.client.async_logout()
                except ArubaInstantError:
                    _LOGGER.debug("Error resetting the Aruba controller session")
            return await self.client.async_get_snapshot()
