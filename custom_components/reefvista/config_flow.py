"""Setting up ReefVista: server address and read key, checked before saving."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_TOKEN, CONF_URL
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import CannotConnect, HostNotAllowed, InvalidAuth, ReefVistaClient, ReefVistaError, normalize_url
from .const import (
    CONF_SCAN_MINUTES,
    CONF_STATISTICS,
    DEFAULT_SCAN_MINUTES,
    DEFAULT_STATISTICS,
    DOMAIN,
    MAX_SCAN_MINUTES,
    MIN_SCAN_MINUTES,
)
from .coordinator import ReefVistaConfigEntry

_LOGGER = logging.getLogger(__name__)

TOKEN_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


class ReefVistaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Asks for the server address and a read key of ReefVista."""

    VERSION = 1

    async def _check(self, url: str, token: str) -> str | None:
        """Try the connection; returns the key of the error, None if it works."""
        client = ReefVistaClient(async_get_clientsession(self.hass), url, token, self.hass.config.language)
        try:
            await client.tanks()
        except InvalidAuth:
            return "invalid_auth"
        except HostNotAllowed:
            return "host_not_allowed"
        except CannotConnect:
            return "cannot_connect"
        except ReefVistaError:
            _LOGGER.exception("Unexpected answer of %s", client.url)
            return "unknown"
        return None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            url = normalize_url(user_input[CONF_URL])
            await self.async_set_unique_id(url)
            self._abort_if_unique_id_configured()
            error = await self._check(url, user_input[CONF_TOKEN])
            if error is None:
                return self.async_create_entry(title="ReefVista", data={CONF_URL: url, CONF_TOKEN: user_input[CONF_TOKEN]})
            errors["base"] = error
        schema = vol.Schema({vol.Required(CONF_URL): str, vol.Required(CONF_TOKEN): TOKEN_SELECTOR})
        return self.async_show_form(step_id="user", data_schema=self.add_suggested_values_to_schema(schema, user_input),
                                    errors=errors)

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """The read key was revoked: ask for a new one."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            error = await self._check(entry.data[CONF_URL], user_input[CONF_TOKEN])
            if error is None:
                return self.async_update_reload_and_abort(entry, data_updates={CONF_TOKEN: user_input[CONF_TOKEN]})
            errors["base"] = error
        return self.async_show_form(step_id="reauth_confirm", data_schema=vol.Schema({vol.Required(CONF_TOKEN): TOKEN_SELECTOR}),
                                    description_placeholders={"url": entry.data[CONF_URL]}, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ReefVistaConfigEntry) -> OptionsFlow:
        return ReefVistaOptionsFlow()


class ReefVistaOptionsFlow(OptionsFlow):
    """Interval of the queries and long-term statistics."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data={CONF_SCAN_MINUTES: int(user_input[CONF_SCAN_MINUTES]),
                                                 CONF_STATISTICS: user_input[CONF_STATISTICS]})
        options = self.config_entry.options
        schema = vol.Schema({
            vol.Required(CONF_SCAN_MINUTES, default=options.get(CONF_SCAN_MINUTES, DEFAULT_SCAN_MINUTES)): NumberSelector(
                NumberSelectorConfig(min=MIN_SCAN_MINUTES, max=MAX_SCAN_MINUTES, step=1, mode=NumberSelectorMode.BOX,
                                     unit_of_measurement="min")),
            vol.Required(CONF_STATISTICS, default=options.get(CONF_STATISTICS, DEFAULT_STATISTICS)): bool,
        })
        return self.async_show_form(step_id="init", data_schema=schema)
