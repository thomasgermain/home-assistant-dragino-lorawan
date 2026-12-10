"""DDS45-LB probe state and interrupt events."""

from datetime import timedelta

from dragino_lorawan import DDS45LB
from homeassistant.const import EVENT_STATE_CHANGED
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from lorawan_connection import DeviceDescriptor, UplinkEvent
from lorawan_connection.mock import MockConnection
import pytest
from pytest_homeassistant.common import MockConfigEntry


@pytest.fixture
def descriptor() -> DeviceDescriptor:
    """Use the DDS45-LB catalog identity."""
    brand_id, model_id = DDS45LB.identifiers["tts"]
    return DeviceDescriptor(
        network_id="network",
        dev_eui="0201010101010101",
        name="Garden",
        application_id="app",
        profile_id="profile",
        stack="tts",
        brand_id=brand_id,
        model_id=model_id,
    )


@pytest.mark.usefixtures("connection_entry", "entity_registry_enabled_by_default")
async def test_probe_and_interrupt(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
) -> None:
    """Show probe connectivity and fire once per interrupt-triggered reading."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    probe = er.async_get(hass).async_get("binary_sensor.garden_ultrasonic_probe")
    assert probe.entity_category is er.EntityCategory.DIAGNOSTIC
    assert hass.states.get("binary_sensor.garden_ultrasonic_probe").state == "unknown"
    assert hass.states.get("event.garden_interrupt").state == "unknown"

    now = dt_util.utcnow()
    fired: list[Event] = []

    @callback
    def record(event: Event) -> None:
        if event.data["entity_id"] == "event.garden_interrupt":
            fired.append(event)

    hass.bus.async_listen(EVENT_STATE_CHANGED, record)

    def emit(payload: str, seconds: int) -> None:
        mock_connection.emit(
            UplinkEvent(
                descriptor=descriptor,
                received_at=now + timedelta(seconds=seconds),
                f_port=2,
                data=bytes.fromhex(payload),
            )
        )

    emit("0cfc051e000ccc01", 1)
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.garden_ultrasonic_probe").state == "on"
    assert hass.states.get("event.garden_interrupt").state == "unknown"

    emit("0cfc051e010ccc00", 2)
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.garden_ultrasonic_probe").state == "off"
    state = hass.states.get("event.garden_interrupt")
    assert state.state != "unknown"
    assert state.attributes["event_type"] == "triggered"
    assert len(fired) == 1

    # A retransmitted older reading and later timer readings do not fire again.
    emit("0cfc051e010ccc01", 0)
    emit("0cfc051e000ccc01", 3)
    await hass.async_block_till_done()
    assert len(fired) == 1
    await hass.config_entries.async_unload(config_entry.entry_id)
