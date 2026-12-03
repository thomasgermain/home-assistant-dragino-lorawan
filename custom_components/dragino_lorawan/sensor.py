"""Dragino sensors."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, override

from homeassistant.components.lorawan import LoRaWANEntity
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    LIGHT_LUX,
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    UnitOfConductivity,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfLength,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from dragino_lorawan import (
    CPL03LB,
    LDDS75,
    LDS02,
    LHT52,
    LHT65,
    LHT65N,
    LSE01,
    LT22222,
    LWL02,
    ContactDevice,
    DraginoDevice,
)

from . import DraginoConfigEntry
from .coordinator import DraginoCoordinator
from .entity import DraginoEntity, async_setup_entities

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class DraginoSensorDescription(SensorEntityDescription):
    """Describe a measurement exposed by a model."""

    channels: tuple[int, ...]
    value_fn: Callable[[LT22222, int], float | int | None]


SENSORS = (
    DraginoSensorDescription(
        key="voltage",
        channels=(1, 2),
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda device, channel: device.voltages[channel],
    ),
    DraginoSensorDescription(
        key="current",
        channels=(1, 2),
        device_class=SensorDeviceClass.CURRENT,
        native_unit_of_measurement=UnitOfElectricCurrent.MILLIAMPERE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda device, channel: device.currents[channel],
    ),
    DraginoSensorDescription(
        key="digital_count",
        channels=(1, 2),
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda device, channel: device.digital_counts[channel],
    ),
    DraginoSensorDescription(
        key="voltage_count",
        channels=(1,),
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda device, channel: device.voltage_count,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DraginoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create measurement entities for the collection."""
    async_setup_entities(
        hass,
        entry,
        async_add_entities,
        lambda coordinator: [
            DraginoSensor(coordinator, description, channel)
            for description in SENSORS
            for channel in description.channels
        ],
    )

    @callback
    def added(coordinator: DraginoCoordinator) -> None:
        async_add_entities(
            DeviceSensor(coordinator, description) for description in SIGNAL_SENSORS
        )
        if isinstance(
            coordinator.data, (LHT65, LDS02, LWL02, CPL03LB, LDDS75, LHT52, LSE01)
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
        if isinstance(coordinator.data, LHT65):
            async_add_entities(
                LHT65Sensor(coordinator, description) for description in LHT65_SENSORS
            )
            if isinstance(coordinator.data, LHT65N):
                async_add_entities(
                    ModelSensor(coordinator, description)
                    for description in LHT65N_SENSORS
                )

        elif isinstance(coordinator.data, (LDS02, LWL02)):
            async_add_entities(
                ContactSensor(coordinator, description)
                for description in CONTACT_SENSORS
            )
        elif isinstance(coordinator.data, CPL03LB):
            async_add_entities(
                CPL03LBSensor(coordinator, description)
                for description in CPL03LB_SENSORS
            )
        elif isinstance(coordinator.data, LDDS75):
            async_add_entities(
                ModelSensor(coordinator, description) for description in LDDS75_SENSORS
            )
        elif isinstance(coordinator.data, LHT52):
            async_add_entities(
                ModelSensor(coordinator, description) for description in LHT52_SENSORS
            )
        elif isinstance(coordinator.data, LSE01):
            async_add_entities(
                ModelSensor(coordinator, description) for description in LSE01_SENSORS
            )
        elif isinstance(coordinator.data, LT22222):
            async_add_entities([LT22222FirmwareSensor(coordinator)])

    entry.async_on_unload(entry.runtime_data.subscribe_coordinator_added(added))


class DraginoSensor(DraginoEntity, SensorEntity):
    """Represent an LT-22222-L measurement."""

    entity_description: DraginoSensorDescription

    def __init__(
        self,
        coordinator: DraginoCoordinator,
        description: DraginoSensorDescription,
        channel: int,
    ) -> None:
        """Bind a measurement description and channel."""
        super().__init__(coordinator, description, channel)

    @property
    @override
    def native_value(self) -> float | int | None:
        return self.entity_description.value_fn(self.device, self.channel)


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


@dataclass(frozen=True, kw_only=True)
class LHT65SensorDescription(SensorEntityDescription):
    """Describe a value supplied by the LHT65 model."""

    value_fn: Callable[[LHT65], float | int | None]


LHT65_SENSORS = (
    LHT65SensorDescription(
        key="temperature",
        translation_key="temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda device: device.temperature,
    ),
    LHT65SensorDescription(
        key="humidity",
        translation_key="humidity",
        device_class=SensorDeviceClass.HUMIDITY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda device: device.humidity,
    ),
    LHT65SensorDescription(
        key="battery_voltage",
        entity_registry_enabled_default=False,
        entity_category=EntityCategory.DIAGNOSTIC,
        translation_key="battery_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda device: device.battery_voltage,
    ),
    LHT65SensorDescription(
        key="external_temperature",
        translation_key="external_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda device: device.external_temperature,
    ),
    LHT65SensorDescription(
        key="illuminance",
        translation_key="illuminance",
        device_class=SensorDeviceClass.ILLUMINANCE,
        native_unit_of_measurement=LIGHT_LUX,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.illuminance,
    ),
    LHT65SensorDescription(
        key="external_voltage",
        translation_key="external_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.external_voltage,
    ),
    LHT65SensorDescription(
        key="external_count",
        translation_key="external_count",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.external_count,
    ),
)


class LHT65Sensor(LoRaWANEntity[DraginoDevice], SensorEntity):
    """Represent an LHT65 measurement."""

    coordinator: DraginoCoordinator
    entity_description: LHT65SensorDescription

    @property
    @override
    def device_info(self) -> DeviceInfo:
        return self.coordinator.device_info

    @property
    @override
    def native_value(self) -> float | int | None:
        device = self.device
        if TYPE_CHECKING:
            assert isinstance(device, LHT65)
        return self.entity_description.value_fn(device)


@dataclass(frozen=True, kw_only=True)
class ModelSensorDescription[DeviceT: DraginoDevice](SensorEntityDescription):
    """Describe a value supplied by one model."""

    value_fn: Callable[[DeviceT], str | float | int | None]


class ModelSensor[DeviceT: DraginoDevice](LoRaWANEntity[DeviceT], SensorEntity):
    """Represent a model-specific measurement."""

    coordinator: DraginoCoordinator
    entity_description: ModelSensorDescription[DeviceT]

    @property
    @override
    def device_info(self) -> DeviceInfo:
        return self.coordinator.device_info

    @property
    @override
    def native_value(self) -> str | float | int | None:
        return self.entity_description.value_fn(self.device)


LHT65N_SENSORS: tuple[ModelSensorDescription[LHT65N], ...] = (
    ModelSensorDescription(
        key="external_humidity",
        translation_key="external_humidity",
        device_class=SensorDeviceClass.HUMIDITY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.external_humidity,
    ),
    ModelSensorDescription(
        key="firmware_version",
        translation_key="firmware_version",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda device: device.firmware_version,
    ),
)


LDDS75_SENSORS: tuple[ModelSensorDescription[LDDS75], ...] = (
    ModelSensorDescription(
        key="distance",
        translation_key="distance",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.MILLIMETERS,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda device: device.distance,
    ),
    ModelSensorDescription(
        key="battery_voltage",
        translation_key="battery_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.battery_voltage,
    ),
    ModelSensorDescription(
        key="external_temperature",
        translation_key="external_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.temperature,
    ),
)


LHT52_SENSORS: tuple[ModelSensorDescription[LHT52], ...] = (
    ModelSensorDescription(
        key="temperature",
        translation_key="temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda device: device.temperature,
    ),
    ModelSensorDescription(
        key="humidity",
        translation_key="humidity",
        device_class=SensorDeviceClass.HUMIDITY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda device: device.humidity,
    ),
    ModelSensorDescription(
        key="external_temperature",
        translation_key="external_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.external_temperature,
    ),
    ModelSensorDescription(
        key="battery_voltage",
        translation_key="battery_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.battery_voltage,
    ),
    ModelSensorDescription(
        key="firmware_version",
        translation_key="firmware_version",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda device: device.firmware_version,
    ),
)

LSE01_SENSORS: tuple[ModelSensorDescription[LSE01], ...] = (
    ModelSensorDescription(
        key="soil_moisture",
        translation_key="soil_moisture",
        device_class=SensorDeviceClass.MOISTURE,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda device: device.soil_moisture,
    ),
    ModelSensorDescription(
        key="soil_temperature",
        translation_key="soil_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda device: device.soil_temperature,
    ),
    ModelSensorDescription(
        key="soil_conductivity",
        translation_key="soil_conductivity",
        device_class=SensorDeviceClass.CONDUCTIVITY,
        native_unit_of_measurement=UnitOfConductivity.MICROSIEMENS_PER_CM,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda device: device.soil_conductivity,
    ),
    ModelSensorDescription(
        key="external_temperature",
        translation_key="external_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.external_temperature,
    ),
    ModelSensorDescription(
        key="battery_voltage",
        translation_key="battery_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.battery_voltage,
    ),
)


@dataclass(frozen=True, kw_only=True)
class ContactSensorDescription(SensorEntityDescription):
    """Describe a door or leak measurement."""

    value_fn: Callable[[ContactDevice], float | int | None]


CONTACT_SENSORS = (
    ContactSensorDescription(
        key="battery_voltage",
        entity_registry_enabled_default=False,
        translation_key="battery_voltage",
        entity_category=EntityCategory.DIAGNOSTIC,
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda device: device.battery_voltage,
    ),
    ContactSensorDescription(
        key="event_count",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        translation_key="event_count",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda device: device.event_count,
    ),
    ContactSensorDescription(
        key="last_duration",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        translation_key="last_duration",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        value_fn=lambda device: device.last_duration,
    ),
)


class ContactSensor(LoRaWANEntity[DraginoDevice], SensorEntity):
    """Represent a door or leak sensor measurement."""

    coordinator: DraginoCoordinator
    entity_description: ContactSensorDescription

    @property
    @override
    def device_info(self) -> DeviceInfo:
        return self.coordinator.device_info

    @property
    @override
    def native_value(self) -> float | int | None:
        device = self.device
        if TYPE_CHECKING:
            assert isinstance(device, ContactDevice)
        return self.entity_description.value_fn(device)


@dataclass(frozen=True, kw_only=True)
class CPL03LBSensorDescription(SensorEntityDescription):
    """Describe a pulse-contact measurement."""

    value_fn: Callable[[CPL03LB], str | float | int | None]


CPL03LB_SENSORS = (
    CPL03LBSensorDescription(
        key="firmware_version",
        translation_key="firmware_version",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda device: device.firmware_version,
    ),
    CPL03LBSensorDescription(
        key="work_mode",
        translation_key="cpl03lb_work_mode",
        device_class=SensorDeviceClass.ENUM,
        options=["cpl01", "cpl03", "interrupt"],
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda device: device.work_mode,
    ),
    CPL03LBSensorDescription(
        key="battery_voltage",
        translation_key="battery_voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.battery_voltage,
    ),
    CPL03LBSensorDescription(
        key="last_duration",
        translation_key="last_duration",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda device: device.last_duration,
    ),
    *(
        CPL03LBSensorDescription(
            key=key,
            translation_key=key,
            state_class=SensorStateClass.TOTAL_INCREASING,
            entity_category=EntityCategory.DIAGNOSTIC,
            entity_registry_enabled_default=False,
            value_fn=value_fn,
        )
        for key, value_fn in (
            ("pulse_count", lambda device: device.pulse_count),
            ("pa8_count", lambda device: device.pa8_count),
            ("pa4_count", lambda device: device.pa4_count),
            ("pb15_count", lambda device: device.pb15_count),
        )
    ),
)


class CPL03LBSensor(LoRaWANEntity[CPL03LB], SensorEntity):
    """Represent a CPL03-LB measurement."""

    coordinator: DraginoCoordinator
    entity_description: CPL03LBSensorDescription

    @property
    @override
    def device_info(self) -> DeviceInfo:
        return self.coordinator.device_info

    @property
    @override
    def native_value(self) -> str | float | int | None:
        return self.entity_description.value_fn(self.device)

    @property
    @override
    def state_class(self) -> SensorStateClass | None:
        """Do not treat interval pulse counts (CMOD=PART) as cumulative totals."""
        if (
            self.entity_description.state_class == SensorStateClass.TOTAL_INCREASING
            and self.device.counts_are_cumulative is not True
        ):
            return None
        return self.entity_description.state_class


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


class LT22222FirmwareSensor(LoRaWANEntity[LT22222], SensorEntity):
    """Represent the LT-22222-L firmware version."""

    coordinator: DraginoCoordinator
    entity_description = SensorEntityDescription(
        key="firmware_version",
        translation_key="firmware_version",
        entity_category=EntityCategory.DIAGNOSTIC,
    )

    def __init__(self, coordinator: DraginoCoordinator) -> None:
        """Bind the firmware description."""
        super().__init__(coordinator, self.entity_description)

    @property
    @override
    def device_info(self) -> DeviceInfo:
        return self.coordinator.device_info

    @property
    @override
    def native_value(self) -> str | None:
        return self.device.firmware_version
