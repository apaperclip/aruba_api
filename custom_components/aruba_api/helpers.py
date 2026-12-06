"""Helpers for Aruba Instant devices."""

from aioarubainstant import ArubaAccessPoint, ArubaInstantSnapshot

from homeassistant.helpers.device_registry import format_mac

from .const import DOMAIN


def api_device_identifier(entry_id: str) -> tuple[str, str]:
    """Return the API endpoint device identifier."""
    return (DOMAIN, f"{entry_id}_api")


def virtual_controller_device_identifier(entry_id: str) -> tuple[str, str]:
    """Return the virtual controller device identifier."""
    return (DOMAIN, f"{entry_id}_virtual_controller")


def access_point_key(access_point: ArubaAccessPoint) -> str | None:
    """Return a stable key for an access point."""
    if access_point.mac and (mac := access_point.mac.strip()):
        return f"mac:{format_mac(mac)}"
    if access_point.serial and (serial := access_point.serial.strip()):
        return f"serial:{serial}"
    return None


def access_point_ip_address(access_point: ArubaAccessPoint) -> str | None:
    """Return the access point IP without the master marker."""
    if access_point.ip_address is None:
        return None
    return access_point.ip_address.removesuffix("*").strip()


def access_point_is_master(access_point: ArubaAccessPoint) -> bool:
    """Return whether the access point is marked as the master."""
    if access_point.ip_address and access_point.ip_address.rstrip().endswith("*"):
        return True
    return access_point.is_master is True


def master_access_point(snapshot: ArubaInstantSnapshot) -> ArubaAccessPoint | None:
    """Return the access point marked as the master."""
    return next(
        (access_point for access_point in snapshot.access_points if access_point_is_master(access_point)),
        None,
    )


def master_access_point_address(snapshot: ArubaInstantSnapshot) -> str | None:
    """Return the master access point as reported by the cluster."""
    if master_ap := snapshot.cluster.master_ap:
        return master_ap
    if (master := master_access_point(snapshot)) is None:
        return None
    return master.name or master.ip_address or master.mac


def virtual_controller_name(snapshot: ArubaInstantSnapshot, fallback: str) -> str:
    """Return the best available name for the virtual controller."""
    master = master_access_point(snapshot)
    master_access_point_name = master.name if master else None
    return snapshot.cluster.name or master_access_point_name or snapshot.cluster.master_ap or fallback


def access_point_device_identifier(entry_id: str, access_point_id: str) -> tuple[str, str]:
    """Return an access point device identifier."""
    return (DOMAIN, f"{entry_id}_ap_{access_point_id}")
