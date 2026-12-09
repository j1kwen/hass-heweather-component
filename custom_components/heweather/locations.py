"""Location list handling for the HeFeng Weather integration."""

from __future__ import annotations

import asyncio
import csv
import io
import logging
from typing import Any

import aiohttp

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

LOCATION_URL = (
    "https://raw.githubusercontent.com/qwd/LocationList/master/"
    "China-City-List-latest.csv"
)

DATA_LOCATIONS = "locations"

# Column positions of the China-City-List CSV.
COL_NAME_EN = 1
COL_PROVINCE = 6
COL_CITY_EN = 8
COL_PROVINCE_ZH = 7
COL_CITY_ZH = 9
COL_DISTRICT_ZH = 2
COL_LOCATION_ID = 0
COL_LATITUDE = 11
COL_LONGITUDE = 12


class LocationIndex:
    """Parsed LocationList: the province/city/district tree plus coordinates."""

    def __init__(self) -> None:
        """Initialize an empty index."""
        self.tree: dict[str, Any] = {}
        self.coordinates: dict[str, tuple[str, str]] = {}


def handle_node(dic: dict, *args: str) -> tuple[Any, str]:
    """Walk or create the nested province/city/district structure."""
    paths, names = args[:3], args[3:]
    node, name = dic, ""
    for index in range(length := len(paths)):
        if names:
            node.setdefault(
                paths[index],
                {
                    "name": names[index],
                    "c": {} if index < length - 1 else names[length],
                },
            )
        node, name = node[paths[index]]["c"], node[paths[index]]["name"]
    return node, name


def dict_map(dic: dict, value: str = "name") -> dict[str, str]:
    """Return a mapping of id -> display name."""
    return {
        key: item.get(value, "")
        for key, item in dic.items()
        if isinstance(item, dict)
    }


def _format_coordinate(value: str) -> str | None:
    """Return a coordinate the v1 API accepts, or None when unusable."""
    try:
        return f"{float(value):.2f}"
    except (TypeError, ValueError):
        return None


def _parse(text: str) -> LocationIndex:
    """Parse the city list into a tree and a Location ID -> coordinates map."""
    index = LocationIndex()
    for row in csv.reader(io.StringIO(text)):
        if (
            len(row) <= COL_LONGITUDE
            or not (province := row[COL_PROVINCE])
            or province == "Adm1_Name_EN"
        ):
            continue
        handle_node(
            index.tree,
            province,
            row[COL_CITY_EN],
            row[COL_NAME_EN],
            row[COL_PROVINCE_ZH],
            row[COL_CITY_ZH],
            row[COL_DISTRICT_ZH],
            row[COL_LOCATION_ID],
        )
        latitude = _format_coordinate(row[COL_LATITUDE])
        longitude = _format_coordinate(row[COL_LONGITUDE])
        if latitude and longitude:
            index.coordinates[row[COL_LOCATION_ID]] = (latitude, longitude)
    return index


async def async_load_locations(hass: HomeAssistant) -> LocationIndex:
    """Return the LocationList index, downloading it once per HA run."""
    store = hass.data.setdefault(DOMAIN, {})
    if isinstance(cached := store.get(DATA_LOCATIONS), LocationIndex):
        return cached
    session = async_get_clientsession(hass)
    async with session.get(
        LOCATION_URL, timeout=aiohttp.ClientTimeout(total=30)
    ) as response:
        response.raise_for_status()
        text = await response.text()
    index = await hass.async_add_executor_job(_parse, text)
    if not index.tree:
        raise ValueError("The city list is empty or malformed")
    store[DATA_LOCATIONS] = index
    _LOGGER.debug("Loaded %s locations from LocationList", len(index.coordinates))
    return index


async def async_coordinates(
    hass: HomeAssistant, location_id: Any
) -> tuple[str, str] | None:
    """Return coordinates for a Location ID from the bundled city list."""
    if not location_id:
        return None
    try:
        index = await async_load_locations(hass)
    except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
        _LOGGER.debug("Could not load the city list for %s", location_id)
        return None
    return index.coordinates.get(str(location_id))
