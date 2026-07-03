"""Binary-Sensor-Entities (Statuswort des Frequenzumrichters)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HeizstabConfigEntry
from .coordinator import HeizstabCoordinator
from .entity import HeizstabEntity


@dataclass(frozen=True, kw_only=True)
class HeizstabBinaryDescription(BinarySensorEntityDescription):
    """Beschreibt einen Status-Binärsensor inkl. Datenzugriff."""

    value_fn: Callable[[dict], bool]


BINARY_SENSORS: tuple[HeizstabBinaryDescription, ...] = (
    HeizstabBinaryDescription(
        key="heating",
        device_class=BinarySensorDeviceClass.RUNNING,
        icon="mdi:radiator",
        value_fn=lambda d: bool(d.get("heating")),
    ),
    HeizstabBinaryDescription(
        key="fault",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=lambda d: bool(d.get("fault")),
    ),
    HeizstabBinaryDescription(
        key="ready",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:power-standby",
        value_fn=lambda d: bool(d.get("ready")),
    ),
    HeizstabBinaryDescription(
        key="switched_on",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:power",
        value_fn=lambda d: bool(d.get("switched_on")),
    ),
    HeizstabBinaryDescription(
        key="switch_on_inhibit",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:lock",
        value_fn=lambda d: bool(d.get("switch_on_inhibit")),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HeizstabConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        HeizstabBinarySensor(coordinator, description)
        for description in BINARY_SENSORS
    )


class HeizstabBinarySensor(HeizstabEntity, BinarySensorEntity):
    """Ein Status-Bit aus dem Statuswort ETA."""

    entity_description: HeizstabBinaryDescription

    def __init__(
        self,
        coordinator: HeizstabCoordinator,
        description: HeizstabBinaryDescription,
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)
