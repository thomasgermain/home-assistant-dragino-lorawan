"""Typed model entities; commands never stand in for device readback."""

from asyncio import timeout
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
import math
from typing import Any, cast, override

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.components.event import EventEntity, EventEntityDescription
from homeassistant.components.lorawan import LoRaWANEntity
from homeassistant.components.number import NumberEntity, NumberEntityDescription
from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.components.sensor import (
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.restore_state import ExtraStoredData, RestoreEntity
from lorawan_connection import ConnectionUnavailable, DownlinkError
import voluptuous as vol

from dragino_lorawan import DraginoDevice

from .const import DOMAIN
from .coordinator import DraginoCoordinator


def observed_mode_in[T, M](
    mode: Callable[[T], M | None], *modes: M
) -> Callable[[T], bool]:
    """Apply a reading unless the observed mode is known to exclude it.

    An unknown mode keeps the reading available, so it stays unknown rather
    than being hidden before the first live report.
    """
    return lambda device: (observed := mode(device)) is None or observed in modes


def strict_integer(minimum: int, maximum: int) -> Callable[[object], int]:
    """Validate an action integer field, rejecting booleans."""

    def validate(value: object) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise vol.Invalid("Value must be an integer")
        if not minimum <= value <= maximum:
            raise vol.Invalid(f"Value must be between {minimum} and {maximum}")
        return value

    return validate


def strict_boolean(value: object) -> bool:
    """Validate an action boolean field."""
    if not isinstance(value, bool):
        raise vol.Invalid("Value must be a boolean")
    return value


@dataclass(frozen=True, kw_only=True)
class SensorSpec[T: DraginoDevice](SensorEntityDescription):
    """A typed reported measurement or diagnostic."""

    value: Callable[[T], str | float | int | None]
    cumulative: Callable[[T], bool | None] | None = None
    supported: Callable[[T], bool] | None = None


@dataclass(frozen=True, kw_only=True)
class BinarySpec[T: DraginoDevice](BinarySensorEntityDescription):
    """A typed reported boolean, preserving unknown."""

    value: Callable[[T], bool | None]
    supported: Callable[[T], bool] | None = None


@dataclass(frozen=True, kw_only=True)
class NumberSpec[T: DraginoDevice](NumberEntityDescription):
    """A numeric command with optional authoritative readback."""

    command: Callable[[T, int], Awaitable[None]]
    value: Callable[[T], int | float | None] | None = None
    supported: Callable[[T], bool] | None = None


@dataclass(frozen=True, kw_only=True)
class SwitchSpec[T: DraginoDevice](SwitchEntityDescription):
    """A boolean command with optional authoritative readback."""

    command: Callable[[T, bool], Awaitable[None]]
    value: Callable[[T], bool | None] | None = None
    supported: Callable[[T], bool] | None = None


@dataclass(frozen=True, kw_only=True)
class SelectSpec[T: DraginoDevice](SelectEntityDescription):
    """An explicit option mapping; no inferred mode writes."""

    options: tuple[str, ...]
    command: Callable[[T, str], Awaitable[None]]
    value: Callable[[T], str | None] | None = None
    supported: Callable[[T], bool] | None = None


@dataclass(frozen=True, kw_only=True)
class ButtonSpec[T: DraginoDevice](ButtonEntityDescription):
    """A request or explicit reset; no automatic invocation."""

    command: Callable[[T], Awaitable[None]]
    supported: Callable[[T], bool] | None = None


@dataclass(frozen=True, kw_only=True)
class OutputSpec[T: DraginoDevice](SwitchEntityDescription):
    """An output whose command waits for the device acknowledgement."""

    command: Callable[[T, bool], Awaitable[None]]
    value: Callable[[T], bool | None]


@dataclass(frozen=True, kw_only=True)
class EventSpec[T: DraginoDevice](EventEntityDescription):
    """Fire once for each newly reported occurrence."""

    occurred_at: Callable[[T], datetime | None]


@dataclass(frozen=True, kw_only=True)
class ActionSpec[T: DraginoDevice]:
    """A device action for commands whose values must be sent together.

    The schema covers only the command fields; the target device is added
    when the action is registered.
    """

    name: str
    schema: dict[vol.Marker, Callable[[Any], Any]]
    command: Callable[[T, Mapping[str, Any]], Awaitable[None]]


type Spec[T: DraginoDevice] = (
    SensorSpec[T]
    | BinarySpec[T]
    | NumberSpec[T]
    | SwitchSpec[T]
    | SelectSpec[T]
    | ButtonSpec[T]
    | OutputSpec[T]
    | EventSpec[T]
    | ActionSpec[T]
)


class ModelEntity[T: DraginoDevice](LoRaWANEntity[T]):
    """Common identity and typed access to a registered model."""

    coordinator: DraginoCoordinator

    @property
    @override
    def device(self) -> T:
        return cast(T, self.coordinator.data)

    @property
    @override
    def device_info(self) -> DeviceInfo:
        return self.coordinator.device_info

    @property
    @override
    def available(self) -> bool:
        supported: Callable[[T], bool] | None = getattr(
            self.entity_description, "supported", None
        )
        return super().available and (supported is None or supported(self.device))


class ReportedSensor[T: DraginoDevice](ModelEntity[T], SensorEntity):
    """Expose only a library-reported value."""

    entity_description: SensorSpec[T]

    @property
    @override
    def native_value(self) -> str | float | int | None:
        return self.entity_description.value(self.device)

    @property
    @override
    def state_class(self) -> SensorStateClass | None:
        """Partial or unknown counters must not produce cumulative statistics."""
        cumulative = self.entity_description.cumulative
        if cumulative is not None and cumulative(self.device) is not True:
            return None
        return self.entity_description.state_class


class ReportedBinarySensor[T: DraginoDevice](ModelEntity[T], BinarySensorEntity):
    """Expose a reported flag without turning unknown into false."""

    entity_description: BinarySpec[T]

    @property
    @override
    def is_on(self) -> bool | None:
        return self.entity_description.value(self.device)


@dataclass
class RequestedData(ExtraStoredData):
    """Persist the local request separately from reported state."""

    requested: str | int | bool | None

    @override
    def as_dict(self) -> dict[str, Any]:
        return {"requested": self.requested}


class CommandEntity[T: DraginoDevice](ModelEntity[T], RestoreEntity):
    """Bound queue waits and retain explicitly unverified local requests."""

    _requested: str | int | bool | None = None

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "last_requested": self._requested,
            "readback": (
                "reported"
                if not isinstance(self.entity_description, ButtonSpec)
                and self.entity_description.value is not None
                else "write_only"
            ),
            "request_is_confirmation": False,
        }

    @property
    @override
    def extra_restore_state_data(self) -> RequestedData:
        return RequestedData(self._requested)

    @override
    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (stored := await self.async_get_last_extra_data()) is not None:
            requested = stored.as_dict().get("requested")
            if isinstance(requested, (str, int, bool)) or requested is None:
                self._requested = requested

    async def _send(
        self, command: Awaitable[None], requested: str | int | bool | None = None
    ) -> None:
        try:
            async with timeout(30):
                await command
        except TimeoutError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="command_queue_timeout"
            ) from err
        except (ConnectionUnavailable, DownlinkError) as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="command_failed"
            ) from err
        except (ValueError, TypeError, RuntimeError) as err:
            raise ServiceValidationError(str(err)) from err
        self._requested = requested
        self.async_write_ha_state()


