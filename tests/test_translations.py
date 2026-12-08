"""Every reason and error the config flow can show has English text."""

import pytest

from custom_components.aruba_api.const import DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.helpers.translation import async_get_translations

ABORT_REASONS = ("already_configured", "unique_id_mismatch", "reauth_successful", "reconfigure_successful")
ERRORS = (
    "cannot_connect",
    "invalid_auth",
    "invalid_host",
    "invalid_response",
    "not_master",
    "rest_disabled",
    "unknown",
)


@pytest.mark.parametrize(
    ("kind", "key"),
    [*(pytest.param("abort", key, id=f"abort-{key}") for key in ABORT_REASONS)]
    + [pytest.param("error", key, id=f"error-{key}") for key in ERRORS],
)
async def test_config_flow_text_exists(hass: HomeAssistant, kind: str, key: str) -> None:
    """The frontend shows a message, not a raw key."""
    translations = await async_get_translations(hass, "en", "config", [DOMAIN])

    assert translations.get(f"component.{DOMAIN}.config.{kind}.{key}")
