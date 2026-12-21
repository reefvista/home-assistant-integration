"""What the user sees in Home Assistant: one device per tank, the latest values with their time, range and rating."""

from datetime import timedelta

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.reefvista.const import CONF_EXCLUDED_TANKS, CONF_SCAN_MINUTES, CONF_STATISTICS, DOMAIN

from .conftest import ICP_NEW, ICP_OLD, TIME_1, TIME_2, WATER_CHANGE


async def setup(hass: HomeAssistant, entry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_values_of_each_tank(hass: HomeAssistant, server, entry) -> None:
    await setup(hass, entry)

    calcium = hass.states.get("sensor.demo_reef_calcium")
    assert calcium.state == "430"
    assert calcium.attributes["unit_of_measurement"] == "mg/l"
    assert calcium.attributes["measured_at"] == dt_util.utc_from_timestamp(TIME_1)
    assert calcium.attributes["target_min"] == 400
    assert calcium.attributes["target_max"] == 450
    assert calcium.attributes["rating"] == "in_range"
    assert calcium.attributes["source"] == "test"
    assert "lab" not in calcium.attributes
    # no statistics by default: no graphs with the time of the query instead of the time of the measurement
    assert "state_class" not in calcium.attributes

    nitrate = hass.states.get("sensor.demo_reef_nitrat")
    assert nitrate.state == "12"
    assert nitrate.attributes["rating"] == "near_high"
    assert nitrate.attributes["measured_at"] == dt_util.utc_from_timestamp(TIME_2)

    assert hass.states.get("sensor.demo_reef_temperatur").attributes["device_class"] == "temperature"
    assert hass.states.get("sensor.frag_tank_kh").state == "7.6"


async def test_never_measured_and_switched_off(hass: HomeAssistant, server, entry) -> None:
    await setup(hass, entry)
    phosphate = hass.states.get("sensor.demo_reef_phosphat")
    assert phosphate.state == "unknown"
    assert phosphate.attributes["rating"] is None
    # pH is switched off in ReefVista: no sensor, even though there is an old value
    assert hass.states.get("sensor.demo_reef_ph") is None


async def test_icp_value_when_there_is_no_home_test(hass: HomeAssistant, server, entry) -> None:
    await setup(hass, entry)
    # never tested at home: the newest analysis that measured strontium, dated by its sample
    strontium = hass.states.get("sensor.demo_reef_strontium")
    assert strontium.state == "11.2"
    assert strontium.attributes["source"] == "icp"
    assert strontium.attributes["measured_at"] == dt_util.utc_from_timestamp(ICP_NEW)
    assert strontium.attributes["lab"] == "Fauna Marin"
    assert strontium.attributes["analysis_number"] == "1002"
    assert strontium.attributes["rating"] == "high"  # 11.2 is more than 25 % of the width above 10
    # iodine was not detectable in the newest analysis: the older one that measured it
    iodine = hass.states.get("sensor.demo_reef_iod")
    assert iodine.state == "0.061"
    assert iodine.attributes["measured_at"] == dt_util.utc_from_timestamp(ICP_OLD)
    assert iodine.attributes["lab"] == "Tropic Marin"
    # a home test wins even if the analysis is newer (calcium 430 from the test, not 470 from the lab)
    assert hass.states.get("sensor.demo_reef_calcium").state == "430"
    # the labs give silicate as SiO₂, the app SiO₄: no stand-in
    assert hass.states.get("sensor.demo_reef_silikat").state == "unknown"
    # no analyses in the other tank
    assert hass.states.get("sensor.frag_tank_strontium").state == "unknown"


async def test_not_detectable_is_no_value(hass: HomeAssistant, server, entry) -> None:
    server.icp[1] = server.icp[1][:1]
    await setup(hass, entry)
    iodine = hass.states.get("sensor.demo_reef_iod")
    assert iodine.state == "unknown"
    assert iodine.attributes["source"] is None
    assert iodine.attributes["rating"] is None


async def test_home_test_replaces_the_icp_value(hass: HomeAssistant, server, entry) -> None:
    await setup(hass, entry)
    server.overviews[1]["latestPerValue"]["sr"] = {"time": TIME_1, "value": 8.0}
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=31))
    await hass.async_block_till_done()
    strontium = hass.states.get("sensor.demo_reef_strontium")
    assert strontium.state == "8.0"
    assert strontium.attributes["source"] == "test"
    assert "analysis_number" not in strontium.attributes


