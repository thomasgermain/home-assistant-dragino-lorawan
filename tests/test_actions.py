"""Atomic multi-value actions for Dragino device settings."""

from datetime import UTC, datetime, timedelta

from dragino_lorawan import CPL03LB
from homeassistant.components.lorawan import device_identifier
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.service import async_get_all_descriptions
from lorawan_connection import DeviceDescriptor, UplinkEvent
from lorawan_connection.mock import MockConnection
import pytest
from pytest_homeassistant.common import MockConfigEntry
import voluptuous as vol

from custom_components.dragino_lorawan.const import DOMAIN


@pytest.fixture
def descriptor() -> DeviceDescriptor:
    """Describe a CPL03-LB on the TTS backend."""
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
async def setup_cpl03lb(
    hass: HomeAssistant,
    connection_entry: MockConfigEntry,
    config_entry: MockConfigEntry,
    mock_connection: MockConnection,
    descriptor: DeviceDescriptor,
) -> str:
    """Set up a device and observe the mode and firmware needed by its actions."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    now = datetime.now(UTC)
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=now,
            f_port=5,
            data=bytes.fromhex("20011401ff0b45"),
        )
    )
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=now + timedelta(seconds=1),
            f_port=6,
            data=bytes.fromhex("08000001000002000003"),
        )
    )
    await hass.async_block_till_done()
    coordinator = config_entry.runtime_data.coordinators[
        ("network", descriptor.dev_eui)
    ]
    device = dr.async_get(hass).async_get_device_by_identifier(
        device_identifier(DOMAIN, coordinator.data), config_entry.entry_id
    )
    assert device is not None
    return device.id


@pytest.mark.usefixtures("setup_cpl03lb")
async def test_cpl03lb_atomic_actions(
    hass: HomeAssistant, setup_cpl03lb: str, mock_connection: MockConnection
) -> None:
    """Each action supplies all related settings and preserves exact wire values."""
    await hass.services.async_call(
        DOMAIN,
        "cpl03lb_set_mod2_trigger",
        {
            "device_id": setup_cpl03lb,
            "channel": 2,
            "rising": True,
            "delay_milliseconds": 20,
        },
        blocking=True,
    )
    (downlink,) = mock_connection.downlinks.values()
    assert downlink.data.hex() == "a402010014"

    mock_connection.downlinks.clear()
    data = {
        "device_id": setup_cpl03lb,
        "enabled": True,
        "pa8_threshold": 600,
        "pa4_threshold": 0,
        "pb15_threshold": 0,
    }
    descriptions = await async_get_all_descriptions(hass)
    fields = descriptions[DOMAIN]["cpl03lb_set_report_on_change"]["fields"]
    assert set(fields) == data.keys()
    assert all(field["required"] for field in fields.values())
    await hass.services.async_call(
        DOMAIN,
        "cpl03lb_set_report_on_change",
        data,
        blocking=True,
    )
    (downlink,) = mock_connection.downlinks.values()
    assert downlink.data.hex() == "a801025800000000"


@pytest.mark.usefixtures("setup_cpl03lb")
async def test_cpl03lb_action_rejects_invalid_values(
    hass: HomeAssistant, setup_cpl03lb: str, mock_connection: MockConnection
) -> None:
    """Invalid complete configurations are rejected before downlink submission."""
    with pytest.raises((ServiceValidationError, vol.Invalid)):
        await hass.services.async_call(
            DOMAIN,
            "cpl03lb_set_report_on_change",
            {
                "device_id": setup_cpl03lb,
                "enabled": True,
                "pa8_threshold": 65536,
                "pa4_threshold": 0,
                "pb15_threshold": 0,
            },
            blocking=True,
        )
    assert not mock_connection.downlinks
