"""Constants for the HeFeng Weather integration."""

from __future__ import annotations

from homeassistant.const import (
    UnitOfDensity,
    UnitOfLength,
    UnitOfPrecipitationDepth,
    UnitOfPressure,
    UnitOfRatio,
    UnitOfSpeed,
    UnitOfTemperature,
    UnitOfVolumetricFlux,
)

DOMAIN = "heweather"

# Config entry versions
VERSION = 2
MINOR_VERSION = 5
LEGACY_API_HOST = "devapi.qweather.com"

# Config keys
CONF_API_HOST = "api_host"
CONF_AUTH_METHOD = "auth_method"
CONF_API_KEY = "api_key"
CONF_KEY_ID = "key_id"
CONF_DEVELOPER_ID = "developer_id"
CONF_PROJECT_ID = "project_id"
CONF_PRIVATE_KEY = "private_key"
CONF_LOCATION = "location"
CONF_NAME = "name"
CONF_ID = "id"
CONF_OPTIONS = "options"
CONF_DISASTERLEVEL = "disasterlevel"
CONF_DISASTERMSG = "disastermsg"
CONF_LOCATION_NAME = "location_name"
CONF_UPDATE_INTERVAL = "update_interval"
CONF_CONSOLE_INTERVAL = "console_update_interval"
CONF_LATITUDE = "latitude"
CONF_LONGITUDE = "longitude"
CONF_TRACKED_ENTITY = "tracked_entity"
CONF_KEY_SOURCE = "key_source"
CONF_UPDATE_CREDENTIALS = "update_credentials"
CONF_PUBLIC_KEY = "public_key"

KEY_SOURCE_EXISTING = "existing"
KEY_SOURCE_GENERATE = "generate"
CURRENT_LOCATION_ID = "current_location"
CURRENT_LOCATION_NAME = "当前位置"

AUTH_JWT = "jwt"
AUTH_API_KEY = "api_key"
SUBENTRY_REGION = "region"

# Update intervals (seconds)
MIN_UPDATE_INTERVAL = 180
DEFAULT_UPDATE_INTERVAL = 600
DEFAULT_CONSOLE_UPDATE_INTERVAL = 3600

# Endpoints
ENDPOINT_GEO = "/geo/v2/city/lookup"
ENDPOINT_WEATHER = "/weather/v1/current/{latitude}/{longitude}"
ENDPOINT_AIR = "/airquality/v1/current/{latitude}/{longitude}"
ENDPOINT_WARNING = "/weatheralert/v1/current/{latitude}/{longitude}"
ENDPOINT_FINANCE = "/finance/v1/summary"

CONSOLE_URL = "https://console.qweather.com"

ATTR_UPDATE_TIME = "更新时间"
ATTRIBUTION = "来自和风天气的天气数据"

CONFIG_DISASTER_LEVEL = {
    "minor": "一般及以上（minor）",
    "moderate": "较重及以上（moderate）",
    "severe": "严重及以上（severe）",
    "extreme": "特别严重（extreme）",
}

CONFIG_DISASTER_MSG = {
    "allmsg": "标题+明细信息",
    "title": "仅标题",
}

# Severity ranking used by the v1 alert API.
DISASTER_LEVEL = {
    "unknown": 0,
    "minor": 1,
    "moderate": 2,
    "severe": 3,
    "extreme": 4,
}

DEFAULT_DISASTER_LEVEL = "minor"

# Legacy numeric levels (v7 API) mapped to the v1 severity codes.
LEGACY_DISASTER_LEVEL = {
    "1": "minor",
    "2": "minor",
    "3": "moderate",
    "4": "severe",
    "5": "severe",
    "6": "extreme",
}

COMPASS_DIRECTIONS = {
    "n": "北",
    "nne": "北东北",
    "ne": "东北",
    "ene": "东东北",
    "e": "东",
    "ese": "东东南",
    "se": "东南",
    "sse": "南东南",
    "s": "南",
    "ssw": "南西南",
    "sw": "西南",
    "wsw": "西西南",
    "w": "西",
    "wnw": "西西北",
    "nw": "西北",
    "nnw": "北西北",
    "vrb": "风向不定",
    "none": "无风",
}

