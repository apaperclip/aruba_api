"""probatio schema for the client selection options form."""

import probatio

from custom_components.aruba_api.const import CONF_TRACKED_CLIENTS
from homeassistant.helpers import selector


def get_options_schema(client_options: list[selector.SelectOptionDict], selected: list[str]) -> probatio.Schema:
    """Return the multi-select of discovered clients, with the current selection as default."""
    return probatio.Schema(
        {
            probatio.Optional(CONF_TRACKED_CLIENTS, default=selected): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=client_options,
                    multiple=True,
                    mode=selector.SelectSelectorMode.LIST,
                )
            )
        }
    )
