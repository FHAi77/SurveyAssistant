# AdsPower API 文档（非 v1 版本）

> 来源: adspower原始文档.json

> 共 27 个接口


---


## 代理管理


### 创建代理

| 属性 | 值 |
|------|-----|
| **Method** | `POST` |
| **URL** | `http://localhost:50325/api/v2/proxy-list/create` |
| **Auth** | Bearer Token |

**Request Body** (`raw`):

```json
[
    {
	"type":"http", //可传http、https、socks5、ssh
	"host":"192.168.0.1", 
	"port":"8000",
	//"user":"username",
	//"password":"password",
	//"proxy_url":"https://www.baidu.com/", //刷新url
	"ipchecker":"ip2location",
    "remark":"remark1"
    },
    {
	"type":"http", //可传http、https、socks5、ssh
	"host":"192.168.0.1", 
	"port":"8000",
	//"user":"username",
	//"password":"password",
	//"proxy_url":"https://www.baidu.com/", //刷新url
	"ipchecker":"ip2location",
    "remark":"remark1"
    },
    {
	"type":"http", //可传http、https、socks5、ssh
	"host":"192.168.0.1", 
	"port":"8000",
	//"user":"username",
	//"password":"password",
	//"proxy_url":"https://www.baidu.com/", //刷新url
	"ipchecker":"ip2location",
    "remark":"remark1"
    }
]
```
---


### 更新代理

| 属性 | 值 |
|------|-----|
| **Method** | `POST` |
| **URL** | `http://localhost:50325/api/v2/proxy-list/update` |
| **Auth** | Bearer Token |

**Request Body** (`raw`):

```json
{
  "proxy_id": "xxx",
  "type": "https",
  "port": "8001",
  "user": "username",
  "password": "password",
  "proxy_url": "https://www.baidu.com/",
  "ipchecker": "ipfoxy",
  "remark": "remark"
}
```
---


### 查询代理

| 属性 | 值 |
|------|-----|
| **Method** | `POST` |
| **URL** | `http://localhost:50325/api/v2/proxy-list/list` |
| **Auth** | Bearer Token |

**Request Body** (`raw`):

```json
{
  "proxy_id": [
    "xxx",
    "xxx"
  ],
  "limit": "10",
  "page": "1"
}
```
---


### 删除代理

| 属性 | 值 |
|------|-----|
| **Method** | `POST` |
| **URL** | `http://localhost:50325/api/v2/proxy-list/delete` |
| **Auth** | Bearer Token |

**Request Body** (`raw`):

```json
{
  "proxy_id": [
    "xxx"
  ]
}
```
---


## 应用中心


### 查询应用分类 v2

| 属性 | 值 |
|------|-----|
| **Method** | `GET` |
| **URL** | `http://localhost:50325/api/v2/category/list` |
| **Auth** | Bearer Token |

---


## 接口检查


### 接口状态

| 属性 | 值 |
|------|-----|
| **Method** | `GET` |
| **URL** | `http://localhost:50325/status` |
| **Auth** | Bearer Token |

---


## 标签管理


### 创建标签

| 属性 | 值 |
|------|-----|
| **Method** | `POST` |
| **URL** | `http://localhost:50325/api/v2/browser-tags/create` |
| **Auth** | Bearer Token |

**Headers:**

| Header | Value | Description |
|--------|-------|-------------|
| `Authorization` | `{{Authorization}}` |  |

**Request Body** (`raw`):

```json
{
  "tags": [
    {
      "name": "1", // 标签名称
      "color": "lightGreen" // 标签颜色
    },
    {
      "name": "2"
    }
  ]
}
```
---


### 更新标签

| 属性 | 值 |
|------|-----|
| **Method** | `POST` |
| **URL** | `http://localhost:50325/api/v2/browser-tags/update` |
| **Auth** | Bearer Token |

**Headers:**

| Header | Value | Description |
|--------|-------|-------------|
| `Authorization` | `{{Authorization}}` |  |

**Request Body** (`raw`):

```json
{
  "tags": [
    {
      "id": "1",
      "name": "name", // 标签名称
      "color": "lightGreen" // 标签颜色
    }
  ]
}
```
---


### 删除标签

| 属性 | 值 |
|------|-----|
| **Method** | `POST` |
| **URL** | `http://localhost:50325/api/v2/browser-tags/delete` |
| **Auth** | Bearer Token |

**Headers:**

| Header | Value | Description |
|--------|-------|-------------|
| `Authorization` | `{{Authorization}}` |  |

**Request Body** (`raw`):

```json
{
  "ids": [
    "1"
  ]
}
```
---


### 查询标签

