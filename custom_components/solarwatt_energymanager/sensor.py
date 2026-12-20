"""Platform for SOLARWATT EnergyManager sensors."""
from __future__ import annotations
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from .const import COORDINATOR, DOMAIN
from .sensor_factory import (create_sensors)
import logging

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities
):
    """Add EnergyManager Sensors."""
    # The coordinator is created, and its first refresh has already succeeded,
    # in __init__.async_setup_entry, so coordinator.data is populated here.
    coordinator = hass.data[DOMAIN][entry.entry_id][COORDINATOR]
    entities = create_sensors(coordinator, coordinator.data)
    _LOGGER.info("sensor.async_setup_entry: created %d sensor entities", len(entities))
    async_add_entities(entities)
