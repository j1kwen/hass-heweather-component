"""Data update coordinators for the HeFeng Weather integration."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigEntryAuthFailed
from homeassistant.core import HomeAssistant
from homeassistant.helpers.location import find_coordinates
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    HeWeatherAuthError,
    HeWeatherConnectionError,
    HeWeatherPermissionError,
    QWeatherClient,
)
from .const import (
    COMPASS_DIRECTIONS,
    CONF_CONSOLE_INTERVAL,
    CONF_DISASTERLEVEL,
    CONF_DISASTERMSG,
    CONF_LATITUDE,
    CONF_LOCATION,
    CONF_LONGITUDE,
    CONF_TRACKED_ENTITY,
    CONF_UPDATE_INTERVAL,
    DEFAULT_CONSOLE_UPDATE_INTERVAL,
    DEFAULT_UPDATE_INTERVAL,
    DISASTER_LEVEL,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


def _num(value: Any) -> float | None:
    """Convert API values to numbers when possible."""
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


class RegionCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Poll v1 weather, air quality and alerts for one location."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: QWeatherClient,
        region: dict[str, Any],
    ) -> None:
        """Initialize the region coordinator."""
        self.client = client
        self.region = region
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{region.get(CONF_LATITUDE, region.get(CONF_TRACKED_ENTITY))}",
            update_interval=timedelta(
                seconds=region.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL)
            ),
        )

    def _coordinates(self) -> tuple[str, str]:
        """Return current coordinates for this region."""
        if tracked := self.region.get(CONF_TRACKED_ENTITY):
            resolved = find_coordinates(self.hass, str(tracked))
            if not resolved:
                raise UpdateFailed(f"Cannot resolve coordinates of {tracked}")
            parts = str(resolved).split(",")
            if len(parts) != 2 or _num(parts[0]) is None or _num(parts[1]) is None:
                raise UpdateFailed(f"Invalid coordinates for {tracked}: {resolved}")
            return f"{float(parts[0]):.2f}", f"{float(parts[1]):.2f}"
        latitude = self.region.get(CONF_LATITUDE)
        longitude = self.region.get(CONF_LONGITUDE)
        if not latitude or not longitude:
            raise UpdateFailed(
                f"No coordinates stored for region {self.region.get(CONF_LOCATION)}"
            )
        return latitude, longitude

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch and parse v1 data for this location."""
        latitude, longitude = self._coordinates()
        try:
            weather, air, warning = await asyncio.gather(
                self.client.async_get_weather(latitude, longitude),
                self.client.async_get_air(latitude, longitude),
                self.client.async_get_warning(latitude, longitude),
            )
        except HeWeatherAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except HeWeatherConnectionError as err:
            raise UpdateFailed(str(err)) from err

        data: dict[str, Any] = {}
        temperature = weather.get("temperature") or {}
        feels_like = weather.get("feelsLike") or {}
        wind = weather.get("wind") or {}
        wind_speed = wind.get("speed") or {}
        precipitation = (weather.get("precipitation") or {}).get("amount") or {}
        pressure = weather.get("pressure") or {}
        visibility = weather.get("visibility") or {}
        dew_point = weather.get("dewPoint") or {}

        data["temperature"] = _num(temperature.get("value"))
        data["humidity"] = (_num(weather.get("humidity")) or 0) * 100
        data["feelsLike"] = _num(feels_like.get("value"))
        data["text"] = (weather.get("condition") or {}).get("text")
        data["windDir"] = COMPASS_DIRECTIONS.get(
            (wind.get("direction") or {}).get("compass", ""),
            (wind.get("direction") or {}).get("compass"),
        )
        data["windScale"] = _num(wind.get("scale"))
        data["windSpeed"] = (_num(wind_speed.get("value")) or 0) * 3.6
        data["precip"] = _num(precipitation.get("value"))
        data["pressure"] = _num(pressure.get("value"))
        data["vis"] = (_num(visibility.get("value")) or 0) / 1000
        data["cloud"] = (_num(weather.get("cloudCover")) or 0) * 100
        data["dew"] = _num(dew_point.get("value"))
        data["updatetime"] = weather.get("validTime")

        indexes = air.get("indexes") or []
        index = next((item for item in indexes if item.get("code") == "cn-mee"), None)
        if index is None:
            index = indexes[0] if indexes else {}
        data["qlty"] = _num(index.get("aqi"))
        data["level"] = index.get("level")
        data["category"] = index.get("category")
        data["primary"] = (index.get("primaryPollutant") or {}).get("name")

        pollutant_codes = {
            "pm25": "pm2p5",
            "pm10": "pm10",
            "no2": "no2",
            "so2": "so2",
            "co": "co",
            "o3": "o3",
        }
        pollutant_data = {
            item.get("code"): item.get("concentration") or {}
            for item in air.get("pollutants") or []
        }
        for sensor_key, api_code in pollutant_codes.items():
            concentration = pollutant_data.get(api_code, {})
            data[sensor_key] = _num(concentration.get("value"))
            data[f"{sensor_key}_unit"] = concentration.get("unit")

        level = int(self.region.get(CONF_DISASTERLEVEL, 3))
        msg_type = self.region.get(CONF_DISASTERMSG, "allmsg")
        titles: list[str] = []
        details: list[str] = []
        for item in warning.get("alerts") or []:
            if DISASTER_LEVEL.get(str(item.get("severity", "")).lower(), 0) < level:
                continue
            title = item.get("headline") or (item.get("eventType") or {}).get(
                "name", ""
            )
            titles.append(title)
            details.append(f"{title}-{item.get('description', '')}")
        if not titles:
            data["disaster_warn"] = f"近日无{level}级及以上灾害"
        elif msg_type == "title":
            data["disaster_warn"] = "#".join(titles)[:255]
        else:
            data["disaster_warn"] = "#".join(details)[:255]

        return data


class ConsoleCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Poll the finance summary for the account."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: QWeatherClient,
    ) -> None:
        """Initialize the console coordinator."""
        self.client = client
        interval = entry.options.get(
            CONF_CONSOLE_INTERVAL, DEFAULT_CONSOLE_UPDATE_INTERVAL
        )
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_console_{entry.entry_id}",
            update_interval=timedelta(seconds=interval),
        )

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch the finance summary, degrading gracefully without permission."""
        try:
            finance = await self.client.async_get_finance()
        except HeWeatherPermissionError:
            return {"available": False}
        except HeWeatherAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except HeWeatherConnectionError as err:
            raise UpdateFailed(str(err)) from err

        charges = finance.get("accruedCharges", {})
        return {
            "available": True,
            "asOf": finance.get("asOf"),
            "balance": _num(finance.get("balance")),
            "accrued_this_month": _num(charges.get("thisMonth")),
            "accrued_previous_day": _num(charges.get("previousDay")),
        }
