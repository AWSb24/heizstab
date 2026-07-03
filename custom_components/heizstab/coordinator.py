"""DataUpdateCoordinator: Modbus-Kommunikation mit dem Frequenzumrichter."""

from __future__ import annotations

import asyncio
import inspect
import logging
import math
import time
from datetime import timedelta

from pymodbus.client import AsyncModbusTcpClient

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CMD_FAULT_RESET,
    CMD_RUN,
    CMD_SHUTDOWN,
    CONTROL_MAX_RATE,
    ETA_FAULT,
    ETA_OP_ENABLED,
    ETA_READY,
    ETA_SWITCH_ON_INHIBIT,
    ETA_SWITCHED_ON,
    MODE_OFF,
    POWER_SMOOTHING_TAU,
    REG_CMD,
    REG_ETA,
    REG_LFR,
    REG_ULN,
    SETPOINT_FULL_SCALE,
    STATUS_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)


def _to_signed(value: int) -> int:
    """16-Bit-Registerwert in vorzeichenbehafteten Integer umwandeln."""
    return value - 0x10000 if value >= 0x8000 else value


def slave_kwargs(client: AsyncModbusTcpClient, unit_id: int) -> dict[str, int]:
    """Passendes Schlüsselwort für die Geräteadresse ermitteln.

    pymodbus benannte den Parameter ``slave`` in neueren Versionen in
    ``device_id`` um – hier wird zur Laufzeit der korrekte Name gewählt.
    """
    try:
        params = inspect.signature(client.read_holding_registers).parameters
    except (TypeError, ValueError):
        params = {}
    if "device_id" in params and "slave" not in params:
        return {"device_id": unit_id}
    return {"slave": unit_id}


