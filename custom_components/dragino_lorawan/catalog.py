"""Register device-local catalogs for existing and newly discovered devices."""

from homeassistant.core import callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import DraginoConfigEntry
from .coordinator import DraginoCoordinator
from .model_entities import create_entities
from .models import CATALOGS


@callback
def async_setup_catalog(
    entry: DraginoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
    platform: str,
) -> None:
    """Subscribe using the same manager-owned lifecycle as existing entities."""

    @callback
    def added(coordinator: DraginoCoordinator) -> None:
        for catalog in CATALOGS:
            if isinstance(coordinator.data, catalog.DEVICE_TYPE):
                async_add_entities(
                    create_entities(coordinator, catalog.SPECS, platform)
                )
                break

    entry.async_on_unload(entry.runtime_data.subscribe_coordinator_added(added))
