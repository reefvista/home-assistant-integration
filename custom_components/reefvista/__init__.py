"""ReefVista: the latest water values of a reef aquarium in Home Assistant.

Reads the ReefVista server through its read-only MCP endpoint with a read key. Only the latest value per parameter is shown;
the history stays in ReefVista.
"""

from __future__ import annotations

from homeassistant.const import CONF_TOKEN, CONF_URL, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import ReefVistaClient
from .const import CONF_EXCLUDED_TANKS, DOMAIN
from .coordinator import ReefVistaConfigEntry, ReefVistaCoordinator

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: ReefVistaConfigEntry) -> bool:
    """Connect to the server and create the sensors."""
    client = ReefVistaClient(async_get_clientsession(hass), entry.data[CONF_URL], entry.data[CONF_TOKEN], hass.config.language)
    _remove_excluded_tanks(hass, entry)
    coordinator = ReefVistaCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_options_changed))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ReefVistaConfigEntry) -> bool:
    """Remove the sensors."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


def _remove_excluded_tanks(hass: HomeAssistant, entry: ReefVistaConfigEntry) -> None:
    """Remove the devices (with their sensors) of the tanks switched off in the options."""
    excluded = {f"{entry.entry_id}_{tank_id}" for tank_id in entry.options.get(CONF_EXCLUDED_TANKS, [])}
    if not excluded:
        return
    registry = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(registry, entry.entry_id):
        if any(domain == DOMAIN and identifier in excluded for domain, identifier in device.identifiers):
            registry.async_update_device(device.id, remove_config_entry_id=entry.entry_id)


async def _options_changed(hass: HomeAssistant, entry: ReefVistaConfigEntry) -> None:
    """Interval, statistics or tanks changed: set the integration up again."""
    await hass.config_entries.async_reload(entry.entry_id)
