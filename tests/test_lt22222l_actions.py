"""Atomic multi-value actions for LT-22222-L configuration."""

from datetime import UTC, datetime

from dragino_lorawan import LT22222L
from homeassistant.components.lorawan import device_identifier
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.service import async_get_all_descriptions
from lorawan_connection import DeviceDescriptor, UplinkEvent
from lorawan_connection.mock import MockConnection
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.dragino_lorawan.const import DOMAIN


@pytest.fixture
def descriptor() -> DeviceDescriptor:
    """Describe an LT-22222-L on the TTS backend."""
    brand, model = LT22222L.identifiers["tts"]
    return DeviceDescriptor(
        network_id="network",
        dev_eui="0201010101010101",
        name="Controller",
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
async def setup_lt22222l(
    hass: HomeAssistant,
    connection_entry: MockConfigEntry,
    config_entry: MockConfigEntry,
    mock_connection: MockConnection,
    descriptor: DeviceDescriptor,
) -> str:
    """Set up the device and establish its observed mode."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=datetime.now(UTC),
            f_port=2,
            data=bytes.fromhex("0000003c00000078000001"),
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


@pytest.mark.usefixtures("setup_lt22222l")
async def test_lt22222l_atomic_actions(
    hass: HomeAssistant, setup_lt22222l: str, mock_connection: MockConnection
) -> None:
    """Every action supplies all settings needed for its encoded command."""
    await hass.services.async_call(
        DOMAIN,
        "lt22222l_set_input_trigger",
        {
            "device_id": [setup_lt22222l],
            "channel": 1,
            "edge": "both",
            "duration_milliseconds": 20,
        },
        blocking=True,
    )
    (downlink,) = mock_connection.downlinks.values()
    assert downlink.data.hex() == "0901020014"

    mock_connection.downlinks.clear()
    await hass.services.async_call(
        DOMAIN,
        "lt22222l_set_analog_trigger_limits",
        {
            "device_id": setup_lt22222l,
            "current": True,
            "low1": 100,
            "high1": 200,
            "low2": 300,
            "high2": 400,
        },
        blocking=True,
    )
    (downlink,) = mock_connection.downlinks.values()
    assert downlink.data.hex() == "aa01006400c8012c0190"

    mock_connection.downlinks.clear()
    await hass.services.async_call(
        DOMAIN,
        "lt22222l_set_digital_output_timed",
        {
            "device_id": setup_lt22222l,
            "channel": 2,
            "on": True,
            "revert": False,
            "milliseconds": 100,
        },
        blocking=True,
    )
    (downlink,) = mock_connection.downlinks.values()
    assert downlink.data.hex() == "a9001101110064"

    mock_connection.downlinks.clear()
    data = {
        "device_id": setup_lt22222l,
        "relay1": True,
        "relay2": False,
        "revert": True,
        "milliseconds": 100,
    }
    descriptions = await async_get_all_descriptions(hass)
    fields = descriptions[DOMAIN]["lt22222l_set_relays_timed"]["fields"]
    assert set(fields) == data.keys()
    assert all(field["required"] for field in fields.values())
    await hass.services.async_call(
        DOMAIN,
        "lt22222l_set_relays_timed",
        data,
        blocking=True,
    )
    (downlink,) = mock_connection.downlinks.values()
    assert downlink.data.hex() == "0501100064"


@pytest.mark.usefixtures("setup_lt22222l")
async def test_long_timed_action_requires_reported_firmware(
    hass: HomeAssistant, setup_lt22222l: str, mock_connection: MockConnection
) -> None:
    """Do not submit a firmware-gated long latch with unknown firmware."""
    with pytest.raises(ServiceValidationError, match="firmware"):
        await hass.services.async_call(
            DOMAIN,
            "lt22222l_set_digital_output_timed",
            {
                "device_id": setup_lt22222l,
                "channel": 1,
                "on": True,
                "revert": True,
                "milliseconds": 65536,
            },
            blocking=True,
        )
    assert not mock_connection.downlinks


@pytest.mark.usefixtures("setup_lt22222l")
async def test_action_rejects_wrong_device_model(
    hass: HomeAssistant, setup_lt22222l: str, mock_connection: MockConnection
) -> None:
    """A device selector cannot route a model-specific action to another model."""
    with pytest.raises(ServiceValidationError, match="requires a"):
        await hass.services.async_call(
            DOMAIN,
            "cpl03lb_set_mod2_trigger",
            {
                "device_id": setup_lt22222l,
                "channel": 1,
                "rising": True,
                "delay_milliseconds": 20,
            },
            blocking=True,
        )
    assert not mock_connection.downlinks


@pytest.mark.usefixtures("setup_lt22222l")
async def test_actions_are_removed_on_unload(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    """Integration reloads do not leave stale global service handlers."""
    assert hass.services.has_service(DOMAIN, "lt22222l_set_relays_timed")
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert not hass.services.has_service(DOMAIN, "lt22222l_set_relays_timed")
    assert not hass.services.has_service(DOMAIN, "cpl03lb_set_mod2_trigger")
