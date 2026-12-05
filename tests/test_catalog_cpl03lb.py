"""CPL03-LB catalog readback, mode guards and exact application commands."""

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from dragino_lorawan import CPL03LB
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from lorawan_connection import DeviceDescriptor, UplinkEvent
from lorawan_connection.mock import MockConnection
import pytest
from pytest_homeassistant.common import MockConfigEntry


@pytest.fixture
def descriptor() -> DeviceDescriptor:
    """Describe a CPL03-LB using the library's identity."""
    brand, model = CPL03LB.identifiers["tts"]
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
def mock_connection(descriptor: DeviceDescriptor) -> MockConnection:
    """Provide the device transport."""
    return MockConnection([descriptor], stack_type="tts")


@pytest.fixture
async def setup_device(
    hass: HomeAssistant,
    connection_entry: MockConfigEntry,
    config_entry: MockConfigEntry,
    entity_registry_enabled_by_default: None,
) -> None:
    """Load all catalog entities."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()


def _entity(hass: HomeAssistant, platform: str, key: str) -> str:
    return er.async_get(hass).async_get_entity_id(
        platform, "dragino_lorawan", f"network:0201010101010101:{key}"
    )


@pytest.mark.usefixtures("setup_device")
async def test_reported_fields(
    hass: HomeAssistant,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
) -> None:
    """Partial directional counts are not cumulative and stale modes clear."""
    now = datetime.now(UTC)
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=now,
            f_port=8,
            data=bytes.fromhex("2100000200000300000000"),
        )
    )
    await hass.async_block_till_done()
    forward = hass.states.get(_entity(hass, "sensor", "pa8_to_pa4_count"))
    assert forward.state == "2"
    assert "state_class" not in forward.attributes
    assert hass.states.get(_entity(hass, "sensor", "pa4_to_pa8_count")).state == "3"
    assert (
        hass.states.get(
            _entity(hass, "binary_sensor", "supports_people_counting")
        ).state
        == "unknown"
    )
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=now + timedelta(seconds=1),
            f_port=5,
            data=bytes.fromhex("20011301ff0b45"),
        )
    )
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=now + timedelta(seconds=2),
            f_port=7,
            data=b"\x2a",
        )
    )
    await hass.async_block_till_done()
    assert (
        hass.states.get(
            _entity(hass, "binary_sensor", "supports_people_counting")
        ).state
        == "on"
    )
    assert (
        hass.states.get(_entity(hass, "sensor", "pa8_to_pa4_count")).state
        == "unavailable"
    )
    assert (
        hass.states.get(_entity(hass, "binary_sensor", "pa8_triggered")).state == "on"
    )
    assert (
        hass.states.get(_entity(hass, "binary_sensor", "pa4_triggered")).state == "on"
    )
    assert (
        hass.states.get(_entity(hass, "binary_sensor", "pb15_triggered")).state == "on"
    )


@pytest.mark.usefixtures("setup_device")
@pytest.mark.parametrize(
    ("platform", "service", "key", "data", "payload"),
    [
        ("button", "press", "request_configuration", {}, "2602"),
        ("number", "set_value", "reporting_interval", {"value": 60}, "0100003c"),
        ("number", "set_value", "power_output_duration", {"value": 100}, "070064"),
        ("switch", "turn_on", "time_sync", {}, "2801"),
    ],
)
async def test_commands_preserve_unknown(
    hass: HomeAssistant,
    mock_connection: MockConnection,
    platform: str,
    service: str,
    key: str,
    data: dict[str, int],
    payload: str,
) -> None:
    """Queue commands without manufacturing readback."""
    entity_id = _entity(hass, platform, key)
    await hass.services.async_call(
        platform,
        service,
        {"entity_id": entity_id, **data},
        blocking=True,
    )
    (downlink,) = mock_connection.downlinks.values()
    assert downlink.data.hex() == payload
    assert downlink.f_port == 2
    assert downlink.confirmed is False
    if platform != "button":
        state = hass.states.get(entity_id)
        assert state.state == "unknown"
        assert state.attributes["last_requested"] == data.get("value", True)
        assert state.attributes["request_is_confirmation"] is False


@pytest.mark.usefixtures("setup_device")
async def test_readback_and_mode_guards(
    hass: HomeAssistant,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
) -> None:
    """Only duration is writable; repeated writes preserve the reported selector."""
    now = datetime.now(UTC)
    timeout_id = _entity(hass, "number", "timeout_alarm_seconds")
    monitored_id = _entity(hass, "binary_sensor", "timeout_alarm_monitored_open")
    random_id = _entity(hass, "number", "random_time_offset")
    assert _entity(hass, "switch", "timeout_alarm_monitored_open") is None
    assert hass.states.get(monitored_id).state == "unknown"
    assert hass.states.get(timeout_id).state == "unavailable"
    assert hass.states.get(random_id).state == "unavailable"
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=now,
            f_port=2,
            data=bytes.fromhex("0000000200003c00000000"),
        )
    )
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=now,
            f_port=4,
            data=bytes.fromhex("00003c0001001e01020305"),
        )
    )
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=now,
            f_port=5,
            data=bytes.fromhex("20011401ff0b45"),
        )
    )
    await hass.async_block_till_done()
    assert hass.states.get(timeout_id).state in ("30", "30.0")
    assert hass.states.get(monitored_id).state == "on"
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": timeout_id, "value": 60},
        blocking=True,
    )
    (downlink,) = mock_connection.downlinks.values()
    assert downlink.data.hex() == "a901003c"
    assert hass.states.get(timeout_id).state in ("30", "30.0")
    assert hass.states.get(timeout_id).attributes["last_requested"] == 60
    mock_connection.downlinks.clear()
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": timeout_id, "value": 120},
        blocking=True,
    )
    (downlink,) = mock_connection.downlinks.values()
    assert downlink.data.hex() == "a9010078"
    assert hass.states.get(timeout_id).state in ("30", "30.0")
    assert hass.states.get(timeout_id).attributes["last_requested"] == 120
    assert hass.states.get(monitored_id).state == "on"
    mock_connection.downlinks.clear()
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": random_id, "value": 10},
        blocking=True,
    )
    (downlink,) = mock_connection.downlinks.values()
    assert downlink.data.hex() == "0f0a"
    assert hass.states.get(random_id).state == "unknown"
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=now + timedelta(seconds=1),
            f_port=6,
            data=bytes.fromhex("08000001000002000003"),
        )
    )
    await hass.async_block_till_done()
    mock_connection.downlinks.clear()
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": _entity(hass, "number", "set_pa4_count"), "value": 42},
        blocking=True,
    )
    (downlink,) = mock_connection.downlinks.values()
    assert downlink.data.hex() == "a60200002a"
    assert hass.states.get(_entity(hass, "number", "set_pa4_count")).state in (
        "2",
        "2.0",
    )
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": _entity(hass, "select", "input_mode"), "option": "cpl01"},
        blocking=True,
    )
    with (
        patch.object(mock_connection, "async_send_downlink") as send,
        pytest.raises(ServiceValidationError, match="pending"),
    ):
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": _entity(hass, "number", "set_pa4_count"), "value": 43},
            blocking=True,
        )
    send.assert_not_awaited()
