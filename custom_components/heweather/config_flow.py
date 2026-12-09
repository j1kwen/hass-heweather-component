"""Config and subentry flows for the HeFeng Weather integration."""

from __future__ import annotations

import asyncio
from typing import Any

import aiohttp
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    SubentryFlowResult,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.location import find_coordinates
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .api import (
    HeWeatherAuthError,
    HeWeatherConnectionError,
    HeWeatherPermissionError,
    QWeatherClient,
)
from .const import (
    AUTH_API_KEY,
    AUTH_JWT,
    CONF_API_HOST,
    CONF_API_KEY,
    CONF_AUTH_METHOD,
    CONF_CONSOLE_INTERVAL,
    CONF_DEVELOPER_ID,
    CONF_DISASTERLEVEL,
    CONF_DISASTERMSG,
    CONF_ID,
    CONF_KEY_ID,
    CONF_KEY_SOURCE,
    CONF_LATITUDE,
    CONF_LOCATION,
    CONF_LOCATION_NAME,
    CONF_LONGITUDE,
    CONF_NAME,
    CONF_OPTIONS,
    CONF_PRIVATE_KEY,
    CONF_PROJECT_ID,
    CONF_PUBLIC_KEY,
    CONF_TRACKED_ENTITY,
    CONF_UPDATE_CREDENTIALS,
    CONF_UPDATE_INTERVAL,
    CONFIG_DISASTER_LEVEL,
    CONFIG_DISASTER_MSG,
    CONFIG_OPTIONS,
    CONSOLE_URL,
    CURRENT_LOCATION_ID,
    CURRENT_LOCATION_NAME,
    DEFAULT_CONSOLE_UPDATE_INTERVAL,
    DEFAULT_DISASTER_LEVEL,
    DEFAULT_OPTIONS,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
    KEY_SOURCE_EXISTING,
    KEY_SOURCE_GENERATE,
    MINOR_VERSION,
    MIN_UPDATE_INTERVAL,
    SUBENTRY_REGION,
    VERSION,
)
from .helpers import (
    client_from_data,
    normalize_private_key,
    qweather_language,
    region_conflict,
    region_prefix,
    validate_api_host,
    validate_private_key,
)
from .locations import async_coordinates, async_load_locations, dict_map, handle_node

INTERVAL_VALIDATOR = vol.All(
    vol.Coerce(int), vol.Range(min=MIN_UPDATE_INTERVAL, max=86400)
)

LOCATION_MODES = {
    "city": "选择城市",
    "current_location": "使用当前位置",
}

TRACKED_ENTITY_SELECTOR = EntitySelector(
    EntitySelectorConfig(domain=["device_tracker", "person"])
)

AUTH_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=[AUTH_JWT, AUTH_API_KEY],
        translation_key="auth_method",
        mode=SelectSelectorMode.LIST,
    )
)

KEY_SOURCE_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=[KEY_SOURCE_EXISTING, KEY_SOURCE_GENERATE],
        translation_key="key_source",
        mode=SelectSelectorMode.LIST,
    )
)

LOCATION_MODE_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=list(LOCATION_MODES),
        translation_key="location_mode",
        mode=SelectSelectorMode.LIST,
    )
)

SENSOR_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=list(CONFIG_OPTIONS),
        translation_key="sensor_option",
        multiple=True,
        mode=SelectSelectorMode.DROPDOWN,
    )
)

DISASTER_LEVEL_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=list(CONFIG_DISASTER_LEVEL),
        translation_key="disaster_level",
        mode=SelectSelectorMode.DROPDOWN,
    )
)

DISASTER_MSG_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=list(CONFIG_DISASTER_MSG),
        translation_key="disaster_msg",
        mode=SelectSelectorMode.LIST,
    )
)


def _has_coordinates(hass, entity_id: str) -> bool:
    """Return whether an entity currently exposes usable coordinates."""
    resolved = find_coordinates(hass, entity_id)
    if not resolved:
        return False
    parts = str(resolved).split(",")
    if len(parts) != 2:
        return False
    try:
        float(parts[0]), float(parts[1])
    except ValueError:
        return False
    return True


def _handle_node(dic: dict, *args: str) -> tuple[Any, str]:
    """Walk or create the nested province/city/district structure."""
    return handle_node(dic, *args)


def _get_dict_map(dic: dict, value: str = "name") -> dict[str, str]:
    """Return a mapping of id -> display name."""
    return dict_map(dic, value)


