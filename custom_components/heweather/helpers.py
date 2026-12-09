"""Helpers for the HeFeng Weather integration."""

from __future__ import annotations

import re
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import QWeatherClient
from .const import (
    CONF_API_HOST,
    CONF_AUTH_METHOD,
    CONF_ID,
    CONF_LOCATION,
    CONF_TRACKED_ENTITY,
    CURRENT_LOCATION_ID,
    DOMAIN,
    SUBENTRY_REGION,
)

_SLUG_RE = re.compile(r"[^a-z0-9_]+")

# Languages supported by the QWeather API for localized text.
SUPPORTED_LANGUAGES = {
    "ar", "bn", "bg", "cs", "da", "de", "el", "en", "es", "et", "fa", "fi",
    "fr", "he", "hi", "hr", "hu", "id", "it", "ja", "ko", "lt", "lv", "ms",
    "nb", "nl", "pl", "pt", "ro", "ru", "sk", "sl", "sr", "sv", "th", "tr",
    "uk", "vi", "zh",
}


def qweather_language(hass: HomeAssistant) -> str:
    """Map the Home Assistant language to a QWeather language code."""
    language = (hass.config.language or "en").lower()
    if language.startswith("zh"):
        if any(tag in language for tag in ("hant", "tw", "hk", "mo")):
            return "zh-hant"
        return "zh"
    base = language.split("-")[0]
    return base if base in SUPPORTED_LANGUAGES else "en"


def slugify(value: str) -> str:
    """Return a Home Assistant friendly object id fragment."""
    return _SLUG_RE.sub("_", value.lower()).strip("_") or "unknown"


def region_prefix(data: dict[str, Any]) -> str:
    """Return the entity id prefix used for a region."""
    if data.get(CONF_TRACKED_ENTITY) or data.get(CONF_LOCATION) == CURRENT_LOCATION_ID:
        return CURRENT_LOCATION_ID
    if custom_id := data.get(CONF_ID):
        return slugify(str(custom_id))
    return f"loc_{data.get(CONF_LOCATION, 'unknown')}"


def all_regions(hass: HomeAssistant) -> list[tuple[str, dict[str, Any]]]:
    """Return all configured regions as (entry_id, region_data)."""
    regions: list[tuple[str, dict[str, Any]]] = []
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.version == 1:
            regions.append((entry.entry_id, dict(entry.data)))
            continue
        for subentry in entry.get_subentries_of_type(SUBENTRY_REGION):
            regions.append((entry.entry_id, dict(subentry.data)))
    return regions


def region_conflict(
    hass: HomeAssistant, location: str, prefix: str, exclude_entry_id: str | None = None
) -> bool:
    """Check whether a location or entity id prefix is already configured."""
    for entry_id, data in all_regions(hass):
        if exclude_entry_id and entry_id == exclude_entry_id:
            continue
        if str(data.get(CONF_LOCATION)) == str(location):
            return True
        if region_prefix(data) == prefix:
            return True
    return False


def validate_api_host(host: str) -> bool:
    """Validate that the user entered a bare API Host, not a URL."""
    if "://" in host or "/" in host or ":" in host or not host.strip():
        return False
    return bool(re.fullmatch(r"[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", host.strip()))


def validate_private_key(key: str) -> bool:
    """Perform a cheap sanity check on an Ed25519 PEM private key."""
    normalized = key.strip().replace("\\n", "\n")
    return "PRIVATE KEY-----" in normalized and "-----END" in normalized


def normalize_private_key(key: str) -> str:
    """Restore newlines when a PEM key was pasted into a single-line field."""
    return key.strip().replace("\\n", "\n")


def client_from_data(hass: HomeAssistant, data: dict[str, Any]) -> QWeatherClient:
    """Build an API client from config entry data."""
    return QWeatherClient(
        async_get_clientsession(hass),
        data[CONF_API_HOST],
        data[CONF_AUTH_METHOD],
        {
            key: value
            for key, value in data.items()
            if key not in (CONF_API_HOST, CONF_AUTH_METHOD)
        },
        qweather_language(hass),
    )


def config_entry_by_host(hass: HomeAssistant, api_host: str) -> ConfigEntry | None:
    """Find an existing config entry for an API Host."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.version >= 2 and entry.data.get("api_host") == api_host:
            return entry
    return None
