# ReefVista for Home Assistant – instructions for AI agents and contributors

Home Assistant integration (HACS) that shows the latest water values of a ReefVista server. ReefVista itself lives in
https://github.com/reefvista/reefvista; its `CLAUDE.md` holds the general rules (privacy, three languages, AI attribution), which
apply here too.

## Files

| Path | Content |
|---|---|
| `custom_components/reefvista/api.py` | client of the server's read-only MCP endpoint `POST /mcp` (JSON-RPC, read key as Bearer) |
| `…/__init__.py` | setup; removes the devices of tanks switched off in the options |
| `…/coordinator.py` | asks `list_tanks` and `get_overview` per tank (except the switched-off ones) at the configured interval |
| `…/sensor.py` | one device per tank; a sensor per active parameter (`latestPerValue`), „Latest measurement“, values out of range, last/next water change (salt calculator notes from `list_measurements`), one per component of the ongoing dosing (`settings.dosings`) |
| `…/binary_sensor.py` | water change due, per tank |
| `…/rating.py` | rating against the target range, same rule as `nearRange` in ReefVista's `app.js` (25 % of the width = near) |
| `…/config_flow.py` | setup (address + read key, checked), discovery by the ReefVista add-on (`async_step_hassio`, only the key is asked), reauth, options (interval, statistics, tanks: stored as `excluded_tanks`, so new tanks are on) |
| `…/translations/` | en, de, it – every text in all three |
| `…/icons.json` | symbol per parameter (translation key = parameter ID in snake case), `lab_value` for the rest |
| `…/brand/` | icon of the integration (256 and 512 px), drawn with `Ops/Icon/draw-icon.swift … linux` of ReefVista |
| `tests/` | pytest with a fake server (`conftest.py`), invented values only |

## Commands

```bash
uv venv -p 3.14 .venv && VIRTUAL_ENV=.venv uv pip install -r requirements_test.txt
.venv/bin/python -m pytest
```

CI: `tests.yml` (pytest), `validate.yml` (hassfest, HACS action). Actions pinned to commit SHAs.

## Rules

- **Read only.** The integration uses nothing but MCP tools of ReefVista; it never writes to the server.
- **No statistics by default** (decision of the maintainer): Home Assistant would store the query time, not the measurement time. The
  option `statistics` exists for users who want them anyway.
- Depend only on fields of the MCP answers; when ReefVista changes `get_overview`, adjust here (and keep older servers working where
  possible).
- No dependencies beyond Home Assistant itself (`requirements` stays empty).
- Every user-visible text in German, Italian and English (`translations/*.json`); address the user informally (du/tu).
- Tests use invented values only; never personal values, addresses or keys.
- License GPL-3.0-or-later **without a CLA** (decision of the maintainer: the integration is not part of a paid app); contributions
  are made under the repository's license.
- Version in `manifest.json`; a release is a tag `v<version>` with a GitHub release (HACS reads it).
- Commits and pull requests in English, with the AI trailers and the “AI Process Reflection” block as in ReefVista.
