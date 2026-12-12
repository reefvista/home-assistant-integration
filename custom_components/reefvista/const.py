"""Constants of the ReefVista integration."""

DOMAIN = "reefvista"

CONF_SCAN_MINUTES = "scan_minutes"
CONF_STATISTICS = "statistics"
# IDs of the tanks the user switched off in the options (stored as excluded, so tanks added later in ReefVista are on)
CONF_EXCLUDED_TANKS = "excluded_tanks"
# Field of the options form: the tanks that get a device
CONF_TANKS = "tanks"

# How often the integration asks the server. Water values are measured by hand a few times a week, so half an hour is plenty.
DEFAULT_SCAN_MINUTES = 30
MIN_SCAN_MINUTES = 5
MAX_SCAN_MINUTES = 1440

# Statistics are off by default: Home Assistant would store the time of the query, not the time of the measurement, which gives
# steps in graphs. The history stays in ReefVista. Users who want long-term statistics anyway can switch them on.
DEFAULT_STATISTICS = False
