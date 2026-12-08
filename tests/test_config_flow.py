"""Setting up: the connection is checked before anything is saved."""

import pytest

from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_TOKEN, CONF_URL
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.reefvista.const import CONF_SCAN_MINUTES, CONF_STATISTICS, DOMAIN

from .conftest import TOKEN, URL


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
        result["flow_id"], {CONF_SCAN_MINUTES: 60, CONF_STATISTICS: True})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {CONF_SCAN_MINUTES: 60, CONF_STATISTICS: True}
