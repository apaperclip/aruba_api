"""Helpers that read cluster facts from an Aruba Instant snapshot."""

from contextlib import suppress
from ipaddress import ip_address

from aioarubainstant import ArubaAccessPoint, ArubaInstantSnapshot


def access_point_key(access_point: ArubaAccessPoint) -> str | None:
    """Return the stable key of an access point: its serial number, whether or not a MAC is reported."""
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


def cluster_serials(snapshot: ArubaInstantSnapshot) -> set[str]:
    """Return the serial numbers of every access point in the cluster."""
    return {
        serial
        for access_point in snapshot.access_points
        if access_point.serial and (serial := access_point.serial.strip())
    }


def preferred_cluster_serial(snapshot: ArubaInstantSnapshot) -> str | None:
    """Return the serial that identifies the cluster now: the master's, else the lowest one."""
    master = master_access_point(snapshot)
    if master is not None and master.serial and (serial := master.serial.strip()):
        return serial
    return min(cluster_serials(snapshot), default=None)
