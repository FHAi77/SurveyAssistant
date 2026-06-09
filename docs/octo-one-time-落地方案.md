# SurveyAssistant 全局单浏览器模式落地方案（支持重新选择指纹浏览器）

## 1. 背景与目标

### 1.1 背景

`SurveyAssistant` 的核心业务是问卷调查自动化，不是浏览器资产管理平台。

在真实使用中，一个用户通常只会长期使用**一种**指纹浏览器：

- 要么使用 `AdsPower`；
- 要么使用 `Octo Browser`；
- 很少出现同一个用户在同一阶段同时混用多种指纹浏览器的情况。

因此，如果把“浏览器类型选择”放到每个任务上，会带来以下问题：

- 用户每次创建任务都要重复做浏览器选择；
- 任务配置项变多，理解成本上升；
- 前后端的数据模型复杂化；
- 很多实际上不会用到的“多浏览器并存”能力，会稀释核心体验。

同时，针对 `Octo Browser`，本项目仍然坚持：

- **不做 persistent 持久化 profile 模式**；
- **只做 one-time 一次性窗口模式**；
- 目标是增强问卷任务的环境隔离和每次执行的差异化。

### 1.2 目标

本方案目标是构建一个对用户更简单的产品模型：

- 系统只存在一个**当前启用的指纹浏览器**；
- 所有任务默认使用这个全局浏览器，不要求任务级选择；
- 代理数据统一保存在**本地数据库的代理管理模块**中，不再依赖上传代理到 `AdsPower`；
- `AdsPower` 与 `Octo` 在创建/更新浏览器时，统一使用**代理参数对象**注入代理配置，而不是依赖代理平台内部的代理 ID；
- `Octo` 复用当前系统代理管理中的代理数据，并与 `AdsPower` 保持一致，在创建任务时选择代理；
- 首次接入时通过向导完成浏览器选择和配置；
- 后续允许用户在设置中**重新选择指纹浏览器**，以适应工具切换；
- 保留统一后端抽象，为未来扩展留接口，但不把复杂度暴露给当前用户。

### 1.3 非目标

本期明确**不做**以下内容：

- 不做任务级多浏览器切换；
- 不做同一批任务中混用多个浏览器 provider；
- 不做 `Octo persistent`；
- 不做 `Octo profile` 资产管理；
- 不做复杂的多浏览器调度系统。

---

## 2. 核心产品思路

### 2.1 从“任务选浏览器”改为“全局选浏览器”

产品上不再让用户在每个任务中选择：

- `AdsPower`
- `Octo（一次性）`

而是改成：

- 系统设置中只有一个全局配置项：`当前指纹浏览器`
- 值为：
  - `adspower`
  - `octo_one_time`

所有任务统一继承这个全局配置。

### 2.2 对用户最简单的心智模型

用户理解方式应当是：

- “我现在这套系统接的是哪种浏览器？”
- “我如果想换浏览器，就去设置里重新选择。”
- “任务本身不需要管浏览器品牌，只需要管任务执行参数。”

而不是：

- “这个任务用 AdsPower，另一个任务用 Octo”
- “我每次建任务都要决定用哪个 provider”

### 2.3 保留“重新选择浏览器”的能力

虽然默认是全局单浏览器模式，但必须保留一个明确能力：

- 用户可在系统设置中**重新选择指纹浏览器**；
- 当用户从 `AdsPower` 切换到 `Octo（一次性）`，或反向切换时，系统可以重新建立对应的全局配置；
- 任务层不关心切换细节，只读取当前生效的全局 provider。

这意味着：

- 产品体验保持简单；
- 架构上仍然具备一定弹性；
- 为用户后续更换浏览器工具提供低成本迁移入口。

### 2.4 代理管理统一原则

本期建议同步升级代理管理模块，形成统一代理模型：

- 代理数据以**本地数据库**为唯一数据源；
- 不再将代理先上传到 `AdsPower` 再通过代理 ID 绑定浏览器；
- `AdsPower` 与 `Octo` 在创建/更新浏览器时，都接收统一的 `proxy_config` 参数对象；
- 任务创建时由用户从系统代理管理中选择代理；
- 浏览器 provider 仅消费“解析后的代理对象”，不感知代理来源于哪一个平台。

