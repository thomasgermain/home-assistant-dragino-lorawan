"""LSE01 catalog raw data and authoritative mode-change guard."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import cast
from unittest.mock import patch

from dragino_lorawan import LSE01
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from lorawan_connection import DeviceDescriptor, DownlinkError, UplinkEvent
from lorawan_connection.mock import MockConnection
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.dragino_lorawan.model_entities import (
    ConfigurationSelect,
    create_entities,
)
from custom_components.dragino_lorawan.models.lse01 import SPECS


@pytest.fixture
def descriptor() -> DeviceDescriptor:
    """Describe an LSE01."""
    brand, model = LSE01.identifiers["tts"]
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
async def test_raw_readings_and_mode_guard(
    hass: HomeAssistant,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
    config_entry: MockConfigEntry,
    catalog_id: Callable[[str, str], str],
) -> None:
    """Only matching fresh live reports confirm a firmware-gated mode request."""
    coordinator = config_entry.runtime_data.coordinators[
        ("network", descriptor.dev_eui)
    ]
    device = cast(LSE01, coordinator.data)
    assert (
        hass.states.get(catalog_id("binary_sensor", "supports_raw_mode")).state
        == "unknown"
    )
    assert hass.states.get(catalog_id("binary_sensor", "sensor_flag")).state == (
        "unknown"
    )
    assert hass.states.get(catalog_id("select", "work_mode")).state == "unavailable"
    mode_control = cast(
        ConfigurationSelect[LSE01], create_entities(coordinator, SPECS, "select")[0]
    )
    with pytest.raises(ServiceValidationError, match="recognized firmware"):
        await mode_control.async_select_option("raw")
    assert not mock_connection.downlinks
    now = datetime.now(UTC)

    async def emit(payload: str, seconds: int) -> None:
        mock_connection.emit(
            UplinkEvent(
                descriptor=descriptor,
                received_at=now + timedelta(seconds=seconds),
                f_port=2,
                data=bytes.fromhex(payload),
            )
        )
        await hass.async_block_till_done()

    await emit("0d1300d508f707a1004e10", 0)
    assert (
        hass.states.get(catalog_id("sensor", "reported_work_mode")).state
        == "calibrated"
    )
    assert (
        hass.states.get(catalog_id("sensor", "raw_soil_moisture")).state
        == "unavailable"
    )
    # No status layout exists; inject trusted firmware only to exercise the gate.
    device.metadata["firmware_version"] = "1.2.0"
    coordinator.async_set_updated_data(device)
    await hass.async_block_till_done()
    assert (
        hass.states.get(catalog_id("binary_sensor", "supports_raw_mode")).state == "off"
    )
    assert hass.states.get(catalog_id("select", "work_mode")).state == "unavailable"
    with pytest.raises(ServiceValidationError, match="1.2.1"):
        await mode_control.async_select_option("raw")
    assert not mock_connection.downlinks
    device.metadata["firmware_version"] = "1.2.1"
    coordinator.async_set_updated_data(device)
    await hass.async_block_till_done()
    assert hass.states.get(catalog_id("select", "work_mode")).state == "calibrated"
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": catalog_id("select", "work_mode"), "option": "raw"},
        blocking=True,
    )
    downlink = next(iter(mock_connection.downlinks.values()))
    assert downlink.data.hex() == "0a01"
    assert downlink.f_port == 2
    assert not downlink.confirmed
    state = hass.states.get(catalog_id("select", "work_mode"))
    assert state.state == "calibrated"
    assert state.attributes["last_requested"] == "raw"
    assert state.attributes["request_is_confirmation"] is False
    await emit("0d1300d508f707a1004e10", 1)
    with pytest.raises(ServiceValidationError, match="pending"):
        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": catalog_id("select", "work_mode"), "option": "calibrated"},
            blocking=True,
        )
    await emit("0d1300d5011803e800c891", 2)
    assert hass.states.get(catalog_id("select", "work_mode")).state == "raw"
    assert (
        hass.states.get(catalog_id("sensor", "soil_dielectric_constant")).state
        == "28.0"
    )
    assert hass.states.get(catalog_id("sensor", "raw_soil_moisture")).state == "1000"
    assert hass.states.get(catalog_id("sensor", "raw_soil_conductivity")).state == "200"
    assert hass.states.get(catalog_id("sensor", "interrupt_flags")).state == "1"
    assert hass.states.get(catalog_id("binary_sensor", "sensor_flag")).state == "on"
    assert hass.states.get("sensor.garden_soil_moisture").state == "unavailable"
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": catalog_id("select", "work_mode"), "option": "calibrated"},
        blocking=True,
    )
    await emit("0d1300d508f707a1004e00", 3)
    assert hass.states.get(catalog_id("select", "work_mode")).state == "calibrated"
    assert (
        hass.states.get(catalog_id("sensor", "raw_soil_moisture")).state
        == "unavailable"
    )
    assert hass.states.get(catalog_id("binary_sensor", "sensor_flag")).state == "off"


@pytest.mark.usefixtures("setup_device")
@pytest.mark.parametrize(
    ("platform", "service", "entity", "data", "payload"),
    [
        ("number", "set_value", "reporting_interval", {"value": 30}, "0100001e"),
        ("switch", "turn_on", "confirmed_uplinks", {}, "05000001"),
        ("switch", "turn_off", "confirmed_uplinks", {}, "05000000"),
    ],
)
async def test_write_only_commands(
    hass: HomeAssistant,
    mock_connection: MockConnection,
    platform: str,
    service: str,
    entity: str,
    data: dict[str, int],
    payload: str,
    catalog_id: Callable[[str, str], str],
) -> None:
    """Queue exact commands without changing reported switch or interval state."""
    entity_id = catalog_id(platform, entity)
    await hass.services.async_call(
        platform,
        service,
        {"entity_id": entity_id, **data},
        blocking=True,
    )
    downlink = next(iter(mock_connection.downlinks.values()))
    assert downlink.data.hex() == payload
    assert downlink.f_port == 2
    assert not downlink.confirmed
    state = hass.states.get(entity_id)
    assert state.state == "unknown"
    assert state.attributes["readback"] == "write_only"
    assert state.attributes["last_requested"] == (
        data["value"] if platform == "number" else service == "turn_on"
    )


@pytest.mark.usefixtures("setup_device")
async def test_command_failure(
    hass: HomeAssistant,
    mock_connection: MockConnection,
    catalog_id: Callable[[str, str], str],
) -> None:
    """Invalid intervals and rejected downlinks never become reported state."""
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": catalog_id("number", "reporting_interval"), "value": 0},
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
