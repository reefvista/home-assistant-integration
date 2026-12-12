"""Fetches the latest values of all tanks at a fixed interval."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import HostNotAllowed, InvalidAuth, ReefVistaClient, ReefVistaError
from .const import CONF_EXCLUDED_TANKS, CONF_SCAN_MINUTES, DEFAULT_SCAN_MINUTES, DOMAIN

_LOGGER = logging.getLogger(__name__)


@dataclass
class ReefVistaData:
    """Answer of one update: the overview and the ICP analyses (newest first) of every tank, by tank ID."""

    tanks: dict[int, dict[str, Any]]
    icp: dict[int, list[dict[str, Any]]] = field(default_factory=dict)


type ReefVistaConfigEntry = ConfigEntry[ReefVistaCoordinator]


class ReefVistaCoordinator(DataUpdateCoordinator[ReefVistaData]):
    """Asks the server for the overview and the ICP analyses of every tank."""

    config_entry: ReefVistaConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ReefVistaConfigEntry, client: ReefVistaClient) -> None:
        minutes = entry.options.get(CONF_SCAN_MINUTES, DEFAULT_SCAN_MINUTES)
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=timedelta(minutes=minutes))
        self.client = client
        self.server_version: str | None = None
        self.excluded_tanks: set[int] = set(entry.options.get(CONF_EXCLUDED_TANKS, []))

    async def _async_setup(self) -> None:
        try:
            self.server_version = await self.client.server_version()
        except InvalidAuth as err:
            raise ConfigEntryAuthFailed from err
        except ReefVistaError as err:
            raise UpdateFailed(str(err)) from err

    async def _async_update_data(self) -> ReefVistaData:
        try:
            # Tanks switched off in the options are not asked for at all
            tanks = [tank for tank in await self.client.tanks() if tank["id"] not in self.excluded_tanks]
            return ReefVistaData({tank["id"]: await self.client.overview(tank["id"]) for tank in tanks},
                                 {tank["id"]: await self.client.icp_analyses(tank["id"]) for tank in tanks})
        except InvalidAuth as err:
            raise ConfigEntryAuthFailed from err
        except HostNotAllowed as err:
            raise UpdateFailed("The server refuses this address (add it to the server addresses in ReefVista)") from err
        except ReefVistaError as err:
            raise UpdateFailed(str(err)) from err
