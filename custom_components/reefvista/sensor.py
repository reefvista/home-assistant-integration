"""Sensors: one per active parameter of each tank (latest value) and the time of the latest measurement."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_STATISTICS, DEFAULT_STATISTICS, DOMAIN
from .coordinator import ReefVistaConfigEntry, ReefVistaCoordinator
from .rating import rate

# Parameters with their own symbol in icons.json (translation key = parameter ID in snake case); every other value of the
# server, e.g. the ICP lab elements, gets the general one. Temperature takes the symbol of its device class.
ICON_KEYS = {
    "calcium", "magnesium", "kh", "potassium", "nitrate", "phosphate", "density", "relative_density", "salinity", "ph",
    "nh4", "no2", "sio4", "sr", "iodine", "boron", "cu", "fe", "o2", "orp", "conductivity",
}


# ICP element of a parameter whose ID differs from the element's key; the lab-only values of ReefVista (Mo, Ba, Li …) use the
# element's key as their ID, in the same unit. Silicate has no ICP stand-in: the labs give SiO₂, the app SiO₄ (like the apps).
ICP_ELEMENT = {"calcium": "ca", "magnesium": "mg", "potassium": "k", "nitrate": "no3", "phosphate": "po4", "iodine": "i",
               "boron": "b"}
NO_ICP = {"sio4", "temperature", "density", "relativeDensity", "salinity", "ph", "kh", "o2", "orp", "conductivity", "nh4"}

SOURCE_TEST = "test"
SOURCE_ICP = "icp"


def icp_reading(parameter_id: str, analyses: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Value of the newest ICP sample that measured the parameter's element (not "not detectable"), or None."""
    if parameter_id in NO_ICP:
        return None
    element = ICP_ELEMENT.get(parameter_id, parameter_id)
    for analysis in sorted(analyses, key=lambda a: a.get("date") or 0, reverse=True):
        for value in analysis.get("values") or []:
            if value.get("element") == element and value.get("status") == "measured" \
                    and isinstance(value.get("value"), (int, float)):
                return {"value": value["value"], "time": analysis.get("date"), "lab": analysis.get("lab"),
                        "analysis_number": analysis.get("number") or analysis.get("id")}
    return None


def icon_key(parameter_id: str) -> str | None:
    """Translation key that selects the symbol of a parameter."""
    if parameter_id == "temperature":
        return None
    key = "".join(f"_{c.lower()}" if c.isupper() else c for c in parameter_id)
    return key if key in ICON_KEYS else "lab_value"


async def async_setup_entry(
    hass: HomeAssistant, entry: ReefVistaConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Create the sensors, and later those of tanks or parameters that are switched on in ReefVista."""
    coordinator = entry.runtime_data
    statistics = entry.options.get(CONF_STATISTICS, DEFAULT_STATISTICS)
    known: set[str] = set()

    @callback
    def add_new() -> None:
        new: list[SensorEntity] = []
        for tank_id, overview in coordinator.data.tanks.items():
            if (key := f"{tank_id}_latest") not in known:
                known.add(key)
                new.append(LatestMeasurementSensor(coordinator, tank_id))
            for parameter in overview.get("parameters", []):
                if parameter.get("active") is False or (key := f"{tank_id}_{parameter['id']}") in known:
                    continue
                known.add(key)
                new.append(ValueSensor(coordinator, tank_id, parameter, statistics))
        if new:
            async_add_entities(new)

    add_new()
    entry.async_on_unload(coordinator.async_add_listener(add_new))


class ReefVistaEntity(CoordinatorEntity[ReefVistaCoordinator]):
    """A sensor of one tank; each tank is a device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: ReefVistaCoordinator, tank_id: int) -> None:
        super().__init__(coordinator)
        self.tank_id = tank_id
        entry = coordinator.config_entry
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_{tank_id}")},
            name=self._tank_name(),
            manufacturer="ReefVista",
            sw_version=coordinator.server_version,
            configuration_url=coordinator.client.url,
        )

    @property
    def overview(self) -> dict[str, Any] | None:
        return self.coordinator.data.tanks.get(self.tank_id)

    def _tank_name(self) -> str:
        overview = self.overview or {}
        for tank in overview.get("tanks", []):
            if tank.get("id") == self.tank_id:
                return tank.get("name") or str(self.tank_id)
        return overview.get("settings", {}).get("tankName") or str(self.tank_id)

    @property
    def available(self) -> bool:
        # A tank deleted in ReefVista stays as an unavailable device until the user removes it
        return super().available and self.overview is not None


