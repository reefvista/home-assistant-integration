"""Setting up: the connection is checked before anything is saved."""

import pytest

from homeassistant.config_entries import SOURCE_HASSIO, SOURCE_USER
from homeassistant.const import CONF_TOKEN, CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.hassio import HassioServiceInfo
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.reefvista.const import CONF_EXCLUDED_TANKS, CONF_SCAN_MINUTES, CONF_STATISTICS, CONF_TANKS, DOMAIN

from .conftest import TOKEN, URL, FakeServer


async def start(hass: HomeAssistant, url: str = "reef.test:8585/", token: str = TOKEN):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    return await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_URL: url, CONF_TOKEN: token})


async def test_setup_saves_the_normalized_address(hass: HomeAssistant, server, aioclient_mock) -> None:
    result = await start(hass)
    assert aioclient_mock.mock_calls[0][3]["Authorization"] == f"Bearer {TOKEN}"
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_URL: URL, CONF_TOKEN: TOKEN}
    assert server.calls[0]["params"]["name"] == "list_tanks"


@pytest.mark.parametrize(("status", "error"), [(401, "invalid_auth"), (403, "host_not_allowed"), (500, "unknown")])
async def test_errors(hass: HomeAssistant, server, status, error) -> None:
    server.status = status
    result = await start(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}


async def test_server_not_reachable(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.post(f"{URL}/mcp", exc=TimeoutError())
    result = await start(hass)
    assert result["errors"] == {"base": "cannot_connect"}


async def test_same_server_only_once(hass: HomeAssistant, server, entry) -> None:
    entry.add_to_hass(hass)
    result = await start(hass, url=URL + "/mcp")
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_new_read_key(hass: HomeAssistant, server, entry) -> None:
    entry.add_to_hass(hass)
    result = await entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_TOKEN: "rv_new-key"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_TOKEN] == "rv_new-key"


async def test_options(hass: HomeAssistant, server, entry) -> None:
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SCAN_MINUTES: 60, CONF_STATISTICS: True, CONF_TANKS: ["1", "2"]})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {CONF_SCAN_MINUTES: 60, CONF_STATISTICS: True, CONF_EXCLUDED_TANKS: []}


async def test_options_list_the_tanks_all_on_by_default(hass: HomeAssistant, server, entry) -> None:
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    field = next(key for key in result["data_schema"].schema if key == CONF_TANKS)
    assert field.default() == ["1", "2"]
    options = result["data_schema"].schema[field].config["options"]
    assert [(o["value"], o["label"]) for o in options] == [("1", "Demo Reef"), ("2", "Frag Tank")]

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SCAN_MINUTES: 30, CONF_STATISTICS: False, CONF_TANKS: ["1"]})
    assert entry.options[CONF_EXCLUDED_TANKS] == [2]

    # opened again: the switched-off tank is not ticked
    result = await hass.config_entries.options.async_init(entry.entry_id)
    field = next(key for key in result["data_schema"].schema if key == CONF_TANKS)
    assert field.default() == ["1"]


async def test_options_need_one_tank(hass: HomeAssistant, server, entry) -> None:
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_SCAN_MINUTES: 30, CONF_STATISTICS: False, CONF_TANKS: []})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_TANKS: "no_tank"}


async def test_options_without_server(hass: HomeAssistant, server, entry) -> None:
    entry.add_to_hass(hass)
    server.status = 500
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "cannot_connect"


ADDON_URL = "http://a0d7b954-reefvista:8585"


def addon_info(host="a0d7b954-reefvista", port=8585) -> HassioServiceInfo:
    return HassioServiceInfo(config={"host": host, "port": port, "addon": "ReefVista"}, name="ReefVista",
                             slug="a0d7b954_reefvista", uuid="1234567890abcdef")


async def test_addon_found_asks_only_for_the_key(hass: HomeAssistant, aioclient_mock) -> None:
    fake = FakeServer()
    aioclient_mock.post(f"{ADDON_URL}/mcp", side_effect=fake.handle)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_HASSIO}, data=addon_info())
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "hassio_confirm"
    assert result["description_placeholders"] == {"addon": "ReefVista"}

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_TOKEN: TOKEN})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_URL: ADDON_URL, CONF_TOKEN: TOKEN}
    assert result["result"].unique_id == ADDON_URL


async def test_addon_found_with_wrong_key(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.post(f"{ADDON_URL}/mcp", status=401)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_HASSIO}, data=addon_info())
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_TOKEN: "rv_wrong"})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_addon_already_set_up(hass: HomeAssistant) -> None:
    MockConfigEntry(domain=DOMAIN, unique_id=ADDON_URL, data={CONF_URL: ADDON_URL, CONF_TOKEN: TOKEN}).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_HASSIO}, data=addon_info())
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


@pytest.mark.parametrize(("host", "port"), [("evil.example.com/x", 8585), ("a b", 8585), (None, 8585), ("reefvista", "8585"),
                                            ("reefvista", 0)])
async def test_invalid_announcement(hass: HomeAssistant, host, port) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_HASSIO}, data=addon_info(host, port))
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "invalid_discovery"
