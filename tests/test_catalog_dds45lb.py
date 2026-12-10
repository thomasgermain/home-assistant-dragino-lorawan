"""DDS45-LB catalog discovery and non-optimistic application commands."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from unittest.mock import patch

from dragino_lorawan import DDS45LB
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from lorawan_connection import DeviceDescriptor, DownlinkError, UplinkEvent
from lorawan_connection.mock import MockConnection
import pytest
from pytest_homeassistant.common import MockConfigEntry


@pytest.fixture
def descriptor() -> DeviceDescriptor:
    """Describe the device using its ChirpStack catalog identity."""
    brand, model = DDS45LB.identifiers["chirpstack"]
    return DeviceDescriptor(
        network_id="network",
        dev_eui="0201010101010101",
        name="Garden",
        stack="chirpstack",
        brand_id=brand,
        model_id=model,
        application_id="app",
        profile_id="profile",
    )


@pytest.fixture
def mock_connection(descriptor: DeviceDescriptor) -> MockConnection:
    """Serve the device from a ChirpStack connection."""
    return MockConnection([descriptor], stack_type="chirpstack")


@pytest.fixture
async def setup_device(
    hass: HomeAssistant,
    connection_entry: MockConfigEntry,
    config_entry: MockConfigEntry,
    entity_registry_enabled_by_default: None,
) -> None:
    """Discover all catalog entities."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()


@pytest.fixture
def catalog_id(
    hass: HomeAssistant, descriptor: DeviceDescriptor
) -> Callable[[str, str], str]:
    """Resolve stable catalog identity independently of translated names."""

    def resolve(platform: str, key: str) -> str:
        entity_id = er.async_get(hass).async_get_entity_id(
            platform, "dragino_lorawan", f"network:{descriptor.dev_eui}:{key}"
        )
        assert entity_id is not None
        return entity_id

    return resolve


@pytest.mark.usefixtures("setup_device")
async def test_catalog_readback(
    hass: HomeAssistant,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
    catalog_id: Callable[[str, str], str],
) -> None:
    """Live and status reports fill readings; configuration stays unknown."""

    def emit(f_port: int, payload: str) -> None:
        mock_connection.emit(
            UplinkEvent(
                descriptor=descriptor,
                received_at=datetime.now(UTC),
                f_port=f_port,
                data=bytes.fromhex(payload),
            )
        )

    emit(2, "0cfc051e000ccc01")
    emit(5, "28011001000cfc")
    await hass.async_block_till_done()
    assert hass.states.get("sensor.garden_distance").state == "1310"
    assert hass.states.get("binary_sensor.garden_ultrasonic_probe").state == "on"
    assert hass.states.get(catalog_id("sensor", "firmware_version")).state == "1.1.0"
    assert hass.states.get(catalog_id("sensor", "frequency_band")).state == "1"
    assert hass.states.get(catalog_id("sensor", "sub_band")).state == "0"
    for platform, key in (
        ("number", "reporting_interval"),
        ("select", "interrupt_mode"),
        ("switch", "time_sync"),
    ):
        assert hass.states.get(catalog_id(platform, key)).state == "unknown"
    emit(2, "0cfc0000000ccc01")
    await hass.async_block_till_done()
    assert hass.states.get("sensor.garden_distance").state == "unknown"


@pytest.mark.usefixtures("setup_device")
@pytest.mark.parametrize(
    ("platform", "service", "entity", "data", "payload"),
    [
        ("number", "set_value", "reporting_interval", {"value": 1200}, "010004b0"),
        (
            "select",
            "select_option",
            "interrupt_mode",
            {"option": "disabled"},
            "06000000",
        ),
        (
            "select",
            "select_option",
            "interrupt_mode",
            {"option": "both_edges"},
            "06000001",
        ),
        (
            "select",
            "select_option",
            "interrupt_mode",
            {"option": "falling_edge"},
            "06000002",
        ),
        (
            "select",
            "select_option",
            "interrupt_mode",
            {"option": "rising_edge"},
            "06000003",
        ),
        ("switch", "turn_on", "time_sync", {}, "2801"),
        ("switch", "turn_off", "time_sync", {}, "2800"),
        ("button", "press", "request_device_status", {}, "2601"),
    ],
)
async def test_commands(
    hass: HomeAssistant,
    mock_connection: MockConnection,
    platform: str,
    service: str,
    entity: str,
    data: dict[str, Any],
    payload: str,
    catalog_id: Callable[[str, str], str],
) -> None:
    """Send model-specific bytes without optimistic configuration state."""
    await hass.services.async_call(
        platform,
        service,
        {"entity_id": catalog_id(platform, entity), **data},
        blocking=True,
    )
    downlink = next(iter(mock_connection.downlinks.values()))
    assert downlink.data.hex() == payload
    assert downlink.f_port == 2
    assert downlink.confirmed is False
    if platform != "button":
        state = hass.states.get(catalog_id(platform, entity))
        assert state.state == "unknown"
        assert state.attributes["readback"] == "write_only"
        assert state.attributes["request_is_confirmation"] is False


@pytest.mark.usefixtures("setup_device")
async def test_command_errors(
    hass: HomeAssistant,
    mock_connection: MockConnection,
    catalog_id: Callable[[str, str], str],
) -> None:
    """Reject invalid input and leave failed requests unconfirmed."""
    for value in (0, 16777216, 1.5):
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                "number",
                "set_value",
                {
                    "entity_id": catalog_id("number", "reporting_interval"),
                    "value": value,
                },
                blocking=True,
            )
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": catalog_id("select", "interrupt_mode"), "option": "pulse"},
            blocking=True,
        )
    assert not mock_connection.downlinks
    with (
        patch.object(
            mock_connection,
            "async_send_downlink",
            side_effect=DownlinkError("Read-only connection"),
        ),
        pytest.raises(HomeAssistantError),
    ):
        await hass.services.async_call(
            "switch",
            "turn_on",
            {"entity_id": catalog_id("switch", "time_sync")},
            blocking=True,
        )
    state = hass.states.get(catalog_id("switch", "time_sync"))
    assert state.state == "unknown"
    assert state.attributes["last_requested"] is None
