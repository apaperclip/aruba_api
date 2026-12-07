"""Options flow: which wireless clients get tracker devices."""

from typing import Any

from custom_components.aruba_api.const import CONF_TRACKED_CLIENTS
from homeassistant.config_entries import ConfigFlowResult, OptionsFlowWithReload
from homeassistant.helpers import selector

from .schemas import get_options_schema


class ArubaOptionsFlow(OptionsFlowWithReload):
    """Manage the selected Aruba wireless clients."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Select which discovered clients should get tracker devices."""
        if user_input is not None:
            return self.async_create_entry(
                title="",
                data={CONF_TRACKED_CLIENTS: sorted(set(user_input.get(CONF_TRACKED_CLIENTS, [])))},
            )

        selected_clients = set(self.config_entry.options.get(CONF_TRACKED_CLIENTS, []))
        # runtime_data is unset while the entry is not loaded
        coordinator = getattr(self.config_entry, "runtime_data", None)
        discovered_clients = coordinator.discovered_clients if coordinator else {}
        active_clients = coordinator.clients if coordinator else {}
        sortable_options: list[tuple[tuple[bool, str, str], selector.SelectOptionDict]] = []
        for mac in set(discovered_clients) | selected_clients:
            client = active_clients.get(mac)
            name = client.hostname if client and client.hostname else discovered_clients.get(mac, mac)
            label = f"{name} ({mac})" if name != mac else mac
            if client is None:
                label += " (offline)"
            # Named clients first, by name ignoring case; MAC-only clients after
            has_name = name != mac
            sort_key = (not has_name, name.casefold() if has_name else "", mac)
            sortable_options.append((sort_key, selector.SelectOptionDict(label=label, value=mac)))
        client_options = [option for _, option in sorted(sortable_options, key=lambda item: item[0])]

        return self.async_show_form(
            step_id="init",
            data_schema=get_options_schema(client_options, sorted(selected_clients)),
        )