建议统一代理对象结构，例如：

- `id`
- `host`
- `port`
- `protocol`
- `username`
- `password`
- `country`
- `region`
- `city`
- `tags`
- `status`

其中：

- 任务和代理管理模块之间通过本地代理 ID 关联；
- provider 层只接收标准化后的代理参数对象；
- 运行记录中保存代理快照，避免后续代理信息变更影响历史追溯。

---

## 3. 产品设计方案

### 3.1 首次使用流程

建议增加一个“浏览器接入向导”作为首次使用入口。

#### 步骤一：选择指纹浏览器

用户只需二选一：

- `AdsPower`
- `Octo（一次性）`

#### 步骤二：填写连接信息

如果选择 `AdsPower`，填写：

- 本地 API 地址
- 必要的连接参数

如果选择 `Octo（一次性）`，填写：

- 本地 API 地址
- 默认启动参数
- 默认清理策略

#### 步骤三：连接测试

系统提供“测试连接”按钮：

- 成功后保存为当前全局浏览器；
- 失败则提示错误原因，不进入下一步。

#### 步骤四：完成接入

接入完成后：

- 生成全局浏览器配置；
- 任务页直接进入“任务参数配置”模式；
- 不再出现浏览器类型选择。

### 3.2 设置页设计

设置页增加一个独立模块：`指纹浏览器设置`

建议包含：

- 当前浏览器类型
- 连接状态
- 基础连接配置
- 默认启动配置
- `重新选择浏览器` 按钮
- `测试连接` 按钮

#### 页面建议文案

- `当前指纹浏览器`
- `浏览器连接设置`
- `默认启动策略`
- `重新选择指纹浏览器`

避免使用：

- `provider switch`
- `profile engine`
- `runtime vendor`

### 3.3 任务页设计

任务页不再展示浏览器品牌选择。

用户只看到：

- 当前系统使用的浏览器类型（只读展示）
- 代理选择
- 与当前浏览器相关的必要任务参数

例如：

#### 代理选择方式

- 创建任务时，从系统代理管理模块中选择代理；
- 任务保存的是系统内的代理关联信息；
- 执行时由后端读取本地代理数据并组装为统一代理参数对象；
- 不要求用户理解 `AdsPower` 或 `Octo` 的代理配置差异。

#### 当全局浏览器为 AdsPower

任务页展示：

- 现有 AdsPower 所需任务参数；
- 代理选择器；
- 若已有 profile 相关任务能力，则保留原有表现。

#### 当全局浏览器为 Octo（一次性）

任务页展示：

- 代理选择器
- 指纹随机化策略
- 地区/语言/时区策略
- 任务结束后销毁说明

也就是说，用户面对的是“当前浏览器下的任务参数”，而不是“任务要选哪种浏览器”。

### 3.4 帮助页设计

帮助页应明确说明：

- 系统一次只使用一种指纹浏览器；
- 所有任务默认继承当前浏览器配置；
- 如果要切换到另一种浏览器，请前往设置页重新选择；
- `Octo` 仅支持一次性窗口模式，不支持持久化 profile。

---

## 4. 后端架构方案

### 4.1 总体原则

虽然产品层面改成“全局单浏览器模式”，但后端仍建议保留统一抽象，避免未来无法扩展。

建议保留以下概念：

- `BrowserProvider`
- `BrowserManager`
- `BrowserSession`
- `LaunchRequest`
- `LaunchResult`

区别在于：

- **选择 provider 的动作从任务级，改成全局配置级**；
- 任务执行时不再自行决定 provider，而是读取当前全局配置。

### 4.2 全局浏览器配置对象

建议新增统一全局配置对象，例如：

- `ActiveBrowserConfig`

建议包含：

- `provider`
- `enabled`
- `connection_config`
- `default_launch_config`
- `updated_at`
- `last_healthcheck_at`
- `last_healthcheck_status`

其中：

- `provider` 取值：`adspower` / `octo_one_time`
- `default_launch_config` 保存默认策略
- `connection_config` 保存连接所需基础配置
- **代理不放在浏览器平台内部维护，而是运行时从本地代理管理模块注入**

