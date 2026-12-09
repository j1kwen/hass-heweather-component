"""The HeFeng Weather integration."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import logging
from types import MappingProxyType
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryError,
    ConfigEntryNotReady,
)

from .api import (
    HeWeatherAuthError,
    HeWeatherConnectionError,
    HeWeatherPermissionError,
    QWeatherClient,
)
from .const import (
    AUTH_API_KEY,
    CONF_API_HOST,
    CONF_API_KEY,
    CONF_AUTH_METHOD,
    CONF_CONSOLE_INTERVAL,
    CONF_DISASTERLEVEL,
    CONF_DISASTERMSG,
    CONF_ID,
    CONF_LATITUDE,
    CONF_LOCATION,
    CONF_LOCATION_NAME,
    CONF_LONGITUDE,
    CONF_NAME,
    CONF_OPTIONS,
    CONF_TRACKED_ENTITY,
    CONF_UPDATE_INTERVAL,
    CURRENT_LOCATION_ID,
    DEFAULT_DISASTER_LEVEL,
    DEFAULT_UPDATE_INTERVAL,
    LEGACY_API_HOST,
    LEGACY_DISASTER_LEVEL,
    OPTION_KEY_ALIASES,
    MINOR_VERSION,
    SUBENTRY_REGION,
    VERSION,
)
from .coordinator import ConsoleCoordinator, RegionCoordinator
from .helpers import client_from_data
from .locations import async_coordinates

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
    return client_from_data(hass, dict(entry.data))


async def async_setup_entry(hass: HomeAssistant, entry: HeWeatherConfigEntry) -> bool:
    """Set up HeFeng Weather from a config entry."""
    await _async_ensure_coordinates(hass, entry)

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
    """Reload the entry when its settings change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: HeWeatherConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_add_coordinates(
    hass: HomeAssistant, client: QWeatherClient, region: dict[str, Any]
) -> tuple[dict[str, Any], bool]:
    """Resolve a stored Location ID to coordinates.

    Coordinates come from the LocationList city list, which already ships
    latitude and longitude for every entry. GeoAPI is only a fallback for the
    rare Location ID the list does not contain, because GeoAPI is not served on
    the legacy public API Host.
    """
    location = region.get(CONF_LOCATION)
    coordinates = await async_coordinates(hass, location)
    if coordinates:
        return {
            **region,
            CONF_LATITUDE: coordinates[0],
            CONF_LONGITUDE: coordinates[1],
        }, True

    try:
        geo = await client.async_geo_lookup(str(location))
    except (
        HeWeatherAuthError,
        HeWeatherConnectionError,
        HeWeatherPermissionError,
        ValueError,
        KeyError,
    ) as err:
        _LOGGER.warning("Could not resolve coordinates for %s: %s", location, err)
        return region, False

    return {
        **region,
        CONF_LATITUDE: geo["lat"],
        CONF_LONGITUDE: geo["lon"],
    }, True


async def _async_ensure_coordinates(
    hass: HomeAssistant, entry: ConfigEntry
) -> None:
    """Fill in coordinates missing from fixed-city regions."""
    missing: list[str] = []
    for subentry in entry.get_subentries_of_type(SUBENTRY_REGION):
        data = dict(subentry.data)
        if data.get(CONF_LATITUDE) and data.get(CONF_LONGITUDE):
            continue
        if data.get(CONF_TRACKED_ENTITY):
            continue
        if data.get(CONF_LOCATION) == CURRENT_LOCATION_ID:
            continue
        coordinates = await async_coordinates(hass, data.get(CONF_LOCATION))
        if coordinates:
            hass.config_entries.async_update_subentry(
                entry,
                subentry,
                data={
                    **data,
                    CONF_LATITUDE: coordinates[0],
                    CONF_LONGITUDE: coordinates[1],
                },
            )
            continue
        missing.append(str(data.get(CONF_LOCATION)))
    if missing:
        raise ConfigEntryNotReady(
            f"Missing coordinates for {', '.join(missing)}; will retry"
        )


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate legacy entries and v2.1 regions to v1 coordinate-based APIs."""
    if entry.version > VERSION:
        return False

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
            CONF_DISASTERLEVEL: LEGACY_DISASTER_LEVEL.get(
                str(old.get(CONF_DISASTERLEVEL, "")), DEFAULT_DISASTER_LEVEL
            ),
            CONF_DISASTERMSG: old.get(CONF_DISASTERMSG, "allmsg"),
            CONF_LOCATION_NAME: old.get(CONF_LOCATION_NAME),
            CONF_UPDATE_INTERVAL: DEFAULT_UPDATE_INTERVAL,
        }
        region_data, _resolved = await _async_add_coordinates(
            hass, client_from_data(hass, new_data), region_data
        )
        hass.config_entries.async_update_entry(
            entry,
            data=new_data,
            version=VERSION,
            minor_version=MINOR_VERSION,
            unique_id=f"{LEGACY_API_HOST}|{old.get('key', '')}|{old.get(CONF_LOCATION)}",
        )
        hass.config_entries.async_add_subentry(
            entry,
            ConfigSubentry(
                data=MappingProxyType(region_data),
                subentry_type=SUBENTRY_REGION,
                title=str(old.get(CONF_NAME) or old.get(CONF_LOCATION)),
                unique_id=str(old.get(CONF_LOCATION)),
            ),
        )
        _LOGGER.info("Migrated legacy HeFeng Weather entry to v1 APIs")
        return True

    if entry.version == VERSION and entry.minor_version < MINOR_VERSION:
        if CONF_CONSOLE_INTERVAL not in entry.data and (
            option := entry.options.get(CONF_CONSOLE_INTERVAL)
        ):
            hass.config_entries.async_update_entry(
                entry,
                data={**dict(entry.data), CONF_CONSOLE_INTERVAL: option},
                options={},
            )
        client = _create_client(entry, hass)
        unresolved = False
        for subentry in list(entry.get_subentries_of_type(SUBENTRY_REGION)):
            data = dict(subentry.data)
            updates: dict[str, Any] = {}
            level = data.get(CONF_DISASTERLEVEL)
            if isinstance(level, str) and level in LEGACY_DISASTER_LEVEL:
                updates[CONF_DISASTERLEVEL] = LEGACY_DISASTER_LEVEL[level]
            options = data.get(CONF_OPTIONS)
            if isinstance(options, list):
                renamed = [OPTION_KEY_ALIASES.get(item, item) for item in options]
                if renamed != options:
                    updates[CONF_OPTIONS] = renamed
            has_coordinates = bool(
                data.get(CONF_LATITUDE) and data.get(CONF_LONGITUDE)
            )
            is_fixed_city = (
                bool(data.get(CONF_LOCATION))
                and not data.get(CONF_TRACKED_ENTITY)
                and data.get(CONF_LOCATION) != CURRENT_LOCATION_ID
            )
            if not has_coordinates and is_fixed_city:
                data, resolved = await _async_add_coordinates(hass, client, data)
                if not resolved:
                    unresolved = True
                else:
                    updates[CONF_LATITUDE] = data[CONF_LATITUDE]
                    updates[CONF_LONGITUDE] = data[CONF_LONGITUDE]
            if updates:
                hass.config_entries.async_update_subentry(
                    entry, subentry, data={**dict(subentry.data), **updates}
                )
        if unresolved:
            _LOGGER.warning(
                "Some regions still lack coordinates, retrying on next start"
            )
            return True
        hass.config_entries.async_update_entry(entry, minor_version=MINOR_VERSION)
        _LOGGER.info("Migrated HeFeng Weather regions to v1 APIs")
    return True
