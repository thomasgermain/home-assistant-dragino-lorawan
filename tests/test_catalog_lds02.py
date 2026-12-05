"""LDS02 EDC diagnostics and conservative door command entities."""

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from dragino_lorawan import LDS02
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from lorawan_connection import DeviceDescriptor, DownlinkError, UplinkEvent
from lorawan_connection.mock import MockConnection
import pytest
from pytest_homeassistant.common import MockConfigEntry


@pytest.fixture
def descriptor() -> DeviceDescriptor:
    """Describe an LDS02."""
    brand, model = LDS02.identifiers["tts"]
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
async def test_edc_is_not_door_mode(
    hass: HomeAssistant,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
) -> None:
    """An EDC selector is neither a door level nor command-mode confirmation."""
    now = datetime.now(UTC)
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=now,
            f_port=7,
            data=bytes.fromhex("8bd000002a"),
        )
    )
    await hass.async_block_till_done()
    assert hass.states.get(_entity(hass, "sensor", "edc_count")).state == "42"
    assert hass.states.get(_entity(hass, "sensor", "edc_count_mode")).state == "open"
    assert hass.states.get(_entity(hass, "sensor", "work_mode")).state == "unknown"
    assert (
        hass.states.get(_entity(hass, "binary_sensor", "supports_edc")).state
        == "unknown"
    )
    assert hass.states.get(_entity(hass, "switch", "event_reporting")).state == (
        "unavailable"
    )
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=now + timedelta(seconds=1),
            f_port=10,
            data=bytes.fromhex("8bd00100000400000500"),
        )
    )
    await hass.async_block_till_done()
    assert hass.states.get(_entity(hass, "sensor", "work_mode")).state == "door"
    assert (
        hass.states.get(_entity(hass, "switch", "event_reporting")).state == "unknown"
    )
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=now + timedelta(seconds=2),
            f_port=10,
            data=bytes.fromhex("cbd00300000000000000"),
        )
    )
    await hass.async_block_till_done()
    assert hass.states.get(_entity(hass, "switch", "event_reporting")).state == (
        "unavailable"
    )
    assert hass.states.get(_entity(hass, "button", "request_reset")).state == (
        "unavailable"
    )


@pytest.mark.usefixtures("setup_device")
@pytest.mark.parametrize(
    ("platform", "service", "key", "data", "payload", "requested"),
    [
        ("number", "set_value", "reporting_interval", {"value": 60}, "0100003c", 60),
        ("number", "set_value", "open_timeout_alarm", {"value": 30}, "a901001e", 30),
        ("number", "set_value", "open_timeout_alarm", {"value": 0}, "a9000000", 0),
        ("switch", "turn_off", "event_reporting", {}, "a701", False),
        ("button", "press", "request_reset", {}, "a601", None),
    ],
)
async def test_write_only_commands(
    hass: HomeAssistant,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
    platform: str,
    service: str,
    key: str,
    data: dict[str, int],
    payload: str,
    requested: int | bool | None,
) -> None:
    """Queue exact bytes without altering settings, counters or durations."""
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=datetime.now(UTC),
            f_port=10,
            data=bytes.fromhex("8bd00100000400000500"),
        )
    )
    await hass.async_block_till_done()
    entity_id = _entity(hass, platform, key)
    await hass.services.async_call(
        platform,
        service,
        {"entity_id": entity_id, **data},
        blocking=True,
    )
    (downlink,) = mock_connection.downlinks.values()
    assert downlink.data.hex() == payload
    assert downlink.f_port == 1
    assert downlink.confirmed is False
    assert hass.states.get("sensor.garden_event_count").state == "4"
    assert hass.states.get("sensor.garden_last_event_duration").state == "5"
    if platform != "button":
        state = hass.states.get(entity_id)
        assert state.state == "unknown"
        assert state.attributes["last_requested"] == requested
        assert state.attributes["readback"] == "write_only"


@pytest.mark.usefixtures("setup_device")
async def test_failed_interval_request(
    hass: HomeAssistant,
    mock_connection: MockConnection,
) -> None:
    """Transport failures do not become requested or reported values."""
    entity_id = _entity(hass, "number", "reporting_interval")
    with (
        patch.object(
            mock_connection,
            "async_send_downlink",
            side_effect=DownlinkError("Read-only key"),
        ),
        pytest.raises(HomeAssistantError),
    ):
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": entity_id, "value": 60},
            blocking=True,
        )
    state = hass.states.get(entity_id)
    assert state.state == "unknown"
    assert state.attributes["last_requested"] is None


@pytest.mark.usefixtures("setup_device")
@pytest.mark.parametrize(
    ("payload", "door", "moisture"),
    [
        ("8bd00300000000000001", "on", "off"),
        ("4bd00300000000000001", "off", "on"),
    ],
)
async def test_combined_contact_and_moisture(
    hass: HomeAssistant,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
    payload: str,
    door: str,
    moisture: str,
) -> None:
    """Combined bits stay independent; a door report clears combined-only leak."""
    now = datetime.now(UTC)
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=now,
            f_port=10,
            data=bytes.fromhex(payload),
        )
    )
    await hass.async_block_till_done()
    assert hass.states.get(_entity(hass, "binary_sensor", "contact")).state == door
    assert hass.states.get(_entity(hass, "binary_sensor", "moisture")).state == moisture
    assert hass.states.get(_entity(hass, "binary_sensor", "alarm")).state == "on"
    for key in ("event_count", "last_duration"):
        assert hass.states.get(_entity(hass, "sensor", key)).state == "unavailable"
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=now + timedelta(seconds=1),
            f_port=10,
            data=bytes.fromhex("0bd00100000400000500"),
        )
    )
    await hass.async_block_till_done()
    assert hass.states.get(_entity(hass, "binary_sensor", "contact")).state == "off"
    assert (
        hass.states.get(_entity(hass, "binary_sensor", "moisture")).state
        == "unavailable"
    )
    assert hass.states.get(_entity(hass, "binary_sensor", "alarm")).state == "off"
    assert hass.states.get(_entity(hass, "sensor", "event_count")).state == "4"