def _generate_ed25519_keypair() -> tuple[str, str]:
    """Return a new Ed25519 key pair as (private PEM, public PEM)."""
    private_key = Ed25519PrivateKey.generate()
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("utf-8")
    public_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")
    return private_pem, public_pem


def _credentials_from_input(
    auth_method: str, user_input: dict[str, Any]
) -> dict[str, Any]:
    """Extract credential fields from user input."""
    if auth_method == AUTH_JWT:
        return {
            CONF_KEY_ID: user_input[CONF_KEY_ID],
            CONF_DEVELOPER_ID: user_input[CONF_DEVELOPER_ID],
            CONF_PROJECT_ID: user_input[CONF_PROJECT_ID],
            CONF_PRIVATE_KEY: normalize_private_key(user_input[CONF_PRIVATE_KEY]),
        }
    return {CONF_API_KEY: user_input[CONF_API_KEY]}


async def _async_validate_credentials(
    hass, api_host: str, auth_method: str, credentials: dict[str, Any]
) -> str | None:
    """Validate credentials and return an error key or None."""
    client = QWeatherClient(
        async_get_clientsession(hass),
        api_host,
        auth_method,
        credentials,
        qweather_language(hass),
    )
    try:
        await client.async_validate()
    except HeWeatherAuthError:
        return "invalid_auth"
    except (HeWeatherConnectionError, HeWeatherPermissionError, ValueError, KeyError):
        return "cannot_connect"
    return None


def _credential_id(auth_method: str, credentials: dict[str, Any]) -> str:
    """Return a stable identifier for the credential."""
    if auth_method == AUTH_JWT:
        return credentials[CONF_KEY_ID]
    return credentials[CONF_API_KEY]


REGION_SETTING_KEYS = (
    CONF_OPTIONS,
    CONF_DISASTERLEVEL,
    CONF_DISASTERMSG,
    CONF_UPDATE_INTERVAL,
)


def _region_settings_schema(values: dict[str, Any] | None = None) -> dict:
    """Return the shared region settings fields, keeping submitted values."""
    values = values or {}
    return {
        vol.Required(
            CONF_OPTIONS, default=values.get(CONF_OPTIONS, list(DEFAULT_OPTIONS))
        ): SENSOR_SELECTOR,
        vol.Required(
            CONF_DISASTERLEVEL,
            default=values.get(CONF_DISASTERLEVEL, DEFAULT_DISASTER_LEVEL),
        ): DISASTER_LEVEL_SELECTOR,
        vol.Required(
            CONF_DISASTERMSG, default=values.get(CONF_DISASTERMSG, "allmsg")
        ): DISASTER_MSG_SELECTOR,
        vol.Required(
            CONF_UPDATE_INTERVAL,
            default=values.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL),
        ): INTERVAL_VALIDATOR,
    }


