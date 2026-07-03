"""Number-Entity: Soll-Leistung des Heizstabs."""

from __future__ import annotations

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberMode,
    RestoreNumber,
)
from homeassistant.const import UnitOfPower
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HeizstabConfigEntry
from .coordinator import HeizstabCoordinator
from .entity import HeizstabEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HeizstabConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([HeizstabSollLeistung(entry.runtime_data)])


class HeizstabSollLeistung(HeizstabEntity, RestoreNumber):
    """Vorgabe der Soll-Leistung (wird in Manuell/Automatik an den FU übergeben)."""

    _attr_device_class = NumberDeviceClass.POWER
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_native_min_value = 0
    _attr_native_step = 50
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator: HeizstabCoordinator) -> None:
        super().__init__(coordinator, "soll_leistung")
        self._attr_native_max_value = coordinator.max_power

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_number_data()
        if last is not None and last.native_value is not None:
            self.coordinator.target_power = last.native_value
        await self.coordinator.async_apply_target()

    @property
    def available(self) -> bool:
        # Sollwert lässt sich auch setzen, wenn der FU kurzzeitig offline ist.
        return True

    @property
    def native_value(self) -> float:
        return self.coordinator.target_power

    async def async_set_native_value(self, value: float) -> None:
        self.coordinator.target_power = value
        self.async_write_ha_state()
        await self.coordinator.async_apply_target()
