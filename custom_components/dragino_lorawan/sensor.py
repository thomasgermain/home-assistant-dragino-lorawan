"""Dragino sensors."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import override

from homeassistant.components.lorawan import LoRaWANEntity
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from dragino_lorawan import (
    CPL03LB,
    DDS45LB,
    LDDS75,
    LDS02,
    LHT52,
    LHT65,
    LHT65N,
    LSE01,
    LWL02,
    DraginoDevice,
)

from . import DraginoConfigEntry
from .catalog import async_setup_catalog
from .coordinator import DraginoCoordinator

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DraginoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create measurement entities for the collection."""
    async_setup_catalog(entry, async_add_entities, "sensor")

    @callback
    def added(coordinator: DraginoCoordinator) -> None:
        async_add_entities(
            DeviceSensor(coordinator, description) for description in SIGNAL_SENSORS
        )
        if isinstance(
            coordinator.data,
            (LHT65, LHT65N, LDS02, LWL02, CPL03LB, LDDS75, DDS45LB, LHT52, LSE01),
        ):
            async_add_entities(
                [
                    DraginoBattery(
                        coordinator,
                        SensorEntityDescription(
                            key="battery",
                            translation_key="battery",
                            device_class=SensorDeviceClass.BATTERY,
                            native_unit_of_measurement=PERCENTAGE,
                            suggested_display_precision=0,
                            state_class=SensorStateClass.MEASUREMENT,
                            entity_category=EntityCategory.DIAGNOSTIC,
                        ),
                    )
                ]
            )

    entry.async_on_unload(entry.runtime_data.subscribe_coordinator_added(added))


@dataclass(frozen=True, kw_only=True)
class DeviceSensorDescription(SensorEntityDescription):
    """Describe a value that is not specific to one model."""

    value_fn: Callable[[DraginoDevice], float | None]


SIGNAL_SENSORS = (
    DeviceSensorDescription(
        key="rssi",
        translation_key="rssi",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.rssi,
    ),
    DeviceSensorDescription(
        key="snr",
        translation_key="snr",
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.snr,
    ),
)


class DeviceSensor(LoRaWANEntity[DraginoDevice], SensorEntity):
    """Represent a value that is not specific to one model."""

    coordinator: DraginoCoordinator
    entity_description: DeviceSensorDescription

    @property
    @override
    def device_info(self) -> DeviceInfo:
        return self.coordinator.device_info

    @property
    @override
    def native_value(self) -> float | None:
        return self.entity_description.value_fn(self.device)


class DraginoBattery(LoRaWANEntity[DraginoDevice], SensorEntity):
    """Represent the device battery percentage."""

    coordinator: DraginoCoordinator

    @property
    @override
    def device_info(self) -> DeviceInfo:
        return self.coordinator.device_info

    @property
    @override
    def native_value(self) -> int | None:
        if (battery_level := self.device.battery_level) is not None:
            return round(battery_level)
        if isinstance(self.device, (LDS02, LWL02)):
            battery_percentage = self.device.battery_percentage
            return round(battery_percentage) if battery_percentage is not None else None
        return None
