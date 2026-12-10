"""DDS45-LB measurements, device status and write-only application configuration."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import (
    EntityCategory,
    UnitOfElectricPotential,
    UnitOfLength,
    UnitOfTemperature,
    UnitOfTime,
)

from dragino_lorawan import DDS45LB

from ..model_entities import (
    BinarySpec,
    ButtonSpec,
    EventSpec,
    NumberSpec,
    SelectSpec,
    SensorSpec,
    Spec,
    SwitchSpec,
)

_INTERRUPT_MODES = {
    "disabled": 0,
    "both_edges": 1,
    "falling_edge": 2,
    "rising_edge": 3,
}

DEVICE_TYPE = DDS45LB
SPECS: tuple[Spec[DDS45LB], ...] = (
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
    SensorSpec(
        key="firmware_version",
        translation_key="firmware_version",
        name="Firmware version",
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda device: device.firmware_version,
    ),
    SensorSpec(
        key="frequency_band",
        translation_key="frequency_band",
        name="Frequency band identifier",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value=lambda device: device.frequency_band,
    ),
    SensorSpec(
        key="sub_band",
        translation_key="sub_band",
        name="Sub-band identifier",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value=lambda device: device.sub_band,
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
    SelectSpec(
        key="interrupt_mode",
        translation_key="interrupt_mode",
        name="Interrupt mode",
        options=tuple(_INTERRUPT_MODES),
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        command=lambda device, option: device.async_set_interrupt_mode(
            _INTERRUPT_MODES[option]
        ),
    ),
    SwitchSpec(
        key="time_sync",
        translation_key="time_sync",
        name="Time synchronization",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        command=lambda device, value: device.async_set_time_sync(value),
    ),
    ButtonSpec(
        key="request_device_status",
        translation_key="request_device_status",
        name="Request device status",
        entity_category=EntityCategory.DIAGNOSTIC,
        command=lambda device: device.async_request_device_status(),
    ),
    EventSpec(
        key="interrupt",
        translation_key="interrupt",
        name="Interrupt",
        event_types=["triggered"],
        occurred_at=lambda device: device.interrupt_at,
    ),
)