async def test_latest_measurement_and_devices(hass: HomeAssistant, server, entry) -> None:
    await setup(hass, entry)
    latest = hass.states.get("sensor.demo_reef_latest_measurement")
    assert latest.state == dt_util.utc_from_timestamp(TIME_1).isoformat()

    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert sorted(d.name for d in devices) == ["Demo Reef", "Frag Tank"]
    assert all(d.sw_version == "2026.12.0" and d.manufacturer == "ReefVista" for d in devices)


async def test_new_value_and_new_parameter(hass: HomeAssistant, server, entry) -> None:
    await setup(hass, entry)
    tank = server.overviews[1]
    tank["latestPerValue"]["calcium"] = {"time": TIME_1 + 3600, "value": 380}
    tank["parameters"].append({"id": "boron", "name": "Bor", "unit": "mg/l", "decimals": 2, "min": 3.8, "max": 5.5})
    tank["latestPerValue"]["boron"] = {"time": TIME_1, "value": 4.4}
    tank["latestPerValue"]["iodine"] = {"time": TIME_1, "value": 0.06}

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=31))
    await hass.async_block_till_done()

    assert hass.states.get("sensor.demo_reef_calcium").state == "380"
    assert hass.states.get("sensor.demo_reef_calcium").attributes["rating"] == "low"
    assert hass.states.get("sensor.demo_reef_iod").state == "0.06"
    assert hass.states.get("sensor.demo_reef_iod").attributes["source"] == "test"
    assert hass.states.get("sensor.demo_reef_bor").state == "4.4"


async def test_statistics_when_switched_on(hass: HomeAssistant, server, entry) -> None:
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, options={CONF_SCAN_MINUTES: 30, CONF_STATISTICS: True})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.demo_reef_calcium").attributes["state_class"] == "measurement"


async def test_revoked_key_asks_for_a_new_one(hass: HomeAssistant, server, entry) -> None:
    server.status = 401
    await setup_failing(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [f["context"]["source"] for f in flows] == ["reauth"]


async def test_server_down_retries(hass: HomeAssistant, server, entry) -> None:
    server.status = 502
    await setup_failing(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def setup_failing(hass: HomeAssistant, entry) -> None:
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def test_symbols() -> None:
    from custom_components.reefvista.sensor import icon_key

    assert icon_key("calcium") == "calcium"
    assert icon_key("relativeDensity") == "relative_density"
    assert icon_key("mo") == "lab_value"  # ICP lab element without a symbol of its own
    assert icon_key("temperature") is None  # symbol of the device class


async def test_names_stay_those_of_the_server(hass: HomeAssistant, server, entry) -> None:
    await setup(hass, entry)
    # the translation key only selects the symbol; the name still comes from the server
    assert hass.states.get("sensor.demo_reef_nitrat").attributes["friendly_name"] == "Demo Reef Nitrat"


async def test_switched_off_tank_is_removed(hass: HomeAssistant, server, entry) -> None:
    await setup(hass, entry)
    def tank_devices() -> set:
        return {i for d in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id) for _, i in d.identifiers}

    assert tank_devices() == {f"{entry.entry_id}_1", f"{entry.entry_id}_2"}
    assert hass.states.get("sensor.frag_tank_kh") is not None

    hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_EXCLUDED_TANKS: [2]})
    await hass.async_block_till_done()

    assert tank_devices() == {f"{entry.entry_id}_1"}
    assert er.async_get(hass).async_get("sensor.frag_tank_kh") is None
    assert hass.states.get("sensor.frag_tank_kh") is None
    assert hass.states.get("sensor.demo_reef_calcium").state == "430"
    # the switched-off tank is not asked for any more
    server.calls.clear()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=31))
    await hass.async_block_till_done()
    asked = {c["params"]["arguments"].get("tank") for c in server.calls if c["method"] == "tools/call"}
    assert asked == {None, 1}