### 4.3 统一 Provider 接口

建议统一接口仍然保留：

```python
class BrowserProvider:
    def health_check(self) -> dict:
        ...

    def launch(self, request: LaunchRequest) -> LaunchResult:
        ...

    def stop(self, session: BrowserSession) -> None:
        ...
```

其中：

- `AdsPowerProvider` 负责适配当前 AdsPower 逻辑；
- `OctoProvider` 只支持 `one-time` 启动模式；
- `BrowserManager` 负责读取当前全局 provider，并路由调用；
- `LaunchRequest` 中应包含统一的 `proxy_config` 参数对象；
- provider 内部负责把 `proxy_config` 映射为各自平台要求的字段结构，而不是消费代理 ID。

### 4.4 BrowserManager 的职责

`BrowserManager` 不再从任务记录中读取浏览器类型，而是：

1. 读取全局配置；
2. 获取当前 `active provider`；
3. 合并默认启动配置与任务级参数；
4. 调起对应 provider；
5. 返回统一的浏览器会话结果。

建议提供类似接口：

- `get_active_provider()`
- `launch_for_task(task)`
- `stop_session(session)`
- `switch_active_provider(new_config)`

### 4.5 重新选择浏览器接口

这是本方案的关键点之一。

后端必须提供一个可明确调用的“切换浏览器”接口，例如：

- `set_active_browser_provider(provider, config)`
- `switch_active_browser_provider(provider, connection_config, default_launch_config)`

该接口职责：

1. 校验目标 provider 是否受支持；
2. 校验连接配置是否合法；
3. 执行健康检查；
4. 写入新的全局浏览器配置；
5. 标记旧配置为失效；
6. 返回切换结果。

#### 切换接口应具备的约束

- 若当前存在运行中的任务，默认不允许立即切换；
- 应提示“请先等待任务完成或手动停止任务”；
- 若未来需要，可增加强制切换模式，但本期不建议开放。

#### 切换接口的意义

它不是为了支持日常多浏览器并存，而是为了支持：

- 用户从 AdsPower 迁移到 Octo；
- 用户从 Octo 切回 AdsPower；
- 用户更换本地浏览器环境或授权方式。

---

## 5. 数据库设计方案

### 5.1 设计原则

数据库不再强调“每个任务用哪个浏览器”，而是强调：

- 系统当前启用了哪种浏览器；
- 每次任务运行时，实际继承了什么浏览器配置；
- 运行时记录了什么快照。

### 5.2 全局配置表建议

建议新增或扩展系统配置表，用于保存全局浏览器配置。

如果当前已有通用配置表，可直接新增键值项；
如果没有，建议新增一张配置表，例如：

- `app_settings`
- 或 `browser_settings`

建议存储内容：

- `active_browser_provider`
- `active_browser_connection_config`
- `active_browser_launch_defaults`
- `browser_last_health_status`
- `browser_last_health_message`

如果采用 JSON 配置，也可以设计为：

```json
{
  "active_browser_provider": "octo_one_time",
  "connection_config": {
    "api_base_url": "http://127.0.0.1:58888"
  },
  "default_launch_config": {
    "proxy_strategy": "random_pool",
    "fingerprint_strategy": "random",
    "locale_strategy": "match_proxy_region",
    "timezone_strategy": "match_proxy_region"
  }
}
```

### 5.3 任务表设计

任务表中**不建议新增 `browser_provider` 作为必填字段**。

建议：

- 任务只保存与执行策略相关的参数；
- 浏览器品牌由系统全局配置统一控制；
- 任务应保存所选本地代理的关联信息，例如 `proxy_id`；
- 执行时再从本地代理库读取完整代理对象并注入 provider；
- 如确有未来扩展需要，可预留一个可空字段：
  - `browser_provider_override`

但本期：

- 不在 UI 中展示；
- 不在流程中启用；
- 只作为未来扩展保留位。

### 5.4 运行记录表设计

虽然任务不存 provider，但运行记录仍然必须记录“本次到底是用哪个浏览器执行的”。

建议运行记录表新增：

