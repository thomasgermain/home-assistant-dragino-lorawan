"""LHT65N status reports and requests."""

from datetime import UTC, datetime

from dragino_lorawan import LHT65N
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from lorawan_connection import DeviceDescriptor, UplinkEvent
from lorawan_connection.mock import MockConnection
import pytest
from pytest_homeassistant.common import MockConfigEntry


@pytest.fixture
def descriptor() -> DeviceDescriptor:
    """Use the ChirpStack catalog identity, the only one for the LHT65N."""
    brand_id, model_id = LHT65N.identifiers["chirpstack"]
    return DeviceDescriptor(
        network_id="network",
        dev_eui="0201010101010101",
        name="Garden",
        application_id="application",
        profile_id="local-profile",
        stack="chirpstack",
        brand_id=brand_id,
        model_id=model_id,
    )


@pytest.fixture
def mock_connection(descriptor: DeviceDescriptor) -> MockConnection:
    """Connect a ChirpStack backend."""
    return MockConnection([descriptor], stack_type="chirpstack")


@pytest.mark.usefixtures("connection_entry")
async def test_status(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
) -> None:
    """Request device status and show the firmware and battery it reports."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    humidity = registry.async_get("sensor.garden_external_humidity")
    assert humidity.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert registry.async_get("sensor.garden_battery") is not None

    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": "button.garden_request_device_status"},
        blocking=True,
    )
    (downlink,) = mock_connection.downlinks.values()
    assert downlink.f_port == 2
    assert downlink.data == b"\x26\x01"
    assert downlink.confirmed is False

    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=datetime.now(UTC),
            f_port=5,
            data=bytes.fromhex("0b014001ff0c4e"),
        )
    )
    await hass.async_block_till_done()
    assert hass.states.get("sensor.garden_firmware_version").state == "1.4.0"
    assert hass.states.get("sensor.garden_temperature").state == "unknown"
    await hass.config_entries.async_unload(config_entry.entry_id)
