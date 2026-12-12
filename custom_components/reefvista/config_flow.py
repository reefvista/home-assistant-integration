"""Setting up ReefVista: server address and read key, checked before saving."""

from __future__ import annotations

from collections.abc import Mapping
import logging
import re
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_TOKEN, CONF_URL
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.hassio import HassioServiceInfo
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import CannotConnect, HostNotAllowed, InvalidAuth, ReefVistaClient, ReefVistaError, normalize_url
from .const import (
    CONF_EXCLUDED_TANKS,
    CONF_SCAN_MINUTES,
    CONF_STATISTICS,
    CONF_TANKS,
    DEFAULT_SCAN_MINUTES,
    DEFAULT_STATISTICS,
    DOMAIN,
    MAX_SCAN_MINUTES,
    MIN_SCAN_MINUTES,
)
from .coordinator import ReefVistaConfigEntry

_LOGGER = logging.getLogger(__name__)

TOKEN_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))

# Name of an add-on in the Supervisor's network, e.g. "a0d7b954-reefvista"
ADDON_HOST = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")


# example addresses shown under the address field (hassfest wants no URLs inside translation strings)
EXAMPLE_ADDRESSES = {"example_home": "http://192.168.1.10:8585", "example_internet": "https://reef.example.com"}


class ReefVistaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Asks for the server address and a read key of ReefVista."""

    VERSION = 1

    _discovered_url: str | None = None
    _addon_name: str = "ReefVista"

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
                                    description_placeholders=EXAMPLE_ADDRESSES,
                                    errors=errors)

    async def async_step_hassio(self, discovery_info: HassioServiceInfo) -> ConfigFlowResult:
        """The ReefVista add-on announced itself (its port is closed by default, so the internal address is otherwise hard to find)."""
        host, port = discovery_info.config.get("host"), discovery_info.config.get("port")
        if not isinstance(host, str) or not ADDON_HOST.match(host) or not isinstance(port, int) or not 0 < port < 65536:
            return self.async_abort(reason="invalid_discovery")
        url = f"http://{host}:{port}"
        # The address, not the Supervisor's message ID: removing the add-on must not delete the entry (and its sensors) silently
        await self.async_set_unique_id(url)
        self._abort_if_unique_id_configured()
        self._discovered_url = url
        self._addon_name = discovery_info.name or "ReefVista"
        return await self.async_step_hassio_confirm()

    async def async_step_hassio_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Only the read key is still needed."""
        assert self._discovered_url is not None
        errors: dict[str, str] = {}
        if user_input is not None:
            error = await self._check(self._discovered_url, user_input[CONF_TOKEN])
            if error is None:
                return self.async_create_entry(title="ReefVista",
                                               data={CONF_URL: self._discovered_url, CONF_TOKEN: user_input[CONF_TOKEN]})
            errors["base"] = error
        return self.async_show_form(step_id="hassio_confirm", data_schema=vol.Schema({vol.Required(CONF_TOKEN): TOKEN_SELECTOR}),
                                    description_placeholders={"addon": self._addon_name}, errors=errors)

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
    """Interval of the queries, long-term statistics and the tanks that get a device."""

    _tanks: list[dict[str, Any]] | None = None

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self.config_entry
        if self._tanks is None:
            client = ReefVistaClient(async_get_clientsession(self.hass), entry.data[CONF_URL], entry.data[CONF_TOKEN],
                                     self.hass.config.language)
            try:
                self._tanks = await client.tanks()
            except ReefVistaError:
                return self.async_abort(reason="cannot_connect")
        tank_ids = [str(tank["id"]) for tank in self._tanks]
        errors: dict[str, str] = {}
        if user_input is not None:
            chosen = set(user_input.get(CONF_TANKS, []))
            if not chosen & set(tank_ids):
                errors[CONF_TANKS] = "no_tank"
            else:
                return self.async_create_entry(data={
                    CONF_SCAN_MINUTES: int(user_input[CONF_SCAN_MINUTES]),
                    CONF_STATISTICS: user_input[CONF_STATISTICS],
                    # only tanks that still exist; one deleted in ReefVista and created again later is on
                    CONF_EXCLUDED_TANKS: [tank["id"] for tank in self._tanks if str(tank["id"]) not in chosen],
                })
        options = entry.options
        excluded = set(options.get(CONF_EXCLUDED_TANKS, []))
        schema = vol.Schema({
            vol.Required(CONF_SCAN_MINUTES, default=options.get(CONF_SCAN_MINUTES, DEFAULT_SCAN_MINUTES)): NumberSelector(
                NumberSelectorConfig(min=MIN_SCAN_MINUTES, max=MAX_SCAN_MINUTES, step=1, mode=NumberSelectorMode.BOX,
                                     unit_of_measurement="min")),
            vol.Required(CONF_STATISTICS, default=options.get(CONF_STATISTICS, DEFAULT_STATISTICS)): bool,
            vol.Required(CONF_TANKS, default=[str(tank["id"]) for tank in self._tanks if tank["id"] not in excluded]):
                SelectSelector(SelectSelectorConfig(
                    options=[SelectOptionDict(value=str(tank["id"]), label=tank.get("name") or str(tank["id"]))
                             for tank in self._tanks],
                    multiple=True, mode=SelectSelectorMode.LIST)),
        })
        return self.async_show_form(step_id="init", data_schema=self.add_suggested_values_to_schema(schema, user_input),
                                    errors=errors)
