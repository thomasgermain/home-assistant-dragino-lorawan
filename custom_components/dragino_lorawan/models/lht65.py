"""Original LHT65 supplementary entities, without variant protocol assumptions."""

from collections.abc import Callable

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.number import NumberMode
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import (
    LIGHT_LUX,
    PERCENTAGE,
    EntityCategory,
    UnitOfElectricPotential,
    UnitOfTemperature,
    UnitOfTime,
)

from dragino_lorawan import LHT65

from ..model_entities import (
    BinarySpec,
    NumberSpec,
    SelectSpec,
    SensorSpec,
    observed_mode_in,
)

DEVICE_TYPE = LHT65

_MODES = {
    "ds18b20": (1, None),
    "illuminance": (5, None),
    "ds18b20_timestamp": (9, None),
    "interrupt_both_edges": (4, 1),
    "interrupt_falling": (4, 2),
    "interrupt_rising": (4, 3),
    "count_falling": (8, 0),
    "count_rising": (8, 1),
}


def _modes(*modes: int) -> Callable[[LHT65], bool]:
    return observed_mode_in(lambda d: d.external_sensor_mode, *modes)


SPECS = (
    SensorSpec(
        key="temperature",
        translation_key="temperature",
        name="Temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda d: d.temperature,
    ),
    SensorSpec(
        key="humidity",
        translation_key="humidity",
        name="Humidity",
        device_class=SensorDeviceClass.HUMIDITY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda d: d.humidity,
    ),
    SensorSpec(
        key="external_temperature",
        translation_key="external_temperature",
        name="External temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda d: d.external_temperature,
        supported=_modes(1, 9),
    ),
    SensorSpec(
        key="illuminance",
        translation_key="illuminance",
        name="Illuminance",
        device_class=SensorDeviceClass.ILLUMINANCE,
        native_unit_of_measurement=LIGHT_LUX,
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda d: d.illuminance,
        supported=_modes(5),
        entity_registry_enabled_default=False,
    ),
    SensorSpec(
        key="external_voltage",
        translation_key="external_voltage",
        name="External voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda d: d.external_voltage,
        supported=_modes(6),
        entity_registry_enabled_default=False,
    ),
    SensorSpec(
        key="external_count",
        translation_key="external_count",
        name="External count",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value=lambda d: d.external_count,
        supported=_modes(7, 8),
        entity_registry_enabled_default=False,
    ),
    SensorSpec(
        key="battery_voltage",
        translation_key="battery_voltage",
        name="Battery voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        suggested_display_precision=2,
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda d: d.battery_voltage,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorSpec(
        key="reported_external_sensor_mode",
        translation_key="reported_external_sensor_mode",
        name="Reported external sensor mode",
        value=lambda d: d.external_sensor_mode,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorSpec(
        key="reported_battery_status",
        translation_key="reported_battery_status",
        name="Reported battery status",
        value=lambda d: d.reported_battery_status,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    SensorSpec(
        key="device_time_seconds",
        translation_key="device_time_seconds",
        name="Device time seconds",
        value=lambda d: d.device_time_seconds,
        supported=_modes(9),
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    BinarySpec(
        key="external_sensor_disconnected",
        translation_key="external_sensor_disconnected",
        name="External sensor disconnected",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value=lambda d: d.external_sensor_disconnected,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    BinarySpec(
        key="external_input",
        translation_key="external_input",
        name="External input",
        value=lambda d: d.external_input,
        supported=_modes(4),
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    BinarySpec(
        key="external_interrupt",
        translation_key="external_interrupt",
        name="External interrupt",
        value=lambda d: d.external_interrupt,
        supported=_modes(4),
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    BinarySpec(
        key="time_sync_succeeded",
        translation_key="time_sync_succeeded",
        name="Time synchronization succeeded",
        value=lambda d: d.time_sync_succeeded,
        supported=_modes(9),
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    BinarySpec(
        key="time_sync_requested",
        translation_key="time_sync_requested",
        name="Time synchronization requested",
        value=lambda d: d.time_sync_requested,
        supported=_modes(9),
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    BinarySpec(
        key="supports_external_modes",
        translation_key="supports_external_modes",
        name="Supports external modes",
        value=lambda d: d.supports_external_modes,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    BinarySpec(
        key="supports_extended_external_modes",
        translation_key="supports_extended_external_modes",
        name="Supports extended external modes",
        value=lambda d: d.supports_extended_external_modes,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    NumberSpec(
        key="reporting_interval",
        translation_key="reporting_interval",
        name="Reporting interval",
        native_min_value=1,
        native_max_value=0xFFFFFF,
        native_step=1,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        mode=NumberMode.BOX,
        entity_category=EntityCategory.CONFIG,
        command=lambda d, v: d.async_set_reporting_interval(v),
    ),
    NumberSpec(
        key="set_adc_mode_power_duration",
        translation_key="set_adc_mode_power_duration",
        name="Set ADC mode power duration",
        native_min_value=0,
        native_max_value=0xFFFF,
        native_step=1,
        native_unit_of_measurement=UnitOfTime.MILLISECONDS,
        mode=NumberMode.BOX,
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        supported=lambda d: d.supports_external_modes is True,
        command=lambda d, v: d.async_set_external_sensor_mode(6, v),
    ),
    NumberSpec(
        key="set_external_count",
        translation_key="set_external_count",
        name="Set external count",
        native_min_value=0,
        native_max_value=0xFFFF,
        native_step=1,
        mode=NumberMode.BOX,
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value=lambda d: d.external_count if d.external_sensor_mode == 7 else None,
        supported=lambda d: d.external_sensor_mode == 7,
        command=lambda d, v: d.async_set_count(v),
    ),
    SelectSpec(
        key="external_sensor_mode",
        translation_key="external_sensor_mode",
        name="External sensor mode",
        options=tuple(_MODES),
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value=lambda d: next(
            (
                name
                for name, (mode, parameter) in _MODES.items()
                if mode == d.external_sensor_mode and parameter is None
            ),
            None,
        ),
        command=lambda d, v: d.async_set_external_sensor_mode(*_MODES[v]),
    ),
)
