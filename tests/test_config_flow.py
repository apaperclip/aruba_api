"""Config flow: user setup, reauthentication, reconfigure and the client selection options."""

from collections.abc import Callable
from unittest.mock import AsyncMock, MagicMock

from aioarubainstant import (
    ArubaAccessPoint,
    ArubaInstantAuthenticationError,
    ArubaInstantCommandError,
    ArubaInstantConnectionError,
    ArubaInstantError,
    ArubaInstantNotMasterError,
    ArubaInstantParseError,
    ArubaInstantRestDisabledError,
    ArubaInstantSessionError,
    ArubaInstantSnapshot,
)
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.aruba_api.const import CONF_TRACKED_CLIENTS, DOMAIN
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

VC_IP = "192.0.2.1"
LOBBY_SERIAL = "CN0000001"
HALL_SERIAL = "CN0000002"
PHONE_MAC = "11:22:33:44:55:01"
LAPTOP_MAC = "11:22:33:44:55:02"

USER_INPUT = {
    CONF_HOST: VC_IP,
    CONF_PORT: 4343,
    CONF_USERNAME: "admin",
    CONF_PASSWORD: "test-password",
    CONF_VERIFY_SSL: True,
}


@pytest.mark.usefixtures("mock_api")
async def test_user_flow(hass: HomeAssistant, mock_setup_entry: AsyncMock) -> None:
    """A reachable controller creates an entry named after its cluster."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Office"
    assert result["data"] == USER_INPUT
    assert result["result"].unique_id == LOBBY_SERIAL
    mock_setup_entry.assert_awaited_once()


@pytest.mark.usefixtures("mock_api", "mock_setup_entry")
async def test_user_flow_takes_the_port_from_a_url(hass: HomeAssistant) -> None:
    """An HTTPS URL in the host field sets host and port."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, CONF_HOST: "https://Aruba.Example.COM:8443/"}
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_HOST] == "aruba.example.com"
    assert result["data"][CONF_PORT] == 8443


@pytest.mark.parametrize(
    ("error", "reason"),
    [
        pytest.param(ArubaInstantAuthenticationError, "invalid_auth", id="invalid-auth"),
        pytest.param(ArubaInstantConnectionError, "cannot_connect", id="cannot-connect"),
        pytest.param(ArubaInstantRestDisabledError, "rest_disabled", id="rest-disabled"),
        pytest.param(ArubaInstantNotMasterError, "not_master", id="not-master"),
        pytest.param(ArubaInstantCommandError, "invalid_response", id="command-error"),
        pytest.param(ArubaInstantParseError, "invalid_response", id="parse-error"),
        pytest.param(ArubaInstantError, "cannot_connect", id="other-library-error"),
        pytest.param(ArubaInstantSessionError, "cannot_connect", id="session-rejected"),
        pytest.param(RuntimeError, "unknown", id="unexpected"),
    ],
)
@pytest.mark.usefixtures("mock_setup_entry")
async def test_user_flow_errors_recover(
    hass: HomeAssistant, mock_api: MagicMock, error: type[Exception], reason: str
) -> None:
    """Each client failure shows its error, and the flow succeeds once the controller answers."""
    snapshot = mock_api.async_get_snapshot.return_value
    mock_api.async_get_snapshot.side_effect = error
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})

    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": reason}

    mock_api.async_get_snapshot.side_effect = None
    mock_api.async_get_snapshot.return_value = snapshot
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize(
    "host",
    [
        pytest.param("ftp://192.0.2.1", id="wrong-scheme"),
        pytest.param("https://192.0.2.1/path", id="with-path"),
        pytest.param("https://user@192.0.2.1", id="with-credentials"),
        pytest.param("   ", id="blank"),
    ],
)
@pytest.mark.usefixtures("mock_api", "mock_setup_entry")
async def test_user_flow_invalid_host_recovers(hass: HomeAssistant, host: str) -> None:
    """A host that is not a hostname, an IP or an HTTPS URL is refused before connecting."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {**USER_INPUT, CONF_HOST: host})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_host"}

    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({CONF_HOST: "https://192.0.2.1:99999"}, id="url-port-out-of-range"),
        pytest.param({CONF_HOST: "https://192.0.2.1:https"}, id="url-port-not-a-number"),
        pytest.param({CONF_PORT: 4343.5}, id="fractional-port"),
    ],
)
@pytest.mark.usefixtures("mock_api", "mock_setup_entry")
async def test_user_flow_invalid_port_recovers(hass: HomeAssistant, changes: dict[str, object]) -> None:
    """A port that is not a whole number from 1 to 65535 is refused before connecting."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {**USER_INPUT, **changes})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_host"}

    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize(
    ("existing_unique_id", "host"),
    [
        pytest.param(LOBBY_SERIAL, VC_IP, id="same-master"),
        pytest.param(HALL_SERIAL, "aruba.example.com", id="other-member-other-address"),
    ],
)
@pytest.mark.usefixtures("mock_api")
async def test_user_flow_already_configured(hass: HomeAssistant, existing_unique_id: str, host: str) -> None:
    """A cluster any configured entry already identifies by one of its access points cannot be added again."""
    MockConfigEntry(domain=DOMAIN, unique_id=existing_unique_id, data=USER_INPUT).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {**USER_INPUT, CONF_HOST: host})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