| 属性 | 值 |
|------|-----|
| **Method** | `POST` |
| **URL** | `http://localhost:50325/api/v2/browser-tags/list` |
| **Auth** | Bearer Token |

**Headers:**

| Header | Value | Description |
|--------|-------|-------------|
| `Authorization` | `{{Authorization}}` |  |

**Query Parameters:**

| Parameter | Value | Description |
|-----------|-------|-------------|
| `ids` | `` |  |

**Request Body** (`raw`):

```json
{
  "ids": [
    "1"
  ],
  "page": 1,
  "limit": 10
}
```
---


## 浏览器环境


### 启动浏览器 v2

| 属性 | 值 |
|------|-----|
| **Method** | `POST` |
| **URL** | `http://localhost:50325/api/v2/browser-profile/start` |
| **Auth** | Bearer Token |

**Request Body** (`raw`):

```json
{
    "profile_id": "abcdefg",
    // "profile_no": "1234",
    "launch_args": ["--window-position=400,0","--blink-settings=imagesEnabled=false", "--disable-notifications"],
    "headless": "0",
    "last_opened_tabs": "1",
    "proxy_detection": "1",
    "password_filling": "0",
    "password_saving": "0",
    "cdp_mask": "1",
    "delete_cache": "0",
    "device_scale": "1"
}
```
---


### 关闭浏览器 v2

| 属性 | 值 |
|------|-----|
| **Method** | `POST` |
| **URL** | `http://localhost:50325/api/v2/browser-profile/stop` |
| **Auth** | Bearer Token |

**Request Body** (`raw`):

```json
{
    // "profile_no": "1234",
    "profile_id": "abcdefg"
}
```
---


### 浏览器状态 v2

| 属性 | 值 |
|------|-----|
| **Method** | `GET` |
| **URL** | `http://localhost:50325/api/v2/browser-profile/active` |
| **Auth** | Bearer Token |

---


### 检查启动状态（当前设备） v2

| 属性 | 值 |
|------|-----|
| **Method** | `GET` |
| **URL** | `http://localhost:50325/api/v2/browser-profile/active` |
| **Auth** | Bearer Token |

---


### 查询环境 v2

| 属性 | 值 |
|------|-----|
| **Method** | `POST` |
| **URL** | `http://localhost:50325/api/v2/browser-profile/list` |
| **Auth** | Bearer Token |

**Request Body** (`raw`):

```json
{
    // "profile_id": ["kopjjm0", "kopjjl8"],
    // "profile_no": ["4320"],
   "tag_ids":["11"],
    "tags_filter":"include",
    "name":"api",
    "name_filter":"include",
    // "group_id": "896975",
    "limit": 10,
    "page": 1
    // "sort_type": "created_time",
    // "sort_order": "asc"
}
```
---


### 新建浏览器环境 v2

| 属性 | 值 |
|------|-----|
| **Method** | `POST` |
| **URL** | `http://localhost:50325/api/v2/browser-profile/create` |
| **Auth** | Bearer Token |

**Request Body** (`raw`):

```json
{
    "name": "环境名称",
    "platform": "baidu.com", //
    "tabs": ["https://google.com", "https://yuanbao.com"], //
    "repeat_config": [],
    "username": "123",
    "password": "123",
    "fakey": "",
    "platform_account": [
    {
      "domain_name": "https://www.google.com",
      "login_user": "abc",
      "password": "123",
      "fakey": "abc123"
    },
    {
      "domain_name": "https://www.facebook.com",
      "login_user": "def",
      "password": "456",
      "fakey": "def456"
    }
  ],
    "cookie":"[{\"domain\": \".baidu.com\",\"expirationDate\": 1724188800,\"name\": \"BAIDUID\",\"path\": \"/\",\"sameSite\": \"unspecified\",\"secure\": true,\"value\": \"xxxxxxxxxx\",\"id\": 1}]",
    "ignore_cookie_error": "1",
    "group_id": "0",
    "ip": "",
    "country": "sg",
    "region": "",
    "city": "sg",
    "remark": "环境备注",
    "ipchecker": "IP2Location",
    //"category_id": "4",
    // "user_proxy_config":{"proxy_soft":"proxy302auto","global_config":"1"},
    "proxyid": "random",
    "fingerprint_config": {
        "automatic_timezone": "1",
        "flash": "block",
        "scan_port_type": "1",
        "location": "ask",
        "location_switch": "1",
        "accuracy": "1000",
        "canvas": "0",
        "webgl": "0",
        "webgl_image": "0",
        "audio": "0",
        "longitude":"180",
        "latitude":"90",
        "webrtc": "local",
        "do_not_track": "true",
        "hardware_concurrency": "default",
        "device_memory": "default",
        "gpu": "2",
        "mac_address_config": {
            "model": "1",
            "address": ""
        },
        "browser_kernel_config": {
            "version": "latest",
            "type":"firefox"
        },
        "random_ua":{
            "ua_system_version": ["Android"]
        }
    },
    "profile_tag_ids": ["1"]
}
```
---


