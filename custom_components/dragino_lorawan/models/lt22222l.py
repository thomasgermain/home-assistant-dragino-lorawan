"""LT22222-L measurements, diagnostics and safely independent commands."""

from collections.abc import Callable

from homeassistant.components.number import NumberMode
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import (
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfTime,
)
import voluptuous as vol

from dragino_lorawan import LT22222L

from ..model_entities import (
    ActionSpec,
    BinarySpec,
    ButtonSpec,
    NumberSpec,
    OutputSpec,
    SelectSpec,
    SensorSpec,
    SwitchSpec,
    observed_mode_in,
    strict_boolean,
    strict_integer,
)

DEVICE_TYPE = LT22222L


def _modes(*modes: int) -> Callable[[LT22222L], bool]:
    return observed_mode_in(lambda d: d.mode, *modes)


def _input_edge(value: object) -> int:
    """Translate the action selector's named edge into the library enum."""
    if isinstance(value, str):
        try:
            return {"falling": 0, "rising": 1, "both": 2}[value]
        except KeyError as err:
            raise vol.Invalid("Edge must be falling, rising, or both") from err
    return strict_integer(0, 2)(value)


_MODES = {
    "analog_digital_inputs": 1,
    "dual_digital_count": 2,
    "digital_count_current": 3,
    "digital_voltage_count": 4,
    "analog_digital_count": 5,
}

_DIGITAL_TRIGGERS = {
    "disabled": (False, False),
    "di1": (True, False),
    "di2": (False, True),
    "both": (True, True),
}