class RegionFlowMixin:
    """Shared steps for configuring a fixed city or the current location."""

    _location_data: dict
    _region_input: dict[str, Any]
    _client: QWeatherClient

    async def async_step_region(self, user_input=None):
        """Choose between a fixed city and the current location."""
        errors: dict[str, str] = {}
        if user_input is not None:
            if user_input["mode"] == "current_location":
                return await self.async_step_current_location()
            try:
                self._location_data = (
                    await async_load_locations(self.hass)
                ).tree
            except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
                errors["base"] = "location_list_failed"
            else:
                self._region_input = {}
                return await self.async_step_province()
        return self.async_show_form(
            step_id="region",
            data_schema=vol.Schema(
                {vol.Required("mode", default="city"): LOCATION_MODE_SELECTOR}
            ),
            errors=errors,
        )

    async def async_step_current_location(self, user_input=None):
        """Configure a region that follows a tracked device or person."""
        errors: dict[str, str] = {}
        if user_input is not None:
            if not _has_coordinates(self.hass, str(user_input[CONF_TRACKED_ENTITY])):
                errors[CONF_TRACKED_ENTITY] = "no_coordinates"
            elif region_conflict(self.hass, CURRENT_LOCATION_ID, CURRENT_LOCATION_ID):
                errors["base"] = "region_already_configured"
            else:
                self._region_input = {
                    **user_input,
                    CONF_LOCATION: CURRENT_LOCATION_ID,
                    CONF_NAME: CURRENT_LOCATION_NAME,
                    CONF_ID: CURRENT_LOCATION_ID,
                    CONF_LOCATION_NAME: CURRENT_LOCATION_NAME,
                }
                return await self._async_finish_region()
        return self.async_show_form(
            step_id="current_location",
            data_schema=vol.Schema(
                {vol.Required(CONF_TRACKED_ENTITY): TRACKED_ENTITY_SELECTOR}
                | _region_settings_schema()
            ),
            errors=errors,
        )

    async def async_step_province(self, user_input=None):
        """Select a province."""
        user_input = user_input or {}
        if CONF_LOCATION in user_input:
            self._region_input.update(user_input)
            return await self.async_step_city()
        return self.async_show_form(
            step_id="province",
            data_schema=vol.Schema(
                {vol.Required(CONF_LOCATION): vol.In(_get_dict_map(self._location_data))}
            ),
        )

    async def async_step_city(self, user_input=None):
        """Select a city."""
        user_input = user_input or {}
        if "city" in user_input:
            self._region_input.update(user_input)
            return await self.async_step_district()
        province = self._region_input[CONF_LOCATION]
        city_data, province_name = _handle_node(self._location_data, province)
        self._region_input["province_name"] = province_name
        return self.async_show_form(
            step_id="city",
            data_schema=vol.Schema(
                {vol.Required("city"): vol.In(_get_dict_map(city_data))}
            ),
            description_placeholders={"tip": province_name},
        )

    def _district_form(
        self,
        district_data: dict,
        tip: str,
        selected: str | None = None,
        errors: dict[str, str] | None = None,
    ):
        """Render the district selector together with the region settings."""
        districts = _get_dict_map(district_data)
        district_field = (
            {vol.Required("district", default=selected): vol.In(districts)}
            if selected
            else {vol.Required("district"): vol.In(districts)}
        )
        return self.async_show_form(
            step_id="district",
            data_schema=vol.Schema(
                {**district_field, **_region_settings_schema(self._region_input)}
            ),
            errors=errors,
            description_placeholders={"tip": tip},
        )

    async def async_step_district(self, user_input=None):
        """Select a district, resolve coordinates and finish configuration."""
        user_input = user_input or {}
        province = self._region_input[CONF_LOCATION]
        city = user_input.get("city", self._region_input.get("city"))
        if not city:
            return await self.async_step_city()
        district_data, city_name = _handle_node(self._location_data, province, city)
        tip = f"{self._region_input['province_name']}-{city_name}"
        if "district" not in user_input:
            return self._district_form(district_data, tip)

        self._region_input.update(
            {key: user_input[key] for key in REGION_SETTING_KEYS if key in user_input}
        )
        location_data, district_name = _handle_node(
            self._location_data, province, city, user_input["district"]
        )
        location = str(location_data)
        prefix = region_prefix({CONF_ID: f"{user_input['district']}_{city}".lower()})
        if region_conflict(self.hass, location, prefix):
            return self._district_form(
                district_data,
                tip,
                user_input["district"],
                {"base": "region_already_configured"},
            )

        coordinates = await async_coordinates(self.hass, location)
        if coordinates is None:
            try:
                geo = await self._client.async_geo_lookup(location)
            except (HeWeatherConnectionError, HeWeatherPermissionError, ValueError):
                return self._district_form(
                    district_data,
                    tip,
                    user_input["district"],
                    {"base": "geo_lookup_failed"},
                )
            latitude, longitude = geo["lat"], geo["lon"]
        else:
            latitude, longitude = coordinates

        self._region_input.update(
            {
                CONF_LOCATION: location,
                CONF_NAME: f"{city_name}{district_name}",
                CONF_ID: prefix,
                CONF_LOCATION_NAME: (
                    f"{self._region_input['province_name']}-{city_name}-{district_name}"
                ),
                CONF_LATITUDE: latitude,
                CONF_LONGITUDE: longitude,
            }
        )
        return await self._async_finish_region()


