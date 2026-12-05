"""LHT52 reported diagnostics and validated application commands."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfElectricPotential,
    UnitOfTemperature,
    UnitOfTime,
)

from dragino_lorawan import LHT52

from ..model_entities import BinarySpec, ButtonSpec, NumberSpec, SensorSpec, SwitchSpec

DEVICE_TYPE = LHT52
SPECS: tuple[
    SensorSpec[LHT52]
    | BinarySpec[LHT52]
    | NumberSpec[LHT52]
    | SwitchSpec[LHT52]
    | ButtonSpec[LHT52],
    ...,
] = (
    SensorSpec(
        key="temperature",
        translation_key="temperature",
        name="Temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda device: device.temperature,
    ),
    SensorSpec(
        key="humidity",
        translation_key="humidity",
        name="Humidity",
        device_class=SensorDeviceClass.HUMIDITY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda device: device.humidity,
    ),
    SensorSpec(
        key="external_temperature",
        translation_key="external_temperature",
        name="External temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
        value=lambda device: device.external_temperature,
    ),
    BinarySpec(
        key="external_probe",
        translation_key="external_probe",
        name="External probe",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda device: (
            None
            if device.external_sensor_disconnected is None
            else not device.external_sensor_disconnected
        ),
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
    SensorSpec(
        key="firmware_version",
        translation_key="firmware_version",
        name="Firmware version",
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda device: device.firmware_version,
    ),
    SensorSpec(
        key="external_sensor_type",
        translation_key="external_sensor_type",
        name="External sensor type",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value=lambda device: device.external_sensor_type,
    ),
    SensorSpec(
        key="external_sensor_raw",
        translation_key="external_sensor_raw",
        name="External sensor raw value",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value=lambda device: device.external_sensor_raw,
    ),
    SensorSpec(
        key="device_time_seconds",
        translation_key="device_time_seconds",
        name="Device sampling time",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        value=lambda device: device.device_time_seconds,
    ),
    SensorSpec(
        key="external_sensor_id",
        translation_key="external_sensor_id",
        name="External sensor ID",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value=lambda device: device.external_sensor_id,
    ),
    SensorSpec(
        key="sensor_model",
        translation_key="sensor_model",
        name="Sensor model identifier",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value=lambda device: device.sensor_model,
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
    SwitchSpec(
        key="confirmed_uplinks",
        translation_key="confirmed_uplinks",
        name="Confirmed uplinks",
        entity_category=EntityCategory.CONFIG,
        command=lambda device, enabled: device.async_set_confirmed_uplinks(enabled),
    ),
    ButtonSpec(
        key="request_device_status",
        translation_key="request_device_status",
        name="Request device status",
        entity_category=EntityCategory.DIAGNOSTIC,
        command=lambda device: device.async_request_device_status(),
    ),
    ButtonSpec(
        key="request_external_sensor_id",
        translation_key="request_external_sensor_id",
        name="Request external sensor ID",
        entity_category=EntityCategory.DIAGNOSTIC,
        command=lambda device: device.async_request_external_sensor_id(),
    ),
)
