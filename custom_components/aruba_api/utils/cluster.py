"""Helpers that read cluster facts from an Aruba Instant snapshot."""

from contextlib import suppress
from ipaddress import ip_address

from aioarubainstant import ArubaAccessPoint, ArubaInstantSnapshot

from homeassistant.helpers.device_registry import format_mac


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


def master_access_point_ip_address(snapshot: ArubaInstantSnapshot) -> str | None:
    """Return the current master access point's IP, never the virtual controller's or a name."""
    if (master := master_access_point(snapshot)) is not None and (address := access_point_ip_address(master)):
        return address
    if master_ap := snapshot.cluster.master_ap:
        with suppress(ValueError):
            return str(ip_address(master_ap.removesuffix("*").strip()))
    return None


def virtual_controller_name(snapshot: ArubaInstantSnapshot, fallback: str) -> str:
    """Return the best available name for the virtual controller."""
    master = master_access_point(snapshot)
    master_access_point_name = master.name if master else None
    return snapshot.cluster.name or master_access_point_name or snapshot.cluster.master_ap or fallback


def cluster_macs(snapshot: ArubaInstantSnapshot) -> set[str]:
    """Return the formatted MACs of every access point in the cluster."""
    return {
        format_mac(mac)
        for access_point in snapshot.access_points
        if access_point.mac and (mac := access_point.mac.strip())
    }


def preferred_cluster_mac(snapshot: ArubaInstantSnapshot) -> str | None:
    """Return the MAC that identifies the cluster now: the master's, else the lowest one."""
    master = master_access_point(snapshot)
    if master is not None and master.mac and (mac := master.mac.strip()):
        return format_mac(mac)
    return min(cluster_macs(snapshot), default=None)
