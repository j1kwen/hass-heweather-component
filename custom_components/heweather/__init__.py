"""The HeFeng Weather integration."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import logging
from types import MappingProxyType

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryError,
    ConfigEntryNotReady,
)
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import HeWeatherAuthError, HeWeatherConnectionError, QWeatherClient
from .const import (
    AUTH_API_KEY,
    CONF_API_HOST,
    CONF_API_KEY,
    CONF_AUTH_METHOD,
    CONF_DISASTERLEVEL,
    CONF_DISASTERMSG,
    CONF_ID,
    CONF_LOCATION,
    CONF_LOCATION_NAME,
    CONF_NAME,
    CONF_OPTIONS,
    CONF_UPDATE_INTERVAL,
    DEFAULT_UPDATE_INTERVAL,
    LEGACY_API_HOST,
    MINOR_VERSION,
    SUBENTRY_REGION,
    VERSION,
)
from .coordinator import ConsoleCoordinator, RegionCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR]


@dataclass
class HeWeatherRuntimeData:
    """Runtime data for one config entry."""

    client: QWeatherClient
    regions: dict[str, RegionCoordinator]
    console: ConsoleCoordinator


type HeWeatherConfigEntry = ConfigEntry[HeWeatherRuntimeData]


def _create_client(entry: ConfigEntry, hass: HomeAssistant) -> QWeatherClient:
    """Create an API client from a config entry."""
    credentials = {
        key: value
        for key, value in entry.data.items()
        if key not in (CONF_API_HOST, CONF_AUTH_METHOD)
    }
    return QWeatherClient(
        async_get_clientsession(hass),
        entry.data[CONF_API_HOST],
        entry.data[CONF_AUTH_METHOD],
        credentials,
    )


async def async_setup_entry(hass: HomeAssistant, entry: HeWeatherConfigEntry) -> bool:
    """Set up HeFeng Weather from a config entry."""
    client = _create_client(entry, hass)

    regions: dict[str, RegionCoordinator] = {}
    for subentry in entry.get_subentries_of_type(SUBENTRY_REGION):
        regions[subentry.subentry_id] = RegionCoordinator(
            hass, entry, client, dict(subentry.data)
        )

    console = ConsoleCoordinator(hass, entry, client)

    try:
        if regions:
            await asyncio.gather(
                *(
                    coordinator.async_config_entry_first_refresh()
                    for coordinator in regions.values()
                )
            )
        try:
            await console.async_config_entry_first_refresh()
        except (ConfigEntryNotReady, HeWeatherConnectionError, HeWeatherAuthError) as err:
            _LOGGER.warning("Could not load console data: %s", err)
    except ConfigEntryAuthFailed:
        raise
    except HeWeatherConnectionError as err:
        raise ConfigEntryError(f"Cannot connect to HeFeng Weather: {err}") from err

    entry.runtime_data = HeWeatherRuntimeData(client, regions, console)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_update_listener(
    hass: HomeAssistant, entry: HeWeatherConfigEntry
) -> None:
    """Reload the entry when the console polling options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: HeWeatherConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate a version 1 (one entry per region) entry to version 2."""
    if entry.version >= VERSION:
        return True

    if entry.version == 1:
        old = dict(entry.data)
        new_data = {
            CONF_API_HOST: LEGACY_API_HOST,
            CONF_AUTH_METHOD: AUTH_API_KEY,
            CONF_API_KEY: old.get("key", ""),
        }
        region_data = {
            CONF_LOCATION: old.get(CONF_LOCATION),
            CONF_NAME: old.get(CONF_NAME),
            CONF_ID: old.get(CONF_ID),
            CONF_OPTIONS: old.get(CONF_OPTIONS, []),
            CONF_DISASTERLEVEL: old.get(CONF_DISASTERLEVEL, "3"),
            CONF_DISASTERMSG: old.get(CONF_DISASTERMSG, "allmsg"),
            CONF_LOCATION_NAME: old.get(CONF_LOCATION_NAME),
            CONF_UPDATE_INTERVAL: DEFAULT_UPDATE_INTERVAL,
        }
        hass.config_entries.async_update_entry(
            entry,
            data=new_data,
            version=VERSION,
            minor_version=MINOR_VERSION,
            unique_id=f"{LEGACY_API_HOST}|{old.get('key', '')}|{old.get(CONF_LOCATION)}",
        )
        try:
            hass.config_entries.async_add_subentry(
                entry,
                ConfigSubentry(
                    data=MappingProxyType(region_data),
                    subentry_type=SUBENTRY_REGION,
                    title=str(old.get(CONF_NAME) or old.get(CONF_LOCATION)),
                    unique_id=str(old.get(CONF_LOCATION)),
                ),
            )
        except Exception as err:  # pragma: no cover - defensive
            raise ConfigEntryError(f"Could not migrate region: {err}") from err
        _LOGGER.info("Migrated HeFeng Weather entry %s to version 2", entry.entry_id)
    return True