async def test_tank_added_later_is_on(hass: HomeAssistant, server, entry) -> None:
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, options={CONF_EXCLUDED_TANKS: [2]})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.frag_tank_kh") is None

    server.tanks.append({"id": 3, "name": "Quarantine", "volume": 40, "sortOrder": 2})
    server.overviews[3] = {**server.overviews[1], "tankId": 3, "settings": {"tankName": "Quarantine"}, "tanks": server.tanks}
    server.icp[3] = []
    server.measurements[3] = []
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=31))
    await hass.async_block_till_done()
    assert hass.states.get("sensor.quarantine_calcium").state == "430"
    assert hass.states.get("sensor.frag_tank_kh") is None


async def test_values_out_of_range(hass: HomeAssistant, server, entry) -> None:
    await setup(hass, entry)
    # nitrate slightly above its range, strontium (from the ICP analysis) clearly; pH is switched off and does not count
    state = hass.states.get("sensor.demo_reef_values_out_of_range")
    assert state.state == "2"
    assert state.attributes["ratings"] == {"Nitrat": "near_high", "Strontium": "high"}
    assert state.attributes["parameters"] == ["Nitrat", "Strontium"]

    server.overviews[1]["latestPerValue"]["nitrate"] = {"time": TIME_1 + 3600, "value": 5}
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=31))
    await hass.async_block_till_done()
    assert hass.states.get("sensor.demo_reef_values_out_of_range").state == "1"


async def test_water_change(hass: HomeAssistant, server, entry) -> None:
    await setup(hass, entry)
    # the newest water change note (in Italian) counts; the salinity adjustment after it does not
    last = dt_util.utc_from_timestamp(WATER_CHANGE)
    assert hass.states.get("sensor.demo_reef_last_water_change").state == last.isoformat()
    following = hass.states.get("sensor.demo_reef_next_water_change")
    assert following.state == (last + timedelta(days=14)).isoformat()
    assert following.attributes["interval_days"] == 14
    assert hass.states.get("binary_sensor.demo_reef_water_change_due").state == "on"
    # no water change recorded in the other tank
    assert hass.states.get("sensor.frag_tank_next_water_change").state == "unknown"
    assert hass.states.get("binary_sensor.frag_tank_water_change_due").state == "unknown"

    # a water change today: not due any more
    server.measurements[1].insert(0, {"id": 10, "time": dt_util.utcnow().timestamp(), "source": "salt",
                                      "note": "Wasserwechsel (Salzrechner):\n• 40 l"})
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=31))
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.demo_reef_water_change_due").state == "off"

    # no interval set (or a dissolved tank): no next water change
    server.overviews[1]["settings"]["waterChangeIntervalDays"] = 0
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=62))
    await hass.async_block_till_done()
    assert hass.states.get("sensor.demo_reef_next_water_change").state == "unknown"


async def test_ongoing_dosing(hass: HomeAssistant, server, entry) -> None:
    await setup(hass, entry)
    mix = hass.states.get("sensor.demo_reef_dosing_demo_calcium_mix")
    assert mix.state == "30"
    assert mix.attributes["unit_of_measurement"] == "ml/day"
    assert mix.attributes["remark"] == "pump at night"
    # a weekly amount per day, one sensor per component
    part_a = hass.states.get("sensor.demo_reef_dosing_demo_two_part_part_a")
    assert part_a.state == "0.43"
    assert part_a.attributes["unit_of_measurement"] == "scoops/day"
    assert part_a.attributes["rhythm"] == "week"
    # dosed only as needed: no amount per day
    assert hass.states.get("sensor.demo_reef_dosing_demo_two_part_part_b").state == "unknown"

    # removed from the ongoing dosing in ReefVista, and a new product
    settings = server.overviews[1]["settings"]
    settings["dosings"] = [settings["dosings"][1], {"agent": "Demo Trace", "parts": [{"name": "Demo Trace", "amount": 2,
                                                                                     "unit": "cups", "rhythm": "day"}]}]
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=31))
    await hass.async_block_till_done()
    assert hass.states.get("sensor.demo_reef_dosing_demo_calcium_mix").state == "unavailable"
    trace = hass.states.get("sensor.demo_reef_dosing_demo_trace")
    assert trace.state == "2"
    assert trace.attributes["unit_of_measurement"] == "cups/d"