@pytest.mark.usefixtures("mock_setup_entry")
async def test_user_flow_without_a_master_uses_the_lowest_serial(
    hass: HomeAssistant, mock_api: MagicMock, snapshot_factory: Callable[..., ArubaInstantSnapshot]
) -> None:
    """With no access point marked as master, the lowest serial identifies the cluster."""
    mock_api.async_get_snapshot.return_value = snapshot_factory(
        access_points=(
            ArubaAccessPoint(name="annex", ip_address="192.0.2.12", serial=" CN0000009 "),
            ArubaAccessPoint(name="hall", ip_address="192.0.2.11", serial="CN0000003"),
        )
    )
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})

    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == "CN0000003"


@pytest.mark.usefixtures("mock_setup_entry")
async def test_user_flow_without_access_point_serials_recovers(
    hass: HomeAssistant, mock_api: MagicMock, snapshot_factory: Callable[..., ArubaInstantSnapshot]
) -> None:
    """A cluster that reports no access point serial cannot be identified, so the flow asks again."""
    snapshot = mock_api.async_get_snapshot.return_value
    mock_api.async_get_snapshot.return_value = snapshot_factory(
        access_points=(ArubaAccessPoint(mac="aa:bb:cc:00:00:01", name="lobby", serial=None),)
    )
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})

    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_response"}

    mock_api.async_get_snapshot.return_value = snapshot
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_reauth(hass: HomeAssistant, init_integration: MockConfigEntry) -> None:
    """New credentials are validated and stored on the entry."""
    result = await init_integration.start_reauth_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_USERNAME: "operator", CONF_PASSWORD: "new-password"}
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert init_integration.data[CONF_USERNAME] == "operator"
    assert init_integration.data[CONF_PASSWORD] == "new-password"


async def test_reauth_error_recovers(
    hass: HomeAssistant, init_integration: MockConfigEntry, mock_api: MagicMock
) -> None:
    """Rejected credentials keep the form open until valid ones are entered."""
    snapshot = mock_api.async_get_snapshot.return_value
    result = await init_integration.start_reauth_flow(hass)

    mock_api.async_get_snapshot.side_effect = ArubaInstantAuthenticationError
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_USERNAME: "admin", CONF_PASSWORD: "wrong"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}

    mock_api.async_get_snapshot.side_effect = None
    mock_api.async_get_snapshot.return_value = snapshot
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_USERNAME: "admin", CONF_PASSWORD: "right"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"


async def test_reconfigure(hass: HomeAssistant, init_integration: MockConfigEntry) -> None:
    """Connection settings change without touching the credentials."""
    result = await init_integration.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: VC_IP, CONF_PORT: 8443, CONF_VERIFY_SSL: False}
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert init_integration.data == {**USER_INPUT, CONF_PORT: 8443, CONF_VERIFY_SSL: False}


async def test_reconfigure_invalid_host_recovers(hass: HomeAssistant, init_integration: MockConfigEntry) -> None:
    """An invalid host keeps the reconfigure form open."""
    result = await init_integration.start_reconfigure_flow(hass)

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: "ftp://x", CONF_PORT: 4343, CONF_VERIFY_SSL: True}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_host"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: VC_IP, CONF_PORT: 4343, CONF_VERIFY_SSL: True}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"


