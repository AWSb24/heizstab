"""Select-Entity: Betriebsart des Heizstabs (Aus / Manuell / Automatik)."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import HeizstabConfigEntry
from .const import MODE_OFF, MODES
from .coordinator import HeizstabCoordinator
from .entity import HeizstabEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HeizstabConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([HeizstabBetriebsart(entry.runtime_data)])


class HeizstabBetriebsart(HeizstabEntity, SelectEntity, RestoreEntity):
    """Betriebsart: Aus (Stopp), Manuell oder Automatik."""

    _attr_options = MODES

    def __init__(self, coordinator: HeizstabCoordinator) -> None:
        super().__init__(coordinator, "betriebsart")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last is not None and last.state in MODES:
            self.coordinator.target_mode = last.state
        await self.coordinator.async_apply_target()

    @property
    def available(self) -> bool:
        # Betriebsart lässt sich auch setzen, wenn der FU kurzzeitig offline ist.
        return True

    @property
    def current_option(self) -> str:
        return self.coordinator.target_mode

    async def async_select_option(self, option: str) -> None:
        if option not in MODES:
            return
        self.coordinator.target_mode = option
        self.async_write_ha_state()
        await self.coordinator.async_apply_target()
