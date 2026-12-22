"""Constants for the Aruba integration."""

from datetime import timedelta

DOMAIN = "aruba_api"

DEFAULT_PORT = 4343
DEFAULT_VERIFY_SSL = True
CONF_TRACKED_CLIENTS = "tracked_clients"
MANUFACTURER = "Aruba"
# Config subentries without a flow: they only group the devices on the integration page.
SUBENTRY_INFRASTRUCTURE = "infrastructure"
SUBENTRY_CLIENTS = "clients"
SUBENTRY_TITLES = {SUBENTRY_INFRASTRUCTURE: "Cluster & access points", SUBENTRY_CLIENTS: "Wi-Fi clients"}
SCAN_INTERVAL = timedelta(seconds=30)
# Waits before the second and third attempt of a poll. Transient outages last up to about 30 s (the master AP renewing
# its DHCP lease drops the virtual controller address); only a poll that fails all three attempts is unavailable.
RETRY_DELAYS_SECONDS = (5, 15)
# Consecutive successful polls without the access point that identifies the entry before the unique ID moves.
UNIQUE_ID_GRACE_POLLS = 10
CLUSTER_CONFLICT_URL = (
    "https://github.com/apaperclip/aruba_api/blob/main/docs/user/CONFIGURATION.md#two-aruba-setups-share-access-points"
)
