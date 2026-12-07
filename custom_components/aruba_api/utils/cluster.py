"""Helpers that read cluster facts from an Aruba Instant snapshot."""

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
