"""Config Flow für die Heizstab-Integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from pymodbus.client import AsyncModbusTcpClient

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import (
    CONF_HOST,
    CONF_NAME,
    CONF_PORT,
    CONF_SCAN_INTERVAL,
)
from homeassistant.core import callback

from .coordinator import slave_kwargs
from .const import (
    CONF_FREQ_AT_MAX_POWER,
    CONF_MAX_POWER,
    CONF_RECONNECT_TIMEOUT,
    CONF_TIMEOUT,
    CONF_UNIT_ID,
    CONF_VOLTAGE_AT_MAX_POWER,
    DEFAULT_FREQ_AT_MAX_POWER,
    DEFAULT_MAX_POWER,
    DEFAULT_NAME,
    DEFAULT_PORT,
    DEFAULT_RECONNECT_TIMEOUT,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_TIMEOUT,
    DEFAULT_UNIT_ID,
    DEFAULT_VOLTAGE_AT_MAX_POWER,
    DOMAIN,
    REG_ETA,
)

_LOGGER = logging.getLogger(__name__)


async def _test_connection(host: str, port: int, unit_id: int, timeout: float) -> bool:
    """Verbindung prüfen, indem das Statuswort (ETA) gelesen wird."""
    client = AsyncModbusTcpClient(host, port=port, timeout=timeout)
    try:
        if not await client.connect():
            return False
        result = await client.read_holding_registers(
            REG_ETA, count=1, **slave_kwargs(client, unit_id)
        )
        return not result.isError()
    except Exception:  # noqa: BLE001 - jede Verbindungsstörung gilt als Fehler
        _LOGGER.exception("Verbindungstest zum Frequenzumrichter fehlgeschlagen")
        return False
    finally:
        client.close()


class HeizstabConfigFlow(ConfigFlow, domain=DOMAIN):
    """Config Flow zum Anlegen eines Heizstabs."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            await self.async_set_unique_id(
                f"{user_input[CONF_HOST]}:{user_input[CONF_PORT]}:"
                f"{user_input[CONF_UNIT_ID]}"
            )
            self._abort_if_unique_id_configured()

            if await _test_connection(
                user_input[CONF_HOST],
                user_input[CONF_PORT],
                user_input[CONF_UNIT_ID],
                user_input[CONF_TIMEOUT],
            ):
                return self.async_create_entry(
                    title=user_input[CONF_NAME], data=user_input
                )
            errors["base"] = "cannot_connect"

        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=DEFAULT_NAME): str,
                vol.Required(CONF_HOST): str,
                vol.Required(CONF_PORT, default=DEFAULT_PORT): vol.All(
                    vol.Coerce(int), vol.Range(min=1)
                ),
                vol.Required(CONF_UNIT_ID, default=DEFAULT_UNIT_ID): vol.In(
                    list(range(1, 248))
                ),
                vol.Required(CONF_MAX_POWER, default=DEFAULT_MAX_POWER): vol.All(
                    vol.Coerce(float), vol.Range(min=1)
                ),
                vol.Required(CONF_TIMEOUT, default=DEFAULT_TIMEOUT): vol.All(
                    vol.Coerce(float), vol.Range(min=1)
                ),
                vol.Required(
                    CONF_RECONNECT_TIMEOUT, default=DEFAULT_RECONNECT_TIMEOUT
                ): vol.All(vol.Coerce(float), vol.Range(min=0)),
            }
        )
        return self.async_show_form(
            step_id="user", data_schema=schema, errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return HeizstabOptionsFlow()


class HeizstabOptionsFlow(OptionsFlow):
    """Optionen: Abfrageintervall, Leistungen und Timeouts anpassbar."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        data = self.config_entry.data
        options = self.config_entry.options

        def current(key: str, default):
            return options.get(key, data.get(key, default))

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_SCAN_INTERVAL,
                    default=current(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=29)),
                vol.Required(
                    CONF_MAX_POWER, default=current(CONF_MAX_POWER, DEFAULT_MAX_POWER)
                ): vol.All(vol.Coerce(float), vol.Range(min=1)),
                vol.Required(
                    CONF_FREQ_AT_MAX_POWER,
                    default=current(
                        CONF_FREQ_AT_MAX_POWER, DEFAULT_FREQ_AT_MAX_POWER
                    ),
                ): vol.All(vol.Coerce(float), vol.Range(min=1)),
                vol.Required(
                    CONF_VOLTAGE_AT_MAX_POWER,
                    default=current(
                        CONF_VOLTAGE_AT_MAX_POWER, DEFAULT_VOLTAGE_AT_MAX_POWER
                    ),
                ): vol.All(vol.Coerce(float), vol.Range(min=1)),
                vol.Required(
                    CONF_TIMEOUT, default=current(CONF_TIMEOUT, DEFAULT_TIMEOUT)
                ): vol.All(vol.Coerce(float), vol.Range(min=1)),
                vol.Required(
                    CONF_RECONNECT_TIMEOUT,
                    default=current(CONF_RECONNECT_TIMEOUT, DEFAULT_RECONNECT_TIMEOUT),
                ): vol.All(vol.Coerce(float), vol.Range(min=0)),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
