"""Sensor platform for the HeFeng Weather integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import HeWeatherConfigEntry
from .const import (
    ATTR_UPDATE_TIME,
    ATTRIBUTION,
    CONF_API_HOST,
    CONF_ID,
    CONF_LOCATION,
    CONF_NAME,
    CONF_OPTIONS,
    CONSOLE_OPTIONS,
    DOMAIN,
    OPTIONS,
    SUBENTRY_REGION,
)
from .coordinator import ConsoleCoordinator, RegionCoordinator
from .helpers import region_prefix


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HeWeatherConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up sensors for regions and the account device."""
    runtime = entry.runtime_data

    for subentry_id, coordinator in runtime.regions.items():
        subentry = entry.subentries[subentry_id]
        data = dict(subentry.data)
        prefix = region_prefix(data)
        options = data.get(CONF_OPTIONS, [])
        async_add_entities(
            [
                HeWeatherSensor(coordinator, data, prefix, option)
                for option in options
                if option in OPTIONS
            ],
            config_subentry_id=subentry_id,
        )

    async_add_entities(
        [
            ConsoleSensor(runtime.console, entry, key)
            for key in CONSOLE_OPTIONS
        ]
    )


class HeWeatherSensor(CoordinatorEntity[RegionCoordinator], SensorEntity):
    """A weather, air quality or warning sensor for one region."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: RegionCoordinator,
        region: dict[str, Any],
        prefix: str,
        option: str,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        state_key, name, icon, unit = OPTIONS[option]
        self._state_key = state_key
        self._attr_name = name
        self._attr_icon = icon
        self._attr_native_unit_of_measurement = unit
        self._attr_unique_id = f"{prefix}_{state_key}"
        self.entity_id = f"sensor.{prefix}_{state_key}"
        self._region = region

    @property
    def device_info(self) -> DeviceInfo:
        """Group this sensor under the region device."""
        return DeviceInfo(
            identifiers={(DOMAIN, str(self._region[CONF_LOCATION]))},
            name=self._region.get(CONF_NAME, self._region[CONF_LOCATION]),
            manufacturer="和风天气",
            model=self._region.get(CONF_ID, "region"),
            sw_version="Web API v7",
        )

    @property
    def native_value(self):
        """Return the sensor state."""
        return (self.coordinator.data or {}).get(self._state_key)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return attribution and observation time."""
        data = self.coordinator.data or {}
        return {
            "attribution": ATTRIBUTION,
            ATTR_UPDATE_TIME: data.get("updatetime"),
        }


class ConsoleSensor(CoordinatorEntity[ConsoleCoordinator], SensorEntity):
    """A finance or request statistics sensor for the API Host account."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: ConsoleCoordinator, entry: HeWeatherConfigEntry, key: str
    ) -> None:
        """Initialize the console sensor."""
        super().__init__(coordinator)
        name, icon, unit = CONSOLE_OPTIONS[key]
        self._key = key
        self._entry = entry
        self._attr_name = name
        self._attr_icon = icon
        self._attr_native_unit_of_measurement = unit
        self._attr_unique_id = f"{entry.entry_id}_{key}"

    @property
    def available(self) -> bool:
        """Only mark available when the console API is permitted."""
        data = self.coordinator.data or {}
        return super().available and bool(data.get("available"))

    @property
    def device_info(self) -> DeviceInfo:
        """Group console sensors under an account device."""
        return DeviceInfo(
            identifiers={(DOMAIN, f"account_{self._entry.entry_id}")},
            name=f"和风天气账户 ({self._entry.data.get(CONF_API_HOST, '')})",
            manufacturer="和风天气",
            model="控制台 API",
            sw_version=self._entry.data.get(CONF_API_HOST, ""),
        )

    @property
    def native_value(self):
        """Return the sensor state."""
        return (self.coordinator.data or {}).get(self._key)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return detailed per-API request counters and data timestamp."""
        data = self.coordinator.data or {}
        if self._key == "requests_24h":
            return {
                "as_of": data.get("asOf"),
                **data.get("requests_by_api", {}),
            }
        if self._key == "errors_24h":
            return {
                "as_of": data.get("asOf"),
                **data.get("errors_by_api", {}),
            }
        return {"as_of": data.get("asOf"), "attribution": ATTRIBUTION}