- `provider`
- `session_mode`
- `session_id`
- `ws_endpoint`
- `debug_port`
- `proxy_snapshot`
- `fingerprint_snapshot`
- `provider_response`
- `provider_config_snapshot`

说明：

- `provider`：记录本次运行使用的是 `adspower` 还是 `octo_one_time`
- `provider_config_snapshot`：记录运行时生效的全局浏览器配置快照
- `proxy_snapshot`：记录本次实际注入浏览器的代理参数对象快照
- 这样即使后续用户切换了浏览器，或代理库中的代理信息被修改，也不会影响历史运行记录的可追溯性。

### 5.5 数据迁移策略

建议分两步：

#### 第一步：新增全局配置结构

- 增加浏览器全局配置存储；
- 默认写入当前已有 AdsPower 配置；
- 让老用户升级后无需额外配置即可继续使用。

#### 第二步：任务执行链路切换

- 启动浏览器时改为读取全局配置；
- 历史任务数据保持兼容；
- 新运行记录写入 provider 快照。

---

## 6. 前端落地方案

### 6.1 受影响页面

建议重点修改：

- `electron/vue-frontend/src/views/TasksView.vue`
- `electron/vue-frontend/src/views/HelpView.vue`
- 设置页相关入口（若已存在设置页面，则扩展；若没有，则新增浏览器设置区域）
- 首次使用引导页或初始化弹窗（如有）

### 6.2 任务页改造

任务页目标是**减法**，不是加法。

#### 要删除或隐藏的内容

- 任务级浏览器类型选择
- 多 provider 相关解释
- 用户不需要理解的 provider 术语

#### 要新增的内容

- 当前浏览器类型只读展示
- 当前浏览器连接状态提示
- 当前浏览器下的必要任务参数

#### 展示建议

页面顶部可显示：

- `当前指纹浏览器：AdsPower`
- 或 `当前指纹浏览器：Octo（一次性）`

旁边提供快捷入口：

- `去设置`
- `重新选择浏览器`

### 6.3 设置页改造

设置页新增一个主模块：`指纹浏览器设置`

模块结构建议为：

#### 基础信息区

- 当前浏览器类型
- 当前连接状态
- 最近一次检测结果

#### 连接配置区

如果是 `AdsPower`：

- API 地址
- 必要授权信息

如果是 `Octo（一次性）`：

- API 地址
- 默认超时
- 默认清理策略

#### 操作区

- `测试连接`
- `保存设置`
- `重新选择指纹浏览器`

### 6.4 重新选择浏览器的交互建议

点击 `重新选择指纹浏览器` 后，进入一个小流程：

1. 选择新的浏览器类型；
2. 填写新的连接配置；
3. 测试连接；
4. 确认切换。

确认切换前，应做提示：

- 切换后，新任务将使用新的浏览器；
- 历史任务记录不会被修改；
- 如果有任务正在运行，暂不允许切换。

### 6.5 帮助页内容建议

帮助页应补充以下说明：

- 系统一次只启用一种指纹浏览器；
- 所有任务默认继承当前浏览器配置；
- 如果用户需要更换指纹浏览器，请在设置中重新选择；
- `Octo` 只支持一次性窗口，不支持持久化 profile。

---

## 7. 执行链路设计

### 7.1 统一执行流程

建议统一为：

1. 读取任务配置；
2. 读取全局浏览器配置；
3. 组合默认启动参数与任务参数；
4. 调用当前 provider 启动浏览器；
5. 获取可接管连接；
6. 执行问卷流程；
7. 保存运行记录；
8. 清理浏览器会话。

### 7.2 参数合并原则

建议明确参数来源优先级：

1. 任务级参数（最高优先级）
2. 任务选择的代理对象
3. 全局默认启动参数
4. provider 内置默认值

例如：

- 若任务明确指定某个代理策略，则覆盖全局默认；
- 若任务选择了某个代理，则执行时从本地代理库读取完整代理对象并注入浏览器；
- 若任务未指定某个启动策略，则沿用全局默认；
- 若全局也未指定，则使用 provider 的安全默认值。

### 7.3 Octo one-time 处理原则

