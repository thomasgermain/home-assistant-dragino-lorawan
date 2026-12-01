"""Test Dragino integration setup and lifecycle."""

from datetime import timedelta
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.lorawan import async_register_connection
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from lorawan_connection import ConnectionUnavailable, DeviceDescriptor, UplinkEvent
from lorawan_connection.mock import MockConnection
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed


@pytest.mark.usefixtures("connection_entry")
async def test_setup_retries_after_connection_recovers(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_connection: MockConnection,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Retry a failed subscription and create entities once the backend recovers."""
    await hass.async_start()
    with patch.object(
        mock_connection,
        "async_subscribe",
        side_effect=ConnectionUnavailable("Backend unavailable"),
    ):
        assert not await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.SETUP_RETRY
    assert not hass.states.async_all("sensor")

    freezer.tick(timedelta(seconds=60))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done(wait_background_tasks=True)

    assert config_entry.state is ConfigEntryState.LOADED
    assert hass.states.get("sensor.garden_temperature").state == "unknown"


async def test_reconnect(
    hass: HomeAssistant,
    connection_entry: MockConfigEntry,
    config_entry: MockConfigEntry,
    mock_connection: MockConnection,
    descriptor: DeviceDescriptor,
) -> None:
    """Resume readings after a replacement connection is registered."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    mock_connection.disconnect()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.garden_temperature").state == "unavailable"

    replacement = MockConnection([descriptor], stack_type="tts")
    unregister = await async_register_connection(
        hass, connection_entry, connection=replacement
    )
    await hass.async_block_till_done()
    replacement.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=dt_util.utcnow(),
            f_port=2,
            data=bytes.fromhex("cbf60b0d0376010add7fff"),
        )
    )
    await hass.async_block_till_done()
    assert hass.states.get("sensor.garden_temperature").state == "28.29"
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    unregister()


@pytest.mark.usefixtures("connection_entry")
async def test_unload_failure(
    hass: HomeAssistant, config_entry: MockConfigEntry
) -> None:
    """Keep the manager running if a platform cannot unload."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    manager = config_entry.runtime_data
    with patch(
        "homeassistant.config_entries.ConfigEntries.async_unload_platforms",
        return_value=False,
    ):
        assert not await hass.config_entries.async_unload(config_entry.entry_id)
    assert config_entry.runtime_data is manager
