"""probatio schemas for the setup, reauthentication and reconfigure forms."""

import probatio

from custom_components.aruba_api.const import DEFAULT_PORT, DEFAULT_VERIFY_SSL
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME, CONF_VERIFY_SSL
from homeassistant.helpers import selector

PASSWORD_SELECTOR = selector.TextSelector(
    selector.TextSelectorConfig(
        type=selector.TextSelectorType.PASSWORD,
        autocomplete="current-password",
    )
)


CONNECTION_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_HOST): selector.TextSelector(),
        probatio.Required(CONF_PORT, default=DEFAULT_PORT): selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=1,
                max=65535,
                mode=selector.NumberSelectorMode.BOX,
            )
        ),
        probatio.Required(CONF_USERNAME): selector.TextSelector(),
        probatio.Required(CONF_PASSWORD): PASSWORD_SELECTOR,
        probatio.Required(CONF_VERIFY_SSL, default=DEFAULT_VERIFY_SSL): selector.BooleanSelector(),
    }
)


RECONFIGURE_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_HOST): selector.TextSelector(),
        probatio.Required(CONF_PORT): selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=1,
                max=65535,
                mode=selector.NumberSelectorMode.BOX,
            )
        ),
        probatio.Required(CONF_VERIFY_SSL): selector.BooleanSelector(),
    }
)

REAUTH_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_USERNAME): selector.TextSelector(),
        probatio.Required(CONF_PASSWORD): PASSWORD_SELECTOR,
    }
)
