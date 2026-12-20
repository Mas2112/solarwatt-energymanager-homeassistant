"""The solarwatt_energymanager integration."""
from __future__ import annotations

import asyncio
from datetime import timedelta
import logging

import async_timeout

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import CONFIG_HOST, COORDINATOR, DOMAIN, ENERGY_MANAGER, POLL_INTERVAL

# Do a lazy import of the upstream client inside runtime functions to avoid
# failing module import when the dependency is not installed. Importing the
# client at module level can cause Home Assistant to mark the integration's
# config flow as an invalid handler if the package is missing.

_LOGGER = logging.getLogger(__name__)

PLATFORMS = ["sensor"]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up solarwatt_energymanager from a config entry."""
    host = entry.data[CONFIG_HOST]
    poll_interval: int = 10
    if POLL_INTERVAL in entry.data:
        try:
            poll_interval = int(entry.data[POLL_INTERVAL])
        except:
            poll_interval = 10

    _LOGGER.info("async_setup_entry: setting up SOLARWATT EnergyManager for host=%s, poll_interval=%s", host, poll_interval)

    try:
        _LOGGER.debug("async_setup_entry: importing solarwatt_energymanager")
        import solarwatt_energymanager as em
        energy_manager = em.EnergyManager(host)
    except Exception as exc:
        raise ConfigEntryNotReady(f"Could not create EnergyManager client for {host}: {exc}") from exc

    async def async_get_data():
        """Fetch data from EnergyManager."""
        _LOGGER.debug("async_get_data: fetching data from EnergyManager")
        data = None
        try:
            # Note: asyncio.TimeoutError and aiohttp.ClientError are already
            # handled by the data update coordinator.
            _LOGGER.debug("async_get_data: calling energy_manager.get_data() with timeout %s seconds", poll_interval)
            async with async_timeout.timeout(poll_interval):
                data = await energy_manager.get_data()
            _LOGGER.debug("async_get_data: successfully fetched data, type=%s", type(data).__name__)
        except asyncio.TimeoutError as timeout_err:
            _LOGGER.error("async_get_data: timeout after %s seconds: %s", poll_interval, timeout_err)
            raise UpdateFailed(f"Timeout communicating with EnergyManager: {timeout_err}")
        except HomeAssistantError as err:
            _LOGGER.error("async_get_data: HomeAssistantError: %s", err, exc_info=err)
            raise UpdateFailed(f"Error communicating with EnergyManager: {err}")
        except Exception as exc:
            _LOGGER.error("async_get_data: unexpected exception type %s: %s", type(exc).__name__, exc, exc_info=exc)
            raise UpdateFailed(f"Unexpected error communicating with EnergyManager: {exc}")

        if data is None:
            _LOGGER.error("async_get_data: EnergyManager returned None")
            raise UpdateFailed("EnergyManager failed to return data")
        return data

    coordinator = DataUpdateCoordinator(
        hass,
        _LOGGER,
        name="Process EnergyManager Data",
        update_interval=timedelta(seconds=poll_interval),
        update_method=async_get_data,
    )

    # The first refresh has to happen here, before the platforms are forwarded.
    # If the EnergyManager is not reachable yet it raises ConfigEntryNotReady,
    # and Home Assistant retries the whole entry setup with backoff until it is.
    # Raised from a forwarded platform instead, the same exception is only
    # logged: the entry stays loaded with no sensors and is never retried.
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = {
        ENERGY_MANAGER: energy_manager,
        POLL_INTERVAL: poll_interval,
        COORDINATOR: coordinator,
    }

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry. No need to call any cleanup for the EnergyManager object."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)

    return unload_ok
