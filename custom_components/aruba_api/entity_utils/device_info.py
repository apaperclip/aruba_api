"""Device registry identifiers for the Aruba controller and access point devices."""

from custom_components.aruba_api.const import DOMAIN


def api_device_identifier(entry_id: str) -> tuple[str, str]:
    """Return the API endpoint device identifier."""
    return (DOMAIN, f"{entry_id}_api")


def virtual_controller_device_identifier(entry_id: str) -> tuple[str, str]:
    """Return the virtual controller device identifier."""
    return (DOMAIN, f"{entry_id}_virtual_controller")


def access_point_device_identifier(entry_id: str, access_point_id: str) -> tuple[str, str]:
    """Return an access point device identifier."""
    return (DOMAIN, f"{entry_id}_ap_{access_point_id}")