对于 `Octo`：

- 每次任务启动时构造 one-time payload；
- 不保留长期 profile；
- 任务结束后销毁临时会话；
- 将实际运行参数写入运行记录快照。

### 7.4 AdsPower 处理原则

对于 `AdsPower`：

- 沿用现有稳定实现；
- 只在接口层统一返回结构；
- 避免大规模改动现有已稳定的执行逻辑。

---

## 8. 重新选择浏览器接口设计

### 8.1 为什么必须单独设计这个接口

产品虽然采用“全局单浏览器模式”，但用户并非永远不会换工具。

可能的场景包括：

- 先用 AdsPower，后续切到 Octo；
- 先试用 Octo，再切回 AdsPower；
- 本地浏览器工具重装，需重新配置；
- 团队统一更换浏览器方案。

因此必须留一个明确、稳定、可演进的切换入口。

### 8.2 推荐接口能力

建议提供统一接口，例如：

- `get_active_browser_provider()`
- `test_browser_provider_connection(provider, config)`
- `switch_active_browser_provider(provider, connection_config, default_launch_config)`
- `resolve_task_proxy_config(task_id)`

其中：

- `resolve_task_proxy_config(task_id)` 用于从本地代理管理模块读取任务所选代理，并转换为标准化代理参数对象；
- 浏览器 provider 不直接访问代理选择 UI 层数据，也不依赖浏览器平台内的代理 ID。

### 8.3 切换接口处理流程

建议流程如下：

1. 接收目标 provider 与配置；
2. 验证 provider 是否受支持；
3. 执行连接测试；
4. 检查是否存在运行中的任务；
5. 若无运行任务，则保存新配置；
6. 更新当前 active provider；
7. 返回切换成功结果。

### 8.4 返回结果建议

返回内容可包含：

- `success`
- `provider`
- `message`
- `health_status`
- `effective_config`

### 8.5 安全约束

建议本期加上以下限制：

- 运行中任务存在时，禁止切换；
- 切换前必须先通过连接测试；
- 旧配置保留为历史记录或备份，便于问题回退；
- 切换成功后只影响新任务，不影响已完成历史记录。

---

## 9. 代码落地建议

### 9.1 优先改造文件

建议优先关注：

- `python/core/database.py`
- `python/core/engine/database_migration.py`
- `python/core/engine/window_manager.py`
- `electron/main.js`
- `electron/vue-frontend/src/views/TasksView.vue`
- `electron/vue-frontend/src/views/HelpView.vue`

### 9.2 推荐开发顺序

#### 第一步：全局配置建模

先改：

- `python/core/database.py`
- `python/core/engine/database_migration.py`

目标：

- 增加全局浏览器配置存储；
- 增加运行记录中的 provider 快照字段；
- 保证升级兼容现有 AdsPower 用户。

#### 第二步：后端统一入口改造

再改：

- `python/core/engine/window_manager.py`
- provider 相关模块

目标：

- 将浏览器选择逻辑从任务级挪到全局配置级；
- 保留 `BrowserManager` 和 provider 适配层；
- 增加切换 active provider 的接口。

#### 第三步：Electron / IPC 配置接口

再改：

- `electron/main.js`

目标：

- 增加获取当前浏览器配置接口；
- 增加测试连接接口；
- 增加重新选择浏览器接口；
- 让前端可读取和更新全局浏览器设置。

#### 第四步：前端简化任务页

再改：

- `electron/vue-frontend/src/views/TasksView.vue`

目标：

- 删除任务级浏览器选择；
- 增加当前浏览器只读展示；
- 将任务参数界面收敛为当前浏览器相关策略。

#### 第五步：帮助页与设置页补充

最后改：

- `electron/vue-frontend/src/views/HelpView.vue`
- 设置页相关组件

目标：

- 增加全局单浏览器模式说明；
- 增加重新选择浏览器说明；
- 提升用户对切换机制的理解。

---

## 10. 推荐数据结构示例

### 10.1 全局浏览器配置示例

