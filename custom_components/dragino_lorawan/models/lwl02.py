"""LWL02 reported mode and non-optimistic application controls."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import EntityCategory, UnitOfElectricPotential, UnitOfTime

from dragino_lorawan import LWL02

from ..model_entities import (
    BinarySpec,
    ButtonSpec,
    NumberSpec,
    SensorSpec,
    SwitchSpec,
    observed_mode_in,
)

DEVICE_TYPE = LWL02
_LEAK_MODE = observed_mode_in(lambda d: d.work_mode, "leak")
_COMBINED_MODE = observed_mode_in(lambda d: d.work_mode, "combined")
SPECS = (
    BinarySpec[LWL02](
        key="moisture",
        name="Moisture",
        translation_key="moisture",
        device_class=BinarySensorDeviceClass.MOISTURE,
        value=lambda d: d.active,
    ),
    BinarySpec[LWL02](
        key="contact",
        name="Door",
        translation_key="door",
        device_class=BinarySensorDeviceClass.DOOR,
        value=lambda d: d.door_open,
        supported=_COMBINED_MODE,
        entity_registry_enabled_default=False,
    ),
    BinarySpec[LWL02](
        key="alarm",
        name="Contact alarm",
        translation_key="contact_alarm",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value=lambda d: d.alarm,
    ),
    SensorSpec[LWL02](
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
    SensorSpec[LWL02](
        key="event_count",
        name="Event count",
        translation_key="event_count",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value=lambda d: d.event_count,
        supported=_LEAK_MODE,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    SensorSpec[LWL02](
        key="last_duration",
        name="Last event duration",
        translation_key="last_duration",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        value=lambda d: d.last_duration,
        supported=_LEAK_MODE,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    SensorSpec[LWL02](
        key="work_mode",
        name="Work mode",
        translation_key="work_mode",
        value=lambda d: d.work_mode,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    NumberSpec[LWL02](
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
    SwitchSpec[LWL02](
        key="event_reporting",
        name="Event reporting",
        translation_key="event_reporting",
        command=lambda d, v: d.async_set_event_reporting(v),
        supported=lambda d: d.work_mode == "leak",
        entity_category=EntityCategory.CONFIG,
    ),
    ButtonSpec[LWL02](
        key="request_reset",
        name="Request reset",
        translation_key="request_reset",
        command=lambda d: d.async_reset_count(),
        entity_category=EntityCategory.CONFIG,
    ),
)
