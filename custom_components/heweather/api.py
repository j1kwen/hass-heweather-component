"""Async API client for the HeFeng Weather integration."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

import aiohttp
import jwt

from .const import (
    AUTH_API_KEY,
    AUTH_JWT,
    CONF_API_KEY,
    CONF_DEVELOPER_ID,
    CONF_KEY_ID,
    CONF_PRIVATE_KEY,
    CONF_PROJECT_ID,
    ENDPOINT_AIR,
    ENDPOINT_FINANCE,
    ENDPOINT_GEO,
    ENDPOINT_WARNING,
    ENDPOINT_WEATHER,
)

_LOGGER = logging.getLogger(__name__)

# Used only to validate credentials before a region is configured.
VALIDATION_LATITUDE = "39.90"
VALIDATION_LONGITUDE = "116.40"
JWT_LIFETIME = 900
JWT_EARLY_REFRESH = 60


class HeWeatherAuthError(Exception):
    """Raised when the credentials are rejected."""


class HeWeatherPermissionError(Exception):
    """Raised when the credential lacks permission for an endpoint."""


class HeWeatherConnectionError(Exception):
    """Raised when the API cannot be reached or returns an error."""


class QWeatherClient:
    """Small async client supporting JWT and API KEY authentication."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        api_host: str,
        auth_method: str,
        credentials: dict[str, Any],
        language: str = "zh",
    ) -> None:
        """Initialize the client."""
        self._session = session
        self._api_host = api_host.rstrip("/")
        self._auth_method = auth_method
        self._credentials = credentials
        self._language = language
        self._token: str | None = None
        self._token_expires_at = 0.0
        self._token_lock = asyncio.Lock()

    @property
    def api_host(self) -> str:
        """Return the configured API Host."""
        return self._api_host

    def _generate_jwt(self) -> str:
        """Generate an EdDSA JWT signed with the user's private key."""
        now = int(time.time())
        payload = {
            "iss": self._credentials[CONF_DEVELOPER_ID],
            "sub": self._credentials[CONF_PROJECT_ID],
            "iat": now - 30,
            "exp": now + JWT_LIFETIME,
        }
        headers = {"kid": self._credentials[CONF_KEY_ID]}
        token = jwt.encode(
            payload,
            self._credentials[CONF_PRIVATE_KEY],
            algorithm="EdDSA",
            headers=headers,
        )
        return token if isinstance(token, str) else token.decode("utf-8")

    async def _token_bearer(self) -> str:
        """Return a cached, still-valid JWT."""
        async with self._token_lock:
            if self._token and time.time() < self._token_expires_at - JWT_EARLY_REFRESH:
                return self._token
            self._token = await asyncio.get_running_loop().run_in_executor(
                None, self._generate_jwt
            )
            self._token_expires_at = time.time() + JWT_LIFETIME
            return self._token

    async def _headers(self) -> dict[str, str]:
        """Build authentication headers."""
        if self._auth_method == AUTH_JWT:
            return {"Authorization": f"Bearer {await self._token_bearer()}"}
        if self._auth_method == AUTH_API_KEY:
            return {"X-QW-Api-Key": self._credentials[CONF_API_KEY]}
        raise HeWeatherAuthError(f"Unknown auth method: {self._auth_method}")

    async def _request(
        self, path: str, params: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Perform a GET request and decode the JSON response."""
        url = f"https://{self._api_host}{path}"
        headers = await self._headers()
        try:
            async with self._session.get(
                url,
                headers=headers,
                params=params,
                timeout=aiohttp.ClientTimeout(total=20),
            ) as response:
                if response.status == 401:
                    raise HeWeatherAuthError("Invalid credentials")
                if response.status == 403:
                    raise HeWeatherPermissionError("No permission for this API")
                if response.status >= 400:
                    raise HeWeatherConnectionError(f"HTTP {response.status}")
                data = await response.json(content_type=None)
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise HeWeatherConnectionError(str(err)) from err

        if not isinstance(data, dict):
            raise HeWeatherConnectionError("Unexpected response")

        if code := data.get("code"):
            if code == "401":
                raise HeWeatherAuthError("Invalid credentials")
            if code == "402":
                raise HeWeatherPermissionError("No permission for this API")
            if code != "200":
                raise HeWeatherConnectionError(f"API error {code}")
        return data

    async def async_validate(self) -> None:
        """Validate credentials with a single v1 weather request."""
        await self.async_get_weather(VALIDATION_LATITUDE, VALIDATION_LONGITUDE)

    @staticmethod
    def _coordinates(latitude: Any, longitude: Any) -> tuple[str, str]:
        """Return coordinates accepted by the v1 endpoints (max 2 decimals)."""
        return f"{float(latitude):.2f}", f"{float(longitude):.2f}"

    async def async_geo_lookup(self, location: str) -> dict[str, Any]:
        """Resolve a Location ID to coordinates with GeoAPI."""
        data = await self._request(ENDPOINT_GEO, {"location": location, "number": "1"})
        locations = data.get("location") or []
        if not locations:
            raise HeWeatherConnectionError(f"No GeoAPI result for {location}")
        result = locations[0]
        latitude, longitude = self._coordinates(
            result.get("lat", ""), result.get("lon", "")
        )
        return {**result, "lat": latitude, "lon": longitude}

    async def async_get_weather(
        self, latitude: Any, longitude: Any
    ) -> dict[str, Any]:
        """Return current weather for a coordinate."""
        lat, lon = self._coordinates(latitude, longitude)
        return await self._request(
            ENDPOINT_WEATHER.format(latitude=lat, longitude=lon),
            {"lang": self._language, "localTime": "true"},
        )

    async def async_get_air(self, latitude: Any, longitude: Any) -> dict[str, Any]:
        """Return current air quality for a coordinate."""
        lat, lon = self._coordinates(latitude, longitude)
        return await self._request(
            ENDPOINT_AIR.format(latitude=lat, longitude=lon),
            {"lang": self._language},
        )

    async def async_get_warning(
        self, latitude: Any, longitude: Any
    ) -> dict[str, Any]:
        """Return current weather alerts for a coordinate."""
        lat, lon = self._coordinates(latitude, longitude)
        return await self._request(
            ENDPOINT_WARNING.format(latitude=lat, longitude=lon),
            {"lang": self._language, "localTime": "true"},
        )

    async def async_get_finance(self) -> dict[str, Any]:
        """Return the account finance summary."""
        return await self._request(ENDPOINT_FINANCE)

    async def async_close(self) -> None:
        """Placeholder for symmetry; the HA shared session is not closed here."""
        return None