```json
{
  "active_browser_provider": "octo_one_time",
  "connection_config": {
    "api_base_url": "http://127.0.0.1:58888"
  },
  "default_launch_config": {
    "proxy_strategy": "random_pool",
    "fingerprint_strategy": "random",
    "locale_strategy": "match_proxy_region",
    "timezone_strategy": "match_proxy_region",
    "screen_strategy": "desktop_random",
    "cleanup_after_finish": true
  },
  "last_healthcheck_status": "ok"
}
```

### 10.2 切换浏览器请求示例

```json
{
  "provider": "adspower",
  "connection_config": {
    "api_base_url": "http://127.0.0.1:50325"
  },
  "default_launch_config": {
    "launch_timeout_ms": 30000
  }
}
```

### 10.3 运行记录快照示例

```json
{
  "provider": "octo_one_time",
  "session_mode": "one_time",
  "session_id": "octo-session-123",
  "ws_endpoint": "ws://127.0.0.1:12345/devtools/browser/xxx",
  "provider_config_snapshot": {
    "active_browser_provider": "octo_one_time"
  },
  "resolved_fingerprint": {
    "os": "windows",
    "browser": "chrome"
  }
}
```

---

## 11. 风险与应对

### 11.1 用户误以为切换浏览器会影响历史任务

风险：

- 用户担心切换后历史记录失效；
- 或误以为老任务会被自动改写。

应对：

- UI 文案明确说明：切换只影响新任务；
- 历史运行记录保留 provider 快照；
- 帮助页说明历史任务不受影响。

### 11.2 现有任务逻辑与 AdsPower 耦合较深

风险：

- 如果现有任务执行流程直接依赖 AdsPower 字段，切换到全局配置模式时可能影响旧逻辑。

应对：

- 先做“读全局配置 + 适配层”的最小改造；
- 不急于一次性重构全部逻辑；
- 优先保证 AdsPower 路径不回归。

### 11.3 切换接口处理不严谨导致运行中状态混乱

风险：

- 用户在任务执行中强行切换浏览器，导致状态不一致。

应对：

- 本期禁止运行中切换；
- 切换前强制检测是否有活跃任务；
- 切换流程必须先测试连接再提交。

---

## 12. 开发里程碑建议

### M1：全局配置落地

目标：

- 建立全局浏览器配置存储；
- 默认写入当前 AdsPower 配置；
- 增加运行记录 provider 快照字段。

验收：

- 老用户升级后无需重新选浏览器即可继续使用；
- 系统可读取当前 active provider。

### M2：统一执行入口落地

目标：

- 浏览器启动入口统一从全局配置读取 provider；
- AdsPower 先完成兼容接入。

验收：

- AdsPower 任务执行不回归；
- 任务层不再决定浏览器品牌。

### M3：Octo one-time 接入

目标：

- Octo one-time 能通过全局配置启用；
- 能正常启动、连接、清理。

验收：

- 切换为 Octo 后可完成单任务执行闭环；
- 运行记录中能看到 provider 和会话快照。

### M4：切换接口与前端交互

目标：

- 前端支持重新选择指纹浏览器；
- 后端支持连接测试与切换；
- 不允许运行中切换。

验收：

- 用户可从设置页完成浏览器更换；
- 切换后的新任务自动继承新浏览器。

### M5：体验收尾

目标：

- 任务页简化完成；
- 帮助页说明完善；
- 错误提示更可读。

验收：

- 用户无需理解多浏览器架构即可使用系统；
- 只有在需要更换工具时才接触“重新选择浏览器”。

---

## 13. 最终建议

推荐 `SurveyAssistant` 采用以下产品与技术策略：

- **默认采用全局单浏览器模式**；
- **任务不再承担浏览器选择责任**；
- **首次接入时选择浏览器，后续在设置中维护**；
- **保留“重新选择指纹浏览器”的接口和交互**；
- **Octo 仅支持 one-time，一次性窗口执行**；
- **后端继续保留统一 provider 抽象，但复杂度不暴露给用户**。

这套方案在当前业务阶段最符合三点：

- 用户理解成本最低；
- 开发改造范围可控；
- 后续若用户更换浏览器工具，也能平滑切换。

如果进入实施阶段，建议先从全局配置和切换接口开始，再改任务页与执行入口。