"""Binary sensor of each tank: the water change is due (the next one, from the latest recorded one and the interval, has come)."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import ReefVistaConfigEntry, ReefVistaCoordinator
from .sensor import ReefVistaEntity, next_water_change


async def async_setup_entry(
    hass: HomeAssistant, entry: ReefVistaConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """One per tank, also for tanks added later in ReefVista."""
    coordinator = entry.runtime_data
    known: set[int] = set()

    @callback
    def add_new() -> None:
        new = [WaterChangeDueSensor(coordinator, tank_id) for tank_id in coordinator.data.tanks if tank_id not in known]
        known.update(coordinator.data.tanks)
        if new:
            async_add_entities(new)

    add_new()
    entry.async_on_unload(coordinator.async_add_listener(add_new))


class WaterChangeDueSensor(ReefVistaEntity, BinarySensorEntity):
    """On from the time of the next water change until a new one is recorded; unknown without a recorded water change."""

    _attr_translation_key = "water_change_due"

    def __init__(self, coordinator: ReefVistaCoordinator, tank_id: int) -> None:
        super().__init__(coordinator, tank_id)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{tank_id}_water_change_due"

    @property
    def is_on(self) -> bool | None:
        due = next_water_change(self.overview, self.coordinator.data.water_changes.get(self.tank_id))
        return None if due is None else dt_util.utcnow() >= due
