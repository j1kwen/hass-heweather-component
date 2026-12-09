# HeFeng Weather（和风天气）Home Assistant 集成

[![HACS 自定义仓库](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz/docs/publish/start/#hacs)
[![License](https://img.shields.io/badge/license-GPL--3.0-blue.svg)](LICENSE)
[![在 Home Assistant 中添加](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=j1kwen&repository=hass-heweather-component&category=integration)

通过 [和风天气 Web API v7](https://dev.qweather.com/docs/api/) 为 Home Assistant 提供中国地区的实时天气、空气质量与灾害预警传感器。

> 数据来自和风天气，使用前请阅读并遵守[和风天气开发者许可协议](https://dev.qweather.com/docs/terms/)。

---

## 功能特性

- **JWT 优先**：推荐 Ed25519 JWT 认证，API KEY 仍可使用但官方已宣布逐步限制。
- **以 API Host 为单位配置**：一个配置条目对应一个 API Host，区域作为可增删的子条目（Home Assistant config subentry）。
- **每个区域一个设备**：同一区域的实体自动归到一个设备；另有独立的「账户」设备展示财务汇总和请求量统计。
- **可选实体**：按需启用 22 类天气/空气质量/预警实体。
- **10 分钟轮询**：每个区域每 10 分钟更新一次。
- **UI 配置**：无需 YAML，认证方式、区域、预警设置都在界面中完成。

---

## 环境要求

- Home Assistant **2025.2 或更高**（配置子条目功能从该版本引入）。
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

集成会自动生成并缓存 JWT（有效期 15 分钟，过期前刷新），请求头使用 `Authorization: Bearer <token>`。

### API KEY（仍可用，但不推荐）

1. 在[控制台 → 项目管理](https://console.qweather.com/project)创建项目，点击「添加凭据」，认证方式选 **API KEY**，保存后复制 Key。
2. 限制：安全性低于 JWT；官方已宣布 **从 2027 年起逐步限制 API KEY 每日请求量**，SDK 5+ 不再支持 API KEY。新项目建议直接用 JWT。

### 获取 API Host

在[控制台 → 设置](https://console.qweather.com/setting)查看你独立的 API Host，形如 `abcxyz.qweatherapi.com`。配置时只填域名本身，不要带 `https://` 或路径。

> **API Host 添加后不可修改**。如果需要换 Host，请删除该配置后重新添加；认证方式（JWT / API KEY）可以在「重新认证」中修改。

---

## 免费额度与用量计算

和风天气采用**按量计费 + 每月免费额度**模式。

| 项目 | 说明 |
| --- | --- |
| 免费额度 | 每自然月**前 50,000 次请求免费**（天气、预报、预警、空气质量、GeoAPI 等基础服务合并计算） |
| 超出后 | 第 50,001～1,000,000 次 **¥0.0007/次**，更高档位降至 ¥0.0005、¥0.00035、¥0.00015、¥0.0001/次 |
| 结算 | 自然月后付费，最小计费金额 ¥0.01；免费额度用完后服务不中断，次月结算 |
| 计数规则 | 一次请求无论返回多少内容都算 1 次；非 2xx 响应不计数（但大量错误请求会导致账号冻结） |
| 统计 | 控制台 → 数据统计；或看集成的「和风天气账户」设备 |

### 本集成每个区域消耗多少请求

每个区域每次刷新固定调用 3 个接口：

- `/v7/weather/now` 天气实况
- `/v7/air/now` 空气质量
- `/v7/warning/now` 灾害预警

轮询间隔固定 10 分钟，因此：

```
每小时：6 次刷新 × 3 接口 = 18 次
每天：  18 × 24            = 432 次
每月：  432 × 30           ≈ 12,960 次
```

**注意：启用或不启用某个传感器不影响请求数**——3 个接口始终都会被调用。想省额度只能减少区域数量。

### 账户统计设备

每个配置还会创建一个「和风天气账户」设备，每小时调用 2 个控制台接口（财务汇总 + 请求量统计）：

```
每月：2 × 24 × 30 = 1,440 次
```

该设备需要凭据开启「控制台 API」权限；未开启时实体显示 `unavailable`，不影响天气实体。

### 如何保证不超出免费额度

- **区域数控制在 3 个以内**：`3 × 12,960 + 1,440 = 40,320 次/月`，低于 50,000；第 4 个区域会让总量达到 `4 × 12,960 + 1,440 = 53,280 次/月`，必然超额。
- **不要把同一地区加到多个配置**：区域在 Home Assistant 中全局唯一（即使使用不同 API Host/账号也不行），配置时会直接报错，避免实体 ID 冲突。
- **每次提交配置表单会额外校验 1 次凭证**，频繁改设置也会少量增加请求量。
- **用账户设备监控**：`近24小时成功请求` 实体的属性里有各 API 的明细；超过 50,000 次后费用会按阶梯价产生。
- **需要更多区域时**：按每区域约 12,960 次/月估算，10 个区域约 129,600 次/月，费用约 `(129,600 - 50,000) × 0.0007 ≈ ¥55.7/月`（未计账户设备）。

> 官方定价可能调整，以[和风天气定价文档](https://dev.qweather.com/docs/finance/pricing/)为准。

---

## 配置集成

1. **设置 → 设备与服务 → 添加集成**，搜索 **HeFeng Weather**。
2. 填写 **API Host** 和 **认证方式**（默认 JWT），点击提交。
3. 按提示填写凭证：
   - JWT：凭据 ID、开发者 ID、项目 ID、私钥。
   - API KEY：Key。
   集成会立即发起 1 次请求验证凭证。
4. 选择省份 → 城市 → 区/县，并设置启用的传感器、预警级别和预警内容，完成第一个区域。
5. 后续在集成卡片的区域子条目上点「添加区域」「修改区域设置」或删除区域。

### 配置参数

| 参数 | 说明 |
| --- | --- |
| API Host | 控制台 → 设置中的独立域名，添加后不可改 |
| 认证方式 | JWT（推荐）或 API KEY；可在「重新认证」中修改 |
| 凭据 ID / 开发者 ID / 项目 ID / 私钥 | JWT 认证所需，见上文 |
| 区域 | 省/市/区县，Location ID 来自 [qwd/LocationList](https://github.com/qwd/LocationList) |
| 启用的类型 | 决定创建哪些传感器实体 |
| 自然灾害级别 | 只展示该级别及以上预警：1=标准 … 6=极端 |
| 灾害预警信息 | 保留「标题+正文」或「仅标题」 |

---

## 传感器实体

区域设备实体 ID：`sensor.<区域前缀>_<类型>`。类型包括：`temprature`、`humidity`、`feelsLike`、`text`、`precip`、`windDir`、`windScale`、`windSpeed`、`dew`、`pressure`、`vis`、`cloud`、`category`、`level`、`primary`、`qlty`、`pm25`、`pm10`、`no2`、`so2`、`co`、`o3`、`disaster_warn`。

账户设备实体：

| 实体 | 说明 |
| --- | --- |
| `balance` | 账户余额 |
| `accrued_this_month` | 本月应计费用 |
| `accrued_previous_day` | 昨日应计费用 |
| `requests_24h` | 近 24 小时成功请求数（属性含各 API 明细） |
| `errors_24h` | 近 24 小时错误请求数 |

---

## 旧配置迁移

旧版集成是「一个区域一个配置条目」。升级后首次启动会自动迁移：

- 认证方式设为 **API KEY**，API Host 设为旧公共域名 `devapi.qweather.com`（老配置中没有 Host 信息）。
- 每个旧区域变成一个区域子条目，设备与实体 ID 保持不变。
- 迁移后 API Host 同样锁定；如需使用自己的 API Host，请删除后重新添加。

迁移不需要人工干预，也不会丢失历史数据。

---

## 已知限制

- 只提供实况、空气质量和预警，没有逐小时/逐日预报。
- 使用 Web API v7 城市接口（官方已标注将废弃），未来可能需要迁移到 v1 坐标接口。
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
