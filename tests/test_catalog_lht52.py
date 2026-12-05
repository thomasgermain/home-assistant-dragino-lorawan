"""LHT52 catalog diagnostics and write-only command integration."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from dragino_lorawan import LHT52
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from lorawan_connection import DeviceDescriptor, DownlinkError, UplinkEvent
from lorawan_connection.mock import MockConnection
import pytest
from pytest_homeassistant.common import MockConfigEntry


@pytest.fixture
def descriptor() -> DeviceDescriptor:
    """Describe an LHT52."""
    brand, model = LHT52.identifiers["tts"]
    return DeviceDescriptor(
        network_id="network",
        dev_eui="0201010101010101",
        name="Garden",
        stack="tts",
        brand_id=brand,
        model_id=model,
        application_id="app",
        profile_id="profile",
    )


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
async def test_diagnostic_reports(
    hass: HomeAssistant,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
    catalog_id: Callable[[str, str], str],
) -> None:
    """Separate live, status and ID reports preserve raw unknown-probe semantics."""
    now = datetime.now(UTC)

    async def emit(port: int, payload: str, seconds: int) -> None:
        mock_connection.emit(
            UplinkEvent(
                descriptor=descriptor,
                received_at=now + timedelta(seconds=seconds),
                f_port=port,
                data=bytes.fromhex(payload),
            )
        )
        await hass.async_block_till_done()

    assert (
        hass.states.get(catalog_id("sensor", "external_sensor_id")).state == "unknown"
    )
    await emit(2, "ff9c03e8ff380100000000", 0)
    assert hass.states.get(catalog_id("sensor", "external_sensor_type")).state == "1"
    assert hass.states.get(catalog_id("sensor", "external_sensor_raw")).state == "65336"
    assert hass.states.get(catalog_id("sensor", "device_time_seconds")).state == "0"
    assert hass.states.get("binary_sensor.garden_external_probe").state == "on"
    await emit(5, "090112010b0b3a", 1)
    await emit(4, "288663b20000009f", 2)
    assert hass.states.get(catalog_id("sensor", "sensor_model")).state == "9"
    assert hass.states.get(catalog_id("sensor", "frequency_band")).state == "1"
    assert hass.states.get(catalog_id("sensor", "sub_band")).state == "11"
    assert hass.states.get(catalog_id("sensor", "external_sensor_id")).state == (
        "288663b20000009f"
    )
    assert hass.states.get("sensor.garden_firmware_version").state == "1.1.2"
    await emit(2, "000000007fff0200000000", 3)
    assert hass.states.get(catalog_id("sensor", "external_sensor_type")).state == "2"
    assert hass.states.get(catalog_id("sensor", "external_sensor_raw")).state == "32767"
    assert hass.states.get("binary_sensor.garden_external_probe").state == "unknown"
    assert hass.states.get(catalog_id("sensor", "external_sensor_id")).state == (
        "288663b20000009f"
    )
    assert (
        hass.states.get(catalog_id("number", "reporting_interval")).state == "unknown"
    )
    assert hass.states.get(catalog_id("switch", "confirmed_uplinks")).state == "unknown"


@pytest.mark.usefixtures("setup_device")
@pytest.mark.parametrize(
    ("platform", "service", "entity", "data", "payload"),
    [
        ("number", "set_value", "reporting_interval", {"value": 300}, "0100012c"),
        ("switch", "turn_on", "confirmed_uplinks", {}, "0501"),
        ("switch", "turn_off", "confirmed_uplinks", {}, "0500"),
        ("button", "press", "request_device_status", {}, "2301"),
        ("button", "press", "request_external_sensor_id", {}, "2302"),
    ],
)
async def test_commands(
    hass: HomeAssistant,
    mock_connection: MockConnection,
    platform: str,
    service: str,
    entity: str,
    data: dict[str, int],
    payload: str,
    catalog_id: Callable[[str, str], str],
) -> None:
    """Send model-specific bytes without optimistic number or switch state."""
    await hass.services.async_call(
        platform,
        service,
        {"entity_id": catalog_id(platform, entity), **data},
        blocking=True,
    )
    downlink = next(iter(mock_connection.downlinks.values()))
    assert downlink.data.hex() == payload
    assert downlink.f_port == 1
    assert not downlink.confirmed
    assert (
        hass.states.get(catalog_id("number", "reporting_interval")).state == "unknown"
    )
    assert hass.states.get(catalog_id("switch", "confirmed_uplinks")).state == "unknown"
    if platform != "button":
        state = hass.states.get(catalog_id(platform, entity))
        assert state.attributes["readback"] == "write_only"
        assert state.attributes["last_requested"] == (
            data["value"] if platform == "number" else service == "turn_on"
        )


@pytest.mark.usefixtures("setup_device")
async def test_command_errors(
    hass: HomeAssistant,
    mock_connection: MockConnection,
    catalog_id: Callable[[str, str], str],
) -> None:
    """Reject invalid input and leave failed requests unconfirmed."""
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": catalog_id("number", "reporting_interval"), "value": 1.5},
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
            {"entity_id": catalog_id("switch", "confirmed_uplinks")},
            blocking=True,
        )
    state = hass.states.get(catalog_id("switch", "confirmed_uplinks"))
    assert state.state == "unknown"
    assert state.attributes["last_requested"] is None
