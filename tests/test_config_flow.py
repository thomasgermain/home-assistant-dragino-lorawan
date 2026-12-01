"""Test user setup and LoRaWAN discovery."""

from collections.abc import Generator
from dataclasses import replace
from unittest.mock import patch

from dragino_lorawan import DraginoDevice
from homeassistant.components.lorawan import (
    LoRaWANDiscoveryInfo,
    async_register_connection,
)
from homeassistant.config_entries import SOURCE_INTEGRATION_DISCOVERY, SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from lorawan_connection import (
    AddedEvent,
    ConnectionUnavailable,
    DeviceDescriptor,
    RemovedEvent,
)
from lorawan_connection.mock import MockConnection
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.dragino_lorawan.const import DOMAIN

from .const import CATALOG_MODELS


@pytest.fixture(autouse=True)
def mock_discovery() -> Generator[None]:
    """Start flows explicitly instead of scheduling them during registration."""
    with patch(
        "homeassistant.components.lorawan.connection.discovery_flow.async_create_flow"
    ):
        yield


def _replace_only_device(
    connection: MockConnection,
    descriptor: DeviceDescriptor,
    replacement: DeviceDescriptor,
) -> None:
    """Replace the mock's initial descriptor."""
    connection.emit(RemovedEvent(descriptor=descriptor))
    connection.stack_type = replacement.stack
    connection.emit(AddedEvent(descriptor=replacement))


@pytest.mark.parametrize(
    ("source", "data"),
    [(SOURCE_USER, None), (SOURCE_INTEGRATION_DISCOVERY, LoRaWANDiscoveryInfo())],
)
@pytest.mark.parametrize(("stack", "model"), CATALOG_MODELS)
@pytest.mark.usefixtures("connection_entry")
async def test_setup(
    hass: HomeAssistant,
    source: str,
    data: LoRaWANDiscoveryInfo | None,
    mock_connection: MockConnection,
    descriptor: DeviceDescriptor,
    stack: str,
    model: type[DraginoDevice],
) -> None:
    """Both entry points accept every supported catalog identity."""
    _replace_only_device(
        mock_connection,
        descriptor,
        replace(
            descriptor,
            stack=stack,
            brand_id=model.identifiers[stack][0],
            model_id=model.identifiers[stack][1],
        ),
    )
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": source}, data=data
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "confirm"
    with patch(
        "custom_components.dragino_lorawan.async_setup_entry", return_value=None
    ) as setup:
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
        await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Dragino"
    assert result["data"] == {}
    assert result["result"].unique_id == DOMAIN
    setup.assert_called_once()


@pytest.mark.parametrize("unique_id", [None, DOMAIN])
@pytest.mark.parametrize(
    ("source", "data"),
    [(SOURCE_USER, None), (SOURCE_INTEGRATION_DISCOVERY, LoRaWANDiscoveryInfo())],
)
async def test_already_configured(
    hass: HomeAssistant,
    source: str,
    data: LoRaWANDiscoveryInfo | None,
    unique_id: str | None,
) -> None:
    """Only one Dragino entry is needed for all connections."""
    MockConfigEntry(domain=DOMAIN, unique_id=unique_id).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": source}, data=data
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1


@pytest.mark.usefixtures("connection_entry")
async def test_duplicate_discovery(hass: HomeAssistant) -> None:
    """Concurrent discoveries share one confirmation flow."""
    await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_INTEGRATION_DISCOVERY},
        data=LoRaWANDiscoveryInfo(),
    )
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_INTEGRATION_DISCOVERY},
        data=LoRaWANDiscoveryInfo(),
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_in_progress"


@pytest.mark.parametrize(
    ("source", "data"),
    [(SOURCE_USER, None), (SOURCE_INTEGRATION_DISCOVERY, LoRaWANDiscoveryInfo())],
)
async def test_no_connections(
    hass: HomeAssistant, source: str, data: LoRaWANDiscoveryInfo | None
) -> None:
    """Explain that a LoRaWAN backend must be configured first."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": source}, data=data
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_lorawan_connections"


@pytest.mark.usefixtures("connection_entry")
async def test_empty_connection(
    hass: HomeAssistant, mock_connection: MockConnection
) -> None:
    """An empty backend cannot create a Dragino entry."""
    mock_connection.devices.clear()
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_supported_devices"


@pytest.mark.parametrize(
    ("brand_id", "model_id"),
    [("dragino", "unknown"), (999, "lht65"), ("dragino", "custom-profile")],
)
@pytest.mark.usefixtures("connection_entry")
async def test_unsupported_device(
    hass: HomeAssistant,
    mock_connection: MockConnection,
    descriptor: DeviceDescriptor,
    brand_id: int | str,
    model_id: str,
) -> None:
    """Require both official catalog identifiers."""
    _replace_only_device(
        mock_connection,
        descriptor,
        replace(descriptor, brand_id=brand_id, model_id=model_id),
    )
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_supported_devices"


@pytest.mark.usefixtures("connection_entry")
async def test_device_removed_before_confirmation(
    hass: HomeAssistant,
    mock_connection: MockConnection,
    descriptor: DeviceDescriptor,
) -> None:
    """A removed device cannot leave an empty integration configured."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    mock_connection.emit(RemovedEvent(descriptor=descriptor))
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_supported_devices"


@pytest.mark.usefixtures("connection_entry")
async def test_connection_unavailable(
    hass: HomeAssistant, mock_connection: MockConnection
) -> None:
    """Explain a backend failure while reading its devices."""
    with patch.object(
        mock_connection, "async_subscribe", side_effect=ConnectionUnavailable
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_USER}
        )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_lorawan_connections"


@pytest.mark.parametrize("error", [None, ConnectionUnavailable])
@pytest.mark.usefixtures("connection_entry")
async def test_supported_device_on_another_connection(
    hass: HomeAssistant,
    mock_connection: MockConnection,
    descriptor: DeviceDescriptor,
    error: type[ConnectionUnavailable] | None,
) -> None:
    """Check later connections when the first is empty or unavailable."""
    mock_connection.devices.clear()
    other_entry = MockConfigEntry(domain="test_connection", entry_id="other")
    other_entry.add_to_hass(hass)
    other_connection = MockConnection([replace(descriptor, network_id="other")])
    unsubscribe = await async_register_connection(
        hass, other_entry, connection=other_connection
    )
    with patch.object(
        mock_connection,
        "async_subscribe",
        wraps=mock_connection.async_subscribe,
        side_effect=error,
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_USER}
        )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "confirm"
    unsubscribe()
