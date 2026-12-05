"""LDDS75 catalog discovery and non-optimistic application commands."""

from collections.abc import Callable
from datetime import UTC, datetime
from unittest.mock import patch

from dragino_lorawan import LDDS75
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from lorawan_connection import DeviceDescriptor, DownlinkError, UplinkEvent
from lorawan_connection.mock import MockConnection
import pytest
from pytest_homeassistant.common import MockConfigEntry


@pytest.fixture
def descriptor() -> DeviceDescriptor:
    """Describe the device using its catalog identity."""
    brand, model = LDDS75.identifiers["tts"]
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
async def test_catalog_readback(
    hass: HomeAssistant,
    descriptor: DeviceDescriptor,
    mock_connection: MockConnection,
    catalog_id: Callable[[str, str], str],
) -> None:
    """A valid extended frame does not invent a firmware capability or interval."""
    entity_id = catalog_id("binary_sensor", "supports_extended_payload")
    assert er.async_get(hass).async_get(entity_id).unique_id == (
        f"network:{descriptor.dev_eui}:supports_extended_payload"
    )
    assert hass.states.get(entity_id).state == "unknown"
    mock_connection.emit(
        UplinkEvent(
            descriptor=descriptor,
            received_at=datetime.now(UTC),
            f_port=2,
            data=bytes.fromhex("0cf20aef0000e501"),
        )
    )
    await hass.async_block_till_done()
    assert hass.states.get("sensor.garden_distance").state == "2799"
    assert hass.states.get("binary_sensor.garden_ultrasonic_probe").state == "on"
    assert hass.states.get(entity_id).state == "unknown"
    assert (
        hass.states.get(catalog_id("number", "reporting_interval")).state == "unknown"
    )


@pytest.mark.usefixtures("setup_device")
@pytest.mark.parametrize(
    ("value", "payload"), [(1, "01000001"), (60, "0100003c"), (16777215, "01ffffff")]
)
async def test_interval_command(
    hass: HomeAssistant,
    mock_connection: MockConnection,
    value: int,
    payload: str,
    catalog_id: Callable[[str, str], str],
) -> None:
    """Record exact bytes while retaining write-only unknown state."""
    entity_id = catalog_id("number", "reporting_interval")
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": entity_id, "value": value},
        blocking=True,
    )
    downlink = next(iter(mock_connection.downlinks.values()))
    assert downlink.data.hex() == payload
    assert downlink.f_port == 2
    assert downlink.confirmed is False
    state = hass.states.get(entity_id)
    assert state.state == "unknown"
    assert state.attributes["last_requested"] == value
    assert state.attributes["readback"] == "write_only"
    assert state.attributes["request_is_confirmation"] is False


@pytest.mark.usefixtures("setup_device")
async def test_interval_errors(
    hass: HomeAssistant,
    mock_connection: MockConnection,
    catalog_id: Callable[[str, str], str],
) -> None:
    """Reject invalid ranges and propagate transport failure without local state."""
    entity_id = catalog_id("number", "reporting_interval")
    for value in (0, 16777216, 1.5):
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                "number",
                "set_value",
                {"entity_id": entity_id, "value": value},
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
            "number",
            "set_value",
            {"entity_id": entity_id, "value": 60},
            blocking=True,
        )
    state = hass.states.get(entity_id)
    assert state.state == "unknown"
    assert state.attributes["last_requested"] is None