class ConfigurationNumber[T: DraginoDevice](CommandEntity[T], NumberEntity):
    """Readback remains unknown for a write-only number after enqueueing."""

    entity_description: NumberSpec[T]

    @property
    @override
    def native_value(self) -> float | int | None:
        value = self.entity_description.value
        return value(self.device) if value is not None else None

    @override
    async def async_set_native_value(self, value: float) -> None:
        if isinstance(value, bool) or not math.isfinite(value) or value % 1:
            raise ServiceValidationError("The value must be a finite whole number")
        if not self.native_min_value <= value <= self.native_max_value:
            raise ServiceValidationError("The value is outside the supported range")
        await self._send(
            self.entity_description.command(self.device, int(value)), int(value)
        )


class ConfigurationSwitch[T: DraginoDevice](CommandEntity[T], SwitchEntity):
    """Readback remains unknown for a write-only switch after enqueueing."""

    entity_description: SwitchSpec[T]

    @property
    @override
    def is_on(self) -> bool | None:
        value = self.entity_description.value
        return value(self.device) if value is not None else None

    @override
    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._send(self.entity_description.command(self.device, True), True)

    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._send(self.entity_description.command(self.device, False), False)


class ConfigurationSelect[T: DraginoDevice](CommandEntity[T], SelectEntity):
    """Reported modes change only after an authoritative uplink."""

    entity_description: SelectSpec[T]

    @property
    @override
    def options(self) -> list[str]:
        return list(self.entity_description.options)

    @property
    @override
    def current_option(self) -> str | None:
        value = self.entity_description.value
        return value(self.device) if value is not None else None

    @override
    async def async_select_option(self, option: str) -> None:
        if option not in self.options:
            raise ServiceValidationError("Unsupported option")
        await self._send(self.entity_description.command(self.device, option), option)


