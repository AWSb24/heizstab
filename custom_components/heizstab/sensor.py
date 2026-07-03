"""Sensor-Entities (Messwerte des Frequenzumrichters)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfElectricPotential,
    UnitOfFrequency,
    UnitOfPower,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HeizstabConfigEntry
from .coordinator import HeizstabCoordinator
from .entity import HeizstabEntity


@dataclass(frozen=True, kw_only=True)
class HeizstabSensorDescription(SensorEntityDescription):
    """Beschreibt einen Heizstab-Sensor inkl. Datenzugriff."""

    value_fn: Callable[[dict], float | int | None]


SENSORS: tuple[HeizstabSensorDescription, ...] = (
    HeizstabSensorDescription(
        key="actual_power",
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.get("actual_power"),
    ),
    HeizstabSensorDescription(
        key="heater_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.get("heater_voltage"),
    ),
    HeizstabSensorDescription(
        key="frequency",
        device_class=SensorDeviceClass.FREQUENCY,
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda d: d.get("frequency"),
    ),
    HeizstabSensorDescription(
        key="mains_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.get("mains_voltage"),
    ),
    HeizstabSensorDescription(
        key="setpoint_hz",
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
        device_class=SensorDeviceClass.FREQUENCY,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        suggested_display_precision=1,
        value_fn=lambda d: d.get("setpoint_hz"),
    ),
    HeizstabSensorDescription(
        key="thermal_state",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:thermometer",
        value_fn=lambda d: d.get("thermal_state"),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HeizstabConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        HeizstabSensor(coordinator, description) for description in SENSORS
    )


class HeizstabSensor(HeizstabEntity, SensorEntity):
    """Ein Messwert-Sensor des Frequenzumrichters."""

    entity_description: HeizstabSensorDescription

    def __init__(
        self,
        coordinator: HeizstabCoordinator,
        description: HeizstabSensorDescription,
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float | int | None:
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)