class HeWeatherConfigFlow(ConfigFlow, RegionFlowMixin, domain=DOMAIN):
    """Handle a config flow for HeFeng Weather."""

    VERSION = VERSION
    MINOR_VERSION = MINOR_VERSION

    def __init__(self) -> None:
        """Initialize the flow."""
        self._api_input: dict[str, Any] = {}
        self._auth_method: str = AUTH_JWT
        self._location_data: dict = {}
        self._region_input: dict[str, Any] = {}
        self._client: QWeatherClient | None = None
        self._reconfig: bool = False
        self._interval: int = DEFAULT_CONSOLE_UPDATE_INTERVAL
        self._generated_private_key: str | None = None
        self._generated_public_key: str | None = None

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Return supported subentry types."""
        return {SUBENTRY_REGION: RegionSubentryFlow}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for API Host and authentication method."""
        errors: dict[str, str] = {}
        user_input = user_input or {}
        if user_input:
            host = user_input[CONF_API_HOST].strip()
            if not validate_api_host(host):
                errors[CONF_API_HOST] = "invalid_api_host"
            else:
                self._api_input = {CONF_API_HOST: host}
                self._auth_method = user_input[CONF_AUTH_METHOD]
                if self._auth_method == AUTH_JWT:
                    return await self.async_step_jwt_key()
                return await self.async_step_api_key()

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_API_HOST): str,
                    vol.Required(CONF_AUTH_METHOD, default=AUTH_JWT): AUTH_SELECTOR,
                }
            ),
            errors=errors,
            description_placeholders={"console_url": CONSOLE_URL},
        )

    async def _async_accept_credentials(
        self, auth_method: str, credentials: dict[str, Any]
    ) -> ConfigFlowResult:
        """Continue after the credentials were validated."""
        self._api_input.update(credentials)
        self._client = client_from_data(
            self.hass,
            {
                CONF_API_HOST: self._api_input[CONF_API_HOST],
                CONF_AUTH_METHOD: auth_method,
                **credentials,
            },
        )
        if self._reconfig:
            return self._async_finish_reconfigure(auth_method, credentials)
        return await self.async_step_region()

    def _async_finish_reconfigure(
        self, auth_method: str, credentials: dict[str, Any]
    ) -> ConfigFlowResult:
        """Store the new API Host and credentials on the existing entry."""
        host = self._api_input[CONF_API_HOST]
        return self.async_update_reload_and_abort(
            self._get_reconfigure_entry(),
            title=host,
            unique_id=f"{host}|{_credential_id(auth_method, credentials)}",
            data={
                CONF_API_HOST: host,
                CONF_AUTH_METHOD: auth_method,
                CONF_CONSOLE_INTERVAL: self._interval,
                **credentials,
            },
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the API Host, credentials and console polling in one place."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_API_HOST].strip()
            if not validate_api_host(host):
                errors[CONF_API_HOST] = "invalid_api_host"
            else:
                self._reconfig = True
                self._api_input = {CONF_API_HOST: host}
                self._auth_method = user_input[CONF_AUTH_METHOD]
                self._interval = user_input[CONF_CONSOLE_INTERVAL]
                needs_credentials = (
                    user_input.get(CONF_UPDATE_CREDENTIALS)
                    or host != entry.data[CONF_API_HOST]
                    or self._auth_method != entry.data[CONF_AUTH_METHOD]
                )
                if not needs_credentials:
                    credentials = {
                        key: value
                        for key, value in entry.data.items()
                        if key
                        not in (
                            CONF_API_HOST,
                            CONF_AUTH_METHOD,
                            CONF_CONSOLE_INTERVAL,
                        )
                    }
                    return self._async_finish_reconfigure(
                        self._auth_method, credentials
                    )
                if self._auth_method == AUTH_JWT:
                    return await self.async_step_jwt_key()
                return await self.async_step_api_key()
        current_interval = entry.data.get(
            CONF_CONSOLE_INTERVAL,
            entry.options.get(CONF_CONSOLE_INTERVAL, DEFAULT_CONSOLE_UPDATE_INTERVAL),
        )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_API_HOST, default=entry.data[CONF_API_HOST]
                    ): str,
                    vol.Required(
                        CONF_AUTH_METHOD, default=entry.data[CONF_AUTH_METHOD]
                    ): AUTH_SELECTOR,
                    vol.Required(
                        CONF_CONSOLE_INTERVAL, default=current_interval
                    ): INTERVAL_VALIDATOR,
                    vol.Optional(CONF_UPDATE_CREDENTIALS, default=False): bool,
                }
            ),
            errors=errors,
            description_placeholders={
                "host": entry.data[CONF_API_HOST],
                "console_url": CONSOLE_URL,
            },
        )

    async def async_step_api_key(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for an API KEY."""
        errors: dict[str, str] = {}
        if user_input is not None:
            credentials = _credentials_from_input(AUTH_API_KEY, user_input)
            error = await _async_validate_credentials(
                self.hass, self._api_input[CONF_API_HOST], AUTH_API_KEY, credentials
            )
            if error:
                errors["base"] = error
            else:
                return await self._async_accept_credentials(
                    AUTH_API_KEY, credentials
                )
        return self.async_show_form(
            step_id="api_key",
            data_schema=vol.Schema({vol.Required(CONF_API_KEY): str}),
            errors=errors,
            description_placeholders={"console_url": CONSOLE_URL},
        )

    async def async_step_jwt_key(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask whether to use an existing key or generate a new key pair."""
        if user_input is not None:
            if user_input[CONF_KEY_SOURCE] == KEY_SOURCE_GENERATE:
                if self._generated_private_key is None:
                    (
                        self._generated_private_key,
                        self._generated_public_key,
                    ) = await self.hass.async_add_executor_job(
                        _generate_ed25519_keypair
                    )
                return await self.async_step_jwt_public()
            self._generated_private_key = None
            self._generated_public_key = None
            return await self.async_step_jwt()
        return self.async_show_form(
            step_id="jwt_key",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_KEY_SOURCE, default=KEY_SOURCE_EXISTING
                    ): KEY_SOURCE_SELECTOR
                }
            ),
        )

    async def async_step_jwt_public(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the generated public key so it can be added to the console."""
        if user_input is not None:
            return await self.async_step_jwt()
        return self.async_show_form(
            step_id="jwt_public",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_PUBLIC_KEY, default=self._generated_public_key or ""
                    ): str
                }
            ),
        )

    async def async_step_jwt(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the credential IDs and, when needed, the private key."""
        errors: dict[str, str] = {}
        generated = self._generated_private_key is not None
        if user_input is not None:
            private_key = (
                self._generated_private_key
                if generated
                else user_input.get(CONF_PRIVATE_KEY, "")
            )
            if not validate_private_key(private_key or ""):
                errors[CONF_PRIVATE_KEY] = "invalid_private_key"
            else:
                credentials = _credentials_from_input(
                    AUTH_JWT, {**user_input, CONF_PRIVATE_KEY: private_key}
                )
                error = await _async_validate_credentials(
                    self.hass, self._api_input[CONF_API_HOST], AUTH_JWT, credentials
                )
                if error:
                    errors["base"] = error
                else:
                    return await self._async_accept_credentials(
                        AUTH_JWT, credentials
                    )
        schema = {
            vol.Required(CONF_KEY_ID): str,
            vol.Required(CONF_DEVELOPER_ID): str,
            vol.Required(CONF_PROJECT_ID): str,
        }
        if not generated:
            schema[vol.Required(CONF_PRIVATE_KEY)] = str
        hint = ""
        if generated and self._generated_public_key:
            hint = (
                "\n\n**Public key / 公钥**\n\n```\n"
                f"{self._generated_public_key.strip()}\n```"
            )
        return self.async_show_form(
            step_id="jwt",
            data_schema=vol.Schema(schema),
            errors=errors,
            description_placeholders={"public_key_hint": hint},
        )

    async def _async_finish_region(self) -> ConfigFlowResult:
        """Create the config entry with the first region as a subentry."""
        region = dict(self._region_input)
        region.pop("province_name", None)
        data = {
            CONF_API_HOST: self._api_input[CONF_API_HOST],
            CONF_AUTH_METHOD: self._auth_method,
            **_credentials_from_input(self._auth_method, self._api_input),
        }
        await self.async_set_unique_id(
            f"{data[CONF_API_HOST]}|{_credential_id(self._auth_method, data)}"
        )
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=data[CONF_API_HOST],
            data=data,
            subentries=[
                {
                    "subentry_type": SUBENTRY_REGION,
                    "title": region[CONF_NAME],
                    "data": region,
                    "unique_id": region[CONF_LOCATION],
                }
            ],
        )

    async def async_step_reauth(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle reauthentication; allow switching the auth method."""
        entry = self._get_reauth_entry()
        self._api_input = {CONF_API_HOST: entry.data[CONF_API_HOST]}
        if user_input and CONF_AUTH_METHOD in user_input:
            self._auth_method = user_input[CONF_AUTH_METHOD]
            if self._auth_method == AUTH_JWT:
                return await self.async_step_reauth_jwt()
            return await self.async_step_reauth_api_key()
        return self.async_show_form(
            step_id="reauth",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_AUTH_METHOD,
                        default=entry.data[CONF_AUTH_METHOD],
                    ): AUTH_SELECTOR
                }
            ),
            description_placeholders={"host": entry.data[CONF_API_HOST]},
        )

    async def async_step_reauth_api_key(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Update the API KEY."""
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None and CONF_API_KEY in user_input:
            credentials = {CONF_API_KEY: user_input[CONF_API_KEY]}
            error = await _async_validate_credentials(
                self.hass, entry.data[CONF_API_HOST], AUTH_API_KEY, credentials
            )
            if error:
                errors["base"] = error
            else:
                return self.async_update_reload_and_abort(
                    entry,
                    data={
                        CONF_API_HOST: entry.data[CONF_API_HOST],
                        CONF_AUTH_METHOD: AUTH_API_KEY,
                        **credentials,
                    },
                )
        return self.async_show_form(
            step_id="reauth_api_key",
            data_schema=vol.Schema({vol.Required(CONF_API_KEY): str}),
            errors=errors,
            description_placeholders={"host": entry.data[CONF_API_HOST]},
        )

    async def async_step_reauth_jwt(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Update JWT credentials."""
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None and CONF_PRIVATE_KEY in user_input:
            if not validate_private_key(user_input[CONF_PRIVATE_KEY]):
                errors[CONF_PRIVATE_KEY] = "invalid_private_key"
            else:
                credentials = _credentials_from_input(AUTH_JWT, user_input)
                error = await _async_validate_credentials(
                    self.hass, entry.data[CONF_API_HOST], AUTH_JWT, credentials
                )
                if error:
                    errors["base"] = error
                else:
                    return self.async_update_reload_and_abort(
                        entry,
                        data={
                            CONF_API_HOST: entry.data[CONF_API_HOST],
                            CONF_AUTH_METHOD: AUTH_JWT,
                            **credentials,
                        },
                    )
        return self.async_show_form(
            step_id="reauth_jwt",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_KEY_ID): str,
                    vol.Required(CONF_DEVELOPER_ID): str,
                    vol.Required(CONF_PROJECT_ID): str,
                    vol.Required(CONF_PRIVATE_KEY): str,
                }
            ),
            errors=errors,
            description_placeholders={"host": entry.data[CONF_API_HOST]},
        )


class RegionSubentryFlow(ConfigSubentryFlow, RegionFlowMixin):
    """Add or change a region under an API Host."""

    def __init__(self) -> None:
        """Initialize the subentry flow."""
        self._location_data: dict = {}
        self._region_input: dict[str, Any] = {}
        self._client: QWeatherClient | None = None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Add a region."""
        self._client = client_from_data(self.hass, dict(self._get_entry().data))
        return await self.async_step_region(user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Change settings for an existing region."""
        entry = self._get_entry()
        subentry = self._get_reconfigure_subentry()
        errors: dict[str, str] = {}
        if user_input is not None:
            if CONF_TRACKED_ENTITY in user_input and not _has_coordinates(
                self.hass, str(user_input[CONF_TRACKED_ENTITY])
            ):
                errors[CONF_TRACKED_ENTITY] = "no_coordinates"
            else:
                return self.async_update_reload_and_abort(
                    entry, subentry, data_updates=user_input
                )
        schema = {
            vol.Required(CONF_OPTIONS): SENSOR_SELECTOR,
            vol.Required(
                CONF_DISASTERLEVEL, default=DEFAULT_DISASTER_LEVEL
            ): DISASTER_LEVEL_SELECTOR,
            vol.Required(CONF_DISASTERMSG): DISASTER_MSG_SELECTOR,
            vol.Required(
                CONF_UPDATE_INTERVAL, default=DEFAULT_UPDATE_INTERVAL
            ): INTERVAL_VALIDATOR,
        }
        if subentry.data.get(CONF_TRACKED_ENTITY):
            schema[vol.Required(CONF_TRACKED_ENTITY)] = TRACKED_ENTITY_SELECTOR
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(schema), subentry.data
            ),
            errors=errors,
        )

    async def _async_finish_region(self) -> SubentryFlowResult:
        """Create the region subentry."""
        region = dict(self._region_input)
        region.pop("province_name", None)
        return self.async_create_entry(
            title=region[CONF_NAME], data=region, unique_id=region[CONF_LOCATION]
        )