class ValueSensor(ReefVistaEntity, SensorEntity):
    """Latest value of one parameter, with its time of measurement, target range and rating as attributes."""

    def __init__(self, coordinator: ReefVistaCoordinator, tank_id: int, parameter: dict[str, Any], statistics: bool) -> None:
        super().__init__(coordinator, tank_id)
        self.parameter_id: str = parameter["id"]
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{tank_id}_{self.parameter_id}"
        # The name comes from the server in the language of Home Assistant (Calcium, Calcio …)
        self._attr_name = parameter.get("name") or self.parameter_id
        self._attr_translation_key = icon_key(self.parameter_id)
        unit = parameter.get("unit") or None
        if unit == "°C":
            self._attr_device_class = SensorDeviceClass.TEMPERATURE
            unit = UnitOfTemperature.CELSIUS
        self._attr_native_unit_of_measurement = unit
        decimals = parameter.get("decimals")
        self._attr_suggested_display_precision = decimals if isinstance(decimals, int) else None
        if statistics:
            self._attr_state_class = SensorStateClass.MEASUREMENT

    def _parameter(self) -> dict[str, Any]:
        for parameter in (self.overview or {}).get("parameters", []):
            if parameter.get("id") == self.parameter_id:
                return parameter
        return {}

    def _reading(self) -> dict[str, Any]:
        """Latest home-test value; only if there never was one, the newest ICP value of the element (with source "icp")."""
        test = ((self.overview or {}).get("latestPerValue") or {}).get(self.parameter_id) or {}
        if isinstance(test.get("value"), (int, float)):
            return {**test, "source": SOURCE_TEST}
        icp = icp_reading(self.parameter_id, self.coordinator.data.icp.get(self.tank_id, []))
        return {**icp, "source": SOURCE_ICP} if icp else {}

    @property
    def available(self) -> bool:
        # Switched off in ReefVista (Settings → Test parameters): unavailable until it is switched on again
        return super().available and self._parameter().get("active") is not False and bool(self._parameter())

    @property
    def native_value(self) -> float | None:
        value = self._reading().get("value")
        return value if isinstance(value, (int, float)) else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        parameter, reading = self._parameter(), self._reading()
        low, high = parameter.get("min"), parameter.get("max")
        attributes = {
            "measured_at": _time(reading.get("time")),
            "source": reading.get("source"),
            "target_min": low,
            "target_max": high,
            "rating": rate(self.native_value, low, high),
        }
        if reading.get("source") == SOURCE_ICP:
            attributes["lab"] = reading.get("lab")
            attributes["analysis_number"] = reading.get("analysis_number")
        return attributes


class LatestMeasurementSensor(ReefVistaEntity, SensorEntity):
    """Time of the latest measurement with values (notes without values do not count)."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_translation_key = "latest_measurement"

    def __init__(self, coordinator: ReefVistaCoordinator, tank_id: int) -> None:
        super().__init__(coordinator, tank_id)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{tank_id}_latest"

    @property
    def native_value(self) -> datetime | None:
        return _time((self.overview or {}).get("latest", {}).get("time"))


def _time(seconds: Any) -> datetime | None:
    """Unix seconds of the server as a time with time zone."""
    return datetime.fromtimestamp(seconds, UTC) if isinstance(seconds, (int, float)) else None
