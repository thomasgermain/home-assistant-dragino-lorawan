"""Original LHT65 catalog commands, mode safety and reported diagnostics."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from lorawan_connection import DeviceDescriptor, DownlinkError, UplinkEvent
from lorawan_connection.mock import MockConnection
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.dragino_lorawan.models.lht65 import SPECS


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


@pytest.fixture
async def setup_device(
    hass: HomeAssistant,
    connection_entry: MockConfigEntry,
    config_entry: MockConfigEntry,
    entity_registry_enabled_by_default: None,
) -> None:
    """Set up the original LHT65 with supplementary entities enabled."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()


@pytest.mark.usefixtures("setup_device")
async def test_reported_diagnostics(
    hass: HomeAssistant,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
    entity_id: Callable[[str, str], str],
) -> None:
    """Keep raw selectors and unknown capabilities; separate level from trigger."""
    assert hass.states.get(
        entity_id("binary_sensor", "supports_external_modes")
    ).state == ("unknown")
    now = datetime.now(UTC)
    event = UplinkEvent(
        descriptor=descriptor,
        received_at=now,
        f_port=2,
        data=bytes.fromhex("cc4e07d001f40401000000"),
    )
    mock_connection.emit(event)
    await hass.async_block_till_done()
    assert hass.states.get(entity_id("binary_sensor", "external_input")).state == "on"
    assert (
        hass.states.get(entity_id("binary_sensor", "external_interrupt")).state == "off"
    )
    assert hass.states.get(entity_id("sensor", "reported_battery_status")).state == "3"
    assert (
        hass.states.get(entity_id("binary_sensor", "supports_external_modes")).state
        == "on"
    )
    assert (
        hass.states.get(
            entity_id("binary_sensor", "supports_extended_external_modes")
        ).state
        == "unknown"
    )
    assert (
        hass.states.get(entity_id("select", "external_sensor_mode")).state == "unknown"
    )
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=now + timedelta(seconds=1),
            f_port=2,
            data=bytes.fromhex("cc4e07d001f40300000000"),
        )
    )
    await hass.async_block_till_done()
    assert (
        hass.states.get(entity_id("sensor", "reported_external_sensor_mode")).state
        == "3"
    )
    assert (
        hass.states.get(entity_id("binary_sensor", "external_input")).state
        == "unavailable"
    )
    for key in ("external_temperature", "external_count", "device_time_seconds"):
        assert hass.states.get(entity_id("sensor", key)).state == "unavailable"
    assert hass.states.get(entity_id("sensor", "temperature")).state != "unavailable"
    assert (
        hass.states.get(entity_id("binary_sensor", "supports_external_modes")).state
        == "on"
    )
    registry = er.async_get(hass)
    entry = registry.async_get(entity_id("sensor", "reported_external_sensor_mode"))
    assert entry.unique_id == (
        f"network:{descriptor.dev_eui}:reported_external_sensor_mode"
    )
    assert entry.entity_category is er.EntityCategory.DIAGNOSTIC
    keys = [spec.key for spec in SPECS]
    assert len(keys) == len(set(keys))


@pytest.mark.usefixtures("setup_device")
async def test_commands_and_mode_guard(
    hass: HomeAssistant,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
    entity_id: Callable[[str, str], str],
) -> None:
    """A queued count or mode does not fabricate readback or bypass the guard."""
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=datetime.now(UTC),
            f_port=2,
            data=bytes.fromhex("cc4e07d001f407003c0000"),
        )
    )
    await hass.async_block_till_done()
    with patch.object(
        mock_connection, "async_send_downlink", return_value="queued"
    ) as send:
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": entity_id("number", "set_external_count"), "value": 65535},
            blocking=True,
        )
        assert send.call_args.args[0].data == bytes.fromhex("a20702ffff")
        assert send.call_args.args[0].f_port == 2
        assert not send.call_args.args[0].confirmed
        assert hass.states.get(entity_id("number", "set_external_count")).state == "60"
        await hass.services.async_call(
            "select",
            "select_option",
            {
                "entity_id": entity_id("select", "external_sensor_mode"),
                "option": "ds18b20",
            },
            blocking=True,
        )
        assert send.call_args.args[0].data == bytes.fromhex("a201")
        assert (
            hass.states.get(entity_id("select", "external_sensor_mode")).state
            == "unknown"
        )
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                "number",
                "set_value",
                {"entity_id": entity_id("number", "set_external_count"), "value": 1},
                blocking=True,
            )
        assert send.await_count == 2
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=datetime.now(UTC),
            f_port=2,
            data=bytes.fromhex("cc4e07d001f40107d00000"),
        )
    )
    await hass.async_block_till_done()
    assert (
        hass.states.get(entity_id("select", "external_sensor_mode")).state == "ds18b20"
    )
    assert (
        hass.states.get(entity_id("number", "set_external_count")).state
        == "unavailable"
    )


