# Changelog

Alle nennenswerten Änderungen dieses Projekts werden hier dokumentiert.
Format angelehnt an [Keep a Changelog](https://keepachangelog.com/de/1.1.0/),
Versionierung nach [SemVer](https://semver.org/lang/de/).

## [0.1.0] – 2026-06-25

Erste Veröffentlichung.

### Hinzugefügt
- Home-Assistant-Integration (Config Flow) zur Steuerung eines Heizstabs über
  einen Schneider Altivar ATV320 Frequenzumrichter via Modbus TCP.
- Einrichtung: IP-Adresse, Port, Unit-ID, Maximalleistung, Timeout,
  Reconnect-Timeout. Optionen: Abfrageintervall, Frequenz bei Maximalleistung
  (`f_max`, Regelungs-Kalibrierung), Spannung bei Maximalleistung (`U_max`,
  Anzeige-Kalibrierung).
- Entities: Betriebsart (Aus/Manuell/Automatik) als `select`, Soll-Leistung als
  `number`, „Fehler quittieren" als `button`; Sensoren für Ist-Leistung,
  Heizstab-/Netzspannung, Ausgangs-/Soll-Frequenz und thermischen Zustand;
  Status-Binärsensoren (Heizt, Störung, Einschaltbereit, Eingeschaltet,
  Einschaltsperre).
- Leistungsstellung per **Vorsteuerung** (`Register = √(P/Pmax) × f_max × 10`),
  robust gegen die EMI-gestörte Modbus-Rückmeldung – im Automatikbetrieb regelt
  eine externe Automation (Node-RED) auf das Smart-Meter-Signal nach.
- Ist-Leistung aus der Heizstabspannung (`P = Pmax × (U/U_max)²`), da der FU
  bei diesem Aufbau Strom/Motorleistung nicht liefert; geglättet per EMA.
- **Zwei Abtastraten:** regelungsrelevante Werte + Schreibzugriffe alle 5 s,
  Statuswort/Ausgangsfrequenz alle 30 s (reduziert die Modbus-Last).
- CiA402-Steuersequenz (6 → 15 / 128 = Fehler-Reset); FU-Watchdog wird pro
  Zyklus zuerst gefüttert; echte Zeitmessung + Kurzantwort-Guard gegen
  EMI-bedingte Aussetzer.
- Deutsche und englische Übersetzungen.

[0.1.0]: https://github.com/asinteractive/heizstab/releases/tag/v0.1.0