# Sensor definitions: option -> (state key, name, icon, unit, diagnostic)
OPTIONS = {
    # 实况天气
    "temprature": (
        "temperature",
        "室外温度",
        "mdi:thermometer",
        UnitOfTemperature.CELSIUS,
        False,
    ),
    "feels_like": (
        "feelsLike",
        "体感温度",
        "mdi:home-thermometer",
        UnitOfTemperature.CELSIUS,
        False,
    ),
    "humidity": ("humidity", "室外湿度", "mdi:water-percent", UnitOfRatio.PERCENTAGE, False),
    "dew": (
        "dew",
        "露点温度",
        "mdi:thermometer-water",
        UnitOfTemperature.CELSIUS,
        False,
    ),
    "text": ("text", "天气描述", "mdi:weather-partly-cloudy", None, False),
    "code": ("code", "天气现象代码", "mdi:code-string", None, False),
    "pressure": ("pressure", "大气压强", "mdi:gauge", UnitOfPressure.HPA, False),
    "vis": ("vis", "能见度", "mdi:eye", UnitOfLength.KILOMETERS, False),
    "cloud": ("cloud", "云量", "mdi:weather-cloudy", UnitOfRatio.PERCENTAGE, False),
    "uv": ("uv_index", "紫外线指数", "mdi:sun-wireless", None, False),
    "precip": (
        "precip",
        "小时累计降水量",
        "mdi:weather-rainy",
        UnitOfPrecipitationDepth.MILLIMETERS,
        False,
    ),
    "precip_intensity": (
        "precip_intensity",
        "降水强度",
        "mdi:weather-pouring",
        UnitOfVolumetricFlux.MILLIMETERS_PER_HOUR,
        False,
    ),
    "precip_type": ("precip_type", "降水类型", "mdi:water", None, False),
    "wind_dir": ("windDir", "风向", "mdi:windsock", None, False),
    "wind_degree": ("wind_degree", "风向角度", "mdi:compass", "°", False),
    "wind_scale": ("windScale", "风力等级", "mdi:weather-windy", None, False),
    "wind_speed": (
        "windSpeed",
        "风速",
        "mdi:weather-windy",
        UnitOfSpeed.KILOMETERS_PER_HOUR,
        False,
    ),
    "wind_gust": (
        "wind_gust",
        "阵风风速",
        "mdi:weather-windy-variant",
        UnitOfSpeed.KILOMETERS_PER_HOUR,
        False,
    ),
    # 空气质量（诊断）
    "qlty": ("qlty", "空气质量指数", "mdi:quality-high", None, True),
    "category": ("category", "空气质量指数级别", "mdi:quality-high", None, True),
    "level": ("level", "空气质量指数等级", "mdi:quality-high", None, True),
    "primary": ("primary", "主要污染物", "mdi:face-mask", None, True),
    "pm25": (
        "pm25",
        "PM2.5",
        "mdi:grain",
        UnitOfDensity.MICROGRAMS_PER_CUBIC_METER,
        True,
    ),
    "pm10": (
        "pm10",
        "PM10",
        "mdi:grain",
        UnitOfDensity.MICROGRAMS_PER_CUBIC_METER,
        True,
    ),
    "no2": (
        "no2",
        "二氧化氮",
        "mdi:emoticon-dead",
        UnitOfDensity.MICROGRAMS_PER_CUBIC_METER,
        True,
    ),
    "so2": (
        "so2",
        "二氧化硫",
        "mdi:emoticon-dead",
        UnitOfDensity.MICROGRAMS_PER_CUBIC_METER,
        True,
    ),
    "co": (
        "co",
        "一氧化碳",
        "mdi:molecule-co",
        UnitOfDensity.MICROGRAMS_PER_CUBIC_METER,
        True,
    ),
    "o3": (
        "o3",
        "臭氧",
        "mdi:weather-cloudy",
        UnitOfDensity.MICROGRAMS_PER_CUBIC_METER,
        True,
    ),
    "no": (
        "no",
        "一氧化氮",
        "mdi:emoticon-dead",
        UnitOfDensity.MICROGRAMS_PER_CUBIC_METER,
        True,
    ),
    "nmhc": (
        "nmhc",
        "非甲烷烃",
        "mdi:molecule",
        UnitOfDensity.MICROGRAMS_PER_CUBIC_METER,
        True,
    ),
    # 灾害预警（诊断）
    "disaster_warn": ("disaster_warn", "灾害预警", "mdi:alert", None, True),
    "warning_count": ("warning_count", "生效预警数量", "mdi:alert-circle", None, True),
    "warning_level": ("warning_level", "预警最高等级", "mdi:alert-octagon", None, True),
}

CONFIG_OPTIONS = {key: value[1] for key, value in OPTIONS.items()}

# Enabled for new regions; users can change the selection later.
DEFAULT_OPTIONS = [
    "temprature",
    "feels_like",
    "humidity",
    "text",
    "precip",
    "wind_dir",
    "wind_speed",
    "pressure",
    "vis",
    "cloud",
    "dew",
    "qlty",
    "category",
    "primary",
    "pm25",
    "pm10",
    "disaster_warn",
]

# Console/account sensors
CONSOLE_OPTIONS = {
    "balance": ["余额", "mdi:currency-cny", "CNY"],
    "accrued_this_month": ["本月应计费用", "mdi:cash", "CNY"],
    "accrued_previous_day": ["昨日应计费用", "mdi:cash-clock", "CNY"],
}

# Option keys renamed so they can be used as translation keys.
OPTION_KEY_ALIASES = {
    "feelsLike": "feels_like",
    "windDir": "wind_dir",
    "windScale": "wind_scale",
    "windSpeed": "wind_speed",
}
