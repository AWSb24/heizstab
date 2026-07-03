"""Konstanten für die Heizstab-Integration (Schneider ATV320 via Modbus TCP)."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "heizstab"

# --- Konfigurations-Schlüssel ---------------------------------------------
CONF_UNIT_ID: Final = "unit_id"
CONF_MAX_POWER: Final = "max_power"
CONF_TIMEOUT: Final = "timeout"
CONF_RECONNECT_TIMEOUT: Final = "reconnect_timeout"
CONF_FREQ_AT_MAX_POWER: Final = "freq_at_max_power"
CONF_VOLTAGE_AT_MAX_POWER: Final = "voltage_at_max_power"

# --- Standardwerte (aus Bestand: Node-RED-Flow + FU Einstellungen) --------
DEFAULT_NAME: Final = "Heizstab"
DEFAULT_PORT: Final = 502
DEFAULT_UNIT_ID: Final = 1
DEFAULT_MAX_POWER: Final = 6000          # W – Maximalleistung des Heizstabs
DEFAULT_TIMEOUT: Final = 5               # s – Antwort-Timeout pro Anfrage (nicht
                                         #     verwechseln mit FU-Watchdog TTO=30 s);
                                         #     kurz halten, damit langsame Antworten
                                         #     den Abfragezyklus nicht blockieren
DEFAULT_RECONNECT_TIMEOUT: Final = 2     # s (Node-RED reconnectTimeout 2000 ms)
DEFAULT_SCAN_INTERVAL: Final = 5         # s – regelungsrelevant (Spannung + Schreiben)
# Statuswort (ETA) + Ausgangsfrequenz nur in diesem (längeren) Takt lesen –
# für die Vorsteuerung unkritisch, spart Modbus-Last auf der EMI-Strecke.
# Für den FU-Watchdog (TTO 30 s) ist dieser Wert irrelevant: gefüttert wird er
# durch die Schreibzugriffe (CMD/LFR), die in jedem Zyklus (scan_interval,
# Standard 5 s) erfolgen. Folge des 30-s-Takts: Status-Sensoren und die
# Fehler-/Starterkennung reagieren bis zu 30 s verzögert.
STATUS_INTERVAL: Final = 30.0            # s

# Absolute Obergrenze des Sollwert-Registers: 1000 = 100,0 Hz.
MAX_FREQUENCY_HZ: Final = 100.0
SETPOINT_FULL_SCALE: Final = 1000        # Registerwert bei 100,0 Hz

# Frequenz (Hz), auf die die Vorsteuer-Wurzelkennlinie skaliert wird
# (reg = sqrt(P/Pmax) * f_max * 10). Bestimmt die Genauigkeit: kalibrieren bis
# eine eingestellte Leistung real (Smart Meter minus Grundlast) passt.
# Formel: f_max_neu = f_max * sqrt(P_soll / P_real).
DEFAULT_FREQ_AT_MAX_POWER: Final = 15.0

# Heizstab-Spannung (UOP, Reg 3208) bei Maximalleistung. Die Ist-Leistung wird
# daraus berechnet: P = Pmax * (U / U_max)^2 (ohmscher Verbraucher). Der FU
# liefert Strom (LCR) und Leistung (OPR) bei diesem Aufbau nicht, daher der
# Umweg über die zuverlässig gelesene Spannung.
DEFAULT_VOLTAGE_AT_MAX_POWER: Final = 350.0

# Closed-Loop-Leistungsregelung (PI-Regler): Der Frequenz-Sollwert wird pro
# Zyklus nachgeführt, bis die gemessene Ist-Leistung der Soll-Leistung
# entspricht. Unabhängig von der (durch die FU-Spannungsanhebung verzerrten)
# Kennlinie. Reglerausgang = Kp*e + Ki*Integral(e), in Register-Einheiten
# (0..1000 = 0..100,0 Hz).
# Steuerung per VORSTEUERUNG (open-loop): reg = sqrt(P/Pmax) * f_max * 10, weil
# Leistung ~ U^2 ~ Register^2 (U folgt dem Register annähernd linear). Bewusst
# OHNE Rückführung, weil die Spannungsmessung über die EMI-gestörte Modbus-
# Strecke verfälscht/verzögert ankommt (Register und gemessene Spannung passen
# zeitlich nicht zusammen) -> jede echte Regelung schwingt auf. Genauigkeit über
# f_max kalibrieren; im Automatikbetrieb regelt Node-RED auf das zuverlässige
# Smart-Meter-Signal (Netzeinspeisung) nach.
CONTROL_MAX_RATE: Final = 6.0     # max. Register-Änderungsrate pro Sekunde (Slew),
                                  # für sanftes Nachführen des Vorsteuer-Sollwerts.
                                  # < FU-Rampe (ACC=22 Reg/s, DEC=50 Reg/s).

# Glättung der (aus U² berechneten, daher verrauschten) Ist-Leistung als
# exponentiell gleitender Mittelwert. Als ZEITKONSTANTE (Sekunden) angegeben,
# damit die Glättung abtastinvariant ist: alpha = 1 - exp(-Intervall / TAU).
# Größer = stärkere Glättung/mehr Trägheit. Gilt für Anzeige UND Regelung.
POWER_SMOOTHING_TAU: Final = 15.0

# --- Modbus-Register (autoritativ aus ATV32_communication_parameters) -----
REG_CMD: Final = 8501        # CMD  – Steuerwort (R/W, BitString16)
REG_LFR: Final = 8502        # LFR  – Frequenz-Sollwert (R/W, 0,1 Hz)
REG_ETA: Final = 3201        # ETA  – Statuswort (R, BitString16)
REG_RFR: Final = 3202        # RFR  – Ausgangsfrequenz (R, 0,1 Hz, signed)
REG_LCR: Final = 3204        # LCR  – Motorstrom (R, 0,1 A)
REG_OTR: Final = 3205        # OTR  – Motor-Drehmoment (R, 0,1 %, signed)
REG_ULN: Final = 3207        # ULN  – Netzspannung (R, 0,1 V)
REG_UOP: Final = 3208        # UOP  – Motor-/Heizstabspannung (R, 1 V)
REG_THD: Final = 3209        # THD  – Thermischer Zustand FU (R, 1 %)
REG_OPR: Final = 3211        # OPR  – Motorleistung (R, 1 % der Nennleistung, signed)

# --- Steuerwort-Werte (CiA402 / DRIVECOM-Profil, CHCF = SEP) --------------
CMD_SHUTDOWN: Final = 6      # 0x0006 – Spannung freigeben + Schnellhalt aus -> einschaltbereit (Stopp)
CMD_RUN: Final = 15          # 0x000F – Betrieb freigeben -> FU läuft
CMD_FAULT_RESET: Final = 128  # 0x0080 – Fehler-Reset (Bit 7, flankengesteuert)

# --- Statuswort-Bits (ETA, CiA402) ----------------------------------------
ETA_READY: Final = 0x0001          # Bit 0 – Einschaltbereit
ETA_SWITCHED_ON: Final = 0x0002    # Bit 1 – Eingeschaltet
ETA_OP_ENABLED: Final = 0x0004     # Bit 2 – Betrieb freigegeben (heizt)
ETA_FAULT: Final = 0x0008          # Bit 3 – Störung
ETA_SWITCH_ON_INHIBIT: Final = 0x0040  # Bit 6 – Einschaltsperre

# --- Betriebsarten ---------------------------------------------------------
MODE_OFF: Final = "aus"
MODE_MANUAL: Final = "manuell"
MODE_AUTO: Final = "automatik"
MODES: Final = [MODE_OFF, MODE_MANUAL, MODE_AUTO]
