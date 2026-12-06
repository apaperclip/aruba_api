"""Constants for aruba_api."""

from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

DOMAIN = "aruba_api"
ATTRIBUTION = "Data provided by http://jsonplaceholder.typicode.com/"

CONF_FILTER_REPLACEMENT_THRESHOLD = "filter_replacement_threshold"
DEFAULT_FILTER_REPLACEMENT_THRESHOLD = 10
