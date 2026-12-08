"""ReefVista: the latest water values of a reef aquarium in Home Assistant.

Reads the ReefVista server through its read-only MCP endpoint with a read key. Only the latest value per parameter is shown;
the history stays in ReefVista.
"""

from __future__ import annotations

from homeassistant.const import CONF_TOKEN, CONF_URL, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import ReefVistaClient
from .coordinator import ReefVistaConfigEntry, ReefVistaCoordinator

PLATFORMS = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: ReefVistaConfigEntry) -> bool:
    """Connect to the server and create the sensors."""
    client = ReefVistaClient(async_get_clientsession(hass), entry.data[CONF_URL], entry.data[CONF_TOKEN], hass.config.language)
    coordinator = ReefVistaCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_options_changed))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ReefVistaConfigEntry) -> bool:
    """Remove the sensors."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _options_changed(hass: HomeAssistant, entry: ReefVistaConfigEntry) -> None:
    """Interval or statistics changed: set the integration up again."""
    await hass.config_entries.async_reload(entry.entry_id)
