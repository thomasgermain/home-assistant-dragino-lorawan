"""Register the device actions defined by the model catalogs."""

from asyncio import timeout
from collections.abc import Callable
from typing import Any

from homeassistant.components.lorawan import DeviceManager, device_identifier
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from lorawan_connection import ConnectionUnavailable, DownlinkError
import voluptuous as vol

from dragino_lorawan import DraginoDevice

from .const import DOMAIN
from .coordinator import DraginoCoordinator
from .model_entities import ActionSpec
from .models import CATALOGS


def _device_id(value: object) -> str:
    """Require one device from the Home Assistant action target."""
    if isinstance(value, str):
        return value
    if (
        isinstance(value, (list, tuple))
        and len(value) == 1
        and isinstance(value[0], str)
    ):
        return value[0]
    raise vol.Invalid("Select exactly one Dragino device")


def _device_for_action[T: DraginoDevice](
    hass: HomeAssistant,
    manager: DeviceManager[DraginoDevice, DraginoCoordinator],
    config_entry_id: str,
    device_id: str,
    device_type: type[T],
) -> T:
    """Resolve one registered Dragino device and enforce its model."""
    registry = dr.async_get(hass)
    for coordinator in manager.coordinators.values():
        device = coordinator.data
        entry = registry.async_get_device_by_identifier(
            device_identifier(DOMAIN, device), config_entry_id
        )
        if entry is None or entry.id != device_id:
            continue
        if not isinstance(device, device_type):
            raise ServiceValidationError(
                f"This action requires a {device_type.model_name} device"
            )
        return device
    raise ServiceValidationError("The Dragino device is not currently available")


async def _async_run_action[T: DraginoDevice](
    hass: HomeAssistant,
    manager: DeviceManager[DraginoDevice, DraginoCoordinator],
    config_entry_id: str,
    call: ServiceCall,
    device_type: type[T],
    action: ActionSpec[T],
) -> None:
    """Run a validated action with the same bounded queue/error behavior as entities."""
    device = _device_for_action(
        hass, manager, config_entry_id, call.data["device_id"], device_type
    )
    try:
        async with timeout(30):
            await action.command(device, call.data)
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


def async_register_actions(
    hass: HomeAssistant,
    manager: DeviceManager[DraginoDevice, DraginoCoordinator],
    config_entry_id: str,
) -> Callable[[], None]:
    """Register model-defined actions and return their unload callback."""
    actions = [
        (catalog.DEVICE_TYPE, action)
        for catalog in CATALOGS
        for action in catalog.SPECS
        if isinstance(action, ActionSpec)
    ]
    for device_type, action in actions:

        async def handle(
            call: ServiceCall,
            *,
            device_type: type[DraginoDevice] = device_type,
            action: ActionSpec[Any] = action,
        ) -> None:
            await _async_run_action(
                hass, manager, config_entry_id, call, device_type, action
            )

        hass.services.async_register(
            DOMAIN,
            action.name,
            handle,
            schema=vol.Schema({vol.Required("device_id"): _device_id, **action.schema}),
        )

    def unregister() -> None:
        for _, action in actions:
            hass.services.async_remove(DOMAIN, action.name)

    return unregister
