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
    CONFIG_DISASTER_LEVEL,
    DEFAULT_CONSOLE_UPDATE_INTERVAL,
    DEFAULT_DISASTER_LEVEL,
    DEFAULT_UPDATE_INTERVAL,
    DISASTER_LEVEL,
    DOMAIN,
    LEGACY_DISASTER_LEVEL,
)

_LOGGER = logging.getLogger(__name__)

PRECIPITATION_TYPES = {
    "rain": "雨",
    "snow": "雪",
    "ice": "冰粒或冻雨",
    "mixed": "混合降水",
    "none": "无降水",
    "unknown": "未知",
}

POLLUTANT_CODES = {
    "pm25": "pm2p5",
    "pm10": "pm10",
    "no": "no",
    "no2": "no2",
    "so2": "so2",
    "co": "co",
    "o3": "o3",
    "nmhc": "nmhc",
}

SEVERITY_LABELS = {
    "unknown": "未知",
    "minor": "一般",
    "moderate": "较重",
    "severe": "严重",
    "extreme": "特别严重",
}

URGENCY_LABELS = {
    "immediate": "立即",
    "expected": "1 小时内",
    "future": "近期",
    "past": "已结束",
    "unknown": "未知",
}

CERTAINTY_LABELS = {
    "observed": "已发生",
    "likely": "很可能",
    "possible": "可能",
    "unlikely": "不太可能",
    "unknown": "未知",
}

MESSAGE_TYPE_LABELS = {
    "alert": "发布",
    "update": "更新",
    "cancel": "取消",
}


def _num(value: Any) -> float | None:
    """Convert API values to numbers when possible."""
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _percent(value: Any) -> float | None:
    """Convert a 0-1 ratio to percent."""
    number = _num(value)
    return None if number is None else round(number * 100, 1)


def _length_km(value: Any, unit: str | None) -> float | None:
    """Convert a length to kilometres."""
    number = _num(value)
    if number is None:
        return None
    return round(number / 1000, 2) if unit in (None, "m") else round(number, 2)


