"""LWL02 commands replace optimistic interval state with honest requests."""

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from dragino_lorawan import LWL02
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from lorawan_connection import DeviceDescriptor, UplinkEvent
from lorawan_connection.mock import MockConnection
import pytest
from pytest_homeassistant.common import MockConfigEntry


@pytest.fixture
def descriptor() -> DeviceDescriptor:
    """Describe an LWL02."""
    brand, model = LWL02.identifiers["tts"]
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
@pytest.mark.parametrize(
    ("platform", "service", "key", "data", "payload", "requested"),
    [
        ("number", "set_value", "reporting_interval", {"value": 60}, "0100003c", 60),
        (
            "number",
            "set_value",
            "reporting_interval",
            {"value": 16777215},
            "01ffffff",
            16777215,
        ),
        ("switch", "turn_on", "event_reporting", {}, "a700", True),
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
    """Retain unknown settings and live readings after queue submission."""
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=datetime.now(UTC),
            f_port=10,
            data=bytes.fromhex("4bd00200000400000501"),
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
async def test_combined_mode_disables_event_control(
    hass: HomeAssistant,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
) -> None:
    """Combined mode has no established event-reporting command applicability."""
    entity_id = _entity(hass, "switch", "event_reporting")
    assert hass.states.get(entity_id).state == "unavailable"
    now = datetime.now(UTC)
    for seconds, mode, expected in (
        (0, "02", "unknown"),
        (1, "03", "unavailable"),
    ):
        mock_connection.emit(
            UplinkEvent(
                descriptor=descriptor,
                received_at=now + timedelta(seconds=seconds),
                f_port=10,
                data=bytes.fromhex(f"cbd0{mode}00000000000000"),
            )
        )
        await hass.async_block_till_done()
        assert hass.states.get(entity_id).state == expected
    assert hass.states.get(_entity(hass, "sensor", "work_mode")).state == "combined"
    assert hass.states.get(_entity(hass, "number", "reporting_interval")).state == (
        "unknown"
    )
    assert hass.states.get(_entity(hass, "button", "request_reset")).state == "unknown"


@pytest.mark.usefixtures("setup_device")
@pytest.mark.parametrize("value", [0, 16777216, 1.5])
async def test_invalid_interval(
    hass: HomeAssistant,
    mock_connection: MockConnection,
    value: float,
) -> None:
    """Reject out-of-range and fractional seconds before enqueueing."""
    with (
        patch.object(mock_connection, "async_send_downlink") as send,
        pytest.raises(ServiceValidationError),
    ):
        await hass.services.async_call(
            "number",
            "set_value",
            {
                "entity_id": _entity(hass, "number", "reporting_interval"),
                "value": value,
            },
            blocking=True,
        )
    send.assert_not_awaited()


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
    """Combined door and leak bits are independent; pure leak clears door."""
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
            data=bytes.fromhex("4bd00200000400000500"),
        )
    )
    await hass.async_block_till_done()
    assert (
        hass.states.get(_entity(hass, "binary_sensor", "contact")).state
        == "unavailable"
    )
    assert hass.states.get(_entity(hass, "binary_sensor", "moisture")).state == "on"
    assert hass.states.get(_entity(hass, "binary_sensor", "alarm")).state == "off"
    assert hass.states.get(_entity(hass, "sensor", "event_count")).state == "4"
