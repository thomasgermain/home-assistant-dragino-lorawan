"""LDS02 measurements and door-mode application controls."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import EntityCategory, UnitOfElectricPotential, UnitOfTime

from dragino_lorawan import LDS02

from ..model_entities import (
    BinarySpec,
    ButtonSpec,
    NumberSpec,
    SensorSpec,
    SwitchSpec,
    observed_mode_in,
)

DEVICE_TYPE = LDS02
_DOOR_MODE = observed_mode_in(lambda d: d.work_mode, "door")
_COMBINED_MODE = observed_mode_in(lambda d: d.work_mode, "combined")
SPECS = (
    BinarySpec[LDS02](
        key="contact",
        name="Door",
        translation_key="door",
        device_class=BinarySensorDeviceClass.DOOR,
        value=lambda d: d.active,
    ),
    BinarySpec[LDS02](
        key="alarm",
        name="Door open alarm",
        translation_key="door_open_alarm",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value=lambda d: d.alarm,
    ),
    BinarySpec[LDS02](
        key="moisture",
        name="Moisture",
        translation_key="moisture",
        device_class=BinarySensorDeviceClass.MOISTURE,
        value=lambda d: d.water_leak,
        supported=_COMBINED_MODE,
        entity_registry_enabled_default=False,
    ),
    SensorSpec[LDS02](
        key="battery_voltage",
        name="Battery voltage",
        translation_key="battery_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        suggested_display_precision=2,
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda d: d.battery_voltage,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorSpec[LDS02](
        key="event_count",
        name="Event count",
        translation_key="event_count",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value=lambda d: d.event_count,
        supported=_DOOR_MODE,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    SensorSpec[LDS02](
        key="last_duration",
        name="Last event duration",
        translation_key="last_duration",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        value=lambda d: d.last_duration,
        supported=_DOOR_MODE,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    SensorSpec[LDS02](
        key="work_mode",
        name="Work mode",
        translation_key="work_mode",
        value=lambda d: d.work_mode,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    SensorSpec[LDS02](
        key="edc_count_mode",
        name="EDC count selector",
        translation_key="edc_count_mode",
        value=lambda d: d.edc_count_mode,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    SensorSpec[LDS02](
        key="edc_count",
        name="EDC count",
        translation_key="edc_count",
        value=lambda d: d.edc_count,
    ),
    BinarySpec[LDS02](
        key="supports_edc",
        name="EDC firmware support",
        translation_key="supports_edc",
        value=lambda d: d.supports_edc,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    NumberSpec[LDS02](
        key="reporting_interval",
        name="Reporting interval",
        translation_key="reporting_interval",
        command=lambda d, v: d.async_set_reporting_interval(v),
        native_min_value=1,
        native_max_value=0xFFFFFF,
        native_step=1,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        entity_category=EntityCategory.CONFIG,
    ),
    NumberSpec[LDS02](
        key="open_timeout_alarm",
        name="Open door timeout alarm",
        translation_key="open_timeout_alarm",
        command=lambda d, v: d.async_set_open_timeout_alarm(v),
        supported=lambda d: d.work_mode == "door",
        native_min_value=0,
        native_max_value=0xFFFF,
        native_step=1,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        entity_category=EntityCategory.CONFIG,
    ),
    SwitchSpec[LDS02](
        key="event_reporting",
        name="Event reporting",
        translation_key="event_reporting",
        command=lambda d, v: d.async_set_event_reporting(v),
        supported=lambda d: d.work_mode == "door",
        entity_category=EntityCategory.CONFIG,
    ),
    ButtonSpec[LDS02](
        key="request_reset",
        name="Request reset",
        translation_key="request_reset",
        command=lambda d: d.async_reset_count(),
        supported=lambda d: d.work_mode == "door",
        entity_category=EntityCategory.CONFIG,
    ),
)