SPECS = (
    SensorSpec(
        key="voltage_1",
        translation_key="voltage",
        translation_placeholders={"channel": "1"},
        name="Voltage 1",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda d: d.voltages[1],
        supported=_modes(1, 5),
    ),
    SensorSpec(
        key="voltage_2",
        translation_key="voltage",
        translation_placeholders={"channel": "2"},
        name="Voltage 2",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda d: d.voltages[2],
        supported=_modes(1, 5),
    ),
    SensorSpec(
        key="current_1",
        translation_key="current",
        translation_placeholders={"channel": "1"},
        name="Current 1",
        device_class=SensorDeviceClass.CURRENT,
        native_unit_of_measurement=UnitOfElectricCurrent.MILLIAMPERE,
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda d: d.currents[1],
        supported=_modes(1, 3, 5),
    ),
    SensorSpec(
        key="current_2",
        translation_key="current",
        translation_placeholders={"channel": "2"},
        name="Current 2",
        device_class=SensorDeviceClass.CURRENT,
        native_unit_of_measurement=UnitOfElectricCurrent.MILLIAMPERE,
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda d: d.currents[2],
        supported=_modes(1, 3),
    ),
    SensorSpec(
        key="digital_count_1",
        translation_key="digital_count",
        translation_placeholders={"channel": "1"},
        name="Digital count 1",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value=lambda d: d.digital_counts[1],
        supported=_modes(2, 3, 4, 5),
    ),
    SensorSpec(
        key="digital_count_2",
        translation_key="digital_count",
        translation_placeholders={"channel": "2"},
        name="Digital count 2",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value=lambda d: d.digital_counts[2],
        supported=_modes(2),
    ),
    SensorSpec(
        key="voltage_count_1",
        translation_key="voltage_count",
        translation_placeholders={"channel": "1"},
        name="Voltage count 1",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value=lambda d: d.voltage_count,
        supported=_modes(4),
    ),
    BinarySpec(
        key="digital_input_1",
        translation_key="digital_input",
        translation_placeholders={"channel": "1"},
        name="Digital input 1",
        value=lambda d: d.digital_inputs[1],
        supported=_modes(1),
    ),
    BinarySpec(
        key="digital_input_2",
        translation_key="digital_input",
        translation_placeholders={"channel": "2"},
        name="Digital input 2",
        value=lambda d: d.digital_inputs[2],
        supported=_modes(1),
    ),
    OutputSpec(
        key="relay_1",
        translation_key="relay",
        translation_placeholders={"channel": "1"},
        name="Relay 1",
        value=lambda d: d.relays[1],
        command=lambda d, on: d.async_set_relay(1, on),
    ),
    OutputSpec(
        key="relay_2",
        translation_key="relay",
        translation_placeholders={"channel": "2"},
        name="Relay 2",
        value=lambda d: d.relays[2],
        command=lambda d, on: d.async_set_relay(2, on),
    ),
    OutputSpec(
        key="digital_output_1",
        translation_key="digital_output",
        translation_placeholders={"channel": "1"},
        name="Digital output 1",
        value=lambda d: d.digital_outputs[1],
        command=lambda d, on: d.async_set_digital_output(1, on),
    ),
    OutputSpec(
        key="digital_output_2",
        translation_key="digital_output",
        translation_placeholders={"channel": "2"},
        name="Digital output 2",
        value=lambda d: d.digital_outputs[2],
        command=lambda d, on: d.async_set_digital_output(2, on),
    ),
    SensorSpec(
        key="reported_work_mode",
        translation_key="reported_work_mode",
        name="Reported work mode",
        value=lambda d: d.mode,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorSpec(
        key="firmware_version",
        translation_key="firmware_version",
        name="Firmware version",
        value=lambda d: d.firmware_version,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    SensorSpec(
        key="frequency_band",
        translation_key="frequency_band",
        name="Frequency band",
        value=lambda d: d.frequency_band,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    SensorSpec(
        key="sub_band",
        translation_key="sub_band",
        name="Sub-band",
        value=lambda d: d.sub_band,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    SensorSpec(
        key="analog_trigger_enabled_flags",
        translation_key="analog_trigger_enabled_flags",
        name="Analog trigger enabled flags",
        value=lambda d: d.analog_trigger_enabled_flags,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    SensorSpec(
        key="analog_trigger_occurrence_flags",
        translation_key="analog_trigger_occurrence_flags",
        name="Analog trigger occurrence flags",
        value=lambda d: d.analog_trigger_occurrence_flags,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    SensorSpec(
        key="digital_trigger_enabled_flags",
        translation_key="digital_trigger_enabled_flags",
        name="Digital trigger enabled flags",
        value=lambda d: d.digital_trigger_enabled_flags,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    SensorSpec(
        key="digital_trigger_occurrence_flags",
        translation_key="digital_trigger_occurrence_flags",
        name="Digital trigger occurrence flags",
        value=lambda d: d.digital_trigger_occurrence_flags,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    BinarySpec(
        key="first_after_join",
        translation_key="first_after_join",
        name="First after join",
        value=lambda d: d.first_after_join,
        supported=_modes(2, 3, 4, 5),
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    BinarySpec(
        key="supports_long_latch",
        translation_key="supports_long_latch",
        name="Supports long output latch",
        value=lambda d: d.supports_long_latch,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    BinarySpec(
        key="supports_saved_outputs",
        translation_key="supports_saved_outputs",
        name="Supports saved outputs",
        value=lambda d: d.supports_saved_outputs,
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
        value=lambda d: d.reporting_interval_seconds,
        command=lambda d, v: d.async_set_reporting_interval(v),
    ),
    NumberSpec(
        key="trigger_interval",
        translation_key="trigger_interval",
        name="Trigger interval",
        native_min_value=6,
        native_max_value=0xFFFF,
        native_step=1,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        mode=NumberMode.BOX,
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        command=lambda d, v: d.async_set_trigger_interval(v),
    ),
    NumberSpec(
        key="save_interval",
        translation_key="save_interval",
        name="Flash save interval",
        native_min_value=30,
        native_max_value=0xFFFFFF,
        native_step=1,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        mode=NumberMode.BOX,
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        supported=lambda d: d.supports_saved_outputs is True,
        command=lambda d, v: d.async_set_save_interval(v),
    ),
    NumberSpec(
        key="set_digital_count_1",
        translation_key="set_digital_count_1",
        name="Set digital count 1",
        native_min_value=0,
        native_max_value=0xFFFFFFFF,
        native_step=1,
        mode=NumberMode.BOX,
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value=lambda d: d.digital_counts[1],
        supported=lambda d: d.mode in (2, 3, 4, 5),
        command=lambda d, v: d.async_set_count(1, v),
    ),
    NumberSpec(
        key="set_digital_count_2",
        translation_key="set_digital_count_2",
        name="Set digital count 2",
        native_min_value=0,
        native_max_value=0xFFFFFFFF,
        native_step=1,
        mode=NumberMode.BOX,
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value=lambda d: d.digital_counts[2],
        supported=lambda d: d.mode == 2,
        command=lambda d, v: d.async_set_count(2, v),
    ),
    NumberSpec(
        key="set_voltage_count",
        translation_key="set_voltage_count",
        name="Set voltage count",
        native_min_value=0,
        native_max_value=0xFFFFFFFF,
        native_step=1,
        mode=NumberMode.BOX,
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value=lambda d: d.voltage_count,
        supported=lambda d: d.mode == 4,
        command=lambda d, v: d.async_set_count(3, v),
    ),
    NumberSpec(
        key="set_voltage_count_threshold_above",
        translation_key="set_voltage_count_threshold_above",
        name="Set voltage count threshold above",
        native_min_value=0,
        native_max_value=0xFFFF,
        native_step=1,
        native_unit_of_measurement=UnitOfElectricPotential.MILLIVOLT,
        mode=NumberMode.BOX,
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        supported=lambda d: d.mode == 4,
        command=lambda d, v: d.async_set_voltage_count_threshold(v, True),
    ),
    NumberSpec(
        key="set_voltage_count_threshold_below",
        translation_key="set_voltage_count_threshold_below",
        name="Set voltage count threshold below",
        native_min_value=0,
        native_max_value=0xFFFF,
        native_step=1,
        native_unit_of_measurement=UnitOfElectricPotential.MILLIVOLT,
        mode=NumberMode.BOX,
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        supported=lambda d: d.mode == 4,
        command=lambda d, v: d.async_set_voltage_count_threshold(v, False),
    ),
    SelectSpec(
        key="digital_triggers",
        translation_key="digital_triggers",
        name="Digital trigger inputs",
        options=tuple(_DIGITAL_TRIGGERS),
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value=lambda d: next(
            (
                name
                for name, (di1, di2) in _DIGITAL_TRIGGERS.items()
                if int(di1) | (int(di2) << 1) == d.digital_trigger_enabled_flags
            ),
            None,
        ),
        command=lambda d, v: d.async_set_digital_triggers(*_DIGITAL_TRIGGERS[v]),
    ),
    SelectSpec(
        key="work_mode",
        translation_key="work_mode",
        name="Work mode",
        options=tuple(_MODES),
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value=lambda d: next(
            (name for name, mode in _MODES.items() if mode == d.mode), None
        ),
        command=lambda d, v: d.async_set_work_mode(_MODES[v]),
    ),
    SwitchSpec(
        key="trigger_mode",
        translation_key="trigger_mode",
        name="Supplemental trigger mode",
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
        value=lambda d: d.trigger_mode_enabled,
        command=lambda d, v: d.async_set_trigger_mode(v),
    ),
    ButtonSpec(
        key="request_device_status",
        translation_key="request_device_status",
        name="Request device status",
        entity_category=EntityCategory.CONFIG,
        command=lambda d: d.async_request_device_status(),
    ),
    ButtonSpec(
        key="request_live_data",
        translation_key="request_live_data",
        name="Request live data",
        entity_category=EntityCategory.CONFIG,
        command=lambda d: d.async_request_live_data(),
    ),
    ButtonSpec(
        key="request_trigger_settings",
        translation_key="request_trigger_settings",
        name="Request trigger settings",
        entity_category=EntityCategory.CONFIG,
        command=lambda d: d.async_request_trigger_settings(),
    ),
    ButtonSpec(
        key="clear_counts",
        translation_key="clear_counts",
        name="Clear counts",
        entity_category=EntityCategory.CONFIG,
        command=lambda d: d.async_clear_counts(),
        supported=lambda d: d.mode in (2, 3, 4, 5),
    ),
    ActionSpec[LT22222L](
        name="lt22222l_set_input_trigger",
        schema={
            vol.Required("channel"): vol.All(strict_integer(1, 2), vol.In((1, 2))),
            vol.Required("edge"): _input_edge,
            vol.Required("duration_milliseconds"): strict_integer(0, 0xFFFF),
        },
        command=lambda d, data: d.async_set_input_trigger(
            data["channel"], data["edge"], data["duration_milliseconds"]
        ),
    ),
    ActionSpec[LT22222L](
        name="lt22222l_set_analog_trigger_limits",
        schema={
            vol.Required("current"): strict_boolean,
            vol.Required("low1"): strict_integer(0, 0xFFFF),
            vol.Required("high1"): strict_integer(0, 0xFFFF),
            vol.Required("low2"): strict_integer(0, 0xFFFF),
            vol.Required("high2"): strict_integer(0, 0xFFFF),
        },
        command=lambda d, data: d.async_set_analog_trigger_limits(
            data["current"], data["low1"], data["high1"], data["low2"], data["high2"]
        ),
    ),
    ActionSpec[LT22222L](
        name="lt22222l_set_digital_output_timed",
        schema={
            vol.Required("channel"): vol.All(strict_integer(1, 2), vol.In((1, 2))),
            vol.Required("on"): strict_boolean,
            vol.Required("revert"): strict_boolean,
            vol.Required("milliseconds"): strict_integer(0, 0xFFFFFFFF),
        },
        command=lambda d, data: d.async_set_digital_output_timed(
            data["channel"], data["on"], data["revert"], data["milliseconds"]
        ),
    ),
    ActionSpec[LT22222L](
        name="lt22222l_set_relays_timed",
        schema={
            vol.Required("relay1"): strict_boolean,
            vol.Required("relay2"): strict_boolean,
            vol.Required("revert"): strict_boolean,
            vol.Required("milliseconds"): strict_integer(0, 0xFFFFFFFF),
        },
        command=lambda d, data: d.async_set_relays_timed(
            data["relay1"], data["relay2"], data["revert"], data["milliseconds"]
        ),
    ),
)