class HeizstabCoordinator(DataUpdateCoordinator[dict[str, object]]):
    """Pollt Status-/Messregister und schreibt Steuerwort + Sollwert."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        host: str,
        port: int,
        unit_id: int,
        max_power: float,
        freq_at_max_power: float,
        voltage_at_max_power: float,
        timeout: float,
        reconnect_timeout: float,
        scan_interval: int,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name="Heizstab",
            update_interval=timedelta(seconds=scan_interval),
        )
        self.entry = entry
        self._host = host
        self._port = port
        self._unit_id = unit_id
        self.max_power = max_power
        self.freq_at_max_power = freq_at_max_power
        self.voltage_at_max_power = voltage_at_max_power
        # Zykluszeit für Slew-Rate/Glättung. Wird pro Zyklus aus der ECHTEN
        # vergangenen Zeit überschrieben (EMI-Aussetzer dehnen Zyklen stark),
        # damit Vorsteuerung und Glättung unabhängig vom tatsächlichen Takt sind.
        self._scan_interval = float(scan_interval)
        self._dt = float(scan_interval)
        self._last_time: float | None = None
        self._lock = asyncio.Lock()

        # Sollvorgaben der Entities (werden von select/number gesetzt).
        self.target_mode: str = MODE_OFF
        self.target_power: float = 0.0
        # Aktueller Frequenz-Sollwert der Vorsteuerung (Register 0..1000).
        self._control_reg: float = 0.0
        # Geglättete Ist-Leistung (gleitender Mittelwert); None = noch kein Wert.
        self._power_ema: float | None = None
        # Zwischengespeicherter Status (ETA) + Ausgangsfrequenz – nur alle
        # STATUS_INTERVAL Sekunden neu gelesen (steuerungsunkritisch).
        self._eta: int = 0
        self._frequency: float = 0.0
        self._last_status_time: float | None = None

        try:
            self._client = AsyncModbusTcpClient(
                host,
                port=port,
                timeout=timeout,
                retries=2,
                reconnect_delay=max(reconnect_timeout, 0.1),
                reconnect_delay_max=max(reconnect_timeout, 0.1),
            )
        except TypeError:
            # Ältere/neuere pymodbus-Version mit anderer Signatur
            self._client = AsyncModbusTcpClient(host, port=port, timeout=timeout)
        self._slave = slave_kwargs(self._client, unit_id)

    # --- Lebenszyklus ------------------------------------------------------
    async def async_shutdown(self) -> None:
        """Verbindung beim Entladen schließen."""
        await super().async_shutdown()
        self._client.close()

    async def _ensure_connected(self) -> None:
        if not self._client.connected:
            await self._client.connect()
        if not self._client.connected:
            raise UpdateFailed(
                f"Keine Verbindung zum Frequenzumrichter {self._host}:{self._port}"
            )

    # --- Low-Level Modbus --------------------------------------------------
    async def _read(self, address: int, count: int) -> list[int]:
        result = await self._client.read_holding_registers(
            address, count=count, **self._slave
        )
        if result.isError():
            raise UpdateFailed(f"Modbus-Lesefehler ab Register {address}: {result}")
        if len(result.registers) < count:
            raise UpdateFailed(
                f"Modbus-Kurzantwort ab Register {address}: "
                f"{len(result.registers)} statt {count} Register"
            )
        return result.registers

    async def _write(self, address: int, value: int) -> None:
        result = await self._client.write_register(
            address, int(value), **self._slave
        )
        if result.isError():
            _LOGGER.warning(
                "Modbus-Schreibfehler Register %s = %s: %s", address, value, result
            )

    # --- Poll-Zyklus -------------------------------------------------------
    async def _async_update_data(self) -> dict[str, object]:
        async with self._lock:
            # Echte vergangene Zeit seit dem letzten Zyklus messen (auf
            # [0,5 s .. 1,5 x Abtastintervall] begrenzt). So rechnen Slew und
            # Glättung mit der realen Zeit – robust gegen EMI-bedingt
            # gedehnte/ausgefallene Zyklen.
            now = time.monotonic()
            # Obergrenze = 1,5x Abtastintervall: ein EMI-gedehnter Zyklus wird
            # so behandelt, als wäre nur knapp ein Intervall vergangen -> kein
            # plötzlicher Riesen-Regelschritt (Slew) nach einem Aussetzer.
            max_dt = max(3.0, 1.5 * self._scan_interval)
            if self._last_time is None:
                self._dt = self._scan_interval
            else:
                self._dt = min(max_dt, max(0.5, now - self._last_time))
            self._last_time = now

            await self._ensure_connected()

            # Ohne gültigen Status-Cache (erster Zyklus oder nach Fehler-Reset)
            # den Status VOR der Steuerung lesen – sonst würde mit ETA=0
            # (Initialwert) bzw. dem alten Fault-Bit gesteuert.
            if self._last_status_time is None:
                await self._read_status(now)

            # Steuerung in JEDEM Zyklus schreiben (mit zwischengespeichertem
            # ETA) -> der FU-Watchdog (TTO 30 s) wird im 5-s-Takt gefüttert,
            # auch wenn die folgenden Messwert-Lesungen bei Störungen hängen.
            await self._write_control(self._eta)

            # Statuswort (ETA) + Ausgangsfrequenz nur im langsamen Takt lesen –
            # steuerungsunkritisch, spart Modbus-Last. Frisch gelesenes ETA gilt
            # für die Anzeige dieses Zyklus und die Steuerung des nächsten.
            if (now - self._last_status_time) >= STATUS_INTERVAL:
                await self._read_status(now)

            # Regelungsrelevante Messwerte jeden Zyklus: 3207 ULN, 3208 UOP, 3209 THD.
            volt_blk = await self._read(REG_ULN, 3)

            data = self._parse(volt_blk)

            _LOGGER.debug(
                "Messwerte gelesen: P_ist=%sW U_Heiz=%sV U_Netz=%sV "
                "f=%sHz f_soll=%sHz Therm=%s%% bereit=%s heizt=%s stoer=%s",
                data["actual_power"],
                data["heater_voltage"],
                data["mains_voltage"],
                data["frequency"],
                data["setpoint_hz"],
                data["thermal_state"],
                data["ready"],
                data["heating"],
                data["fault"],
            )
            return data

    async def _read_status(self, now: float) -> None:
        """Statuswort (ETA) + Ausgangsfrequenz lesen und cachen."""
        status_blk = await self._read(REG_ETA, 2)  # 3201 ETA, 3202 RFR
        self._eta = status_blk[0]
        self._frequency = _to_signed(status_blk[1]) / 10.0
        self._last_status_time = now

    def _parse(self, volt_blk: list[int]) -> dict[str, object]:
        eta = self._eta
        heater_voltage = float(volt_blk[1])  # UOP (3208), 1 V

        # Ist-Leistung aus der Heizstabspannung (ohmsch: P = Pmax * (U/Umax)^2).
        # Der FU liefert Strom (LCR) und Leistung (OPR) bei diesem Aufbau nicht.
        if self.voltage_at_max_power > 0:
            ratio = heater_voltage / self.voltage_at_max_power
            raw_power = self.max_power * ratio * ratio
        else:
            raw_power = 0.0

        # Glättung: das Quadrieren der schwankenden Spannung verstärkt Rauschen.
        # Exponentiell gleitender Mittelwert dämpft Anzeige und Regler-Rückführung.
        if self._power_ema is None:
            self._power_ema = raw_power
        elif POWER_SMOOTHING_TAU > 0:
            alpha = 1.0 - math.exp(-self._dt / POWER_SMOOTHING_TAU)
            self._power_ema += alpha * (raw_power - self._power_ema)
        else:
            self._power_ema = raw_power
        actual_power = round(self._power_ema)

        return {
            "eta": eta,
            "ready": bool(eta & ETA_READY),
            "switched_on": bool(eta & ETA_SWITCHED_ON),
            "heating": bool(eta & ETA_OP_ENABLED),
            "fault": bool(eta & ETA_FAULT),
            "switch_on_inhibit": bool(eta & ETA_SWITCH_ON_INHIBIT),
            "frequency": self._frequency,                      # Hz (gecacht, RFR)
            "mains_voltage": volt_blk[0] / 10.0,               # V (ULN)
            "heater_voltage": heater_voltage,                  # V (UOP)
            "thermal_state": float(volt_blk[2]),               # % (THD)
            "actual_power": actual_power,                       # W (aus Spannung)
            "setpoint_hz": self._control_reg / 10.0,           # Hz (kommandiert)
        }

    # --- Steuerlogik (CiA402-Zustandsmaschine) -----------------------------
    def _compute_command(self, eta: int) -> tuple[int, int]:
        """Steuerwort + Frequenz-Sollwert per VORSTEUERUNG (open-loop).

        reg = sqrt(P/Pmax) * f_max * 10, weil Leistung ~ U^2 ~ Register^2.
        Bewusst OHNE Rückführung: Die Spannungsmessung kommt über die
        EMI-gestörte Modbus-Strecke verfälscht/verzögert an, sodass jede echte
        Regelung aufschwingt. Genauigkeit über f_max kalibrieren; im
        Automatikbetrieb regelt Node-RED auf das Smart-Meter-Signal nach.
        """
        # Aus oder keine Leistung gefordert -> Stopp, Vorsteuerung zurücksetzen.
        if self.target_mode == MODE_OFF or self.target_power <= 0:
            self._control_reg = 0.0
            return CMD_SHUTDOWN, 0

        # Störung -> sicher stoppen.
        if eta & ETA_FAULT:
            return CMD_SHUTDOWN, 0

        # Vorsteuerung: Register direkt aus dem Sollwert (Wurzel-Kennlinie).
        if self.max_power > 0:
            ratio = max(0.0, min(1.0, self.target_power / self.max_power))
        else:
            ratio = 0.0
        desired = math.sqrt(ratio) * self.freq_at_max_power * 10.0

        # Sanftes Nachführen (Slew-Rate); die FU-Rampe glättet zusätzlich.
        max_step = CONTROL_MAX_RATE * self._dt
        self._control_reg = max(
            self._control_reg - max_step,
            min(self._control_reg + max_step, desired),
        )
        self._control_reg = max(0.0, min(float(SETPOINT_FULL_SCALE), self._control_reg))
        setpoint = round(self._control_reg)

        # CiA402: erst einschaltbereit (CMD 6), dann Betrieb freigeben (CMD 15).
        if not eta & ETA_READY:
            return CMD_SHUTDOWN, setpoint
        return CMD_RUN, setpoint

    async def _write_control(self, eta: int) -> None:
        cmd, setpoint = self._compute_command(eta)
        _LOGGER.debug(
            "Steuerung: Modus=%s Soll=%sW ETA=0x%04X "
            "(bereit=%d ein=%d heizt=%d stoerung=%d sperre=%d) -> CMD=%d Sollwert=%d",
            self.target_mode,
            self.target_power,
            eta,
            bool(eta & ETA_READY),
            bool(eta & ETA_SWITCHED_ON),
            bool(eta & ETA_OP_ENABLED),
            bool(eta & ETA_FAULT),
            bool(eta & ETA_SWITCH_ON_INHIBIT),
            cmd,
            setpoint,
        )
        await self._write(REG_CMD, cmd)
        await self._write(REG_LFR, setpoint)

    # --- Von Entities aufgerufen ------------------------------------------
    async def async_apply_target(self) -> None:
        """Sollvorgaben sofort an den FU übertragen und Daten aktualisieren."""
        await self.async_request_refresh()

    async def async_reset_fault(self) -> None:
        """Fehler quittieren: Reset-Flanke (128) und anschließend Stopp (6)."""
        async with self._lock:
            await self._ensure_connected()
            await self._write(REG_CMD, CMD_FAULT_RESET)
            await asyncio.sleep(1.0)
            await self._write(REG_CMD, CMD_SHUTDOWN)
            # Status-Cache invalidieren: Der nächste Zyklus liest ETA sofort
            # frisch, statt bis zu STATUS_INTERVAL mit dem alten Fault-Bit
            # weiterzusteuern (Störungs-Sensor bliebe sonst bis zu 30 s "an").
            self._last_status_time = None
        await self.async_request_refresh()
