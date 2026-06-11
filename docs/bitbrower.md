# 比特浏览器（BitBrowser）浏览器窗口接口 API 文档

> 本文档从 BitBrowser 官方文档中提取，涵盖浏览器窗口的完整 Local API 接口。
> **基础说明**
> - 所有接口请求 Method：`POST`
> - 传参方式：`body` 传参，传递 JSON 格式数据（非 form-data，非 url 参数）
> - 通用请求地址：`http://127.0.0.1:54345`（默认端口，可在客户端设置中修改）

---

## 通用响应格式

```json
// 请求成功返回示例
{
  "success": true,
  "data": { ... }
}

// 请求失败返回示例
{
  "success": false,
  "msg": "错误信息描述"
}
```

---

## 目录

- [健康检查](#健康检查)
- [创建浏览器窗口](#创建浏览器窗口)
- [修改窗口与指纹（批量）](#修改窗口与指纹批量)
- [打开浏览器窗口](#打开浏览器窗口)
- [关闭浏览器窗口](#关闭浏览器窗口)
- [重置浏览器关闭状态](#重置浏览器关闭状态)
- [删除浏览器窗口](#删除浏览器窗口)
- [获取浏览器窗口详情](#获取浏览器窗口详情)
- [分页获取浏览器窗口列表](#分页获取浏览器窗口列表)
- [排列窗口及调整尺寸](#排列窗口及调整尺寸)
- [一键自适应排列窗口](#一键自适应排列窗口)
- [批量修改窗口分组](#批量修改窗口分组)
- [批量修改窗口代理信息](#批量修改窗口代理信息)
- [批量修改窗口备注](#批量修改窗口备注)
- [通过序号批量关闭窗口](#通过序号批量关闭窗口)
- [关闭所有窗口](#关闭所有窗口)
- [获取已打开窗口的进程 PID](#获取已打开窗口的进程-pid)
- [获取所有已打开窗口的进程 ID](#获取所有已打开窗口的进程-id)
- [获取存活窗口的 PIDs](#获取存活窗口的-pids)
- [批量删除窗口](#批量删除窗口)
- [清理窗口缓存](#清理窗口缓存)
- [保留扩展数据删除缓存](#保留扩展数据删除缓存)
- [获取所有已打开窗口的调试端口](#获取所有已打开窗口的调试端口)
- [代理检测接口](#代理检测接口)
- [随机指纹值](#随机指纹值)
- [设置实时 Cookie](#设置实时-cookie)
- [清空 Cookie](#清空-cookie)
- [获取实时 Cookies](#获取实时-cookies)
- [格式化 Cookie](#格式化-cookie)
- [获取所有显示器列表](#获取所有显示器列表)
- [执行 RPA 任务](#执行-rpa-任务)
- [停止 RPA 任务](#停止-rpa-任务)
- [仿真输入](#仿真输入)
- [读取本地 Excel 文件](#读取本地-excel-文件)
- [读取文本类文件](#读取文本类文件)
- [附录：browserFingerPrint 指纹对象](#附录browserfingerprint-指纹对象)

---

## 健康检查

无参数，可用来测试 Local Server 是否连接成功。

**POST** `/health`

```json
// 只会返回这一种数据
{
  "success": true
}
```

---

## 创建浏览器窗口

`browserFingerPrint` 指纹对象必传。

**POST** `/browser/update`

> **注意事项**
> - 创建窗口需要随机指纹对象时，只传空对象 `{}` 即可，指纹值留空会随机
> - Win7/Win8/Win Server 2012 已不再支持 109 及以上内核，请指定 `coreVersion` 为 `104` 防止打不开
> - Win8 以下不支持 Firefox 火狐内核
> - 创建窗口时，参数只需提交必要参数，如代理信息、分组信息、指纹信息，如无必要不建议提交与修改

```json
// 创建 Windows 窗口，并设置 socks5 代理示例
{
  "name": "windows browser",
  "proxyMethod": 2,
  "proxyType": "socks5",
  "host": "1.2.3.4",
  "port": 1020,
  "proxyUserName": "abc",
  "proxyPassword": "def",
  "browserFingerPrint": {
    "coreVersion": "130",
    "ostype": "PC",
    "os": "Win32",
    "osVersion": "11,10"
  }
}
```

### 请求参数

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| groupId | string | 是 | 分组 ID，如不指定则默认创建 API 分组并分配窗口 |
| platform | string | 否 | 账号平台 URL，如 `https://www.facebook.com` |
| url | string | 否 | 额外打开的 url，多个用逗号 `,` 连接 |
| remark | string | 否 | 浏览器窗口备注信息 |
| userName | string | 否 | 平台账号用户名，用于自动填充 |
| password | string | 否 | 平台账号密码，用于自动填充 |
| isSynOpen | number | 否 | 多开设置，是否允许多个账号同时打开同一窗口，`1`（允许），`0`（禁止） |
| faSecretKey | string | 否 | 2FA 密钥的 SecretKey |
| cookie | string | 否 | 平台账号 cookie，JSON 格式的 cookie 字符串 |
| proxyMethod | number | 是 | 代理方式，`2` 自定义，`3` 提取 IP，默认 `2` |
| proxyType | string | 否 | 代理类型，`['noproxy', 'http', 'https', 'socks5', 'ssh']` 之一，默认 `noproxy` |
| host | string | 否 | 代理主机 |
| port | number | 否 | 代理端口 |
| ipCheckService | string | 否 | IP 信息查询库，默认 `ip123in`，选项：`ip-api`、`ip123in`、`luminati` |
| isIpv6 | string | 否 | IP 协议，是否是 IPv6，默认 `false` |
| proxyUserName | string | 否 | 代理账号 |
| proxyPassword | string | 否 | 代理账号密码 |
| refreshProxyUrl | string | 否 | 代理刷新 URL |
| enableSocks5Udp | boolean | 否 | 是否开启 UDP 协议（需代理支持） |
| country | string | 否 | 国家地区 code（动态代理可能用到） |
| province | string | 否 | 州/省 code（动态代理可能用到） |
| city | string | 否 | 城市 code（动态代理可能用到） |
| workbench | string | 否 | 浏览器窗口工作台页面，`localserver` 或 `disable`，默认 `localserver` |
| abortImage | boolean | 否 | 禁止加载图片，默认 `false` |
| abortImageMaxSize | number | 否 | 禁止加载固定大小以上的图片（如 10KB），需 `abortImage` 为 `true` 时生效，默认 `0` |
| abortMedia | boolean | 否 | 禁止视频自动播放，默认 `false` |
| muteAudio | boolean | 否 | 浏览器静音，默认 `false` |
| stopWhileNetError | boolean | 否 | 网络不通停止打开，默认 `false` |
| stopWhileIpChange | boolean | 否 | IP 发生变化停止打开，默认 `false` |
| stopWhileCountryChange | boolean | 否 | IP 对应国家发生变化停止打开，默认 `false` |
| dynamicIpUrl | string | 否 | `proxyMethod = 3` 时，提取 IP 链接 |
| dynamicIpChannel | string | 否 | 提取链接服务商，`rola`、`doveip`、`cloudam`、`common`，默认 `common` |
| isDynamicIpChangeIp | boolean | 否 | 提取 IP，每次打开都提取新 IP，默认 `false` |
| duplicateCheck | number | 否 | 提取 IP 校验重复，`1` 校验，`0` 不校验，最多重新提取 5 次 |
| isGlobalProxyInfo | boolean | 否 | 是否使用全局动态代理信息，针对 `iphtml`、`oxylabs`、`lumauto`、`ipidea` 动态代理 |
| syncTabs | boolean | 否 | 是否同步浏览器 tabs，默认 `true` |
| syncCookies | boolean | 否 | 同步 Cookie，默认 `true` |
| syncIndexedDb | boolean | 否 | 同步 IndexedDB，默认 `false` |
| syncLocalStorage | boolean | 否 | 同步 Local Storage 数据，默认 `false` |
| syncBookmarks | boolean | 否 | 同步书签，默认 `false` |
| syncAuthorization | boolean | 否 | 同步已保存的密码，默认 `false` |
| credentialsEnableService | boolean | 否 | 禁止保存密码弹窗，默认 `false` |
| syncHistory | boolean | 否 | 同步历史记录，默认 `false` |
| syncExtensions | boolean | 否 | 同步扩展应用数据，默认 `false` |
| isValidUsername | boolean | 否 | 根据平台用户名密码校验重复，`false` 创建时有效 |
| allowedSignin | boolean | 否 | 允许 Google 账号登录浏览器，默认 `false`，不建议开启 |
| clearCacheFilesBeforeLaunch | boolean | 否 | 启动前清理缓存文件 |
| clearCacheWithoutExtensions | boolean | 否 | 启动前清理缓存文件（保留扩展数据） |
| clearCookiesBeforeLaunch | boolean | 否 | 启动前清理 cookie |
| clearHistoriesBeforeLaunch | boolean | 否 | 启动前清理历史记录 |
| randomFingerprint | boolean | 否 | 每次启动均随机指纹 |
| disableGpu | boolean | 否 | 是否关闭 GPU 硬件加速，默认 `false` |
| disableTranslatePopup | boolean | 否 | 禁止浏览器弹出谷歌翻译，默认 `false` |
| disableNotifications | boolean | 否 | 禁止弹出消息通知弹窗，默认 `false` |
| disableClipboard | boolean | 否 | 禁止网站读取剪贴板内容，默认 `false` |
| memorySaver | boolean | 否 | 省内存模式，默认 `false`，不建议开启 |
| browserFingerPrint | object | 是 | 指纹对象，参考下方附录 |

---

## 修改窗口与指纹（批量）

只传需要更新的字段即可，如需更新 `name` 则只传 `name`。所有可修改参数与 `/browser/update` 接口一致。修改代理请使用专用接口 `/browser/proxy/update`。

**POST** `/browser/update/partial`

```json
// 请求参数示例：批量修改两个窗口的 name 与 groupId
{
  "ids": ["3baa6e990fee4e839c72722c8dc18019", "3baa6e990fee4e839c72722c8dc18011"],
  "name": "修改的name",
  "groupId": "41notc1202sr8gu5o6emb9ihaqbzbkic"
}
```

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| ids | array | 是 | 要修改的浏览器窗口 ID 数组 |

其他参数同 `/browser/update` 接口，可选传需要修改的字段。

---

## 打开浏览器窗口

返回 WebSocket 和 HTTP 连接地址，以及内核版本和 chromedriver 路径。

**POST** `/browser/open`

```json
// Body 请求参数示例
{
  "id": "3baa6e990fee4e839c72722c8dc18019",
  "args": [],
  "queue": true
}
```

### 请求参数

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| id | string | 是 | 浏览器窗口 ID（不是序号） |
| args | array | 否 | 浏览器启动参数，Chromium 合法启动参数均支持 |
| queue | boolean | 否 | 是否以队列方式打开，设为 `true` 可防止多线程并发报错 |
| ignoreDefaultUrls | boolean | 否 | 打开窗口时，忽略已同步的 url，只打开空白页面或工作台页面 |
| newPageUrl | string | 否 | 指定打开时的 url，`ignoreDefaultUrls` 为 `true` 时可配置 |

### args 常用参数

| 参数 | 说明 |
|---|---|
| `--remote-debugging-address=0.0.0.0` | 开放局域网端口，默认 ws 地址为 `127`，使用此参数后可用局域网或公网 IP 连接 |
| `--headless` | 无头模式（注意需清空已同步/设置的 url，最多同时打开一个页面） |
| `--incognito` | 隐私模式（无痕模式） |
| `--load-extension=xxx/extension/path1,xxx/extension/path2` | 加载扩展，多个用逗号分隔 |

完整 Chromium 命令行参数参考：https://peter.sh/experiments/chromium-command-line-switches/

### 响应示例

```json
{
  "success": true,
  "data": {
    "ws": "ws://127.0.0.1:53325/devtools/browser/857b2d0d-aae6-4852-ab3c-0784f0b2c1fb",
    "http": "127.0.0.1:53325",
    "coreVersion": "112",
    "driver": "/Users/ddd/Library/Application Support/Electron/chromedriver/112/chromedriver",
    "seq": 3474,
    "name": "",
    "remark": "",
    "groupId": "2c9c29a28161edd0018161f3790d0002",
    "pid": 31295
  }
}
```

---

## 关闭浏览器窗口

调用完不要立即删除窗口或重新打开，等待 **5 秒** 后进程彻底退出再操作。

**POST** `/browser/close`

```json
{
  "id": "3baa6e990fee4e839c72722c8dc18019"
}
```

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| id | string | 是 | 浏览器窗口 ID |

---

## 重置浏览器关闭状态

**注意**：此接口仅用于窗口异常关闭后，再次打开时提示"窗口正在打开中/关闭中"导致 API 无法继续打开窗口时使用。**使用此接口时需确认窗口已实际关闭。**

**POST** `/browser/closing/reset`

```json
{
  "id": "3baa6e990fee4e839c72722c8dc18019"
}
```

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| id | string | 是 | 浏览器窗口 ID |

---

## 删除浏览器窗口

此删除为**彻底删除**接口，删除后无法从回收站找回。

**POST** `/browser/delete`

```json
{
  "id": "3baa6e990fee4e839c72722c8dc18019"
}
```

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| id | string | 是 | 浏览器窗口 ID |

---

## 获取浏览器窗口详情

**POST** `/browser/detail`

```json
{
  "id": "3baa6e990fee4e839c72722c8dc18019"
}
```

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| id | string | 是 | 浏览器窗口 ID |

### 响应数据（data）字段说明

| 字段 | 类型 | 说明 |
|---|---|---|
| id | string | 窗口 ID |
| seq | number | 窗口序号 |
| name | string | 窗口名称 |
| remark | string | 备注 |
| groupId | string | 分组 ID |
| platform | string | 平台 URL |
| url | string | 额外打开的 URL |
| userName | string | 用户名 |
| password | string | 密码 |
| cookie | string | Cookie |
| proxyMethod | number | 代理方式，`2` 自定义，`3` 提取 IP |
| proxyType | string | 代理类型 |
| host | string | 代理主机 |
| port | number | 代理端口 |
| proxyUserName | string | 代理用户名 |
| proxyPassword | string | 代理密码 |
| ip / lastIp / country | string | IP / 上次 IP / 国家 |
| status | number | 窗口状态，`0` 关闭，其他值表示打开中 |
| createdTime | string | 创建时间 |
| browserFingerPrint | object | 指纹对象，参考下方附录 |
| syncTabs / syncCookies / syncHistory 等 | boolean | 同步开关 |
| muteAudio / disableGpu 等 | boolean | 功能开关 |
| abortImage / abortMedia 等 | boolean | 禁用开关 |

### 响应示例（browserFingerPrint 部分）

```json
{
  "success": true,
  "data": {
    "id": "af25e626167f4870b8f257e697bb4f05",
    "seq": 4447,
    "name": "windows browser",
    "groupId": "2c9c29a28161edd0018161f3790d0002",
    "proxyMethod": 2,
    "proxyType": "socks5",
    "host": "1.2.3.4",
    "port": 1020,
    "status": 0,
    "createdTime": "2024-12-25 10:29:06",
    "browserFingerPrint": {
      "id": "b5396bfe57e14a5aa7c469b6b749420c",
      "coreVersion": "130",
      "coreProduct": "chrome",
      "ostype": "PC",
      "os": "Win32",
      "osVersion": "10",
      "version": "129",
      "userAgent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.6668.100 Safari/537.36",
      "isIpCreateTimeZone": true,
      "webRTC": "3",
      "ignoreHttpsErrors": false,
      "position": "1",
      "isIpCreatePosition": true,
      "isIpCreateLanguage": true,
      "resolutionType": "0",
      "resolution": "1920 x 1080",
      "openWidth": 1280,
      "openHeight": 720,
      "fontType": "2",
      "canvas": "0",
      "webGL": "0",
      "webGLMeta": "0",
      "audioContext": "0",
      "mediaDevice": "1",
      "hardwareConcurrency": "4",
      "deviceMemory": "8",
      "clientRectNoiseEnabled": true,
      "deviceInfoEnabled": true,
      "computerName": "DESKTOP-E9N2HJQP",
      "macAddr": "74-29-AF-3A-E9-63",
      "webgpu": {
        "vendor": "intel",
        "architecture": "gen-6"
      }
    }
  }
}
```

---

## 分页获取浏览器窗口列表

`page` 参数从 **0** 开始，0 是第一页。**一次最多获取 100 条，超出仍返回 100 条。**

**POST** `/browser/list`

```json
{
  "page": 0,
  "pageSize": 10
}
```

### 请求参数

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| page | number | 是 | 分页，从 0 开始 |
| pageSize | number | 是 | 分页数量，最大 100，默认 10 |
| groupId | string | 否 | 分组 ID，传入时查询此分组下的窗口列表 |
| name | string | 否 | 窗口名称，模糊匹配 |
| remark | string | 否 | 序号，精确查询 |
| seq | number | 否 | 窗口序号，精确查询指定序号 |
| minSeq | number | 否 | 最小序号，范围查询（不可与 seq 同时使用） |
| maxSeq | number | 否 | 最大序号，范围查询（不可与 seq 同时使用） |
| sort | string | 否 | 排序参数，仅允许 `desc`（倒序）或 `asc`（正序） |
| ownedByMe | boolean | 否 | 获取【自建】窗口，仅返回当前登录账号创建的窗口 |
| opened | boolean | 否 | 获取已打开的窗口（状态可能不完全准确） |

---

## 排列窗口及调整尺寸

**POST** `/windowbounds`

```json
{
  "type": "box",
  "startX": 0,
  "startY": 0,
  "width": 500,
  "height": 400,
  "col": 3,
  "spaceX": 50,
  "spaceY": 50,
  "offsetX": 50,
  "offsetY": 50,
  "orderBy": "asc",
  "ids": ["6bb433a5833245039c13c822402ab30f", "799f01cbd1dd4e28b5ac6edcc88a00b5"],
  "seqlist": [4348]
}
```

### 请求参数

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| type | string | 是 | 排列方式：`box`（宫格）或 `diagonal`（对角线） |
| startX | number | 是 | 起始 X 位置，默认 0 |
| startY | number | 是 | 起始 Y 位置，默认 0 |
| width | number | 是 | 宽度，最小 500 |
| height | number | 是 | 高度，最小 200 |
| col | number | 是 | 宫格排列时每行的列数 |
| spaceX | number | 是 | 宫格横向间距，默认 0 |
| spaceY | number | 是 | 宫格纵向间距，默认 0 |
| offsetX | number | 是 | 对角线横向偏移量 |
| offsetY | number | 是 | 对角线纵向偏移量 |
| orderBy | string | 是 | 按序号排列，`asc` 正序，`desc` 倒序 |
| ids | array | 否 | 要排列的窗口 ID 数组，不传则排列全部（传入时自动忽略 seqlist） |
| seqlist | array | 否 | 要排列的窗口序号数组，不传则排列全部 |
| screenId | number | 否 | 显示器屏幕 ID，具体 ID 可通过 `/alldisplays` 接口获取 |

---

## 一键自适应排列窗口

**POST** `/windowbounds/flexable`

```json
{
  "seqlist": [12, 14, 1889]
}
```

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| seqlist | array | 否 | 窗口序号列表，不传则排列全部窗口 |

---

## 批量修改窗口分组

批量指定窗口到同一个分组下。

**POST** `/browser/group/update`

```json
{
  "groupId": "41notc1202sr8gu5o6emb9ihaqbzbkic",
  "browserIds": ["af25e626167f4870b8f257e697bb4f05", "3baa6e990fee4e839c72722c8dc18019"]
}
```

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| groupId | string | 是 | 目标分组 ID |
| browserIds | array | 是 | 窗口 ID 数组 |

---

## 批量修改窗口代理信息

批量修改窗口的代理信息为同一个代理信息。

**POST** `/browser/proxy/update`

```json
{
  "ids": ["26d23866312e4f6e8262a31b7fbe0ce1"],
  "ipCheckService": "ip123in",
  "proxyMethod": 2,
  "proxyType": "socks5",
  "host": "hzyd.donghui.tech",
  "port": 36303,
  "proxyUserName": "SK-N618-US-1001-1200-1050",
  "proxyPassword": "ip-109.121.47.56"
}
```

### 请求参数

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| ids | array | 是 | 浏览器窗口 ID 数组 |
| ipCheckService | string | 否 | IP 查询渠道，默认 `ip123in`，选项：`ip-api`、`luminati` |
| proxyMethod | number | 是 | 代理方式，`2` 自定义代理，`3` 提取 IP，默认 `2` |
| proxyType | string | 是 | 代理类型：`http`、`https`、`socks5`、`ssh`，默认 `noproxy` |
| host | string | 是 | 代理主机 |
| port | number | 是 | 代理端口 |
| proxyUserName | string | 是 | 代理用户名 |
| proxyPassword | string | 是 | 代理密码 |
| refreshProxyUrl | string | 否 | 代理刷新 URL |
| dynamicIpUrl | string | 否 | 提取 IP URL |
| dynamicIpChannel | string | 否 | 提取 IP 服务商：`rola`、`ipidea`、`doveip`、`cloudam`、`common` |
| isDynamicIpChangeIp | boolean | 否 | `true` 每次打开窗口都提取新 IP，`false` 上次 IP 失效时才提取 |
| isIpv6 | boolean | 否 | 是否为 IPv6，默认 `false` |

---

## 批量修改窗口备注

**POST** `/browser/remark/update`

```json
{
  "remark": "备注信息",
  "browserIds": ["af25e626167f4870b8f257e697bb4f05", "3baa6e990fee4e839c72722c8dc18019"]
}
```

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| browserIds | array | 是 | 窗口 ID 数组，只改一个时传一个 ID 即可 |
| remark | string | 是 | 备注信息 |

---

## 通过序号批量关闭窗口

**POST** `/browser/close/byseqs`

```json
{
  "seqs": [12, 13]
}
```

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| seqs | array | 是 | 窗口序号列表 |

---

## 关闭所有窗口

无参数。

**POST** `/browser/close/all`

---

## 获取已打开窗口的进程 PID

也可用来判断窗口是否已打开，支持批量查询。

**POST** `/browser/pids`

```json
{
  "ids": ["af25e626167f4870b8f257e697bb4f05", "3baa6e990fee4e839c72722c8dc18019"]
}
```

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| ids | array | 是 | 窗口 ID 集合 |

```json
// 返回示例：窗口ID对应进程PID
{
  "success": true,
  "data": {
    "02d39dd4f9c54e40bc1ef51929d27235": 69902,
    "39dd4f4e40bc1ef51929d27232sdf3ds": 84773
  }
}
```

---

## 获取所有已打开窗口的进程 ID

获取所有**活着的**已打开窗口的进程 ID，会自动过滤已死掉的进程。无参数。

**POST** `/browser/pids/all`

```json
{
  "success": true,
  "data": {
    "02d39dd4f9c54e40bc1ef51929d27235": 69902,
    "39dd4f4e40bc1ef51929d27232sdf3ds": 84773
  }
}
```

---

## 获取存活窗口的 PIDs

会检查进程，减少进程退出但窗口状态未关闭的问题。

**POST** `/browser/pids/alive`

```json
{
  "ids": ["af25e626167f4870b8f257e697bb4f05", "3baa6e990fee4e839c72722c8dc18019"]
}
```

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| ids | array | 是 | 窗口 ID 集合 |

---

## 批量删除窗口

彻底删除记录，包括本地缓存与云端缓存，删除后**无法恢复**。一次最多 100 个。

**POST** `/browser/delete/ids`

```json
{
  "ids": ["af25e626167f4870b8f257e697bb4f05", "3baa6e990fee4e839c72722c8dc18019"]
}
```

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| ids | array | 是 | 窗口 ID 集合 |

---

## 清理窗口缓存

**注意**：会清理所有本地缓存文件和服务端缓存文件。

**POST** `/cache/clear`

```json
{
  "ids": ["af25e626167f4870b8f257e697bb4f05", "3baa6e990fee4e839c72722c8dc18019"]
}
```

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| ids | array | 是 | 窗口 ID 集合 |

---

## 保留扩展数据删除缓存

**POST** `/cache/clear/exceptExtensions`

```json
{
  "ids": ["af25e626167f4870b8f257e697bb4f05"]
}
```

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| ids | array | 是 | 窗口 ID 集合 |

---

## 获取所有已打开窗口的调试端口

**POST** `/browser/ports`

```json
// 返回：窗口ID对应调试端口
{
  "success": true,
  "data": {
    "8caf925feebb4d2fb0bfd79ed9591e11": "64170",
    "c6925679d4e848a59e7ec49e44184013": "64217"
  }
}
```

---

## 代理检测接口

可查询代理信息并检测代理是否可用。注意：如 IP 需要在全局代理下使用，需开启全局代理。

**POST** `/checkagent`

```json
{
  "host": "1.2.23",
  "port": 1234,
  "proxyType": "socks5",
  "proxyUserName": "username",
  "proxyPassword": "password",
  "ipCheckService": "ip123in",
  "checkExists": 1
}
```

### 请求参数

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| host | string | 是 | 代理主机 |
| port | number | 是 | 代理端口 |
| proxyType | string | 是 | 代理类型，`http`、`socks5`、`ssh` 选一 |
| proxyUserName | string | 是 | 代理用户名 |
| proxyPassword | string | 是 | 代理密码 |
| ipCheckService | string | 是 | IP 检测渠道，默认 `ip123in`，可选 `ip-api` |
| checkExists | number | 是 | 检测 IP 是否已使用，`1` 校验，`0` 不校验 |

### 响应示例

```json
{
  "success": true,
  "data": {
    "success": true,
    "data": {
      "ip": "94.154.157.98",
      "countryName": "英国(GB)",
      "stateProv": "England(ENG)",
      "countryCode": "GB",
      "region": "ENG",
      "city": "London",
      "languages": "en-GB",
      "timeZone": "Europe/London",
      "offset": "1",
      "longitude": "-0.0991",
      "latitude": "51.5269",
      "zip": "EC1V",
      "status": 1,
      "used": false,
      "usedTime": null
    }
  }
}
```

---

## 随机指纹值

传入窗口 ID，随机一次指纹，返回指纹对象（不是窗口对象）。

**POST** `/browser/fingerprint/random`

```json
{
  "browserId": "af25e626167f4870b8f257e697bb4f05"
}
```

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| browserId | string | 是 | 窗口 ID |

---

## 设置实时 Cookie

对已打开窗口设置实时 cookie。

**POST** `/browser/cookies/set`

```json
{
  "browserId": "af25e626167f4870b8f257e697bb4f05",
  "cookies": [
    {
      "name": "ck_name",
      "value": "ck_value",
      "domain": "example.com",
      ...
    }
  ]
}
```

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| browserId | string | 是 | 窗口 ID |
| cookies | array | 是 | 要设置的 cookies 数组，必须符合标准 cookies 格式（参考附录） |

---

## 清空 Cookie

支持 7.0.2 及以上版本客户端。无论窗口是否打开，均可清理本地缓存中的 cookie。云端已同步的 cookie 由 `saveSynced` 字段控制，默认云端一并清理。

**POST** `/browser/cookies/clear`

```json
{
  "browserId": "af25e626167f4870b8f257e697bb4f05",
  "saveSynced": true
}
```

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| browserId | string | 是 | 窗口 ID |
| saveSynced | boolean | 是 | 是否清空窗口已同步到服务端的 cookie，默认为 `true` |

---

## 获取实时 Cookies

获取已打开窗口的实时 cookies。注意实时 cookie 可能一直在变，两次获取结果可能不一致。

**POST** `/browser/cookies/get`

```json
{
  "browserId": "af25e626167f4870b8f257e697bb4f05"
}
```

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| browserId | string | 是 | 窗口 ID |

### 响应示例

```json
{
  "success": true,
  "data": [
    {
      "name": "i18n_redirected",
      "value": "zh",
      "domain": "www.browserscan.net",
      "path": "/",
      "expires": 1766633932,
      "httpOnly": false,
      "secure": true,
      "session": false,
      "sameParty": false
    },
    {
      "name": "_ga",
      "value": "GA1.1.821789507.1734754466",
      "domain": ".browserscan.net",
      "path": "/",
      "expires": 1766633932,
      "httpOnly": false,
      "secure": false,
      "session": false
    }
  ]
}
```

---

## 格式化 Cookie

将给定 cookie 数据格式化为标准格式。

**POST** `/browser/cookies/format`

```json
{
  "cookie": "sbd=dec",
  "hostname": "abc.com"
}
```

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| cookie | any | 是 | 给定 cookie 数据，可能是数组、字符串等 |
| hostname | string | 是 | cookie 的 domain 值。对于未携带 domain 的 cookie，需手动指定（如 `.abc.com`） |

---

## 获取所有显示器列表

无参数。

**POST** `/alldisplays`

### 响应示例

```json
{
  "success": true,
  "data": [
    {
      "id": 1,
      "label": "内建视网膜显示器",
      "bounds": { "x": 0, "y": 0, "width": 1728, "height": 1117 },
      "workArea": { "x": 0, "y": 38, "width": 1728, "height": 1004 },
      "colorDepth": 30,
      "displayFrequency": 120,
      "scaleFactor": 2,
      "rotation": 0,
      "internal": true,
      "touchSupport": "unknown"
    },
    {
      "id": 2,
      "label": "HandaCai",
      "bounds": { "x": -1920, "y": 37, "width": 1920, "height": 1080 },
      "workArea": { "x": -1920, "y": 62, "width": 1920, "height": 1055 },
      "colorDepth": 24,
      "displayFrequency": 60,
      "scaleFactor": 1,
      "rotation": 0,
      "internal": false
    }
  ]
}
```

---

## 执行 RPA 任务

**POST** `/rpa/run`

```json
{
  "id": "2c9cce4492132cd8019213385aec0018"
}
```

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| id | string | 是 | RPA 任务 ID（从 RPA 管理界面，编辑任务处复制 ID） |

---

## 停止 RPA 任务

**POST** `/rpa/stop`

```json
{
  "id": "2c9cce4492132cd8019213385aec0018"
}
```

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| id | string | 是 | RPA 任务 ID |

---

## 仿真输入

自动将剪贴板中的文本延迟输入到页面聚焦的输入框中。**页面中必须有聚焦的输入框。**

**POST** `/autopaste`

```json
{
  "browserId": "2c9cce4492132cd8019213385aec0018",
  "url": "https://www.baidu.com"
}
```

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| browserId | string | 是 | 窗口 ID |
| url | string | 是 | 调用仿真输入的页面 URL，必须严格相等 |

---

## 读取本地 Excel 文件

建议配合 RPA 使用。

**POST** `/utils/readexcel`

```json
{
  "filepath": "C:\\Users\\User\\Downloads\\abc.xlsx"
}
```

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| filepath | string | 是 | 本地 Excel 文件的绝对路径 |

---

## 读取文本类文件

支持 JSON、TXT 等文本文件，建议配合 RPA 使用。

**POST** `/utils/readfile`

```json
{
  "filepath": "C:\\Users\\User\\Downloads\\data.json"
}
```

| 名称 | 类型 | 必选 | 说明 |
|---|---|---|---|
| filepath | string | 是 | 本地文件的绝对路径，读取后返回 stringfy 结果，JSON 格式文件使用时自行格式化 |

---

## 附录：browserFingerPrint 指纹对象

`browserFingerPrint` 是创建/修改窗口时传递的指纹配置对象，以下为完整字段说明。

### 基础指纹

| 字段 | 类型 | 说明 |
|---|---|---|
| coreProduct | string | 内核，`chrome` 或 `firefox`，默认 `chrome` |
| coreVersion | string | Chrome 内核默认 `130`，Firefox 内核默认 `128` |
| ostype | string | 操作系统平台：`PC`、`Android`、`IOS` |
| os | string | navigator.platform 值，严格与操作系统对应：Windows `Win32`，macOS `MacIntel`，Linux `Linux x86_64`，iOS `iPhone`，Android `Linux armv81` |
| osVersion | string | 操作系统版本，不填按 os 随机。Windows 候选：`11,10`，Android：`14,13,12,11,10,9`，iOS：`17.0,16.6,...` 可多值逗号分隔 |
| version | string | 浏览器版本，不填则随机，建议与 `coreVersion` 保持一致 |

### 高级指纹

| 字段 | 类型 | 说明 |
|---|---|---|
| userAgent | string | UA，不填自动生成 |
| isIpCreateTimeZone | boolean | 基于 IP 生成对应的时区，默认 `true` |
| timeZone | string | 时区，`isIpCreateTimeZone` 为 `false` 时设置，参考时区列表 |
| timeZoneOffset | number | 时区偏移量，`isIpCreateTimeZone` 为 `false` 时设置 |
| webRTC | string | WebRTC：`0` 替换，`1` 允许，`2` 禁止，`3` 隐私 |
| ignoreHttpsErrors | boolean | 忽略 HTTPS 证书错误 |
| position | string | 地理位置：`0` 询问，`1` 允许，`2` 禁止 |
| isIpCreatePosition | boolean | 基于 IP 生成地理位置，默认 `true` |
| lat / lng | string | 纬度/经度，`isIpCreatePosition` 为 `false` 时设置 |
| precisionData | string | 精度（米），`isIpCreatePosition` 为 `false` 时设置 |
| isIpCreateLanguage | boolean | 基于 IP 生成浏览器语言，默认 `true` |
| languages | string | 浏览器语言，`isIpCreateLanguage` 为 `false` 时设置 |
| isIpCreateDisplayLanguage | boolean | 基于 IP 生成界面语言，默认 `false` |
| displayLanguages | string | 界面语言，`isIpCreateDisplayLanguage` 为 `false` 时设置，默认跟随系统 |
| openWidth / openHeight | number | 窗口打开时的尺寸（与指纹无关），默认 `1280` / `720` |
| resolutionType | string | 分辨率类型：`0` 跟随电脑，`1` 自定义 |
| resolution | string | 自定义分辨率值，如 `"1920 x 1080"` |
| windowSizeLimit | boolean | 分辨率类型为自定义且 `ostype` 为 `PC` 时，约束窗口最大尺寸不超过分辨率 |
| devicePixelRatio | number | 显示缩放比例，默认 `1`，建议填写 `1`, `1.5`, `2`, `2.5`, `3` |
| fontType | string | 字体生成类型：`0` 系统默认，`2` 随机 |
| canvas | string | Canvas：`0` 随机，`1` 关闭 |
| webGL | string | WebGL 图像：`0` 随机，`1` 关闭 |
| webGLMeta | string | WebGL 元数据：`0` 自定义，`1` 关闭 |
| webGLManufacturer | string | WebGLMeta 自定义时的厂商值，建议留空自动生成 |
| webGLRender | string | WebGLMeta 自定义时的渲染值，建议留空自动生成 |
| audioContext | string | AudioContext：`0` 随机，`1` 关闭 |
| mediaDevice | string | 媒体设备：`0` 随机，`1` 关闭 |
| speechVoices | string | Speech Voices：`0` 随机，`1` 关闭 |
| hardwareConcurrency | string | 硬件并发数 |
| deviceMemory | string | 设备内存，`4` 或 `8`，不要传入大于 8 的值 |
| doNotTrack | string | DoNotTrack：`1` 开启，`0` 关闭 |
| clientRectNoiseEnabled | boolean | ClientRects：`true` 使用匹配值代替真实 ClientRects，`false` 使用浏览器默认值 |
| portScanProtect | string | 端口扫描保护：`0` 开启（阻止所有本地 127 ws 连接），`1` 关闭 |
| portWhiteList | string | 端口扫描保护开启时的白名单，逗号分隔 |
| deviceInfoEnabled | boolean | 自定义设备信息，默认开启 |
| computerName | string | 设备名，`deviceInfoEnabled` 为 `true` 时设置，建议留空自动生成 |
| macAddr | string | MAC 地址，`deviceInfoEnabled` 为 `true` 时设置，建议留空自动生成 |
| hostIP | string | 主机 IP，`deviceInfoEnabled` 为 `true` 时设置，建议留空自动生成 |
| disableSslCipherSuitesFlag | boolean | SSL 是否禁用特性，默认不禁用 |
| disableSslCipherSuites | string | SSL 禁用特性，序列化值，参考附录 |
| enablePlugins | boolean | 是否启用插件指纹 |
| plugins | string | `enablePlugins` 为 `true` 时的插件指纹序列化值 |
| launchArgs | string | 启动参数，如 `"--incognito"`，多个用逗号分隔，如 `"--incognito,--no-sandbox"` |

### 完整示例

```json
{
  "coreProduct": "chrome",
  "coreVersion": "130",
  "ostype": "PC",
  "os": "Win32",
  "osVersion": "11,10",
  "version": "",
  "userAgent": "",
  "isIpCreateTimeZone": true,
  "timeZone": "",
  "timeZoneOffset": 0,
  "webRTC": "3",
  "ignoreHttpsErrors": false,
  "position": "1",
  "isIpCreatePosition": true,
  "lat": "",
  "lng": "",
  "precisionData": "",
  "isIpCreateLanguage": true,
  "languages": "",
  "isIpCreateDisplayLanguage": false,
  "displayLanguages": "",
  "openWidth": 1280,
  "openHeight": 720,
  "resolutionType": "0",
  "resolution": "1920 x 1080",
  "windowSizeLimit": true,
  "devicePixelRatio": 1,
  "fontType": "2",
  "canvas": "0",
  "webGL": "0",
  "webGLMeta": "0",
  "webGLManufacturer": "",
  "webGLRender": "",
  "audioContext": "0",
  "mediaDevice": "0",
  "speechVoices": "0",
  "hardwareConcurrency": "4",
  "deviceMemory": "8",
  "doNotTrack": "1",
  "clientRectNoiseEnabled": true,
  "portScanProtect": "0",
  "portWhiteList": "",
  "deviceInfoEnabled": true,
  "computerName": "",
  "macAddr": "",
  "hostIP": "",
  "disableSslCipherSuitesFlag": false,
  "disableSslCipherSuites": null,
  "enablePlugins": false,
  "plugins": "",
  "launchArgs": ""
}
```
