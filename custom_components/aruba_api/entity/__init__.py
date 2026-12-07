"""Base entities for aruba_api: the virtual controller and each access point."""

from .access_point import ArubaAccessPointEntity
from .virtual_controller import ArubaApiEntity, ArubaVirtualControllerEntity

__all__ = [
    "ArubaAccessPointEntity",
    "ArubaApiEntity",
    "ArubaVirtualControllerEntity",
]
