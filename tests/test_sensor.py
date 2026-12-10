"""Tests for device readings and lifecycle."""

from dataclasses import replace
import json
from pathlib import Path
from typing import Any

from dragino_lorawan import (
    CPL03LB,
    DDS45LB,
    LDDS75,
    LDS02,
    LHT52,
    LHT65,
    LHT65N,
    LSE01,
    LT22222L,
    LWL02,
    DraginoDevice,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util
from lorawan_connection import (
    AddedEvent,
    DeviceDescriptor,
    RemovedEvent,
    UpdatedEvent,
    UplinkEvent,
)
from lorawan_connection.mock import MockConnection
import pytest
from pytest_homeassistant.common import MockConfigEntry

FIXTURE_DIR = Path(__file__).parent / "fixtures"


def _load_sensor_fixture(name: str) -> dict[str, Any]:
    """Load a recorded sensor payload and its expected states."""
    return json.loads((FIXTURE_DIR / f"{name}.json").read_text(encoding="utf-8"))


async def _test_device_sensors(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_connection: MockConnection,
    descriptor: DeviceDescriptor,
    stack: str,
    model: type[DraginoDevice],
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Replay one model payload through each official catalog identity."""
    fixture = _load_sensor_fixture(
        "lt22222" if model is LT22222L else model.__name__.lower()
    )
    assert fixture["model"] == model.__name__
    mock_connection.emit(RemovedEvent(descriptor=descriptor))
    descriptor = replace(
        descriptor,
        stack=stack,
        brand_id=model.identifiers[stack][0],
        model_id=model.identifiers[stack][1],
    )
    mock_connection.stack_type = stack
    mock_connection.emit(AddedEvent(descriptor=descriptor))

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    expected = fixture["expected"]
    for key in expected:
        assert hass.states.get(f"sensor.garden_{key}").state == "unknown"

    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=dt_util.utcnow(),
            f_port=fixture["f_port"],
            data=bytes.fromhex(fixture["payload"]),
        )
    )
    await hass.async_block_till_done()

    for key, value in expected.items():
        state = hass.states.get(f"sensor.garden_{key}")
        assert state.state == str(value)
        registered = entity_registry.async_get(state.entity_id)
        assert registered.unique_id.startswith(f"network:{descriptor.dev_eui}:")

    device = device_registry.async_get_device_by_identifier(
        ("dragino_lorawan", f"network:{descriptor.dev_eui}"), config_entry.entry_id
    )
    assert device is not None
    assert device.name == "Garden"
    assert device.manufacturer == "Dragino"
    assert device.model == model.model_name
    assert device.config_entry_id == config_entry.entry_id

    mock_connection.disconnect()
    await hass.async_block_till_done()
    for key in expected:
        assert hass.states.get(f"sensor.garden_{key}").state == "unavailable"

    manager = config_entry.runtime_data
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert not manager.coordinators


@pytest.mark.parametrize("stack", LHT65.identifiers)
@pytest.mark.usefixtures("connection_entry", "entity_registry_enabled_by_default")
async def test_lht65_sensors(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_connection: MockConnection,
    descriptor: DeviceDescriptor,
    stack: str,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Replay the recorded LHT65 sensor payload."""
    await _test_device_sensors(
        hass,
        config_entry,
        mock_connection,
        descriptor,
        stack,
        LHT65,
        entity_registry,
        device_registry,
    )


@pytest.mark.parametrize("stack", LHT65N.identifiers)
@pytest.mark.usefixtures("connection_entry", "entity_registry_enabled_by_default")
async def test_lht65n_sensors(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_connection: MockConnection,
    descriptor: DeviceDescriptor,
    stack: str,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Replay the recorded LHT65N sensor payload."""
    await _test_device_sensors(
        hass,
        config_entry,
        mock_connection,
        descriptor,
        stack,
        LHT65N,
        entity_registry,
        device_registry,
    )


@pytest.mark.parametrize("stack", LHT52.identifiers)
@pytest.mark.usefixtures("connection_entry", "entity_registry_enabled_by_default")
async def test_lht52_sensors(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_connection: MockConnection,
    descriptor: DeviceDescriptor,
    stack: str,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Replay the recorded LHT52 sensor payload."""
    await _test_device_sensors(
        hass,
        config_entry,
        mock_connection,
        descriptor,
        stack,
        LHT52,
        entity_registry,
        device_registry,
    )


@pytest.mark.usefixtures("connection_entry", "entity_registry_enabled_by_default")
async def test_lht52_status(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_connection: MockConnection,
    descriptor: DeviceDescriptor,
) -> None:
    """Read LHT52 status reports and external probe connectivity."""
    mock_connection.emit(RemovedEvent(descriptor=descriptor))
    brand, model = LHT52.identifiers["tts"]
    descriptor = replace(descriptor, brand_id=brand, model_id=model)
    mock_connection.emit(AddedEvent(descriptor=descriptor))
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=dt_util.utcnow(),
            f_port=5,
            data=bytes.fromhex("090100010b0b3a"),
        )
    )
    await hass.async_block_till_done()
    assert hass.states.get("sensor.garden_firmware_version").state == "1.0.0"
    assert hass.states.get("sensor.garden_battery_voltage").state == "2.874"
    assert hass.states.get("sensor.garden_temperature").state == "unknown"
    probe = er.async_get(hass).async_get("binary_sensor.garden_external_probe")
    assert probe.disabled_by is None
    assert hass.states.get("binary_sensor.garden_external_probe").state == "unknown"
    for payload, expected in (
        ("08cd022008fc0161cd4edd", "on"),
        ("08cd02207fff0161cd4edd", "off"),
    ):
        mock_connection.emit(
            UplinkEvent(
                descriptor=descriptor,
                received_at=dt_util.utcnow(),
                f_port=2,
                data=bytes.fromhex(payload),
            )
        )
        await hass.async_block_till_done()
        state = hass.states.get("binary_sensor.garden_external_probe")
        assert state.state == expected
    await hass.config_entries.async_unload(config_entry.entry_id)


@pytest.mark.parametrize("stack", LDS02.identifiers)
@pytest.mark.usefixtures("connection_entry", "entity_registry_enabled_by_default")
async def test_lds02_sensors(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_connection: MockConnection,
    descriptor: DeviceDescriptor,
    stack: str,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Replay the recorded LDS02 sensor payload."""
    await _test_device_sensors(
        hass,
        config_entry,
        mock_connection,
        descriptor,
        stack,
        LDS02,
        entity_registry,
        device_registry,
    )


@pytest.mark.parametrize("stack", LWL02.identifiers)
@pytest.mark.usefixtures("connection_entry", "entity_registry_enabled_by_default")
async def test_lwl02_sensors(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_connection: MockConnection,
    descriptor: DeviceDescriptor,
    stack: str,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Replay the recorded LWL02 sensor payload."""
    await _test_device_sensors(
        hass,
        config_entry,
        mock_connection,
        descriptor,
        stack,
        LWL02,
        entity_registry,
        device_registry,
    )


@pytest.mark.parametrize("stack", CPL03LB.identifiers)
@pytest.mark.usefixtures("connection_entry", "entity_registry_enabled_by_default")
async def test_cpl03lb_sensors(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_connection: MockConnection,
    descriptor: DeviceDescriptor,
    stack: str,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Replay the recorded CPL03-LB sensor payload."""
    await _test_device_sensors(
        hass,
        config_entry,
        mock_connection,
        descriptor,
        stack,
        CPL03LB,
        entity_registry,
        device_registry,
    )


@pytest.mark.parametrize("stack", LDDS75.identifiers)
@pytest.mark.usefixtures("connection_entry", "entity_registry_enabled_by_default")
async def test_ldds75_sensors(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_connection: MockConnection,
    descriptor: DeviceDescriptor,
    stack: str,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Replay the recorded LDDS75 sensor payload."""
    await _test_device_sensors(
        hass,
        config_entry,
        mock_connection,
        descriptor,
        stack,
        LDDS75,
        entity_registry,
        device_registry,
    )


@pytest.mark.parametrize("stack", DDS45LB.identifiers)
@pytest.mark.usefixtures("connection_entry", "entity_registry_enabled_by_default")
async def test_dds45lb_sensors(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_connection: MockConnection,
    descriptor: DeviceDescriptor,
    stack: str,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Replay the recorded DDS45-LB sensor payload."""
    await _test_device_sensors(
        hass,
        config_entry,
        mock_connection,
        descriptor,
        stack,
        DDS45LB,
        entity_registry,
        device_registry,
    )


@pytest.mark.parametrize("stack", LSE01.identifiers)
@pytest.mark.usefixtures("connection_entry", "entity_registry_enabled_by_default")
async def test_lse01_sensors(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_connection: MockConnection,
    descriptor: DeviceDescriptor,
    stack: str,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Replay the recorded LSE01 sensor payload."""
    await _test_device_sensors(
        hass,
        config_entry,
        mock_connection,
        descriptor,
        stack,
        LSE01,
        entity_registry,
        device_registry,
    )


@pytest.mark.usefixtures("connection_entry")
async def test_lse01_interrupt(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_connection: MockConnection,
    descriptor: DeviceDescriptor,
) -> None:
    """Fire the LSE01 interrupt event for an interrupt-triggered reading."""
    mock_connection.emit(RemovedEvent(descriptor=descriptor))
    brand, model = LSE01.identifiers["tts"]
    descriptor = replace(descriptor, brand_id=brand, model_id=model)
    mock_connection.emit(AddedEvent(descriptor=descriptor))
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("event.garden_interrupt").state == "unknown"
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=dt_util.utcnow(),
            f_port=2,
            data=bytes.fromhex("0d1300d508f707a1004e11"),
        )
    )
    await hass.async_block_till_done()
    state = hass.states.get("event.garden_interrupt")
    assert state.attributes["event_type"] == "triggered"
    await hass.config_entries.async_unload(config_entry.entry_id)


@pytest.mark.parametrize("stack", LT22222L.identifiers)
@pytest.mark.usefixtures("connection_entry", "entity_registry_enabled_by_default")
async def test_lt22222_sensors(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_connection: MockConnection,
    descriptor: DeviceDescriptor,
    stack: str,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """Replay the recorded LT-22222-L sensor payload."""
    await _test_device_sensors(
        hass,
        config_entry,
        mock_connection,
        descriptor,
        stack,
        LT22222L,
        entity_registry,
        device_registry,
    )


@pytest.mark.usefixtures("connection_entry")
async def test_later_device(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_connection: MockConnection,
    descriptor: DeviceDescriptor,
) -> None:
    """Add devices after setup and update their names."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    added = replace(descriptor, dev_eui="0201010101010102", name="Second")
    mock_connection.emit(AddedEvent(descriptor=added))
    await hass.async_block_till_done()
    entity = er.async_get(hass).async_get("sensor.second_temperature")
    assert entity is not None
    mock_connection.emit(UpdatedEvent(descriptor=replace(added, name="Renamed")))
    await hass.async_block_till_done()
    assert (
        config_entry.runtime_data.coordinators[
            ("network", added.dev_eui)
        ].data.descriptor.name
        == "Renamed"
    )
    await hass.config_entries.async_unload(config_entry.entry_id)


@pytest.mark.usefixtures("connection_entry")
async def test_optional_probes(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    """Disable optional LHT65 probes until the user enables them."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    for key in ("illuminance", "external_voltage", "external_count"):
        entity = registry.async_get(f"sensor.garden_{key}")
        assert entity.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert registry.async_get("sensor.garden_battery_voltage").disabled_by is None
    await hass.config_entries.async_unload(config_entry.entry_id)
