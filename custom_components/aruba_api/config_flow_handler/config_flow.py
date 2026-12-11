"""Config flow for Aruba Instant: user setup, reauthentication and reconfigure."""

from collections.abc import Mapping
import logging
from typing import Any, override

from aioarubainstant import (
    ArubaInstantAuthenticationError,
    ArubaInstantCommandError,
    ArubaInstantConnectionError,
    ArubaInstantError,
    ArubaInstantNotMasterError,
    ArubaInstantParseError,
    ArubaInstantRestDisabledError,
    ArubaInstantSessionError,
)

from custom_components.aruba_api.const import DOMAIN
from custom_components.aruba_api.data import ArubaConfigEntry
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_USERNAME
from homeassistant.core import callback

from .options_flow import ArubaOptionsFlow
from .schemas import CONNECTION_SCHEMA, REAUTH_SCHEMA, RECONFIGURE_SCHEMA
from .validators import (
    ArubaConfigFlowResult,
    NoAccessPointSerialError,
    async_validate_input,
    exception_classes,
    normalize_data,
)

_LOGGER = logging.getLogger(__name__)


class ArubaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle an Aruba config flow."""

    VERSION = 1

    @override
    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ArubaConfigEntry) -> ArubaOptionsFlow:
        """Return the client selection options flow."""
        return ArubaOptionsFlow()

    async def _async_validate(self, data: dict[str, Any], errors: dict[str, str]) -> ArubaConfigFlowResult | None:
        """Validate data and map library errors to config flow errors."""
        try:
            return await async_validate_input(data)
        except ValueError:
            errors["base"] = "invalid_host"
        except ArubaInstantSessionError:
            errors["base"] = "cannot_connect"
        except ArubaInstantAuthenticationError:
            errors["base"] = "invalid_auth"
        except ArubaInstantConnectionError as err:
            _LOGGER.debug(
                "Aruba connection validation failed (%s)",
                exception_classes(err),
            )
            errors["base"] = "cannot_connect"
        except ArubaInstantRestDisabledError:
            errors["base"] = "rest_disabled"
        except ArubaInstantNotMasterError:
            errors["base"] = "not_master"
        except ArubaInstantCommandError, ArubaInstantParseError, NoAccessPointSerialError:
            errors["base"] = "invalid_response"
        except ArubaInstantError as err:
            _LOGGER.debug(
                "Aruba validation failed (%s)",
                exception_classes(err),
            )
            errors["base"] = "cannot_connect"
        except Exception as err:  # noqa: BLE001
            _LOGGER.error(
                "Unexpected %s while validating the Aruba controller",
                type(err).__name__,
            )
            errors["base"] = "unknown"
        return None

    @override
    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle a user-initiated config flow."""
        errors: dict[str, str] = {}
        normalized_input: dict[str, Any] | None = None
        if user_input is not None:
            try:
                normalized_input = normalize_data(user_input)
            except TypeError, ValueError:
                errors["base"] = "invalid_host"
            else:
                if result := await self._async_validate(normalized_input, errors):
                    if any(
                        entry.unique_id in result.cluster_serials
                        for entry in self._async_current_entries(include_ignore=False)
                    ):
                        return self.async_abort(reason="already_configured")
                    await self.async_set_unique_id(result.unique_id)
                    self._abort_if_unique_id_configured()
                    return self.async_create_entry(
                        title=result.title,
                        data=normalized_input,
                    )

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(CONNECTION_SCHEMA, normalized_input or user_input),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """Start reauthentication."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle updated credentials."""
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            data = {**entry.data, **user_input}
            if result := await self._async_validate(data, errors):
                if entry.unique_id not in result.cluster_serials:
                    return self.async_abort(reason="unique_id_mismatch")
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates=user_input,
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=self.add_suggested_values_to_schema(REAUTH_SCHEMA, {CONF_USERNAME: entry.data[CONF_USERNAME]}),
            errors=errors,
            description_placeholders={"name": entry.title},
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Reconfigure controller connection settings."""
        errors: dict[str, str] = {}
        entry = self._get_reconfigure_entry()
        normalized_input: dict[str, Any] | None = None
        if user_input is not None:
            try:
                normalized_input = normalize_data({**entry.data, **user_input})
            except TypeError, ValueError:
                errors["base"] = "invalid_host"
            else:
                if result := await self._async_validate(normalized_input, errors):
                    if entry.unique_id not in result.cluster_serials:
                        return self.async_abort(reason="unique_id_mismatch")
                    return self.async_update_reload_and_abort(entry, data=normalized_input)

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(RECONFIGURE_SCHEMA, normalized_input or entry.data),
            errors=errors,
            description_placeholders={"name": entry.title},
        )