### 更新环境 v2

| 属性 | 值 |
|------|-----|
| **Method** | `POST` |
| **URL** | `http://localhost:50325/api/v2/browser-profile/update` |
| **Auth** | Bearer Token |

**Request Body** (`raw`):

```json
{
  "profile_id": "k1axwp9q",
  "name": "环境名称"
}
```
---


### 删除环境 v2

| 属性 | 值 |
|------|-----|
| **Method** | `POST` |
| **URL** | `http://localhost:50325/api/v2/browser-profile/delete` |
| **Auth** | Bearer Token |

**Request Body** (`raw`):

```json
{
  "profile_id": [
    "环境ID 1",
    "环境ID 2"
  ]
}
```
---


### 清除缓存 v2

| 属性 | 值 |
|------|-----|
| **Method** | `POST` |
| **URL** | `http://localhost:50325/api/v2/browser-profile/delete-cache` |
| **Auth** | Bearer Token |

**Request Body** (`raw`):

```json
{
  "profile_id": [
    "环境ID"
  ],
  "type": [
    "history",
    "image_file"
  ]
}
```
---


### 分享环境

| 属性 | 值 |
|------|-----|
| **Method** | `POST` |
| **URL** | `http://localhost:50325/api/v2/browser-profile/share` |
| **Auth** | Bearer Token |

**Request Body** (`raw`):

```json
{
  "profile_id": [
    "xxx",
    "xxx",
    "xxx"
  ],
  "share_type": 1,
  "receiver": "123@123.com",
  "content": [
    "name",
    "proxy",
    "remark",
    "tabs"
  ]
}
```
---


### 查询环境cookies

| 属性 | 值 |
|------|-----|
| **Method** | `GET` |
| **URL** | `http://localhost:50325/api/v2/browser-profile/cookies` |
| **Auth** | Bearer Token |

---


### 查询环境User-Agent

| 属性 | 值 |
|------|-----|
| **Method** | `POST` |
| **URL** | `http://localhost:50325/api/v2/browser-profile/ua` |
| **Auth** | Bearer Token |

**Headers:**

| Header | Value | Description |
|--------|-------|-------------|
| `Authorization` | `{{Authorization}}` |  |

**Request Body** (`raw`):

```json
{
  "profile_id": [
    "xxx",
    "xxx",
    "xxx"
  ],
  "profile_no": [
    "xxx",
    "xxx",
    "xxx"
  ]
}
```
---


### 关闭所有环境

| 属性 | 值 |
|------|-----|
| **Method** | `POST` |
| **URL** | `http://localhost:50325/api/v2/browser-profile/stop-all` |
| **Auth** | Bearer Token |

**Request Body** (`raw`):

```

```
---


### 生成新指纹

| 属性 | 值 |
|------|-----|
| **Method** | `POST` |
| **URL** | `http://localhost:50325/api/v2/browser-profile/new-fingerprint` |
| **Auth** | Bearer Token |

**Headers:**

| Header | Value | Description |
|--------|-------|-------------|
| `Authorization` | `{{Authorization}}` |  |

**Request Body** (`raw`):

```json
{
  "profile_id": [
    "xxx",
    "xxx",
    "xxx",
    "xxx"
  ],
  "profile_no": [
    "xxx",
    "xxx",
    "xxx"
  ]
}
```
---


### 内核列表

| 属性 | 值 |
|------|-----|
| **Method** | `GET` |
| **URL** | `http://localhost:50325/api/v2/browser-profile/kernels` |
| **Auth** | Bearer Token |

---


### 下载内核

| 属性 | 值 |
|------|-----|
| **Method** | `POST` |
| **URL** | `http://localhost:50325/api/v2/browser-profile/download-kernel` |
| **Auth** | Bearer Token |

**Headers:**

| Header | Value | Description |
|--------|-------|-------------|
| `Authorization` | `{{Authorization}}` |  |

**Request Body** (`raw`):

```json
{
  "kernel_type": "Chrome",
  "kernel_version": "143"
}
```
---


### 更新至最新补丁

| 属性 | 值 |
|------|-----|
| **Method** | `POST` |
| **URL** | `http://localhost:50325/api/v2/browser-profile/update-patch` |
| **Auth** | Bearer Token |

**Request Body** (`raw`):

```json
{
  "version_type": "beta"
}
```
---
