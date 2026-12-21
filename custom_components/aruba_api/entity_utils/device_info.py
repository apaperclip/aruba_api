"""Device registry identifiers for the Aruba controller and access point devices."""

from aioarubainstant import ArubaClient

from custom_components.aruba_api.const import DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo


def virtual_controller_device_identifier(entry_id: str) -> tuple[str, str]:
    """Return the virtual controller device identifier."""
    return (DOMAIN, f"{entry_id}_virtual_controller")


def access_point_device_identifier(entry_id: str, access_point_id: str) -> tuple[str, str]:
    """Return an access point device identifier."""
    return (DOMAIN, f"{entry_id}_ap_{access_point_id}")


def client_device_info(hass: HomeAssistant, entry_id: str, mac: str, client: ArubaClient | None) -> DeviceInfo:
    """Link to a wireless client's device, naming it without overwriting a name it already has.

    The hostname names the device whenever the controller reports one. Without it, the MAC only names a device that
    does not exist yet, the same rule Home Assistant's ScannerEntity applies, so a client that is offline or lost its
    hostname keeps the name it had.
    """
    connections = {(dr.CONNECTION_NETWORK_MAC, mac)}
    if client is not None and client.hostname:
        return DeviceInfo(connections=connections, name=client.hostname)
    if dr.async_get(hass).async_get_device_by_connection((dr.CONNECTION_NETWORK_MAC, mac), entry_id) is not None:
        return DeviceInfo(connections=connections)
    return DeviceInfo(connections=connections, name=mac)
