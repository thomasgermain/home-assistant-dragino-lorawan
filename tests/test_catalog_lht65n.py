"""Independent LHT65N catalog diagnostics and guarded application controls."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from dragino_lorawan import LHT65N
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from lorawan_connection import DeviceDescriptor, DownlinkError, UplinkEvent
from lorawan_connection.mock import MockConnection
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.dragino_lorawan.models.lht65n import SPECS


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
def descriptor() -> DeviceDescriptor:
    """Use the independent model's ChirpStack identifier."""
    brand, model = LHT65N.identifiers["chirpstack"]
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
    """Provide a ChirpStack connection."""
    return MockConnection([descriptor], stack_type="chirpstack")


@pytest.fixture
async def setup_device(
    hass: HomeAssistant,
    connection_entry: MockConfigEntry,
    config_entry: MockConfigEntry,
    entity_registry_enabled_by_default: None,
) -> None:
    """Enable the supplementary catalog."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()


@pytest.mark.usefixtures("setup_device")
async def test_status_and_alarm_isolation(
    hass: HomeAssistant,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
    entity_id: Callable[[str, str], str],
) -> None:
    """Diagnostics/configuration do not replace the live mode or invent alarms."""
    assert hass.states.get(
        entity_id("binary_sensor", "supports_alarm_configuration")
    ).state == ("unknown")
    now = datetime.now(UTC)
    for port, payload, time in (
        (2, "cc4e07d001f40107d00000", now),
        (5, "0b015601ff0c4e", now + timedelta(seconds=10)),
        (8, "013cf8300bb8", now + timedelta(seconds=1)),
    ):
        mock_connection.emit(
            UplinkEvent(
                descriptor=descriptor,
                received_at=time,
                f_port=port,
                data=bytes.fromhex(payload),
            )
        )
    await hass.async_block_till_done()
    assert hass.states.get(entity_id("sensor", "external_sensor_type")).state == "1"
    assert (
        hass.states.get(entity_id("select", "external_sensor_mode")).state == "ds18b20"
    )
    assert hass.states.get(
        entity_id("binary_sensor", "supports_additional_probe_ids")
    ).state == ("on")
    assert hass.states.get(entity_id("sensor", "sub_band")).state == "unknown"
    assert hass.states.get(entity_id("sensor", "alarm_mode")).state == "1"
    assert (
        hass.states.get(entity_id("sensor", "alarm_low_temperature")).state == "-20.0"
    )
    assert (
        hass.states.get(entity_id("sensor", "alarm_high_temperature")).state == "30.0"
    )
    assert (
        hass.states.get(entity_id("sensor", "alarm_fluctuation_degrees")).state
        == "unknown"
    )
    assert hass.states.get(entity_id("switch", "probe_id_reporting")).state == "unknown"
    keys = [spec.key for spec in SPECS]
    assert len(keys) == len(set(keys))


@pytest.mark.usefixtures("setup_device")
@pytest.mark.parametrize(
    ("platform", "service", "key", "data", "payload"),
    [
        ("number", "set_value", "reporting_interval", {"value": 300}, "0100012c"),
        (
            "number",
            "set_value",
            "set_external_count",
            {"value": 4294967295},
            "a20802ffffffff",
        ),
        ("switch", "turn_on", "time_sync", {}, "2801"),
        ("button", "press", "request_alarm_configuration", {}, "a5ff"),
    ],
)
async def test_commands_preserve_reported_state(
    hass: HomeAssistant,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
    entity_id: Callable[[str, str], str],
    platform: str,
    service: str,
    key: str,
    data: dict[str, int],
    payload: str,
) -> None:
    """Each command delegates exact bytes without local state fabrication."""
    now = datetime.now(UTC)
    for port, frame in ((5, "0b015601ff0c4e"), (2, "cc4e07d001f4080000003c")):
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
            {"entity_id": entity_id(platform, key), **data},
            blocking=True,
        )
    (downlink,) = send.call_args.args
    assert downlink.data.hex() == payload
    assert downlink.f_port == 2
    assert not downlink.confirmed
    assert hass.states.get(entity_id("number", "set_external_count")).state == "60"
    assert hass.states.get(entity_id("number", "reporting_interval")).state == "unknown"
    assert hass.states.get(entity_id("switch", "time_sync")).state == "unknown"


@pytest.mark.usefixtures("setup_device")
async def test_probe_control_mode_and_error(
    hass: HomeAssistant,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
    entity_id: Callable[[str, str], str],
) -> None:
    """Probe settings stay write-only and pending modes block dependent writes."""
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=datetime.now(UTC),
            f_port=2,
            data=bytes.fromhex("cc4e07d001f40107d00000"),
        )
    )
    await hass.async_block_till_done()
    with patch.object(
        mock_connection, "async_send_downlink", return_value="queued"
    ) as send:
        await hass.services.async_call(
            "switch",
            "turn_on",
            {"entity_id": entity_id("switch", "probe_id_reporting")},
            blocking=True,
        )
        assert send.call_args.args[0].data == bytes.fromhex("a801")
        assert (
            hass.states.get(entity_id("switch", "probe_id_reporting")).state
            == "unknown"
        )
        await hass.services.async_call(
            "select",
            "select_option",
            {
                "entity_id": entity_id("select", "external_sensor_mode"),
                "option": "ds18b20_timestamp",
            },
            blocking=True,
        )
        assert send.call_args.args[0].data == bytes.fromhex("a209")
        assert (
            hass.states.get(entity_id("select", "external_sensor_mode")).state
            == "ds18b20"
        )
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                "switch",
                "turn_off",
                {"entity_id": entity_id("switch", "probe_id_reporting")},
                blocking=True,
            )
        assert send.await_count == 2
    with (
        patch.object(
            mock_connection, "async_send_downlink", side_effect=DownlinkError("Queue")
        ),
        pytest.raises(HomeAssistantError),
    ):
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": entity_id("number", "reporting_interval"), "value": 300},
            blocking=True,
        )
    assert hass.states.get(entity_id("number", "reporting_interval")).state == "unknown"


@pytest.mark.usefixtures("setup_device")
@pytest.mark.parametrize(
    ("option", "payload"),
    [
        ("tmp117", "a202"),
        ("interrupt_both_edges", "a20401"),
        ("interrupt_falling", "a20402"),
        ("interrupt_rising", "a20403"),
        ("count_falling", "a2080100"),
        ("count_rising", "a2080101"),
        (None, "a2060000"),
    ],
)
async def test_atomic_modes_and_firmware_gate(
    hass: HomeAssistant,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
    entity_id: Callable[[str, str], str],
    option: str | None,
    payload: str,
) -> None:
    """Firmware-gated modes reject unknown firmware; atomic parameters are explicit."""
    with patch.object(
        mock_connection, "async_send_downlink", return_value="queued"
    ) as send:
        if option is not None:
            with pytest.raises(ServiceValidationError):
                await hass.services.async_call(
                    "select",
                    "select_option",
                    {
                        "entity_id": entity_id("select", "external_sensor_mode"),
                        "option": option,
                    },
                    blocking=True,
                )
            send.assert_not_awaited()
        mock_connection.emit(
            UplinkEvent(
                descriptor=descriptor,
                received_at=datetime.now(UTC),
                f_port=5,
                data=bytes.fromhex("0b015601ff0c4e"),
            )
        )
        await hass.async_block_till_done()
        if option is None:
            await hass.services.async_call(
                "number",
                "set_value",
                {
                    "entity_id": entity_id("number", "set_adc_mode_power_duration"),
                    "value": 0,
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
    assert hass.states.get(entity_id("sensor", "external_sensor_type")).state == str(
        mode
    )
    assert hass.states.get(entity_id("select", "external_sensor_mode")).state == (
        "tmp117" if mode == 2 else "unknown"
    )
    assert (
        hass.states.get(entity_id("number", "set_adc_mode_power_duration")).state
        == "unknown"
    )


@pytest.mark.usefixtures("setup_device")
async def test_readings_follow_observed_mode(
    hass: HomeAssistant,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
    entity_id: Callable[[str, str], str],
) -> None:
    """Probe readings outside the observed type are unavailable, not stale."""
    keys = (
        ("sensor", "external_temperature"),
        ("sensor", "external_humidity"),
        ("sensor", "illuminance"),
        ("sensor", "external_count"),
        ("sensor", "device_time_seconds"),
        ("binary_sensor", "external_input"),
        ("binary_sensor", "external_sensor_disconnected"),
    )
    for domain, key in keys:
        assert hass.states.get(entity_id(domain, key)).state == "unknown"
    now = datetime.now(UTC)
    for seconds, frame, available in (
        (
            0,
            "cc4e07d001f40107d00000",
            {"external_temperature", "external_sensor_disconnected"},
        ),
        (1, "cc4e07d001f40500640000", {"illuminance"}),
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
    assert hass.states.get(entity_id("sensor", "illuminance")).state == "100.0"
