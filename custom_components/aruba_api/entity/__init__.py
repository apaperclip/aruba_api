"""
Entity package for aruba_api.

Architecture:
    All platform entities inherit from (PlatformEntity, ArubaEntity).
    MRO order matters — platform-specific class first, then the integration base.
    Entities read data from coordinator.data and NEVER call the API client directly.
    Unique IDs follow the pattern: {entry_id}_{description.key}

See entity/base.py for the ArubaEntity base class.
"""

from .base import ArubaEntity

__all__ = ["ArubaEntity"]
