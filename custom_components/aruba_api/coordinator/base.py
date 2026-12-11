"""Data update coordinator for Aruba Instant."""

from asyncio import sleep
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
    ArubaInstantSessionError,
    ArubaInstantSnapshot,
)

from custom_components.aruba_api.const import (
    CLUSTER_CONFLICT_URL,
    DOMAIN,
    RETRY_DELAYS_SECONDS,
    SCAN_INTERVAL,
    UNIQUE_ID_GRACE_POLLS,
)
from custom_components.aruba_api.utils.cluster import access_point_key, cluster_serials, preferred_cluster_serial
from custom_components.aruba_api.utils.ssl import get_ssl_context
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.device_registry import format_mac
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

if TYPE_CHECKING:
    from custom_components.aruba_api.data import ArubaConfigEntry

_LOGGER = logging.getLogger(__name__)

# Errors a moment later may not repeat: a lost connection, a rejected session, a master failover, a bad answer.
TRANSIENT_ERRORS = (
    ArubaInstantCommandError,
    ArubaInstantConnectionError,
    ArubaInstantNotMasterError,
    ArubaInstantParseError,
    ArubaInstantSessionError,
)
SESSION_RESET_ERRORS = (ArubaInstantCommandError, ArubaInstantParseError, ArubaInstantSessionError)


class ArubaDataUpdateCoordinator(DataUpdateCoordinator[ArubaInstantSnapshot]):
    """Coordinate Aruba Instant snapshots."""

    config_entry: ArubaConfigEntry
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
        self._polls_without_identity = 0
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
        except ArubaInstantSessionError as err:
            # A subclass of the authentication error in aioarubainstant, but the credentials were accepted.
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="connection_error",
            ) from err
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
            await self._async_reset_session()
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
        self._async_track_cluster_identity(snapshot)
        return snapshot

    @callback
    def _async_track_cluster_identity(self, snapshot: ArubaInstantSnapshot) -> None:
        """Move the entry's unique ID to a current access point once its own has left the cluster for good."""
        entry = self.config_entry
        serials = cluster_serials(snapshot)
        issue_id = f"cluster_conflict_{entry.entry_id}"
        if not serials or entry.unique_id in serials:
            self._polls_without_identity = 0
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            return

        self._polls_without_identity += 1
        if self._polls_without_identity < UNIQUE_ID_GRACE_POLLS:
            return

        if other := next(
            (
                other
                for other in self.hass.config_entries.async_entries(DOMAIN, include_ignore=False)
                if other.entry_id != entry.entry_id and other.unique_id in serials
            ),
            None,
        ):
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                issue_id,
                config_entry_id=entry.entry_id,
                is_fixable=False,
                severity=ir.IssueSeverity.ERROR,
                translation_key="cluster_conflict",
                learn_more_url=CLUSTER_CONFLICT_URL,
                translation_placeholders={"title": entry.title, "other_title": other.title},
            )
            return

        new_unique_id = preferred_cluster_serial(snapshot)
        _LOGGER.debug("Access point %s left the cluster; identifying it by %s", entry.unique_id, new_unique_id)
        self.hass.config_entries.async_update_entry(entry, unique_id=new_unique_id)
        self._polls_without_identity = 0
        ir.async_delete_issue(self.hass, DOMAIN, issue_id)

    async def _async_get_snapshot(self) -> ArubaInstantSnapshot:
        """Fetch a snapshot, retrying transient failures after each of RETRY_DELAYS_SECONDS."""
        for delay in RETRY_DELAYS_SECONDS:
            try:
                return await self.client.async_get_snapshot()
            except TRANSIENT_ERRORS as err:
                _LOGGER.debug("Aruba update failed, retrying in %ss: %s: %s", delay, type(err).__name__, err)
                if isinstance(err, SESSION_RESET_ERRORS):
                    await self._async_reset_session()
            await sleep(delay)
        try:
            return await self.client.async_get_snapshot()
        except ArubaInstantError as err:
            _LOGGER.debug(
                "Aruba update gave up after %d attempts: %s: %s", len(RETRY_DELAYS_SECONDS) + 1, type(err).__name__, err
            )
            raise

    async def _async_reset_session(self) -> None:
        """Log out, so the next attempt starts with a fresh session."""
        try:
            await self.client.async_logout()
        except ArubaInstantError:
            _LOGGER.debug("Error resetting the Aruba controller session")
