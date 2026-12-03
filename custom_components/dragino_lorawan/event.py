"""Dragino events."""

from datetime import datetime
from typing import override

from homeassistant.components.event import EventEntity, EventEntityDescription
from homeassistant.components.lorawan import LoRaWANEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from dragino_lorawan import LDDS75, LSE01

from . import DraginoConfigEntry
from .coordinator import DraginoCoordinator

PARALLEL_UPDATES = 0

INTERRUPT = EventEntityDescription(
    key="interrupt",
    translation_key="interrupt",
    event_types=["triggered"],
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DraginoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Dragino events."""

    @callback
    def added(coordinator: DraginoCoordinator) -> None:
        if isinstance(coordinator.data, (LDDS75, LSE01)):
            async_add_entities([InterruptEvent(coordinator, INTERRUPT)])

    entry.async_on_unload(entry.runtime_data.subscribe_coordinator_added(added))


class InterruptEvent(LoRaWANEntity[LDDS75 | LSE01], EventEntity):
    """Fire when the interrupt pin triggers an uplink."""

    coordinator: DraginoCoordinator

    def __init__(
        self, coordinator: DraginoCoordinator, description: EventEntityDescription
    ) -> None:
        """Remember the last interrupt so only new ones fire."""
        super().__init__(coordinator, description)
        self._interrupt_at: datetime | None = self.device.interrupt_at

    @property
    @override
    def device_info(self) -> DeviceInfo:
        return self.coordinator.device_info

    @callback
    @override
    def _handle_coordinator_update(self) -> None:
        interrupt_at = self.device.interrupt_at
        if interrupt_at is not None and interrupt_at != self._interrupt_at:
            self._interrupt_at = interrupt_at
            self._trigger_event("triggered")
        super()._handle_coordinator_update()