async def test_options_select_clients(hass: HomeAssistant, init_integration: MockConfigEntry) -> None:
    """The options form lists the seen clients and stores the selection."""
    result = await hass.config_entries.options.async_init(init_integration.entry_id)
    assert result["type"] is FlowResultType.FORM
    options = result["data_schema"].schema[CONF_TRACKED_CLIENTS].config["options"]
    assert [option["value"] for option in options] == [PHONE_MAC, LAPTOP_MAC]

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_TRACKED_CLIENTS: [LAPTOP_MAC, PHONE_MAC]}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert init_integration.options == {CONF_TRACKED_CLIENTS: [PHONE_MAC, LAPTOP_MAC]}


def _other_master(snapshot_factory: Callable[..., ArubaInstantSnapshot]) -> ArubaInstantSnapshot:
    """The same cluster after failover: the hall is master, the lobby an ordinary member."""
    return snapshot_factory(
        access_points=(
            ArubaAccessPoint(name="lobby", ip_address="192.0.2.10", serial=LOBBY_SERIAL),
            ArubaAccessPoint(name="hall", ip_address="192.0.2.11*", serial=HALL_SERIAL),
        )
    )


def _other_cluster(snapshot_factory: Callable[..., ArubaInstantSnapshot]) -> ArubaInstantSnapshot:
    """A cluster that shares no access point with the configured one."""
    return snapshot_factory(
        access_points=(ArubaAccessPoint(name="warehouse", ip_address="192.0.2.99*", serial="CN0009901"),)
    )


async def test_reauth_accepts_the_same_cluster_after_failover(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_api: MagicMock,
    snapshot_factory: Callable[..., ArubaInstantSnapshot],
) -> None:
    """A different master is still the same cluster, and the unique ID does not change."""
    result = await init_integration.start_reauth_flow(hass)
    mock_api.async_get_snapshot.return_value = _other_master(snapshot_factory)

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_USERNAME: "admin", CONF_PASSWORD: "new-password"}
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert init_integration.unique_id == LOBBY_SERIAL


async def test_reauth_rejects_another_cluster(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_api: MagicMock,
    snapshot_factory: Callable[..., ArubaInstantSnapshot],
) -> None:
    """Credentials that reach a cluster without the entry's access point are not stored."""
    result = await init_integration.start_reauth_flow(hass)
    mock_api.async_get_snapshot.return_value = _other_cluster(snapshot_factory)

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_USERNAME: "admin", CONF_PASSWORD: "new-password"}
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "unique_id_mismatch"
    assert init_integration.data[CONF_PASSWORD] == "test-password"


@pytest.mark.parametrize(
    ("snapshot_builder", "reason"),
    [
        pytest.param(_other_master, "reconfigure_successful", id="same-cluster-new-master"),
        pytest.param(_other_cluster, "unique_id_mismatch", id="other-cluster"),
    ],
)
async def test_reconfigure_checks_cluster_membership(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_api: MagicMock,
    snapshot_factory: Callable[..., ArubaInstantSnapshot],
    snapshot_builder: Callable[[Callable[..., ArubaInstantSnapshot]], ArubaInstantSnapshot],
    reason: str,
) -> None:
    """Reconfigure accepts the same cluster under a new master and refuses a different one."""
    result = await init_integration.start_reconfigure_flow(hass)
    mock_api.async_get_snapshot.return_value = snapshot_builder(snapshot_factory)

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: "192.0.2.50", CONF_PORT: 4343, CONF_VERIFY_SSL: True}
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == reason


async def test_reconfigure_keeps_a_renamed_title(hass: HomeAssistant, init_integration: MockConfigEntry) -> None:
    """Reconfigure changes what the user entered, not the name they gave the entry."""
    hass.config_entries.async_update_entry(init_integration, title="Head office")
    result = await init_integration.start_reconfigure_flow(hass)

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: VC_IP, CONF_PORT: 8443, CONF_VERIFY_SSL: True}
    )

    assert result["reason"] == "reconfigure_successful"
    assert init_integration.title == "Head office"