class CommandButton[T: DraginoDevice](CommandEntity[T], ButtonEntity):
    """Queue an explicit request without inventing its response."""

    entity_description: ButtonSpec[T]

    @override
    async def async_press(self) -> None:
        await self._send(self.entity_description.command(self.device))


class AcknowledgedOutput[T: DraginoDevice](ModelEntity[T], SwitchEntity):
    """Wait for the acknowledgement; state follows telemetry only."""

    entity_description: OutputSpec[T]

    @property
    @override
    def is_on(self) -> bool | None:
        return self.entity_description.value(self.device)

    @override
    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._async_set(True)

    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._async_set(False)

    async def _async_set(self, on: bool) -> None:
        try:
            async with timeout(30):
                await self.entity_description.command(self.device, on)
        except TimeoutError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="command_timeout"
            ) from err
        except (ConnectionUnavailable, DownlinkError) as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="command_failed"
            ) from err


class ReportedEvent[T: DraginoDevice](ModelEntity[T], EventEntity):
    """Fire only for occurrences reported after the entity was created."""

    entity_description: EventSpec[T]

    def __init__(self, coordinator: DraginoCoordinator, spec: EventSpec[T]) -> None:
        """Remember the last occurrence so only new ones fire."""
        super().__init__(coordinator, spec)
        self._occurred_at = spec.occurred_at(self.device)

    @callback
    @override
    def _handle_coordinator_update(self) -> None:
        occurred_at = self.entity_description.occurred_at(self.device)
        if occurred_at is not None and occurred_at != self._occurred_at:
            self._occurred_at = occurred_at
            self._trigger_event(self.entity_description.event_types[0])
        super()._handle_coordinator_update()


def create_entities[T: DraginoDevice](
    coordinator: DraginoCoordinator,
    specs: tuple[Spec[T], ...],
    platform: str,
) -> list[ModelEntity[T]]:
    """Create only the requested platform's entities."""
    entities: list[ModelEntity[T]] = []
    for spec in specs:
        if platform == "sensor" and isinstance(spec, SensorSpec):
            entities.append(ReportedSensor(coordinator, spec))
        elif platform == "binary_sensor" and isinstance(spec, BinarySpec):
            entities.append(ReportedBinarySensor(coordinator, spec))
        elif platform == "number" and isinstance(spec, NumberSpec):
            entities.append(ConfigurationNumber(coordinator, spec))
        elif platform == "switch" and isinstance(spec, SwitchSpec):
            entities.append(ConfigurationSwitch(coordinator, spec))
        elif platform == "switch" and isinstance(spec, OutputSpec):
            entities.append(AcknowledgedOutput(coordinator, spec))
        elif platform == "select" and isinstance(spec, SelectSpec):
            entities.append(ConfigurationSelect(coordinator, spec))
        elif platform == "button" and isinstance(spec, ButtonSpec):
            entities.append(CommandButton(coordinator, spec))
        elif platform == "event" and isinstance(spec, EventSpec):
            entities.append(ReportedEvent(coordinator, spec))
    return entities