def _speed_kmh(value: Any, unit: str | None) -> float | None:
    """Convert a speed to km/h."""
    number = _num(value)
    if number is None:
        return None
    return round(number * 3.6, 1) if unit in (None, "m/s") else round(number, 1)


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

    def _severity_threshold(self) -> int:
        """Return the minimum alert severity rank to expose."""
        value = str(self.region.get(CONF_DISASTERLEVEL, DEFAULT_DISASTER_LEVEL))
        if value in DISASTER_LEVEL:
            return DISASTER_LEVEL[value]
        # Legacy numeric levels from the v7 API.
        return DISASTER_LEVEL.get(
            LEGACY_DISASTER_LEVEL.get(value, DEFAULT_DISASTER_LEVEL), 1
        )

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
        condition = weather.get("condition") or {}
        temperature = weather.get("temperature") or {}
        feels_like = weather.get("feelsLike") or {}
        wind = weather.get("wind") or {}
        wind_direction = wind.get("direction") or {}
        wind_speed = wind.get("speed") or {}
        wind_gust = weather.get("windGust") or {}
        precipitation = weather.get("precipitation") or {}
        precip_amount = precipitation.get("amount") or {}
        precip_intensity = precipitation.get("intensity") or {}
        pressure = weather.get("pressure") or {}
        visibility = weather.get("visibility") or {}
        dew_point = weather.get("dewPoint") or {}

        data["text"] = condition.get("text")
        data["code"] = condition.get("code")
        data["temperature"] = _num(temperature.get("value"))
        data["humidity"] = _percent(weather.get("humidity"))
        data["feelsLike"] = _num(feels_like.get("value"))
        data["dew"] = _num(dew_point.get("value"))
        data["pressure"] = _num(pressure.get("value"))
        data["vis"] = _length_km(visibility.get("value"), visibility.get("unit"))
        data["cloud"] = _percent(weather.get("cloudCover"))
        data["uv_index"] = _num(weather.get("uvIndex"))
        data["precip"] = _num(precip_amount.get("value"))
        data["precip_intensity"] = _num(precip_intensity.get("value"))
        data["precip_type"] = PRECIPITATION_TYPES.get(
            precipitation.get("type"), precipitation.get("type")
        )
        data["windDir"] = COMPASS_DIRECTIONS.get(
            str(wind_direction.get("compass", "")).lower(),
            wind_direction.get("compass"),
        )
        data["wind_degree"] = _num(wind_direction.get("degree"))
        data["windScale"] = _num(wind.get("scale"))
        data["windSpeed"] = _speed_kmh(wind_speed.get("value"), wind_speed.get("unit"))
        data["wind_gust"] = _speed_kmh(wind_gust.get("value"), wind_gust.get("unit"))
        data["updatetime"] = weather.get("validTime")
        data["weather_units"] = {
            "temperature": temperature.get("unit"),
            "pressure": pressure.get("unit"),
            "visibility": visibility.get("unit"),
            "precipitation": precip_amount.get("unit"),
            "precipitation_intensity": precip_intensity.get("unit"),
        }

        indexes = air.get("indexes") or []
        index = next((item for item in indexes if item.get("code") == "cn-mee"), None)
        if index is None:
            index = next(
                (item for item in indexes if item.get("code") == "qaqi"),
                indexes[0] if indexes else {},
            )
        primary = index.get("primaryPollutant") or {}
        health = index.get("health") or {}
        advice = health.get("advice") or {}
        data["qlty"] = _num(index.get("aqi"))
        data["aqi_display"] = index.get("aqiDisplay")
        data["aqi_name"] = index.get("name")
        data["category"] = index.get("category")
        data["level"] = _num(index.get("level"))
        data["primary"] = primary.get("name")
        data["primary_code"] = primary.get("code")
        data["primary_full_name"] = primary.get("fullName")
        data["aqi_color"] = index.get("color")
        data["health_effect"] = health.get("effect")
        data["health_advice_general"] = advice.get("generalPopulation")
        data["health_advice_sensitive"] = advice.get("sensitivePopulation")
        data["indexes"] = indexes
        data["stations"] = air.get("stations") or []

        pollutants = air.get("pollutants") or []
        pollutant_map = {item.get("code"): item for item in pollutants}
        for sensor_key, api_code in POLLUTANT_CODES.items():
            concentration = (pollutant_map.get(api_code) or {}).get("concentration") or {}
            data[sensor_key] = _num(concentration.get("value"))
            data[f"{sensor_key}_unit"] = concentration.get("unit")
        data["pollutants"] = [
            {
                "code": item.get("code"),
                "name": item.get("name"),
                "full_name": item.get("fullName"),
                "value": (item.get("concentration") or {}).get("value"),
                "unit": (item.get("concentration") or {}).get("unit"),
                "sub_indexes": item.get("subIndexes"),
            }
            for item in pollutants
        ]

        threshold = self._severity_threshold()
        msg_type = self.region.get(CONF_DISASTERMSG, "allmsg")
        alerts: list[dict[str, Any]] = []
        titles: list[str] = []
        details: list[str] = []
        for item in warning.get("alerts") or []:
            severity = str(item.get("severity") or "unknown").lower()
            rank = DISASTER_LEVEL.get(severity, 0)
            if rank < threshold:
                continue
            event = item.get("eventType") or {}
            message = item.get("messageType") or {}
            color = item.get("color") or {}
            headline = item.get("headline") or event.get("name", "")
            alerts.append(
                {
                    "id": item.get("id"),
                    "headline": headline,
                    "event": event.get("name"),
                    "event_code": event.get("code"),
                    "severity": severity,
                    "severity_label": SEVERITY_LABELS.get(severity, severity),
                    "level": rank,
                    "urgency": URGENCY_LABELS.get(
                        str(item.get("urgency")), item.get("urgency")
                    ),
                    "certainty": CERTAINTY_LABELS.get(
                        str(item.get("certainty")), item.get("certainty")
                    ),
                    "message_type": MESSAGE_TYPE_LABELS.get(
                        str(message.get("code")), message.get("code")
                    ),
                    "sender": item.get("senderName"),
                    "issued_time": item.get("issuedTime"),
                    "effective_time": item.get("effectiveTime"),
                    "onset_time": item.get("onsetTime"),
                    "expire_time": item.get("expireTime"),
                    "color": color.get("code"),
                    "icon": item.get("icon"),
                    "description": item.get("description"),
                    "criteria": item.get("criteria"),
                    "instruction": item.get("instruction"),
                    "response_types": item.get("responseTypes") or [],
                    "supersedes": message.get("supersedes") or [],
                }
            )
            titles.append(headline)
            details.append(f"{headline}-{item.get('description', '')}")

        data["warning_count"] = len(alerts)
        data["warning_level"] = max((alert["level"] for alert in alerts), default=0)
        data["alerts"] = alerts

        if not titles:
            level_name = next(
                (
                    label
                    for key, label in CONFIG_DISASTER_LEVEL.items()
                    if DISASTER_LEVEL.get(key) == threshold
                ),
                DEFAULT_DISASTER_LEVEL,
            )
            data["disaster_warn"] = (
                "近日无灾害预警" if threshold <= 1 else f"近日无{level_name}预警"
            )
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
        interval = entry.data.get(
            CONF_CONSOLE_INTERVAL,
            entry.options.get(CONF_CONSOLE_INTERVAL, DEFAULT_CONSOLE_UPDATE_INTERVAL),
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
