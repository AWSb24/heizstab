"""Button-Entity: Fehler am Frequenzumrichter quittieren."""

from __future__ import annotations

from homeassistant.components.button import ButtonDeviceClass, ButtonEntity
from homeassistant.const import EntityCategory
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
    async_add_entities([HeizstabFehlerReset(entry.runtime_data)])


class HeizstabFehlerReset(HeizstabEntity, ButtonEntity):
    """Quittiert eine Störung (Steuerwort-Reset-Flanke)."""

    _attr_device_class = ButtonDeviceClass.RESTART
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: HeizstabCoordinator) -> None:
        super().__init__(coordinator, "fehler_quittieren")

    async def async_press(self) -> None:
        await self.coordinator.async_reset_fault()
