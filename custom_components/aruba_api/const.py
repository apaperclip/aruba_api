"""Constants for the Aruba integration."""

from datetime import timedelta

DOMAIN = "aruba_api"

DEFAULT_PORT = 4343
DEFAULT_VERIFY_SSL = True
CONF_TRACKED_CLIENTS = "tracked_clients"
MANUFACTURER = "Aruba"
SCAN_INTERVAL = timedelta(seconds=30)
