"""LT22222-L catalog channel isolation, diagnostics and mode safety."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from dragino_lorawan import LT22222L
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from lorawan_connection import DeviceDescriptor, DownlinkError, UplinkEvent
from lorawan_connection.mock import MockConnection
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.dragino_lorawan.model_entities import ActionSpec
from custom_components.dragino_lorawan.models.lt22222l import SPECS


@pytest.fixture
def entity_id(
    hass: HomeAssistant, descriptor: DeviceDescriptor
) -> Callable[[str, str], str]:
    """Resolve stable catalog keys independently of translated entity names."""

    def resolve(domain: str, key: str) -> str:
        result = er.async_get(hass).async_get_entity_id(
            domain, "dragino_lorawan", f"network:{descriptor.dev_eui}:{key}"
        )
        assert result is not None
        return result

    return resolve


@pytest.fixture(params=["tts", "chirpstack"])
def descriptor(request: pytest.FixtureRequest) -> DeviceDescriptor:
    """Use the renamed LT22222L model on either backend."""
    stack = request.param
    brand, model = LT22222L.identifiers[stack]
    return DeviceDescriptor(
        network_id="network",
        dev_eui="0201010101010101",
        name="Garden",
        stack=stack,
        brand_id=brand,
        model_id=model,
        application_id="app",
        profile_id="profile",
    )


@pytest.fixture
def mock_connection(descriptor: DeviceDescriptor) -> MockConnection:
    """Provide the selected backend."""
    return MockConnection([descriptor], stack_type=descriptor.stack)


@pytest.fixture
async def setup_device(
    hass: HomeAssistant,
    connection_entry: MockConfigEntry,
    config_entry: MockConfigEntry,
    entity_registry_enabled_by_default: None,
) -> None:
    """Enable supplementary entities."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()


@pytest.mark.usefixtures("setup_device")
async def test_diagnostic_report_isolation(
    hass: HomeAssistant,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
    entity_id: Callable[[str, str], str],
) -> None:
    """Status and trigger reports preserve work mode and independent counters."""
    assert hass.states.get(
        entity_id("binary_sensor", "supports_saved_outputs")
    ).state == ("unknown")
    now = datetime.now(UTC)
    for port, frame, time in (
        (2, "0000003c00000078900002", now),
        (5, "01ff016000012c", now + timedelta(seconds=10)),
        (2, "a55a050000000000000106", now + timedelta(seconds=1)),
    ):
        mock_connection.emit(
            UplinkEvent(
                descriptor=descriptor,
                received_at=time,
                f_port=port,
                data=bytes.fromhex(frame),
            )
        )
    await hass.async_block_till_done()
    assert hass.states.get(entity_id("sensor", "reported_work_mode")).state == "2"
    assert (
        hass.states.get(entity_id("select", "work_mode")).state == "dual_digital_count"
    )
    assert hass.states.get(entity_id("number", "set_digital_count_1")).state == "60"
    assert hass.states.get(entity_id("number", "set_digital_count_2")).state == "120"
    assert hass.states.get(entity_id("number", "reporting_interval")).state == "300"
    assert hass.states.get(entity_id("switch", "trigger_mode")).state == "on"
    assert (
        hass.states.get(entity_id("sensor", "analog_trigger_enabled_flags")).state
        == "165"
    )
    assert (
        hass.states.get(entity_id("sensor", "analog_trigger_occurrence_flags")).state
        == "90"
    )
    assert (
        hass.states.get(entity_id("sensor", "digital_trigger_enabled_flags")).state
        == "3"
    )
    assert hass.states.get(entity_id("select", "digital_triggers")).state == "both"
    assert (
        hass.states.get(entity_id("sensor", "digital_trigger_occurrence_flags")).state
        == "0"
    )
    assert hass.states.get(entity_id("sensor", "sub_band")).state == "unknown"
    assert (
        hass.states.get(entity_id("binary_sensor", "supports_saved_outputs")).state
        == "on"
    )
    keys = [spec.key for spec in SPECS if not isinstance(spec, ActionSpec)]
    assert len(keys) == len(set(keys))


@pytest.mark.usefixtures("setup_device")
@pytest.mark.parametrize(
    ("platform", "service", "entity", "data", "payload"),
    [
        (
            "number",
            "set_value",
            "set_digital_count_1",
            {"value": 4294967295},
            "a801ffffffff",
        ),
        ("number", "set_value", "set_digital_count_2", {"value": 1}, "a80200000001"),
        ("number", "set_value", "reporting_interval", {"value": 600}, "01000258"),
        ("number", "set_value", "trigger_interval", {"value": 6}, "ac0006"),
        ("number", "set_value", "save_interval", {"value": 30}, "a700001e"),
        ("switch", "turn_off", "trigger_mode", {}, "0a0600"),
        ("button", "press", "request_device_status", {}, "2601"),
        ("button", "press", "request_live_data", {}, "08ff"),
        ("button", "press", "request_trigger_settings", {}, "ab06"),
        ("button", "press", "clear_counts", {}, "a601"),
        (
            "select",
            "select_option",
            "digital_triggers",
            {"option": "di1"},
            "aa020100",
        ),
    ],
)
async def test_commands_preserve_readback(
    hass: HomeAssistant,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
    entity_id: Callable[[str, str], str],
    platform: str,
    service: str,
    entity: str,
    data: dict[str, int | str],
    payload: str,
) -> None:
    """Queue independent commands without resetting other reported channels."""
    now = datetime.now(UTC)
    for port, frame in ((2, "0000003c00000078000002"), (5, "01ff016000012c")):
        mock_connection.emit(
            UplinkEvent(
                descriptor=descriptor,
                received_at=now,
                f_port=port,
                data=bytes.fromhex(frame),
            )
        )
    await hass.async_block_till_done()
    with patch.object(
        mock_connection, "async_send_downlink", return_value="queued"
    ) as send:
        await hass.services.async_call(
            platform,
            service,
            {"entity_id": entity_id(platform, entity), **data},
            blocking=True,
        )
    (downlink,) = send.call_args.args
    assert downlink.data.hex() == payload
    assert downlink.f_port == 2
    assert not downlink.confirmed
    assert hass.states.get(entity_id("number", "set_digital_count_1")).state == "60"
    assert hass.states.get(entity_id("number", "set_digital_count_2")).state == "120"
    assert hass.states.get(entity_id("number", "reporting_interval")).state == "300"


