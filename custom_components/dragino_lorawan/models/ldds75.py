"""LDDS75 measurements, capabilities and write-only application configuration."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import (
    EntityCategory,
    UnitOfElectricPotential,
    UnitOfLength,
    UnitOfTemperature,
    UnitOfTime,
)

from dragino_lorawan import LDDS75

from ..model_entities import BinarySpec, EventSpec, NumberSpec, SensorSpec, Spec

DEVICE_TYPE = LDDS75
SPECS: tuple[Spec[LDDS75], ...] = (
    SensorSpec(
        key="distance",
        translation_key="distance",
        name="Distance",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.MILLIMETERS,
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda device: device.distance,
    ),
    SensorSpec(
        key="external_temperature",
        translation_key="external_temperature",
        name="External temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
        value=lambda device: device.temperature,
    ),
    SensorSpec(
        key="battery_voltage",
        translation_key="battery_voltage",
        name="Battery voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        suggested_display_precision=2,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda device: device.battery_voltage,
    ),
    BinarySpec(
        key="ultrasonic_probe",
        translation_key="ultrasonic_probe",
        name="Ultrasonic probe",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda device: device.sensor_detected,
    ),
    BinarySpec(
        key="supports_extended_payload",
        translation_key="supports_extended_payload",
        name="Supports extended payload",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value=lambda device: device.supports_extended_payload,
    ),
    NumberSpec(
        key="reporting_interval",
        translation_key="reporting_interval",
        name="Reporting interval",
        entity_category=EntityCategory.CONFIG,
        native_min_value=1,
        native_max_value=16777215,
        native_step=1,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        command=lambda device, value: device.async_set_reporting_interval(value),
    ),
    EventSpec(
        key="interrupt",
        translation_key="interrupt",
        name="Interrupt",
        event_types=["triggered"],
        occurred_at=lambda device: device.interrupt_at,
    ),
)
