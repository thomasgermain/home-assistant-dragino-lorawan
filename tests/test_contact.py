"""Tests for door and water leak sensors."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

from dragino_lorawan import LDS02, LWL02
from homeassistant.components.lorawan.websocket_api import _snapshot
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from lorawan_connection import DeviceDescriptor, RemovedEvent, UplinkEvent
from lorawan_connection.mock import MockConnection
import pytest
from pytest_homeassistant.common import MockConfigEntry


@pytest.fixture(params=[LDS02, LWL02])
def model(request):
    """Exercise both sensor models."""
    return request.param


@pytest.fixture(params=["tts", "chirpstack"])
def descriptor(model, request) -> DeviceDescriptor:
    """Use the official catalog identity on each backend."""
    stack = request.param
    brand, model_id = model.identifiers[stack]
    return DeviceDescriptor(
        network_id="network",
        dev_eui="0201010101010101",
        name="Garden",
        stack=stack,
        brand_id=brand,
        model_id=model_id,
        application_id="app",
        profile_id="profile",
    )


@pytest.fixture
def mock_connection(descriptor: DeviceDescriptor) -> MockConnection:
    """Provide the selected backend."""
    return MockConnection([descriptor], stack_type=descriptor.stack)


@pytest.mark.usefixtures("connection_entry", "entity_registry_enabled_by_default")
async def test_contact_entities(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_connection: MockConnection,
    descriptor: DeviceDescriptor,
    model,
) -> None:
    """Discover entities and decode the ChirpStack catalog examples."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    binary = (
        "binary_sensor.garden_door"
        if model is LDS02
        else "binary_sensor.garden_moisture"
    )
    assert hass.states.get(binary).state == "unknown"
    payload = bytes.fromhex(
        "0b8801001bb300000000" if model is LDS02 else "0c1e0200000400000000"
    )
    event = UplinkEvent(
        descriptor=descriptor, received_at=datetime.now(UTC), f_port=10, data=payload
    )
    mock_connection.emit(event)
    await hass.async_block_till_done()
    assert hass.states.get(binary).state == "off"
    if model is LDS02:
        assert hass.states.get("binary_sensor.garden_door_open_alarm").state == "off"
    assert hass.states.get("sensor.garden_battery_voltage").state == (
        "2.952" if model is LDS02 else "3.102"
    )
    assert hass.states.get("sensor.garden_battery").state == (
        "85" if model is LDS02 else "100"
    )
    assert hass.states.get("sensor.garden_event_count").state == (
        "7091" if model is LDS02 else "4"
    )
    assert hass.states.get("sensor.garden_last_event_duration").state == "0"
    entity = er.async_get(hass).async_get(binary)
    metadata = next(
        device
        for device in _snapshot(hass)["devices"]
        if device["dev_eui"] == descriptor.dev_eui
    )
    assert metadata["device_id"] == entity.device_id
    assert metadata["support"] == "supported"
    assert metadata["connection"]["entry_id"] == "network"
    assert metadata["last_uplink"] == event.received_at.isoformat()
    assert (
        entity.unique_id
        == f"network:{descriptor.dev_eui}:{'contact' if model is LDS02 else 'moisture'}"
    )
    active = (
        bytes([payload[0] | model.status_mask])
        + payload[1:6]
        + bytes.fromhex("00000501")
    )
    mock_connection.emit(
        replace(
            event, data=active, received_at=event.received_at + timedelta(seconds=1)
        )
    )
    # Invalid and delayed frames must not overwrite a newer reading.
    for invalid in (
        replace(event, data=active, f_port=2),
        replace(event, data=b""),
        replace(event, data=active[:8]),
        replace(event, data=active[:2] + b"\x09" + active[3:]),
        event,
    ):
        mock_connection.emit(invalid)
    await hass.async_block_till_done()
    assert hass.states.get(binary).state == "on"
    assert hass.states.get("sensor.garden_last_event_duration").state == "5"
    if model is LDS02:
        assert hass.states.get("binary_sensor.garden_door_open_alarm").state == "on"
    mock_connection.emit(
        replace(
            event,
            data=active[:2] + b"\x03" + active[3:],
            received_at=event.received_at + timedelta(seconds=2),
        )
    )
    await hass.async_block_till_done()
    assert hass.states.get("sensor.garden_event_count").state == "unavailable"
    assert hass.states.get(binary).state == "on"
    mock_connection.emit(RemovedEvent(descriptor=descriptor))
    await hass.async_block_till_done()
    assert hass.states.get(binary) is None
    await hass.config_entries.async_unload(config_entry.entry_id)


@pytest.mark.usefixtures("connection_entry")
async def test_diagnostic_defaults(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    model: type[LDS02 | LWL02],
) -> None:
    """Keep battery enabled and optional diagnostics disabled."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    combined_only = "moisture" if model is LDS02 else "door"
    for entity_id in (
        "sensor.garden_work_mode",
        f"binary_sensor.garden_{combined_only}",
    ):
        entity = registry.async_get(entity_id)
        assert entity.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    battery = registry.async_get("sensor.garden_battery")
    assert battery.disabled_by is None
    assert battery.entity_category is er.EntityCategory.DIAGNOSTIC
    voltage = registry.async_get("sensor.garden_battery_voltage")
    assert voltage.entity_category is er.EntityCategory.DIAGNOSTIC
    assert voltage.disabled_by is None
    for name in ("event_count", "last_event_duration"):
        entity_id = f"sensor.garden_{name}"
        entity = registry.async_get(entity_id)
        assert entity.disabled_by is er.RegistryEntryDisabler.INTEGRATION
        assert entity.entity_category is er.EntityCategory.DIAGNOSTIC
        assert hass.states.get(entity_id) is None
    await hass.config_entries.async_unload(config_entry.entry_id)


@pytest.mark.parametrize(
    ("millivolts", "expected"),
    [
        (2000, 0),
        (2100, 0),
        (2600, 50),
        (2225, 13),
        (2625, 52),
        (2952, 85),
        (3000, 90),
        (3100, 100),
        (3300, 100),
    ],
)
def test_profile_battery_estimate(model, descriptor, millivolts, expected) -> None:
    """Match profile clamping and JavaScript rounding for both models."""
    device = model(descriptor)
    assert device.battery_percentage is None
    payload = (
        (millivolts | (model.status_mask << 8)).to_bytes(2, "big")
        + bytes([model.mode])
        + bytes(7)
    )
    device.handle_event(
        UplinkEvent(
            descriptor=descriptor,
            received_at=datetime.now(UTC),
            f_port=10,
            data=payload,
        )
    )
    assert device.battery_percentage == expected


def test_nine_byte_leak_report() -> None:
    """Decode the LWL02 profile's nine-byte leak report."""
    brand, model_id = LWL02.identifiers["tts"]
    descriptor = DeviceDescriptor(
        network_id="network",
        stack="tts",
        dev_eui="0201010101010101",
        name="Leak",
        application_id="app",
        profile_id="profile",
        brand_id=brand,
        model_id=model_id,
    )
    device = LWL02(descriptor)
    device.handle_event(
        UplinkEvent(
            descriptor=descriptor,
            received_at=datetime.now(UTC),
            f_port=10,
            data=bytes.fromhex("4b8802000004000005"),
        )
    )
    assert device.active is True
    assert device.event_count == 4
    assert device.last_duration == 5
    assert device.battery_percentage == 85