@pytest.mark.usefixtures("setup_device")
@pytest.mark.parametrize(
    ("entity", "value", "payload"),
    [
        ("set_voltage_count", 4294967295, "a803ffffffff"),
        ("set_voltage_count_threshold_above", 65535, "a5ffff01"),
        ("set_voltage_count_threshold_below", 0, "a5000000"),
    ],
)
async def test_voltage_count_commands(
    hass: HomeAssistant,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
    entity_id: Callable[[str, str], str],
    entity: str,
    value: int,
    payload: str,
) -> None:
    """AVI1 commands explicitly supply direction or channel, without defaults."""
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=datetime.now(UTC),
            f_port=2,
            data=bytes.fromhex("0000003c00000078000004"),
        )
    )
    await hass.async_block_till_done()
    with patch.object(
        mock_connection, "async_send_downlink", return_value="queued"
    ) as send:
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": entity_id("number", entity), "value": value},
            blocking=True,
        )
    assert send.call_args.args[0].data.hex() == payload
    assert hass.states.get(entity_id("number", "set_voltage_count")).state == "120"
    for direction in ("above", "below"):
        assert (
            hass.states.get(
                entity_id("number", f"set_voltage_count_threshold_{direction}")
            ).state
            == "unknown"
        )


@pytest.mark.usefixtures("setup_device")
async def test_mode_guard_and_count_range(
    hass: HomeAssistant,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
    entity_id: Callable[[str, str], str],
) -> None:
    """Mode writes await live confirmation; mode-5 count width remains enforced."""
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=datetime.now(UTC),
            f_port=2,
            data=bytes.fromhex("0000003c00000078000002"),
        )
    )
    await hass.async_block_till_done()
    with patch.object(
        mock_connection, "async_send_downlink", return_value="queued"
    ) as send:
        await hass.services.async_call(
            "select",
            "select_option",
            {
                "entity_id": entity_id("select", "work_mode"),
                "option": "analog_digital_count",
            },
            blocking=True,
        )
        assert send.call_args.args[0].data == bytes.fromhex("0a05")
        assert (
            hass.states.get(entity_id("select", "work_mode")).state
            == "dual_digital_count"
        )
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                "number",
                "set_value",
                {"entity_id": entity_id("number", "set_digital_count_1"), "value": 1},
                blocking=True,
            )
        mock_connection.emit(
            UplinkEvent(
                descriptor=descriptor,
                received_at=datetime.now(UTC),
                f_port=2,
                data=bytes.fromhex("000000000000003c000005"),
            )
        )
        await hass.async_block_till_done()
        assert (
            hass.states.get(entity_id("select", "work_mode")).state
            == "analog_digital_count"
        )
        assert (
            hass.states.get(entity_id("number", "set_digital_count_2")).state
            == "unavailable"
        )
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                "number",
                "set_value",
                {
                    "entity_id": entity_id("number", "set_digital_count_1"),
                    "value": 65536,
                },
                blocking=True,
            )
        assert send.await_count == 1
    with (
        patch.object(
            mock_connection, "async_send_downlink", side_effect=DownlinkError("Queue")
        ),
        pytest.raises(HomeAssistantError),
    ):
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": entity_id("number", "set_digital_count_1"), "value": 1},
            blocking=True,
        )
    assert hass.states.get(entity_id("number", "set_digital_count_1")).state == "60"


@pytest.mark.usefixtures("setup_device")
async def test_readings_follow_observed_mode(
    hass: HomeAssistant,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
    entity_id: Callable[[str, str], str],
) -> None:
    """Channel readings outside the observed work mode are unavailable."""
    keys = (
        ("sensor", "voltage_1"),
        ("sensor", "current_2"),
        ("sensor", "digital_count_1"),
        ("sensor", "digital_count_2"),
        ("sensor", "voltage_count_1"),
        ("binary_sensor", "digital_input_1"),
        ("binary_sensor", "first_after_join"),
    )
    for domain, key in keys:
        assert hass.states.get(entity_id(domain, key)).state == "unknown"
    now = datetime.now(UTC)
    for seconds, frame, available in (
        (
            0,
            "0000003c00000078000002",
            {"digital_count_1", "digital_count_2", "first_after_join"},
        ),
        (
            1,
            "0000003c00000078000001",
            {"voltage_1", "current_2", "digital_input_1"},
        ),
        (
            2,
            "000000000000003c000004",
            {"digital_count_1", "voltage_count_1", "first_after_join"},
        ),
    ):
        mock_connection.emit(
            UplinkEvent(
                descriptor=descriptor,
                received_at=now + timedelta(seconds=seconds),
                f_port=2,
                data=bytes.fromhex(frame),
            )
        )
        await hass.async_block_till_done()
        for domain, key in keys:
            state = hass.states.get(entity_id(domain, key)).state
            assert (state != "unavailable") is (key in available), (frame, key)
