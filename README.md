**English** · [Deutsch](README.de.md) · [Italiano](README.it.md)

# ReefVista for Home Assistant

Shows the latest water values of your reef aquarium from [ReefVista](https://github.com/reefvista/reefvista) in Home Assistant:
calcium, magnesium, KH, nitrate, phosphate, potassium, temperature, salinity and every other test parameter you switched on in
ReefVista – one device per tank.

Each sensor carries as attributes:

- `measured_at` – when the value was measured (not when Home Assistant asked)
- `target_min`, `target_max` – your target range from ReefVista
- `source` – `test` (home test) or `icp`: a value you never tested at home comes from the newest ICP analysis that measured it (not “not detectable”), dated by its sample; then also `lab` and `analysis_number`. Once there is a home-test value, it is used.
- `rating` – `in_range`, `near_low` / `near_high` (just outside, gold in ReefVista), `low` / `high` (outside), `no_range`

A sensor **Latest measurement** shows the time of the latest measurement of each tank. Per tank there are also:

- **Values out of range** – how many switched-on values are outside their target range (slightly or clearly); their names and
  ratings in the attributes `parameters` and `ratings`. Handy for a notification.
- **Last water change**, **Next water change** and **Water change due** (on/off) – from the latest water change you recorded with
  the salt calculator (**Record water change**) and the interval of the tank in ReefVista. Without a recorded water change they stay
  unknown.
- **Dosing …** – one sensor per product (and component) of the ongoing dosing in ReefVista with its amount per day (a weekly amount
  divided by 7, unknown for “as needed”), with `amount`, `rhythm` and `remark` as attributes.

The integration only reads. It uses the read key of ReefVista's MCP endpoint, which opens nothing else on the server.

## Why no graphs

By default the sensors have no long-term statistics. Home Assistant stores the time it asked for a value, not the time the value was
measured, so a test done in the morning would appear in graphs at the next query. The history with the real times stays in ReefVista.
If you want statistics anyway, switch them on in the options of the integration. The option only concerns the long-term
statistics, not the history of the last days (that is set in Home Assistant's recorder). If you switch it off again, Home Assistant
offers to delete the stored statistics under **Developer tools → Statistics**.

## Install

You need a ReefVista server (version 2026.12.0 or newer) that Home Assistant can reach – for example the
[ReefVista add-on](https://github.com/reefvista/home-assistant-addon).

1. In HACS, add this repository as a custom repository (type *Integration*):
   `https://github.com/reefvista/home-assistant-integration`
2. Install **ReefVista** and restart Home Assistant.
3. In ReefVista, create a read key under **Settings → AI agents (MCP)**.
4. In Home Assistant, go to **Settings → Devices & services → Add integration → ReefVista** and enter the server address
   (e.g. `http://192.168.1.10:8585`) and the read key.

If ReefVista runs as the [add-on](https://github.com/reefvista/home-assistant-addon) in the same Home Assistant, it shows up under
**Settings → Devices & services** as **Discovered** with its address filled in (version 2026.12.0 of the add-on or newer); you only
enter the read key. The add-on's port does not need to be open for this.

In the options you can set how often Home Assistant asks the server (default every 30 minutes), switch on statistics and choose
the tanks that appear in Home Assistant. A tank you switch off is removed with its device and sensors; tanks you add later in
ReefVista are on.

If the server refuses the address (“The server refuses this address”), use its IP address or add the name you use to the server
addresses in ReefVista.

## Questions and problems

Problems with the integration go to the issues of this repository: https://github.com/reefvista/home-assistant-integration/issues
Questions and ideas about ReefVista itself go to the main repository: https://github.com/reefvista/reefvista

## License

GPL-3.0-or-later, like ReefVista. See [LICENSE](LICENSE). Contributions are made under the same license; no contributor
agreement is needed for this repository. The name “ReefVista” and the app icon are not covered by the license.
