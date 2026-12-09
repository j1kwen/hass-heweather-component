# HeFeng Weather（和风天气）Home Assistant 集成

[![HACS 自定义仓库](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz/docs/publish/start/#hacs)
[![License](https://img.shields.io/badge/license-GPL--3.0-blue.svg)](LICENSE)
[![在 Home Assistant 中添加](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=j1kwen&repository=hass-heweather-component&category=integration)

通过 [和风天气 Web API v7](https://dev.qweather.com/docs/api/) 为 Home Assistant 提供中国地区的实时天气、空气质量与灾害预警传感器。支持在 UI 中完成配置，一个配置条目对应一个区县，并自动归入同一个设备。

> 数据来自和风天气，使用本集成前请先阅读并遵守[和风天气开发者许可协议](https://dev.qweather.com/docs/terms/)。

---

## 功能特性

- **UI 配置**：无需 YAML，在「设置 → 设备与服务 → 添加集成」中完成配置。
- **按城市/区县建设备**：一个配置条目对应一个区县，同一地点的实体归属同一个设备。
- **可选实体**：按需勾选 22 类天气/空气质量/预警实体，不勾选的不会创建。
- **定时轮询**：每 10 分钟更新一次，一次更新请求 3 个接口（实况、空气质量、灾害预警）。
- **可调整选项**：后续可在集成的「选项」中修改 API Key、启用的实体、预警级别和预警内容，无需删除重建。
- **中文界面**：配置流程和选项流程提供简体中文翻译。

---

## 环境要求

- Home Assistant（支持 UI 配置集成的版本；新版兼容性见[已知限制](#已知限制)）。
- [HACS](https://hacs.xyz/)（可选，用于安装和更新）。
- 和风天气开发者账号及 API Key（申请方式见下文）。

---

## 安装

### 方式一：通过 HACS 安装（推荐）

1. 打开 HACS → 右上角三个点 → **自定义仓库**。
2. 填写：
   - 仓库：`https://github.com/j1kwen/hass-heweather-component`
   - 类别：`集成（Integration）`
3. 添加后搜索 **HeFeng Weather**，点击下载，然后重启 Home Assistant。
4. 也可以直接点击上方的「在 Home Assistant 中添加」徽章跳转。

### 方式二：手动安装

1. 下载本仓库的 `custom_components/heweather` 目录。
2. 将其放到 Home Assistant 配置目录下的 `custom_components/heweather/`。
3. 重启 Home Assistant。

---

## 获取和风天气 API Key

本集成使用 **API KEY** 身份认证。申请步骤如下：

1. **注册账号**：前往[和风天气开发者平台注册页](https://id.qweather.com/#/register?redirect=https%3A%2F%2Fconsole.qweather.com)注册并登录。
2. **创建项目**：打开[控制台 → 项目管理](https://console.qweather.com/project)，点击右上角「创建项目」，填写项目名称（最多 20 个字符）并保存。一个账号最多创建 10 个项目。
3. **添加凭据**：在项目中点击凭据区域右侧的「添加凭据」，凭据名称随意填写，认证方式选择 **API KEY**，点击保存。每个项目最多 20 个凭据，保存后即可看到 Key。
4. **复制 Key**：把生成的 API Key 填到 Home Assistant 的配置表单中。Key 属于敏感信息，请妥善保管，不要提交到公开仓库或分享给他人。

补充说明：

- 和风天气同时支持 JWT 认证，且官方更推荐 JWT；但**本集成目前仅支持 API KEY**，因此请务必选择 API KEY 类型。
- 官方公告：**从 2027 年 2 月 1 日起将逐步限制使用 API KEY 认证的每日请求数量**。届时本集成可能需要适配 JWT 才能继续正常使用。
- 官方还为每个开发者分配独立的 **API Host**（在[控制台 → 设置](https://console.qweather.com/setting)查看）。当前版本的代码仍使用公共域名 `devapi.qweather.com`，尚未接入 API Host；详见[已知限制](#已知限制)。
- 凭据可以添加「应用限制」「API 限制」以提高安全性；如果添加了 API 限制，请放行 `天气实况`、`空气质量`、`灾害预警` 三类接口。

---

## 免费版 API 的调用限制

和风天气目前采用**按量计费 + 每月免费额度**的模式（官方文档中不再使用旧版「免费订阅」套餐的说法）。

| 项目 | 说明 |
| --- | --- |
| 免费额度 | 每个自然月 **前 50,000 次请求免费**（天气、预报、预警、空气质量、GeoAPI 等「天气和基础服务」合并计算） |
| 超出后价格 | 当月第 50,001～1,000,000 次：**¥0.0007 / 次**；更高档位依次降至 ¥0.0005、¥0.00035、¥0.00015、¥0.0001 / 次 |
| 结算周期 | 按自然月后付费；最小计费金额 ¥0.01 |
| 免费额度用完后 | 服务不会中断，继续使用并在次月按实际用量结算 |
| 请求次数计算 | 一次请求无论返回多少内容都算 1 次；HTTP 状态码非 2xx 的响应不计入请求数（但异常的大量错误请求会导致账号被冻结） |
| 用量查询 | 控制台 → 数据统计，可查看最近 24 小时 / 30 天 / 6 个月的请求量 |

### 本集成的用量估算

每个配置条目（每个城市/区县）每 10 分钟调用 3 个接口：

- `/v7/weather/now`（天气实况）
- `/v7/air/now`（空气质量）
- `/v7/warning/now`（灾害预警）

即 **6 次/小时 × 24 小时 × 3 接口 = 432 次/天 ≈ 12,960 次/月**（按 30 天计）。

因此，在每月 50,000 次免费额度内，大约可以添加 **3 个城市/区县**。此外，每次在配置流程或选项流程中提交表单时，集成还会额外发起 1 次实况请求用于校验 Key 是否有效。

> 官方定价与规则可能调整，请以[和风天气定价文档](https://dev.qweather.com/docs/finance/pricing/)和[常见问题](https://dev.qweather.com/help/)为准。

---

## 配置集成

1. 进入 **设置 → 设备与服务 → 添加集成**，搜索 **HeFeng Weather**。
2. 在第一页填写：
   - **API key**：上一步申请的 Key。
   - **启用的类型**：勾选需要创建的传感器，至少选 1 项。
   - **自然灾害级别**：预警筛选的最低级别，默认 `3`（中等）。
   - **灾害预警信息**：`标题+明细信息` 或 `仅标题`。
   - **省份**：选择省份/直辖市/自治区。
3. 依次选择 **城市** 和 **区/县**，提交后完成配置。
4. 后续可在集成卡片的「选项」中修改 Key、启用的实体和预警设置；同一地点不会被重复添加。

### 配置参数说明

| 参数 | 说明 |
| --- | --- |
| API key | 和风天气控制台创建的 API KEY 凭据 |
| 启用的类型 | 决定创建哪些传感器实体，可多选 |
| 自然灾害级别 | 只展示该级别及以上的预警；1=标准、2=次要、3=中等、4=主要、5=严重、6=极端 |
| 灾害预警信息 | 预警实体保留完整标题+正文，还是只保留标题 |
| 省份 / 城市 / 区/县 | 用于生成和风天气的 Location ID，城市列表来自[和风天气城市列表](https://github.com/qwd/LocationList) |

---

## 传感器实体

实体 ID 格式为 `sensor.<区县>_<城市>_<类型>`，具体类型如下：

| 类型 | 名称 | 单位 |
| --- | --- | --- |
| `temprature` | 室外温度 | °C |
| `humidity` | 室外湿度 | % |
| `feelsLike` | 体感温度 | °C |
| `text` | 天气描述 | — |
| `precip` | 小时降水量 | mm/h |
| `windDir` | 风向 | — |
| `windScale` | 风力等级 | — |
| `windSpeed` | 风速 | km/h |
| `dew` | 露点温度 | °C |
| `pressure` | 大气压强 | hPa |
| `vis` | 能见度 | km |
| `cloud` | 云量 | % |
| `category` | 空气质量指数级别 | — |
| `level` | 空气质量指数等级 | — |
| `primary` | 空气质量的主要污染物 | — |
| `qlty` | AQI 空气质量指数 | — |
| `pm25` | PM2.5 | µg/m³ |
| `pm10` | PM10 | µg/m³ |
| `no2` | 二氧化氮 | µg/m³ |
| `so2` | 二氧化硫 | µg/m³ |
| `co` | 一氧化碳 | µg/m³ |
| `o3` | 臭氧 | µg/m³ |
| `disaster_warn` | 灾害预警 | — |

每个实体带有 `更新时间`（接口返回的观测时间 `obsTime`）和 `attribution` 属性。没有符合条件的预警时，预警实体显示「近日无 N 级及以上灾害」。

---

## 已知限制

- **公共 API 域名即将停用**：代码目前硬编码 `devapi.qweather.com`。官方公告称 `api.qweather.com`、`devapi.qweather.com`、`geoapi.qweather.com` 等公共地址将从 2026 年起逐步停止服务，应改用自己的 API Host（形如 `xxxx.xy.qweatherapi.com`）。在该适配完成前，接口失效时集成会报错。
- **Home Assistant 版本兼容**：当前代码使用了旧版常量（如 `TEMP_CELSIUS`、`PRECIPITATION_MILLIMETERS_PER_HOUR`），较新的 Home Assistant 已不再导出这些名称，可能需要迁移到 `UnitOfTemperature` 等新枚举后才能在新版 HA 上加载。
- **仅支持中国城市**：配置流程使用[和风天气中国城市列表](https://github.com/qwd/LocationList)，暂不支持海外城市，也不支持手动输入 Location ID。
- **无预报类实体**：当前只提供实况、空气质量和预警，没有逐小时/逐日预报。
- **预警文本解析**：预警实体通过匹配标题中的「发布…」提取简称，个别非常规标题可能解析失败。
- **API KEY 限制**：官方计划从 2027-02-01 起限制 API KEY 的每日请求量，未来可能需要改为 JWT 认证。

---

## 卸载

进入 **设置 → 设备与服务 → HeFeng Weather**，选择对应条目点击「删除」。如需完全移除，再删除 `custom_components/heweather` 目录并重启 Home Assistant。

---

## 相关链接

- [和风天气开发者平台](https://dev.qweather.com/)
- [和风天气定价文档](https://dev.qweather.com/docs/finance/pricing/)
- [HACS 集成发布规范](https://hacs.xyz/docs/publish/integration/)
- [城市列表数据：qwd/LocationList](https://github.com/qwd/LocationList)（配置流程中的省/市/区县及 Location ID 均来源于此）
- [品牌图标来源：Home Assistant brands（heweather）](https://github.com/home-assistant/brands/tree/master/custom_integrations/heweather)
- [问题反馈](https://github.com/j1kwen/hass-heweather-component/issues)

本项目使用 [GPL-3.0 License](LICENSE)。
