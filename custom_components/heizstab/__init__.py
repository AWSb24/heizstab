"""Heizstab-Integration (Schneider ATV320 / Frequenzumrichter via Modbus TCP)."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    CONF_HOST,
    CONF_PORT,
    CONF_SCAN_INTERVAL,
    Platform,
)
from homeassistant.core import HomeAssistant

from .const import (
    CONF_FREQ_AT_MAX_POWER,
    CONF_MAX_POWER,
    CONF_RECONNECT_TIMEOUT,
    CONF_TIMEOUT,
    CONF_UNIT_ID,
    CONF_VOLTAGE_AT_MAX_POWER,
    DEFAULT_FREQ_AT_MAX_POWER,
    DEFAULT_MAX_POWER,
    DEFAULT_RECONNECT_TIMEOUT,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_TIMEOUT,
    DEFAULT_UNIT_ID,
    DEFAULT_VOLTAGE_AT_MAX_POWER,
    DOMAIN,
)
from .coordinator import HeizstabCoordinator

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
]

type HeizstabConfigEntry = ConfigEntry[HeizstabCoordinator]


def _option(entry: ConfigEntry, key: str, default):
    """Wert aus Options bevorzugen, sonst aus Setup-Daten, sonst Default."""
    return entry.options.get(key, entry.data.get(key, default))


async def async_setup_entry(hass: HomeAssistant, entry: HeizstabConfigEntry) -> bool:
    """Integration aus einem Config Entry einrichten."""
    coordinator = HeizstabCoordinator(
        hass,
        entry,
        host=entry.data[CONF_HOST],
        port=entry.data.get(CONF_PORT, 502),
        unit_id=entry.data.get(CONF_UNIT_ID, DEFAULT_UNIT_ID),
        max_power=_option(entry, CONF_MAX_POWER, DEFAULT_MAX_POWER),
        freq_at_max_power=_option(
            entry, CONF_FREQ_AT_MAX_POWER, DEFAULT_FREQ_AT_MAX_POWER
        ),
        voltage_at_max_power=_option(
            entry, CONF_VOLTAGE_AT_MAX_POWER, DEFAULT_VOLTAGE_AT_MAX_POWER
        ),
        timeout=_option(entry, CONF_TIMEOUT, DEFAULT_TIMEOUT),
        reconnect_timeout=_option(
            entry, CONF_RECONNECT_TIMEOUT, DEFAULT_RECONNECT_TIMEOUT
        ),
        scan_interval=_option(entry, CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
    )

    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: HeizstabConfigEntry) -> bool:
    """Config Entry entladen."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        await entry.runtime_data.async_shutdown()
    return unload_ok


async def _async_update_listener(
    hass: HomeAssistant, entry: HeizstabConfigEntry
) -> None:
    """Bei geänderten Optionen neu laden."""
    await hass.config_entries.async_reload(entry.entry_id)
