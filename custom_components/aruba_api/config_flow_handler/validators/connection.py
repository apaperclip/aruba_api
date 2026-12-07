"""Connect to the controller and identify its cluster."""

from contextlib import suppress
from dataclasses import dataclass
from typing import Any

from aioarubainstant import ArubaInstantClient, ArubaInstantError, ArubaInstantSnapshot

from custom_components.aruba_api.utils.cluster import virtual_controller_name
from custom_components.aruba_api.utils.ssl import get_ssl_context
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME, CONF_VERIFY_SSL

from .sanitizers import normalize_host


def exception_classes(err: BaseException) -> str:
    """Return an exception chain containing class names only."""
    classes: list[str] = []
    current: BaseException | None = err
    while current is not None and type(current).__name__ not in classes:
        classes.append(type(current).__name__)
        current = current.__cause__ or current.__context__
    return " -> ".join(classes)


@dataclass(frozen=True, slots=True)
class ArubaConfigFlowResult:
    """Validated Aruba connection information."""

    snapshot: ArubaInstantSnapshot
    unique_id: str

    @property
    def title(self) -> str:
        """Return the config entry title."""
        return virtual_controller_name(self.snapshot, self.unique_id)


def cluster_unique_id(snapshot: ArubaInstantSnapshot, fallback_host: str) -> str:
    """Return the best available stable cluster identity."""
    if management_address := snapshot.cluster.management_address:
        with suppress(ValueError):
            return normalize_host(management_address)[0]
    return normalize_host(fallback_host)[0]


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

    return ArubaConfigFlowResult(
        snapshot,
        cluster_unique_id(snapshot, data[CONF_HOST]),
    )