@pytest.mark.usefixtures("setup_device")
async def test_write_only_and_errors(
    hass: HomeAssistant,
    mock_connection: MockConnection,
    entity_id: Callable[[str, str], str],
) -> None:
    """Intervals remain unknown and invalid writes or transport errors propagate."""
    entity = entity_id("number", "reporting_interval")
    with patch.object(
        mock_connection, "async_send_downlink", return_value="queued"
    ) as send:
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": entity, "value": 300},
            blocking=True,
        )
        assert send.call_args.args[0].data == bytes.fromhex("0100012c")
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                "number",
                "set_value",
                {"entity_id": entity, "value": 1.5},
                blocking=True,
            )
        assert send.await_count == 1
    state = hass.states.get(entity)
    assert state.state == "unknown"
    assert state.attributes["last_requested"] == 300
    assert state.attributes["readback"] == "write_only"
    with (
        patch.object(
            mock_connection, "async_send_downlink", side_effect=DownlinkError("Queue")
        ),
        pytest.raises(HomeAssistantError),
    ):
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": entity, "value": 600},
            blocking=True,
        )
    assert hass.states.get(entity).attributes["last_requested"] == 300


@pytest.mark.usefixtures("setup_device")
@pytest.mark.parametrize(
    ("option", "payload"),
    [
        ("interrupt_both_edges", "a20401"),
        ("interrupt_falling", "a20402"),
        ("interrupt_rising", "a20403"),
        ("count_falling", "a2080100"),
        ("count_rising", "a2080101"),
        (None, "a206ffff"),
    ],
)
async def test_atomic_mode_parameters(
    hass: HomeAssistant,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
    entity_id: Callable[[str, str], str],
    option: str | None,
    payload: str,
) -> None:
    """Named atomic controls supply every parameter and never infer edge readback."""
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=datetime.now(UTC),
            f_port=2,
            data=bytes.fromhex("cc4e07d001f4080000003c"),
        )
    )
    await hass.async_block_till_done()
    with patch.object(
        mock_connection, "async_send_downlink", return_value="queued"
    ) as send:
        if option is None:
            await hass.services.async_call(
                "number",
                "set_value",
                {
                    "entity_id": entity_id("number", "set_adc_mode_power_duration"),
                    "value": 65535,
                },
                blocking=True,
            )
        else:
            await hass.services.async_call(
                "select",
                "select_option",
                {
                    "entity_id": entity_id("select", "external_sensor_mode"),
                    "option": option,
                },
                blocking=True,
            )
    assert send.call_args.args[0].data.hex() == payload
    mode = bytes.fromhex(payload)[1]
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=datetime.now(UTC),
            f_port=2,
            data=bytes.fromhex("cc4e07d001f4") + bytes((mode,)) + b"\x00" * 4,
        )
    )
    await hass.async_block_till_done()
    assert hass.states.get(
        entity_id("sensor", "reported_external_sensor_mode")
    ).state == str(mode)
    assert (
        hass.states.get(entity_id("select", "external_sensor_mode")).state == "unknown"
    )
    assert (
        hass.states.get(entity_id("number", "set_adc_mode_power_duration")).state
        == "unknown"
    )
