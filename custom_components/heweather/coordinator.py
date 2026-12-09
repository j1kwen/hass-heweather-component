"""Data update coordinators for the HeFeng Weather integration."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
import re
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigEntryAuthFailed
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    HeWeatherAuthError,
    HeWeatherConnectionError,
    HeWeatherPermissionError,
    QWeatherClient,
)
from .const import (
    CONF_CONSOLE_INTERVAL,
    CONF_DISASTERLEVEL,
    CONF_DISASTERMSG,
    CONF_LOCATION,
    CONF_UPDATE_INTERVAL,
    DEFAULT_CONSOLE_UPDATE_INTERVAL,
    DEFAULT_UPDATE_INTERVAL,
    DISASTER_LEVEL,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


def _num(value: Any) -> float | None:
    """Convert API string values to numbers when possible."""
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


class RegionCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Poll weather, air quality and warnings for one region."""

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
            name=f"{DOMAIN}_{region[CONF_LOCATION]}",
            update_interval=timedelta(
                seconds=region.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL)
            ),
        )

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch and parse data for this region."""
        location = self.region[CONF_LOCATION]
        try:
            weather, air, warning = await asyncio.gather(
                self.client.async_get_weather(location),
                self.client.async_get_air(location),
                self.client.async_get_warning(location),
            )
        except HeWeatherAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except HeWeatherConnectionError as err:
            raise UpdateFailed(str(err)) from err

        now = weather.get("now", {})
        air_now = air.get("now", {})
        warnings = warning.get("warning", [])

        level = int(self.region.get(CONF_DISASTERLEVEL, 3))
        msg_type = self.region.get(CONF_DISASTERMSG, "allmsg")
        titles: list[str] = []
        details: list[str] = []
        for item in warnings:
            if DISASTER_LEVEL.get(item.get("severity", ""), 0) < level:
                continue
            match = re.search(r"发布(.*?)$", item.get("title", ""))
            title = match.group(1) if match else item.get("title", "")
            titles.append(title)
            details.append(f"{title}-{item.get('text', '')}")

        if not titles:
            disaster = f"近日无{level}级及以上灾害"
        elif msg_type == "title":
            disaster = "#".join(titles)[:255]
        else:
            disaster = "#".join(details)[:255]

        return {
            "temperature": _num(now.get("temp")),
            "humidity": _num(now.get("humidity")),
            "feelsLike": _num(now.get("feelsLike")),
            "text": now.get("text"),
            "windDir": now.get("windDir"),
            "windScale": now.get("windScale"),
            "windSpeed": _num(now.get("windSpeed")),
            "precip": _num(now.get("precip")),
            "pressure": _num(now.get("pressure")),
            "vis": _num(now.get("vis")),
            "cloud": _num(now.get("cloud")),
            "dew": _num(now.get("dew")),
            "category": air_now.get("category"),
            "primary": air_now.get("primary"),
            "level": air_now.get("level"),
            "pm25": air_now.get("pm2p5"),
            "pm10": air_now.get("pm10"),
            "no2": air_now.get("no2"),
            "so2": air_now.get("so2"),
            "co": air_now.get("co"),
            "o3": air_now.get("o3"),
            "qlty": air_now.get("aqi"),
            "disaster_warn": disaster,
            "updatetime": now.get("obsTime"),
        }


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
