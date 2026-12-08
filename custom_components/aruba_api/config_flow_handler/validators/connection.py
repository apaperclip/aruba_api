"""Connect to the controller and identify its cluster."""

from contextlib import suppress
from dataclasses import dataclass
from typing import Any

from aioarubainstant import ArubaInstantClient, ArubaInstantError, ArubaInstantSnapshot

from custom_components.aruba_api.utils.cluster import cluster_serials, preferred_cluster_serial, virtual_controller_name
from custom_components.aruba_api.utils.ssl import get_ssl_context
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME, CONF_VERIFY_SSL


def exception_classes(err: BaseException) -> str:
    """Return an exception chain containing class names only."""
    classes: list[str] = []
    current: BaseException | None = err
    while current is not None and type(current).__name__ not in classes:
        classes.append(type(current).__name__)
        current = current.__cause__ or current.__context__
    return " -> ".join(classes)


class NoAccessPointSerialError(Exception):
    """The controller reported no access point serial number to identify the cluster by."""


@dataclass(frozen=True, slots=True)
class ArubaConfigFlowResult:
    """Validated Aruba connection information."""

    snapshot: ArubaInstantSnapshot
    unique_id: str
    cluster_serials: frozenset[str]

    @property
    def title(self) -> str:
        """Return the config entry title."""
        return virtual_controller_name(self.snapshot, self.unique_id)


async def async_validate_input(data: dict[str, Any]) -> ArubaConfigFlowResult:
    """Validate connection data and return controller information."""
    client = ArubaInstantClient(
        data[CONF_HOST],
        data[CONF_USERNAME],
        data[CONF_PASSWORD],
        port=data[CONF_PORT],
        verify_ssl=get_ssl_context(data[CONF_VERIFY_SSL]),
    )
    try:
        snapshot = await client.async_get_snapshot()
    finally:
        with suppress(ArubaInstantError):
            await client.async_close()

    if (unique_id := preferred_cluster_serial(snapshot)) is None:
        raise NoAccessPointSerialError
    return ArubaConfigFlowResult(snapshot, unique_id, frozenset(cluster_serials(snapshot)))
