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
)

DOMAIN = "heweather"

# Config entry versions
VERSION = 2
MINOR_VERSION = 2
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

CURRENT_LOCATION_ID = "current_location"
CURRENT_LOCATION_NAME = "当前位置"

AUTH_JWT = "jwt"
AUTH_API_KEY = "api_key"
AUTH_METHODS = {
    AUTH_JWT: "JWT (推荐)",
    AUTH_API_KEY: "API KEY (有限制)",
}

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

ATTR_UPDATE_TIME = "更新时间"
ATTRIBUTION = "来自和风天气的天气数据"

CONFIG_OPTIONS = {
    "disaster_warn": "灾害预警信息",
    "temprature": "温度",
    "humidity": "湿度",
    "category": "空气质量",
    "feelsLike": "体感温度",
    "text": "天气情况",
    "windDir": "风向",
    "windScale": "风力",
    "windSpeed": "风速",
    "pressure": "大气压强",
    "vis": "能见度",
    "cloud": "云量",
    "dew": "露点温度",
    "precip": "当前小时累计降水量",
    "qlty": "AQI空气质量",
    "level": "空气质量级别",
    "primary": "主要污染物",
    "pm25": "PM2.5",
    "pm10": "PM10",
    "co": "一氧化碳",
    "so2": "二氧化硫",
    "no2": "二氧化氮",
    "o3": "臭氧",
}

CONFIG_DISASTER_LEVEL = {
    "1": "标准-Standard",
    "2": "次要-Minor",
    "3": "中等-Moderate",
    "4": "主要-Major",
    "5": "严重-Severe",
    "6": "极端-Extreme",
}

CONFIG_DISASTER_MSG = {
    "allmsg": "标题+明细信息",
    "title": "仅标题",
}

DISASTER_LEVEL = {
    "unknown": 0,
    "minor": 1,
    "moderate": 3,
    "severe": 5,
    "extreme": 6,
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

# Sensor definitions: option -> (state key, name, icon, unit)
OPTIONS = {
    "temprature": ["temperature", "室外温度", "mdi:thermometer", UnitOfTemperature.CELSIUS],
    "humidity": ["humidity", "室外湿度", "mdi:water-percent", UnitOfRatio.PERCENTAGE],
    "feelsLike": ["feelsLike", "体感温度", "mdi:home-thermometer", UnitOfTemperature.CELSIUS],
    "text": ["text", "天气描述", "mdi:weather-sunny", " "],
    "precip": ["precip", "小时累计降水量", "mdi:weather-rainy", UnitOfPrecipitationDepth.MILLIMETERS],
    "windDir": ["windDir", "风向", "mdi:windsock", " "],
    "windScale": ["windScale", "风力等级", "mdi:weather-windy", " "],
    "windSpeed": ["windSpeed", "风速", "mdi:weather-windy", UnitOfSpeed.KILOMETERS_PER_HOUR],
    "dew": ["dew", "露点温度", "mdi:thermometer-water", UnitOfTemperature.CELSIUS],
    "pressure": ["pressure", "大气压强", "mdi:car-brake-low-pressure", UnitOfPressure.HPA],
    "vis": ["vis", "能见度", "mdi:eye", UnitOfLength.KILOMETERS],
    "cloud": ["cloud", "云量", "mdi:weather-cloudy", UnitOfRatio.PERCENTAGE],
    "primary": ["primary", "空气质量的主要污染物", "mdi:face-mask", " "],
    "category": ["category", "空气质量指数级别", "mdi:quality-high", " "],
    "level": ["level", "空气质量指数等级", "mdi:quality-high", " "],
    "pm25": ["pm25", "PM2.5", "mdi:grain", UnitOfDensity.MICROGRAMS_PER_CUBIC_METER],
    "pm10": ["pm10", "PM10", "mdi:grain", UnitOfDensity.MICROGRAMS_PER_CUBIC_METER],
    "no2": ["no2", "二氧化氮", "mdi:emoticon-dead", UnitOfDensity.MICROGRAMS_PER_CUBIC_METER],
    "so2": ["so2", "二氧化硫", "mdi:emoticon-dead", UnitOfDensity.MICROGRAMS_PER_CUBIC_METER],
    "co": ["co", "一氧化碳", "mdi:molecule-co", UnitOfDensity.MICROGRAMS_PER_CUBIC_METER],
    "o3": ["o3", "臭氧", "mdi:weather-cloudy", UnitOfDensity.MICROGRAMS_PER_CUBIC_METER],
    "qlty": ["qlty", "综合空气质量", "mdi:quality-high", " "],
    "disaster_warn": ["disaster_warn", "灾害预警", "mdi:alert", " "],
}

# Console/account sensors
CONSOLE_OPTIONS = {
    "balance": ["余额", "mdi:currency-cny", "CNY"],
    "accrued_this_month": ["本月应计费用", "mdi:cash", "CNY"],
    "accrued_previous_day": ["昨日应计费用", "mdi:cash-clock", "CNY"],
}
