# HeFeng Weather（和风天气）Home Assistant 集成

[![HACS 自定义仓库](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz/docs/publish/start/#hacs)
[![License](https://img.shields.io/badge/license-GPL--3.0-blue.svg)](LICENSE)
[![在 Home Assistant 中添加](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=j1kwen&repository=hass-heweather-component&category=integration)

通过 [和风天气 v1 API](https://dev.qweather.com/docs/api/) 为 Home Assistant 提供全球经纬度定位的实时天气、空气质量与灾害预警传感器。

> 数据来自和风天气，使用前请阅读并遵守[和风天气开发者许可协议](https://dev.qweather.com/docs/terms/)。

---

## 功能特性

- **JWT 优先**：推荐 Ed25519 JWT 认证，API KEY 仍可使用但官方已宣布逐步限制。
- **全量使用 v1 接口**：实时天气、实时空气质量、实时天气预警均为 v1 坐标接口；固定城市的经纬度直接取自 LocationList（自带经纬度字段），无需额外请求。
- **支持当前位置**：可跟踪指定的设备/人员实体，每次刷新读取其经纬度；名称固定为「当前位置」，位置可变动。
- **以 API Host 为单位配置**：一个配置条目对应一个 API Host，区域作为可增删的子条目（Home Assistant config subentry）。
- **每个区域一个设备**：同一区域的实体自动归到一个设备；另有独立的「账户」设备只展示财务汇总。
- **完整字段覆盖**：实况天气 18 项、空气质量（含 8 种污染物与健康建议）、灾害预警（含预警明细与防御指南），可选实体按需启用。
- **诊断分类**：空气质量与灾害预警实体归入「诊断」，避免污染主界面。
- **轮询间隔可调**：每个区域单独设置，最小 180 秒、默认 600 秒；控制台财务汇总默认每小时轮询一次，可在「重新配置」中调整。
- **UI 配置**：无需 YAML，认证方式、区域、预警设置和轮询间隔都在界面中完成。

---

## 环境要求

- Home Assistant **2025.3 或更高**（配置子条目功能从该版本引入）。
- [HACS](https://hacs.xyz/)（可选）。

---

## 安装

### 通过 HACS 安装（推荐）

1. HACS → 右上角三个点 → **自定义仓库**。
2. 仓库：`https://github.com/j1kwen/hass-heweather-component`，类别：`集成（Integration）`。
3. 添加后搜索 **HeFeng Weather**，下载并重启 Home Assistant。
4. 也可点击顶部「在 Home Assistant 中添加」徽章跳转。

### 手动安装

把 `custom_components/heweather` 放到 HA 配置目录的 `custom_components/heweather/`，重启 Home Assistant。

---

## 申请凭证

### JWT（推荐）

1. 注册并登录[和风天气开发者平台](https://id.qweather.com/#/register)。
2. 在[控制台 → 项目管理](https://console.qweather.com/project)创建项目，然后点击「添加凭据」，认证方式选 **JSON Web Token**，上传 Ed25519 公钥。
3. 本地生成密钥对：

   ```bash
   openssl genpkey -algorithm ED25519 -out ed25519-private.pem
   openssl pkey -pubout -in ed25519-private.pem > ed25519-public.pem
   ```

4. 保存后记下三个值：
   - **凭据 ID（kid）**：控制台 → 项目管理中该凭据的 ID。
   - **开发者 ID（iss）**：控制台 → 设置中以 `Q` 开头的 10 位 ID。
   - **项目 ID（sub）**：控制台 → 项目管理中的项目 ID。
5. 配置时把私钥文件内容（PEM）粘贴到「Ed25519 私钥」字段。私钥只在本地用于签名，不会发送给除和风天气以外的服务。

> **不想自己生成密钥？** 配置时第一步选「由集成生成新的 Ed25519 密钥对」，集成会在下一步单独展示公钥；先把公钥保存到控制台的凭据里（此时才会生成凭据 ID），再回到配置流程填写三个 ID。私钥只保留在 Home Assistant 本地。

集成会自动生成并缓存 JWT（有效期 15 分钟，过期前刷新），请求头使用 `Authorization: Bearer <token>`。

### API KEY（仍可用，但不推荐）

1. 在[控制台 → 项目管理](https://console.qweather.com/project)创建项目，点击「添加凭据」，认证方式选 **API KEY**，保存后复制 Key。
2. 限制：安全性低于 JWT；官方已宣布 **从 2027 年起逐步限制 API KEY 每日请求量**，SDK 5+ 不再支持 API KEY。新项目建议直接用 JWT。

### 获取 API Host

在[控制台 → 设置](https://console.qweather.com/setting)查看你独立的 API Host，形如 `abcxyz.qweatherapi.com`。配置时只填域名本身，不要带 `https://` 或路径。

> **所有设置都在一个入口**：集成卡片右上角菜单 → **重新配置**，可改 API Host、认证方式、凭据和控制台轮询间隔。
> API Host 或认证方式变化时会要求重新填写凭据；只改轮询间隔则勾选「更新凭据」以外的默认状态即可直接保存。
> 该入口在配置加载失败时同样可用，方便填错 Host 后修正。

---

## 免费额度与用量计算

和风天气采用**按量计费 + 每月免费额度**模式。

| 项目 | 说明 |
| --- | --- |
| 免费额度 | 每自然月**前 50,000 次请求免费**（天气、预报、预警、空气质量、GeoAPI 等基础服务合并计算） |
| 超出后 | 第 50,001～1,000,000 次 **¥0.0007/次**，更高档位降至 ¥0.0005、¥0.00035、¥0.00015、¥0.0001/次 |
| 结算 | 自然月后付费，最小计费金额 ¥0.01；免费额度用完后服务不中断，次月结算 |
| 计数规则 | 一次请求无论返回多少内容都算 1 次；非 2xx 响应不计数（但大量错误请求会导致账号冻结） |
| 统计 | 控制台 → 数据统计；集成的「和风天气账户」设备只展示财务汇总，不统计请求量 |

### 本集成每个区域消耗多少请求

每个区域每次刷新固定调用 3 个接口：

- `/weather/v1/current/{lat}/{lon}` 实时天气
- `/airquality/v1/current/{lat}/{lon}` 实时空气质量
- `/weatheralert/v1/current/{lat}/{lon}` 实时天气预警

轮询间隔**按区域单独设置**，最小 180 秒（3 分钟），默认 600 秒（10 分钟）。每次刷新固定 3 个接口，因此每个区域每月的请求数为：

```
7,776,000 ÷ 轮询间隔（秒）
默认 600 秒：7,776,000 ÷ 600 = 12,960 次/月
最小 180 秒：7,776,000 ÷ 180 = 43,200 次/月（单个区域几乎占满 50,000 次免费额度）
```

**注意：启用或不启用某个传感器不影响请求数**——3 个接口始终都会被调用。想省额度，可以调大轮询间隔（降低刷新频率）或减少区域数量。

配置时还有一次性请求：提交凭据时调用 1 次天气接口验证。固定城市的经纬度直接读自 [LocationList](https://github.com/qwd/LocationList) 的 `Latitude`/`Longitude` 列，**不调用 GeoAPI**，也不产生请求量；只有极少数列表中没有的 Location ID 才会回退调用一次 GeoAPI。「使用当前位置」直接读取 Home Assistant 实体坐标，同样不调用 GeoAPI。

### 账户财务设备

每个 API Host 配置还会创建一个「和风天气账户」设备，**只读取财务汇总**（`/finance/v1/summary`），默认每小时轮询一次：

```
默认 3600 秒：1 × 24 × 30 = 720 次/月
```

该间隔在集成卡片的「重新配置」中调整。财务数据本身**截止到上一个小时或更早**，存在 1 小时或更长的延迟，调小轮询间隔并不会让数据更新得更快，只会增加请求量。

该设备需要凭据开启「控制台 API」权限；未开启时实体显示 `unavailable`，不影响天气实体。请求量统计请到和风天气控制台 → 数据统计查看。

### 不同轮询间隔下的免费额度占用

按 30 天/月、控制台财务汇总默认 720 次/月计算：

| 区域轮询间隔 | 单区域请求/月 | 免费额度内最多区域数 |
| --- | --- | --- |
| 180 秒（最小） | 43,200 次 | 1 个（合计 43,920 次） |
| 300 秒 | 25,920 次 | 1 个（合计 26,640 次） |
| 600 秒（默认） | 12,960 次 | 3 个（合计 39,600 次） |
| 900 秒 | 8,640 次 | 5 个（合计 43,920 次） |
| 1200 秒 | 6,480 次 | 7 个（合计 46,080 次） |
| 1800 秒 | 4,320 次 | 11 个（合计 48,240 次） |
| 3600 秒 | 2,160 次 | 22 个（合计 48,240 次） |

### 如何保证不超出免费额度

- **默认 600 秒时控制在 3 个区域以内**：`3 × 12,960 + 720 = 39,600 次/月`，低于 50,000；第 4 个区域会达到 `4 × 12,960 + 720 = 52,560 次/月`，必然超额。
- **调大轮询间隔来减少请求量**：例如把每个区域从 600 秒改为 1800 秒，单区域从 12,960 次降到 4,320 次/月，同样额度可覆盖 11 个区域。天气实况本身通常约每小时更新一次，10 分钟刷新往往已足够频繁。
- **不要把同一地区加到多个配置**：区域在 Home Assistant 中全局唯一（即使使用不同 API Host/账号也不行），配置时会直接报错，避免实体 ID 冲突。
- **每次提交配置表单会额外校验 1 次凭证**，频繁改设置也会少量增加请求量。
- **用控制台监控请求量**：超过 50,000 次后费用会按阶梯价产生；集成的账户设备只显示余额与应计费用。
- **需要更多区域时**：按每区域 12,960 次/月估算，10 个区域约 129,600 次/月，费用约 `(129,600 - 50,000) × 0.0007 ≈ ¥55.7/月`（未计账户设备）。

> 官方定价可能调整，以[和风天气定价文档](https://dev.qweather.com/docs/finance/pricing/)为准。

---

## 配置集成

1. **设置 → 设备与服务 → 添加集成**，搜索 **HeFeng Weather**。
2. 填写 **API Host** 和 **认证方式**（默认 JWT），点击提交。
3. 按提示填写凭证：
   - JWT：先选「密钥来源」——用已有私钥，或由集成生成密钥对（下一步单独展示公钥，需先加到控制台）；再填写凭据 ID、开发者 ID、项目 ID。
   - API KEY：Key。
   集成会立即发起 1 次请求验证凭证。
4. 选择**位置类型**：
   - **选择城市**：省份 → 城市 → 区/县；传感器、预警和轮询间隔在最后的区县步骤一并设置，经纬度直接取自 LocationList。
   - **使用当前位置**：选择要跟踪的设备或人员实体；每次刷新读取其经纬度，设备名称固定为「当前位置」。
   使用当前位置时，这一步同时设置启用的传感器、预警级别、预警内容和**轮询间隔**（最小 180 秒，默认 600 秒）。
5. 后续在集成卡片的区域子条目上点「添加区域」「修改区域设置」或删除区域；每个区域的轮询间隔互不影响。当前位置也支持重新配置跟踪实体。
6. 后续调整统一在卡片菜单的「重新配置」：API Host、认证方式、凭据、控制台轮询间隔（默认 3600 秒）都在同一页。

### 配置参数

| 参数 | 说明 |
| --- | --- |
| API Host | 控制台 → 设置中的独立域名；在「重新配置」中修改 |
| 认证方式 | JWT（推荐）或 API KEY；在「重新配置」中切换，切换后需重新填写凭据 |
| 密钥来源 | 使用已有私钥，或由集成生成 Ed25519 密钥对 |
| 凭据 ID / 开发者 ID / 项目 ID / 私钥 | JWT 认证所需，见上文；私钥可由集成生成 |
| 位置类型 | 固定城市或使用当前位置 |
| 区域 | 省/市/区县，Location ID 与经纬度均来自 [qwd/LocationList](https://github.com/qwd/LocationList) |
| 跟踪实体 | 「使用当前位置」时选择的设备/人员实体，坐标随其实时位置变化 |
| 启用的类型 | 决定创建哪些传感器实体 |
| 自然灾害级别 | 只展示该级别及以上预警：一般（minor）… 特别严重（extreme） |
| 灾害预警信息 | 保留「标题+正文」或「仅标题」 |
| 轮询间隔（按区域） | 最小 180 秒，默认 600 秒；调大可减少请求量，见上文额度计算 |
| 控制台轮询间隔（按 API Host） | 默认 3600 秒；与 API Host 一起在「重新配置」中修改，财务数据有 1 小时或更长延迟 |

---

## 传感器实体

区域设备实体 ID：`sensor.<区域前缀>_<类型>`。「使用当前位置」的区域前缀固定为 `current_location`，例如 `sensor.current_location_temperature`，与固定城市采用相同的命名规则。

### 实况天气

| 类型 | 含义 | 单位 |
| --- | --- | --- |
| `temprature` | 室外温度 | °C |
| `feelsLike` | 体感温度 | °C |
| `humidity` | 相对湿度 | % |
| `dew` | 露点温度 | °C |
| `text` | 天气描述（随 Home Assistant 语言本地化） | – |
| `code` | 天气现象代码 | – |
| `pressure` | 海平面气压 | hPa |
| `vis` | 能见度 | km |
| `cloud` | 云量 | % |
| `uv_index` | 紫外线指数 | – |
| `precip` | 过去一小时降水量 | mm |
| `precip_intensity` | 降水强度 | mm/h |
| `precip_type` | 降水类型（雨/雪/冰粒或冻雨/混合/无） | – |
| `windDir` | 风向（16 方位，中文） | – |
| `wind_degree` | 风向角度 | ° |
| `windScale` | 蒲福风级 | – |
| `windSpeed` | 风速 | km/h |
| `wind_gust` | 阵风风速 | km/h |

> `temprature` 的拼写是历史遗留，为保证已有实体 ID 不变而保留。

### 空气质量（诊断）

| 类型 | 含义 |
| --- | --- |
| `qlty` | 空气质量指数（优先中国 `cn-mee`，无则 `qaqi`） |
| `category` | 空气质量指数级别（优/良…，本地化文本） |
| `level` | 空气质量指数等级（1–6） |
| `primary` | 首要污染物 |
| `pm25` / `pm10` | PM2.5 / PM10 |
| `no` / `no2` / `so2` / `co` / `o3` / `nmhc` | 一氧化氮 / 二氧化氮 / 二氧化硫 / 一氧化碳 / 臭氧 / 非甲烷烃 |

各污染物单位按 API 返回值动态显示（如 μg/m³、ppb、ppm）。`qlty` 实体的属性里有 `aqi_display`、`color`、`indexes`（所有 AQI 标准）、`pollutants`（含分指数）、`stations`（监测站）、以及 `health_effect` / `health_advice_general` / `health_advice_sensitive`。

### 灾害预警（诊断）

| 类型 | 含义 |
| --- | --- |
| `disaster_warn` | 预警摘要文本（标题，或标题+详细描述） |
| `warning_count` | 当前生效预警数量 |
| `warning_level` | 最高等级（0=无，1=一般，2=较重，3=严重，4=特别严重） |

`disaster_warn` 实体的 `alerts` 属性包含每条预警的全部字段：`id`、`headline`、`event`、`event_code`、`severity`、`urgency`、`certainty`、`message_type`、`sender`、`issued_time`、`effective_time`、`onset_time`、`expire_time`、`color`、`icon`、`description`、`criteria`、`instruction`、`response_types`、`supersedes`。

> 风力、空气质量、预警等实体标记为诊断类别，默认折叠在设备的「诊断」区域；可在「启用的类型」中自行增减。

账户设备实体：

| 实体 | 说明 |
| --- | --- |
| `balance` | 账户余额 |
| `accrued_this_month` | 本月应计费用 |
| `accrued_previous_day` | 昨日应计费用 |

账户设备的实体带有 `as_of` 属性，表示数据截止时间。请求量统计请到[和风天气控制台](https://console.qweather.com/)查看。

---

## 旧配置迁移

旧版集成是「一个区域一个配置条目」。升级后首次启动会自动迁移：

- 认证方式设为 **API KEY**，API Host 设为旧公共域名 `devapi.qweather.com`（老配置中没有 Host 信息）。
- 每个旧区域变成一个区域子条目，设备与实体 ID 保持不变。
- 启动时从 LocationList 的经纬度列补齐旧区域的坐标并写入子条目；只在列表未收录该 Location ID 时才回退调用 GeoAPI。都取不到时集成会在下次启动自动重试，不会中断迁移。
- 预警级别从旧版数字（1–6）自动换算为新版严重程度（minor/moderate/severe/extreme），不会因为字段变更而漏报或误报。
- 迁移后 API Host 同样锁定；如需使用自己的 API Host，请删除后重新添加。

迁移不需要人工干预，也不会丢失历史数据。

---

## 已知限制

- 只提供实况、空气质量和预警，没有逐小时/逐日预报。
- 控制台 API 数据有约 1 小时延迟，且需要在凭据设置中单独开启权限。
- 区域全局唯一，同一地区不能在多个配置中重复添加。

---

## 卸载

删除集成配置条目即可；完全移除请删除 `custom_components/heweather` 目录并重启 Home Assistant。

---

## 相关链接

- [和风天气开发者平台](https://dev.qweather.com/)
- [和风天气定价文档](https://dev.qweather.com/docs/finance/pricing/)
- [城市列表数据：qwd/LocationList](https://github.com/qwd/LocationList)
- [品牌图标来源：Home Assistant brands（heweather）](https://github.com/home-assistant/brands/tree/master/custom_integrations/heweather)
- [问题反馈](https://github.com/j1kwen/hass-heweather-component/issues)

本项目使用 [GPL-3.0 License](LICENSE)。
