"""Restore local intent without restoring or fabricating device configuration."""

from unittest.mock import patch

from dragino_lorawan import LWL02
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from lorawan_connection import DeviceDescriptor
from lorawan_connection.mock import MockConnection
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.dragino_lorawan.const import DOMAIN


@pytest.fixture
def descriptor() -> DeviceDescriptor:
    """Use a device whose reporting interval has no readback."""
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


@pytest.mark.usefixtures("connection_entry", "entity_registry_enabled_by_default")
async def test_requested_value_survives_reload(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_connection: MockConnection,
    descriptor: DeviceDescriptor,
) -> None:
    """Restoration never turns a write-only request into a confirmed reading."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    entity_id = er.async_get(hass).async_get_entity_id(
        "number", DOMAIN, f"network:{descriptor.dev_eui}:reporting_interval"
    )
    await hass.services.async_call(
        "number", "set_value", {"entity_id": entity_id, "value": 900}, blocking=True
    )
    state = hass.states.get(entity_id)
    assert state.state == "unknown"
    assert state.attributes["last_requested"] == 900
    with patch.object(mock_connection, "async_send_downlink") as send:
        await hass.config_entries.async_reload(config_entry.entry_id)
        await hass.async_block_till_done()
    send.assert_not_awaited()
    state = hass.states.get(entity_id)
    assert state.state == "unknown"
    assert state.attributes["last_requested"] == 900
    assert state.attributes["request_is_confirmation"] is False
