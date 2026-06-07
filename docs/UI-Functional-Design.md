# AI 问卷调查自动化系统 — UI 交互与功能设计文档

## 文档信息

| 项目 | 内容 |
|------|------|
| 版本 | v1.0 |
| 日期 | 2026-05-27 |
| 状态 | 初稿 |

---

## 一、系统概述

### 1.1 系统架构

```
┌─────────────────────────────────────────────────────────────────┐
│                        Electron App                              │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐             │
│  │   任务创建   │  │   任务监控   │  │   日志查看   │             │
│  │    页面     │  │    页面     │  │    页面     │             │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘             │
│         │                │                │                     │
│         └────────────────┼────────────────┘                     │
│                          │                                      │
│                    ┌─────┴─────┐                                │
│                    │  Zustand  │  状态管理                        │
│                    │   Store   │                                │
│                    └─────┬─────┘                                │
│                          │                                      │
│                    ┌─────┴─────┐                                │
│                    │  HTTP 7898 │  Electron ↔ Python             │
│                    └─────┬─────┘                                │
└──────────────────────────┼──────────────────────────────────────┘
                           │
                           ▼
┌──────────────────────────────────────────────────────────────────┐
│                       Python Backend                             │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
│  │   FastAPI   │  │  SQLite DB  │  │AdsPower    │              │
│  │   REST API  │  │             │  │Browser API │              │
│  └─────────────┘  └─────────────┘  └─────────────┘              │
│                                                                   │
│  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐                │
│  │AdsPower│ │  Proxy  │ │Browser  │ │  Play   │                │
│  │Manager  │ │Manager  │ │Launcher │ │ wright  │                │
│  └─────────┘ └─────────┘ └─────────┘ └─────────┘                │
└──────────────────────────────────────────────────────────────────┘
```

### 1.2 技术栈

| 层级 | 技术选型 | 说明 |
|------|----------|------|
| 桌面框架 | Electron 28+ | 跨平台桌面应用 |
| 前端框架 | React 18 | 组件化开发 |
| UI 组件库 | Ant Design 5 | 企业级组件 |
| 状态管理 | Zustand | 轻量状态管理 |
| 后端框架 | FastAPI | 高性能 Python Web 框架 |
| 数据库 | SQLite | 轻量级数据库 |
| 浏览器 | AdsPower Browser | 本地已安装 |
| 自动化 | Playwright | 浏览器控制 |
| AI 模型 | 阿里百炼 | VLM 页面理解 |

### 1.3 通讯协议

- **协议**: HTTP REST API
- **端口**: 7898（可配置）
- **格式**: JSON
- **实时通信**: Server-Sent Events (SSE) 用于日志推送

### 1.4 AdsPower Browser 说明

- **本地 API**: http://localhost:50325（无需 Token）
- **代理配置**: 从 cliproxy 后台获取账号密码，配置到 AdsPower Browser，由 AdsPower 自动获取代理 IP
- **环境管理**: 使用 AdsPower 的分组/环境功能，创建和管理浏览器环境

---

## 二、数据库设计

### 2.1 ER 图

```
┌─────────────────┐       ┌─────────────────┐
│     tasks       │       │    profiles     │
├─────────────────┤       ├─────────────────┤
│ id (PK)         │       │ id (PK)         │
│ url             │       │ name            │
│ count           │       │ country         │
│ country         │       │ language        │
│ profile_id (FK) │───────│ timezone        │
│ status          │       │ traits (JSON)   │
│ created_at      │       │ created_at      │
│ updated_at      │       │ updated_at      │
└─────────────────┘       └─────────────────┘
         │
         │
         ▼
┌─────────────────┐       ┌─────────────────┐
│    browsers     │       │    proxies      │
├─────────────────┤       ├─────────────────┤
│ id (PK)         │       │ id (PK)         │
│ task_id (FK)    │       │ country         │
│ ws_endpoint     │       │ protocol        │
│ status          │       │ host            │
│ country         │       │ port            │
│ started_at      │       │ username        │
│ closed_at       │       │ password        │
└─────────────────┘       │ is_active       │
                          │ fail_count      │
                          └─────────────────┘
```

### 2.2 表结构详细定义

#### 2.2.1 tasks 表（任务表）

```sql
CREATE TABLE tasks (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    url             TEXT NOT NULL,                    -- 问卷链接
    count           INTEGER NOT NULL DEFAULT 1,        -- 浏览器数量
    country         TEXT NOT NULL,                     -- 国家代码如 US, DE, CN
    profile_id      INTEGER,                          -- 关联的画像ID
    status          TEXT NOT NULL DEFAULT 'pending',  -- pending, running, completed, failed, cancelled
    error_message   TEXT,                             -- 错误信息
    created_at     DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

#### 2.2.2 profiles 表（用户画像表）

```sql
CREATE TABLE profiles (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL UNIQUE,             -- 画像名称
    country         TEXT NOT NULL,                    -- 对应国家
    language        TEXT NOT NULL DEFAULT 'en-US',   -- 浏览器语言
    timezone        TEXT,                             -- 时区如 America/New_York
    traits          TEXT NOT NULL DEFAULT '{}',       -- JSON存储答题特征
                                                        -- {
                                                        --   "income": "medium",
                                                        --   "education": "college",
                                                        --   "occupation": "professional",
                                                        --   "age_range": "25-34",
                                                        --   "interests": ["technology", "gaming"]
                                                        -- }
    is_active       INTEGER DEFAULT 1,
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

#### 2.2.3 browsers 表（浏览器实例表）

```sql
CREATE TABLE browsers (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id         INTEGER NOT NULL,                 -- 关联任务
    adspower_profile_id TEXT,                             -- AdsPower Profile ID
    debug_port      INTEGER,                          -- CDP 调试端口
    ws_endpoint     TEXT,                            -- WebSocket 端点
    status          TEXT NOT NULL DEFAULT 'created', -- created, starting, running, closed, error
    country         TEXT,                             -- 使用的代理国家
    error_message   TEXT,
    started_at      DATETIME,
    closed_at       DATETIME,
    FOREIGN KEY (task_id) REFERENCES tasks(id)
);
```

#### 2.2.4 proxies 表（代理配置表）

```sql
CREATE TABLE proxies (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    country         TEXT NOT NULL,                    -- 代理国家代码，如 US, DE, CN
    protocol        TEXT NOT NULL DEFAULT 'socks5',   -- socks5, http, https
    host            TEXT NOT NULL,                    -- 代理主机地址
    port            INTEGER NOT NULL,                 -- 代理端口
    username        TEXT,                             -- 代理认证用户名（cliproxy后台获取）
    password        TEXT,                             -- 代理认证密码（cliproxy后台获取）
    is_active       INTEGER DEFAULT 1,                -- 是否启用
    fail_count      INTEGER DEFAULT 0,                -- 失败次数
    last_used_at    DATETIME,
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

#### 2.2.5 logs 表（日志表）

```sql
CREATE TABLE logs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id         INTEGER,                          -- 关联任务（可为空）
    browser_id      INTEGER,                          -- 关联浏览器实例
    level           TEXT NOT NULL,                    -- DEBUG, INFO, WARNING, ERROR
    message         TEXT NOT NULL,
    metadata        TEXT,                             -- JSON格式的额外数据
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

---

## 三、API 接口设计

### 3.1 基础信息

| 项目 | 内容 |
|------|------|
| 基础 URL | http://localhost:7898/api/v1 |
| 认证方式 | 无（本地应用） |
| 请求格式 | application/json |
| 响应格式 | JSON |
| 实时数据 | Server-Sent Events |

### 3.2 统一响应格式

**成功响应：**
```json
{
    "success": true,
    "data": { ... },
    "message": "操作成功"
}
```

**错误响应：**
```json
{
    "success": false,
    "error": {
        "code": "TASK_NOT_FOUND",
        "message": "任务不存在"
    }
}
```

### 3.3 任务管理 API

#### 3.3.1 创建任务

```
POST /api/v1/tasks
```

**请求体：**
```json
{
    "url": "https://survey.example.com/survey123",
    "count": 5,
    "country": "US",
    "profile_id": 1
}
```

**响应：**
```json
{
    "success": true,
    "data": {
        "id": 1,
        "url": "https://survey.example.com/survey123",
        "count": 5,
        "country": "US",
        "profile_id": 1,
        "status": "pending",
        "created_at": "2026-05-27T23:00:00Z"
    }
}
```

**校验规则：**
- `url`: 必填，有效的 HTTP/HTTPS URL
- `count`: 必填，1-20 之间的整数
- `country`: 必填，支持的国家代码
- `profile_id`: 可选，存在时必须有效

#### 3.3.2 获取任务列表

```
GET /api/v1/tasks
```

**查询参数：**
| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| page | int | 1 | 页码 |
| page_size | int | 20 | 每页数量 |
| status | string | - | 按状态筛选 |
| order_by | string | created_at | 排序字段 |
| order_dir | string | desc | 排序方向 |

**响应：**
```json
{
    "success": true,
    "data": {
        "items": [...],
        "total": 100,
        "page": 1,
        "page_size": 20,
        "total_pages": 5
    }
}
```

#### 3.3.3 获取任务详情

```
GET /api/v1/tasks/{task_id}
```

**响应：**
```json
{
    "success": true,
    "data": {
        "id": 1,
        "url": "https://survey.example.com/survey123",
        "count": 5,
        "country": "US",
        "status": "running",
        "browsers": [
            {
                "id": 1,
                "status": "running",
                "country": "US",
                "started_at": "2026-05-27T23:00:05Z"
            },
            {
                "id": 2,
                "status": "running",
                "country": "US",
                "started_at": "2026-05-27T23:00:06Z"
            }
        ],
        "created_at": "2026-05-27T23:00:00Z"
    }
}
```

#### 3.3.4 取消任务

```
POST /api/v1/tasks/{task_id}/cancel
```

**说明：** 取消正在运行的任务，关闭所有关联的浏览器。

**响应：**
```json
{
    "success": true,
    "message": "任务已取消"
}
```

#### 3.3.5 删除任务

```
DELETE /api/v1/tasks/{task_id}
```

**说明：** 删除已完成或已失败的任务。

### 3.4 用户画像 API

#### 3.4.1 获取画像列表

```
GET /api/v1/profiles
```

**响应：**
```json
{
    "success": true,
    "data": [
        {
            "id": 1,
            "name": "US Young Professional",
            "country": "US",
            "language": "en-US",
            "timezone": "America/New_York",
            "traits": {
                "income": "medium",
                "education": "college",
                "age_range": "25-34"
            }
        }
    ]
}
```

#### 3.4.2 创建画像

```
POST /api/v1/profiles
```

**请求体：**
```json
{
    "name": "US Young Professional",
    "country": "US",
    "language": "en-US",
    "timezone": "America/New_York",
    "traits": {
        "income": "medium",
        "education": "college",
        "occupation": "professional",
        "age_range": "25-34",
        "interests": ["technology", "gaming"]
    }
}
```

#### 3.4.3 更新画像

```
PUT /api/v1/profiles/{profile_id}
```

#### 3.4.4 删除画像

```
DELETE /api/v1/profiles/{profile_id}
```

### 3.5 浏览器控制 API

#### 3.5.1 启动单个浏览器（调试用）

```
POST /api/v1/browsers/launch
```

**请求体：**
```json
{
    "country": "US",
    "url": "https://www.google.com"
}
```

**响应：**
```json
{
    "success": true,
    "data": {
        "id": 1,
        "browser_id": "abc-123-def",
        "debug_port": 20001,
        "ws_endpoint": "ws://127.0.0.1:20001/devtools/browser/...",
        "status": "starting"
    }
}
```

#### 3.5.2 关闭浏览器

```
POST /api/v1/browsers/{browser_id}/close
```

#### 3.5.3 获取浏览器状态

```
GET /api/v1/browsers/{browser_id}
```

#### 3.5.4 截图

```
POST /api/v1/browsers/{browser_id}/screenshot
```

**响应：**
```json
{
    "success": true,
    "data": {
        "screenshot_url": "/api/v1/browsers/1/screenshot/latest.png"
    }
}
```

### 3.6 系统 API

#### 3.6.1 健康检查

```
GET /api/v1/health
```

**响应：**
```json
{
    "success": true,
    "data": {
        "status": "healthy",
        "adspower_connected": true,
        "database": "ok"
    }
}
```

#### 3.6.2 获取支持的代理国家

```
GET /api/v1/countries
```

**响应：**
```json
{
    "success": true,
    "data": [
        { "code": "US", "name": "美国", "flag": "🇺🇸" },
        { "code": "DE", "name": "德国", "flag": "🇩🇪" },
        { "code": "CN", "name": "中国", "flag": "🇨🇳" },
        { "code": "GB", "name": "英国", "flag": "🇬🇧" },
        { "code": "JP", "name": "日本", "flag": "🇯🇵" },
        { "code": "KR", "name": "韩国", "flag": "🇰🇷" },
        { "code": "FR", "name": "法国", "flag": "🇫🇷" },
        { "code": "CA", "name": "加拿大", "flag": "🇨🇦" },
        { "code": "AU", "name": "澳大利亚", "flag": "🇦🇺" },
        { "code": "BR", "name": "巴西", "flag": "🇧🇷" }
    ]
}
```

### 3.7 日志 API

#### 3.7.1 获取日志（轮询）

```
GET /api/v1/logs
```

**查询参数：**
| 参数 | 类型 | 说明 |
|------|------|------|
| task_id | int | 筛选任务日志 |
| browser_id | int | 筛选浏览器日志 |
| level | string | DEBUG/INFO/WARNING/ERROR |
| since | datetime | 获取指定时间后的日志 |

#### 3.7.2 日志流（SSE）

```
GET /api/v1/logs/stream
```

**说明：** 使用 Server-Sent Events 实时推送日志。

**事件格式：**
```
event: log
data: {"id":1,"level":"INFO","message":"任务已启动","task_id":1,"timestamp":"2026-05-27T23:00:00Z"}

event: log
data: {"id":2,"level":"INFO","message":"浏览器启动中","browser_id":1,"timestamp":"2026-05-27T23:00:01Z"}
```

---

## 四、项目目录结构

```
project/
│
├── electron/                          # Electron 前端应用
│   ├── src/
│   │   ├── main.ts                   # Electron 主进程
│   │   ├── preload.ts                # 预加载脚本
│   │   ├── pages/                    # 页面组件
│   │   │   ├── TasksPage.tsx         # 任务管理页面
│   │   │   ├── TaskDetailPage.tsx    # 任务详情页面
│   │   │   ├── ProfilesPage.tsx      # 画像管理页面
│   │   │   ├── SettingsPage.tsx     # 系统配置页面
│   │   │   └── LogsPage.tsx         # 日志查看页面
│   │   ├── components/               # 通用组件
│   │   │   ├── TaskTable.tsx
│   │   │   ├── TaskCreateModal.tsx
│   │   │   ├── BrowserCard.tsx
│   │   │   ├── BrowserGrid.tsx
│   │   │   ├── ProfileCard.tsx
│   │   │   ├── ProfileForm.tsx
│   │   │   ├── LogViewer.tsx
│   │   │   ├── CountrySelect.tsx
│   │   │   └── StepperInput.tsx
│   │   ├── stores/                   # Zustand 状态管理
│   │   │   ├── taskStore.ts
│   │   │   ├── browserStore.ts
│   │   │   ├── profileStore.ts
│   │   │   └── settingsStore.ts
│   │   ├── services/                # API 服务层
│   │   │   └── api.ts
│   │   ├── styles/                  # 样式文件
│   │   └── App.tsx                 # 应用入口
│   ├── public/                      # 静态资源
│   └── package.json
│
├── python/                           # Python 后端服务
│   ├── main.py                      # FastAPI 入口
│   ├── api/                        # API 路由
│   │   ├── __init__.py
│   │   ├── tasks.py                # 任务 API
│   │   ├── browsers.py             # 浏览器 API
│   │   ├── profiles.py             # 画像 API
│   │   ├── proxies.py              # 代理 API
│   │   ├── logs.py                 # 日志 API
│   │   └── settings.py             # 设置 API
│   ├── core/                       # 核心模块
│   │   ├── __init__.py
│   │   ├── config.py               # 配置管理
│   │   ├── database.py             # 数据库连接
│   │   ├── models.py               # 数据模型
│   │   ├── adspower/               # AdsPower Browser 封装
│   │   │   ├── __init__.py
│   │   │   ├── client.py           # AdsPower API 客户端
│   │   │   └── manager.py          # AdsPower 管理器
│   │   ├── browser/                # 浏览器管理
│   │   │   ├── __init__.py
│   │   │   ├── launcher.py         # 浏览器启动
│   │   │   └── controller.py      # Playwright 控制
│   │   └── vlm/                    # VLM 集成
│   │       ├── __init__.py
│   │       └── client.py           # 阿里百炼客户端
│   ├── schemas/                    # Pydantic 模型
│   │   ├── __init__.py
│   │   ├── task.py
│   │   ├── browser.py
│   │   ├── profile.py
│   │   ├── proxy.py
│   │   └── log.py
│   ├── requirements.txt
│   └── pyproject.toml
│
├── data/                            # 数据目录
│   ├── survey_assistant.db         # SQLite 数据库
│   ├── logs/                       # 日志文件
│   └── screenshots/               # 截图缓存
│
├── config/                         # 配置文件
│   └── config.yaml                 # 应用配置
│
├── docs/                           # 文档
│   ├── PRD.md                      # 产品需求文档
│   └── UI-Functional-Design.md     # UI 与功能设计
│
└── build/                          # 构建输出
    └── win/                        # Windows 安装包
```

---

## 五、UI 设计

### 4.1 页面结构

```
┌──────────────────────────────────────────────────────────────┐
│  ┌─────────────────────────────────────────────────────────┐ │
│  │                      顶部导航栏                          │ │
│  │  [📋 任务管理]  [👤 画像管理]  [🔧 配置]  [📊 日志]       │ │
│  └─────────────────────────────────────────────────────────┘ │
│                                                               │
│  ┌─────────────────────────────────────────────────────────┐ │
│  │                                                          │ │
│  │                      主内容区域                           │ │
│  │                                                          │ │
│  │                                                          │ │
│  └─────────────────────────────────────────────────────────┘ │
│                                                               │
│  ┌─────────────────────────────────────────────────────────┐ │
│  │                      状态栏                              │ │
│  │  AdsPower: 已连接  │  活跃浏览器: 3  │  CPU: 45%     │ │
│  └─────────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────┘
```

### 4.2 页面列表

| 页面 | 路由 | 说明 |
|------|------|------|
| 任务管理 | `/tasks` | 任务列表和创建 |
| 任务详情 | `/tasks/:id` | 任务详情和浏览器监控 |
| 画像管理 | `/profiles` | 用户画像 CRUD |
| 系统配置 | `/settings` | 系统设置 |
| 日志查看 | `/logs` | 日志查看器 |

### 4.3 任务管理页面

#### 4.3.1 布局结构

```
┌─────────────────────────────────────────────────────────────────┐
│  任务管理                                              [新建任务] │
├─────────────────────────────────────────────────────────────────┤
│  ┌─────────────────────────────────────────────────────────────┐│
│  │ [筛选: 全部 ▼]  [国家: 全部 ▼]  [搜索: ___________] [🔍]   ││
│  └─────────────────────────────────────────────────────────────┘│
│                                                                 │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │ 状态 | 问卷链接              | 国家 | 数量 | 画像    | 创建时间││
│  ├─────────────────────────────────────────────────────────────┤│
│  │ 🟢运行 | survey.example...   | US  | 5    | US Pro  | 23:00  ││
│  │ ⏳等待 | test.surveys.com...| DE  | 3    | DE Adult| 22:55  ││
│  │ ✅完成 | another.survey...   | JP  | 2    | JP Gamer| 22:30  ││
│  │ ❌失败 | failed.test.com...   | CA  | 1    | CA Prof | 22:20  ││
│  └─────────────────────────────────────────────────────────────┘│
│                                                                 │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │                       分页器                                 ││
│  │                   < 1 2 3 4 5 >                             ││
│  └─────────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────────┘
```

#### 4.3.2 新建任务弹窗

```
┌─────────────────────────────────────────────────────────────┐
│  新建任务                                              [×]   │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  问卷链接 *                                                  │
│  ┌─────────────────────────────────────────────────────────┐│
│  │ https://survey.example.com/questionnaire                  ││
│  └─────────────────────────────────────────────────────────┘│
│                                                             │
│  浏览器数量 *                                                │
│  ┌─────────────────────────────────────────────────────────┐│
│  │ [1] [- ] [+]                                           ││
│  └─────────────────────────────────────────────────────────┘│
│                                                             │
│  国家地区 *                                                  │
│  ┌─────────────────────────────────────────────────────────┐│
│  │ 🇺🇸 美国                                                 ││
│  └─────────────────────────────────────────────────────────┘│
│                                                             │
│  用户画像                                                   │
│  ┌─────────────────────────────────────────────────────────┐│
│  │ US Young Professional                              [▼] ││
│  └─────────────────────────────────────────────────────────┘│
│                                                             │
│  ┌─────────────────────────────────────────────────────────┐│
│  │                        [取消]        [创建任务]          ││
│  └─────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────┘
```

**交互说明：**
- 问卷链接：必填，失去焦点时自动验证 URL 格式
- 浏览器数量：步进器，最小1，最大20
- 国家地区：下拉选择器，显示国旗和名称
- 用户画像：下拉选择器，可选，创建后可修改

### 4.4 任务详情页面

#### 4.4.1 布局结构

```
┌─────────────────────────────────────────────────────────────────┐
│  ← 返回任务列表              任务详情                   [取消任务] │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌──────────────────────────────┐  ┌──────────────────────────┐│
│  │  任务信息                    │  │  浏览器状态              ││
│  ├──────────────────────────────┤  ├──────────────────────────┤│
│  │  URL: survey.example.com     │  │  ┌────┐ ┌────┐ ┌────┐   ││
│  │  状态: 🟢 运行中            │  │  │ 🟢 │ │ 🟢 │ │ 🟡 │   ││
│  │  国家: 🇺🇸 美国              │  │  │ 1  │ │ 2  │ │ 3  │   ││
│  │  数量: 5/5 已启动            │  │  └────┘ └────┘ └────┘   ││
│  │  画像: US Professional       │  │  ┌────┐ ┌────┐          ││
│  │  创建: 2026-05-27 23:00:00   │  │  │ 🟢 │ │ 🟢 │          ││
│  └──────────────────────────────┘  │  │ 4  │ │ 5  │          ││
│                                    │  └────┘ └────┘          ││
│  ┌──────────────────────────────┐  ├──────────────────────────┤│
│  │  浏览器详情                  │  │  图例                    ││
│  ├──────────────────────────────┤  │  🟢 运行中              ││
│  │  浏览器 1                    │  │  🟡 启动中              ││
│  │  状态: 运行中                │  │  🔴 错误                 ││
│  │  代理: us.cliproxy.io:3010   │  │  ⚫ 已关闭               ││
│  │  启动: 23:00:05              │  │                          ││
│  │  [截图] [关闭] [打开窗口]     │  │                          ││
│  └──────────────────────────────┘  └──────────────────────────┘│
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

#### 4.4.2 浏览器状态卡片

```
┌─────────────────────────┐
│  浏览器 1         🟢    │
├─────────────────────────┤
│  状态: 运行中           │
│  代理: us.cliproxy...   │
│  启动时间: 23:00:05     │
│  运行时间: 00:15:32     │
│                         │
│  ┌───────────────────┐  │
│  │    [截图预览]      │  │
│  └───────────────────┘  │
│                         │
│  [🔍 截图] [📷 实时] [✕ 关闭] │
└─────────────────────────┘
```

**状态说明：**
- 🟢 运行中：浏览器正常运行
- 🟡 启动中：正在连接/加载
- 🔴 错误：连接失败或异常
- ⚫ 已关闭：正常关闭

### 4.5 画像管理页面

#### 4.5.1 布局结构

```
┌─────────────────────────────────────────────────────────────────┐
│  用户画像管理                                      [新建画像]    │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐               │
│  │ 🇺🇸 US Pro  │ │ 🇩🇪 DE Adult│ │ 🇨🇳 CN Student│               │
│  ├─────────────┤ ├─────────────┤ ├─────────────┤               │
│  │ 画像名称    │ │ 画像名称    │ │ 画像名称    │               │
│  │ US Young... │ │ DE Middle...│ │ CN Young... │               │
│  │             │ │             │ │             │               │
│  │ 年龄: 25-34 │ │ 年龄: 35-44 │ │ 年龄: 18-24 │               │
│  │ 收入: 中等  │ │ 收入: 较高  │ │ 收入: 较低  │               │
│  │ 教育: 大学  │ │ 教育: 研究生│ │ 教育: 高中  │               │
│  │             │ │             │ │             │               │
│  │ [编辑] [删除]│ │ [编辑] [删除]│ │ [编辑] [删除]│               │
│  └─────────────┘ └─────────────┘ └─────────────┘               │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

#### 4.5.2 新建/编辑画像弹窗

```
┌─────────────────────────────────────────────────────────────┐
│  新建用户画像                                        [×]    │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  画像名称 *                                                  │
│  ┌─────────────────────────────────────────────────────────┐│
│  │ US Professional                                         ││
│  └─────────────────────────────────────────────────────────┘│
│                                                             │
│  对应国家 *                                                  │
│  ┌─────────────────────────────────────────────────────────┐│
│  │ 🇺🇸 美国                                                 ││
│  └─────────────────────────────────────────────────────────┘│
│                                                             │
│  浏览器语言                                                  │
│  ┌─────────────────────────────────────────────────────────┐│
│  │ en-US                                                   ││
│  └─────────────────────────────────────────────────────────┘│
│                                                             │
│  时区                                                        │
│  ┌─────────────────────────────────────────────────────────┐│
│  │ America/New_York                                        ││
│  └─────────────────────────────────────────────────────────┘│
│                                                             │
│  ─────────────────────────────────────────────────────────  │
│  答题特征配置                                                │
│                                                             │
│  年龄段                                                      │
│  ○ 18-24  ○ 25-34  ○ 35-44  ○ 45-54  ○ 55+                │
│                                                             │
│  收入水平                                                    │
│  ○ 较低  ● 中等  ○ 较高  ○ 高收入                           │
│                                                             │
│  教育程度                                                    │
│  ○ 高中  ● 大学  ○ 研究生  ○ 博士                           │
│                                                             │
│  职业类型                                                    │
│  ┌─────────────────────────────────────────────────────────┐│
│  │ 学生, 专业人士, IT, 金融, 医疗, 教育, 市场营销          ││
│  └─────────────────────────────────────────────────────────┘│
│                                                             │
│  兴趣爱好（多选）                                            │
│  ☑ 科技  ☑ 游戏  ☐ 旅行  ☐ 美食  ☐ 运动  ☐ 阅读           │
│                                                             │
│  ┌─────────────────────────────────────────────────────────┐│
│  │                        [取消]        [保存]             ││
│  └─────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────┘
```

### 4.6 日志查看页面

#### 4.6.1 布局结构

```
┌─────────────────────────────────────────────────────────────────┐
│  日志查看                                              [导出]    │
├─────────────────────────────────────────────────────────────────┤
│  ┌─────────────────────────────────────────────────────────────┐│
│  │ [任务: 全部 ▼] [级别: 全部 ▼] [🔍 搜索] [自动滚动☑] [清空] ││
│  └─────────────────────────────────────────────────────────────┘│
│                                                                 │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │ 23:00:01 [INFO ] [任务#1] 任务已创建                        ││
│  │ 23:00:02 [INFO ] [任务#1] 正在启动浏览器 1/5               ││
│  │ 23:00:03 [INFO ] [浏览器#1] 分配代理: US                   ││
│  │ 23:00:04 [INFO ] [浏览器#1] 创建 AdsPower Profile...           ││
│  │ 23:00:05 [INFO ] [浏览器#1] 启动浏览器...                   ││
│  │ 23:00:06 [DEBUG] [浏览器#1] WebSocket 连接: ws://127.0...   ││
│  │ 23:00:07 [INFO ] [浏览器#1] 浏览器已就绪                    ││
│  │ 23:00:08 [INFO ] [浏览器#1] 打开问卷链接...                 ││
│  │ 23:00:09 [WARNING] [浏览器#2] 代理连接超时，重试中...        ││
│  │ 23:00:10 [INFO ] [浏览器#2] 代理重连成功                    ││
│  │ 23:00:11 [INFO ] [浏览器#3] 浏览器已就绪                    ││
│  │ 23:00:12 [ERROR ] [浏览器#4] 启动失败: Profile 创建失败     ││
│  └─────────────────────────────────────────────────────────────┘│
│                                                                 │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │  共 1562 条日志  │  第 1/157 页  │        < 1 2 3 ... >      ││
│  └─────────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────────┘
```

**日志级别颜色：**
- DEBUG：灰色 `#999999`
- INFO：蓝色 `#1890ff`
- WARNING：橙色 `#fa8c16`
- ERROR：红色 `#f5222d`

### 4.7 系统配置页面

#### 4.7.1 布局结构

```
┌─────────────────────────────────────────────────────────────────┐
│  系统配置                                                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │  AdsPower Browser 配置                                         ││
│  ├─────────────────────────────────────────────────────────────┤│
│  │                                                             ││
│  │  API 地址                                                   ││
│  │  ┌─────────────────────────────────────────────────────────┐││
│  │  │ http://localhost:58888                                 │││
│  │  └─────────────────────────────────────────────────────────┘││
│  │                                                             ││
│  │  本地 API 地址                                              ││
│  │  ┌─────────────────────────────────────────────────────────┐││
│  │  │ ••••••••••••••••••••••                        [显示]   │││
│  │  └─────────────────────────────────────────────────────────┘││
│  │                                                             ││
│  │  [连接状态: 🟢 已连接]              [检查连接]               ││
│  │                                                             ││
│  └─────────────────────────────────────────────────────────────┘│
│                                                                 │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │  代理配置 (cliproxy)                              [添加]   ││
│  ├─────────────────────────────────────────────────────────────┤│
│  │                                                             ││
│  │  ┌───────────────────────────────────────────────────────┐ ││
│  │  │ 🇺🇸 美国  │ socks5 │ us.cliproxy.io:3010  │ [测试]  │ ││
│  │  │ 🇩🇪 德国  │ socks5 │ de.cliproxy.io:3010  │ [测试]  │ ││
│  │  │ 🇨🇳 中国  │ socks5 │ cn.cliproxy.io:3010  │ [测试]  │ ││
│  │  └───────────────────────────────────────────────────────┘ ││
│  │                                                             ││
│  │  [编辑全部代理]                                              ││
│  │                                                             ││
│  └─────────────────────────────────────────────────────────────┘│
│                                                                 │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │  VLM 配置 (阿里百炼)                                         ││
│  ├─────────────────────────────────────────────────────────────┤│
│  │                                                             ││
│  │  API 地址                                                   ││
│  │  ┌─────────────────────────────────────────────────────────┐││
│  │  │ https://dashscope.aliyuncs.com/compatible-mode/v1       ││
│  │  └─────────────────────────────────────────────────────────┘││
│  │                                                             ││
│  │  API Key                                                    ││
│  │  ┌─────────────────────────────────────────────────────────┐││
│  │  │ ••••••••••••••••••••••                        [显示]   │││
│  │  └─────────────────────────────────────────────────────────┘││
│  │                                                             ││
│  │  模型名称                                                   ││
│  │  ┌─────────────────────────────────────────────────────────┐││
│  │  │ qwen-vl-plus                                            ││
│  │  └─────────────────────────────────────────────────────────┘││
│  │                                                             ││
│  └─────────────────────────────────────────────────────────────┘│
│                                                                 │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │  应用设置                                                    ││
│  ├─────────────────────────────────────────────────────────────┤│
│  │                                                             ││
│  │  HTTP 服务端口                                               ││
│  │  ┌─────────────────────────────────────────────────────────┐││
│  │  │ 7898                                                    │││
│  │  └─────────────────────────────────────────────────────────┘││
│  │                                                             ││
│  │  日志级别                                                   ││
│  │  ┌─────────────────────────────────────────────────────────┐││
│  │  │ INFO                                               [▼]  ││
│  │  └─────────────────────────────────────────────────────────┘││
│  │                                                             ││
│  │  最大并发浏览器数                                             ││
│  │  ┌─────────────────────────────────────────────────────────┐││
│  │  │ [5] [- ] [+]                                           │││
│  │  └─────────────────────────────────────────────────────────┘││
│  │                                                             ││
│  └─────────────────────────────────────────────────────────────┘│
│                                                                 │
│                          [保存配置]                              │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## 六、交互流程

### 5.1 创建任务流程

```
用户点击"新建任务"
        │
        ▼
    弹出创建弹窗
        │
        ▼
填写表单 ─────────────────┐
│                        │
▼                        ▼
表单验证失败？          表单验证通过？
    │                        │
    ▼                        │
显示错误提示            关闭弹窗
    │                        │
    └────────────────┬───────┘
                     │
                     ▼
            调用 POST /api/v1/tasks
                     │
                     ▼
            返回任务创建成功
                     │
                     ▼
            自动跳转到任务详情页
                     │
                     ▼
            浏览器自动启动
                     │
                     ▼
            实时更新浏览器状态
```

### 5.2 浏览器启动流程（后端）

```
任务创建
    │
    ▼
┌───────────────────────────────────────┐
│           批量启动浏览器               │
│  (根据 count 数量，并发/顺序启动)       │
└───────────────────────────────────────┘
    │
    ├─── 并发模式：同时启动 N 个浏览器
    │         (N <= max_concurrent)
    │
    └─── 顺序模式：一个个启动
              (避免资源竞争)
    │
    ▼
┌───────────────────────────────────────┐
│           单个浏览器启动流程            │
└───────────────────────────────────────┘
    │
    ▼
1. 从代理配置获取代理信息
   根据任务国家获取对应代理配置
   │
   ▼
2. 调用 AdsPower API 启动浏览器环境
   POST http://localhost:50325/api/v1/group/open
   请求示例：
   {
     "user_id": "your_user_id",
     "group_id": "your_group_id",
     "fingerprint": {
       "language": "en-US",
       "timezone": "America/New_York"
     },
     "proxy": {
       "type": "socks5",
       "host": "us.cliproxy.io",
       "port": 3010,
       "login": "username",
       "password": "password"
     }
   }
   │
   ▼
3. 获取 ws_endpoint
   (从 AdsPower 启动响应中提取)
   │
   ▼
4. Playwright 接管
   playwright.chromium.connect_over_cdp(ws_endpoint)
   │
   ▼
5. 打开问卷 URL
   page.goto(task.url)
   │
   ▼
6. 更新数据库状态
   browsers.status = 'running'
   │
   ▼
7. 窗口关闭后清理
   (从 AdsPower 关闭浏览器后清理相关记录)
```

### 5.3 日志推送流程（SSE）

```
Python Backend                         Electron App
     │                                      │
     │ ◄─────── HTTP GET /logs/stream ──────│
     │                                      │
     │ ─────── SSE Connection Established ──►
     │                                      │
     │                                      │
     │ [产生日志]                            │
     │    │                                 │
     │    ▼                                 │
     │ 保存到 SQLite                         │
     │    │                                 │
     │    ▼                                 │
     │ ─────── SSE Event ──────────────────►│
     │    data: {log data}                  │
     │                                      │
     │                                      │
     │ [产生日志]                            │
     │    │                                 │
     │    ▼                                 │
     │ ─────── SSE Event ──────────────────►│
     │    data: {log data}                  │
     │                                      │
     ▼                                      ▼
```

---

## 七、组件设计

### 6.1 核心组件列表

| 组件名称 | 类型 | 说明 |
|----------|------|------|
| `AppLayout` | Layout | 应用主布局，包含导航和状态栏 |
| `TaskTable` | Table | 任务列表展示 |
| `TaskCreateModal` | Modal | 创建任务弹窗 |
| `TaskDetailPanel` | Panel | 任务详情面板 |
| `BrowserCard` | Card | 单个浏览器状态卡片 |
| `BrowserGrid` | Grid | 浏览器网格布局 |
| `ProfileCard` | Card | 用户画像卡片 |
| `ProfileForm` | Form | 画像编辑表单 |
| `CountrySelect` | Select | 国家选择器 |
| `LogViewer` | Component | 日志查看器 |
| `LogEntry` | Component | 单条日志 |
| `StatusBadge` | Badge | 状态徽章 |
| `StepperInput` | Input | 步进输入器 |
| `SettingsForm` | Form | 配置表单 |

### 6.2 状态管理（Zustand Store）

#### 6.2.1 Task Store

```typescript
interface TaskStore {
  // 状态
  tasks: Task[];
  currentTask: Task | null;
  loading: boolean;
  error: string | null;
  
  // 分页
  page: number;
  pageSize: number;
  total: number;
  
  // 操作
  fetchTasks: (params?: TaskQueryParams) => Promise<void>;
  fetchTaskById: (id: number) => Promise<void>;
  createTask: (data: CreateTaskInput) => Promise<Task>;
  cancelTask: (id: number) => Promise<void>;
  deleteTask: (id: number) => Promise<void>;
  
  // SSE 日志订阅
  subscribeToLogs: (taskId?: number) => void;
  unsubscribeFromLogs: () => void;
}
```

#### 6.2.2 Browser Store

```typescript
interface BrowserStore {
  // 状态
  browsers: Map<number, Browser>;  // browserId -> Browser
  screenshots: Map<number, string>;  // browserId -> screenshotUrl
  
  // 操作
  updateBrowser: (browser: Browser) => void;
  addBrowser: (browser: Browser) => void;
  removeBrowser: (browserId: number) => void;
  takeScreenshot: (browserId: number) => Promise<void>;
}
```

#### 6.2.3 Profile Store

```typescript
interface ProfileStore {
  profiles: Profile[];
  loading: boolean;
  
  fetchProfiles: () => Promise<void>;
  createProfile: (data: CreateProfileInput) => Promise<Profile>;
  updateProfile: (id: number, data: UpdateProfileInput) => Promise<Profile>;
  deleteProfile: (id: number) => Promise<void>;
}
```

#### 6.2.4 Settings Store

```typescript
interface SettingsStore {
  settings: AppSettings;
  adspowerStatus: 'connected' | 'disconnected' | 'checking';
  
  fetchSettings: () => Promise<void>;
  saveSettings: (settings: AppSettings) => Promise<void>;
  checkAdsPowerConnection: () => Promise<void>;
}
```

---

## 八、错误处理

### 7.1 前端错误处理策略

| 场景 | 处理方式 |
|------|----------|
| API 请求失败 | 显示错误提示，自动重试 3 次 |
| 任务创建失败 | 显示具体错误原因 |
| SSE 连接断开 | 自动重连，丢失的日志从轮询接口补充 |
| AdsPower Browser 未启动 | 引导用户启动 AdsPower Browser |

### 7.2 后端错误码定义

| 错误码 | 说明 | HTTP 状态码 |
|--------|------|-------------|
| `INVALID_URL` | 无效的 URL 格式 | 400 |
| `INVALID_COUNT` | 无效的浏览器数量 | 400 |
| `TASK_NOT_FOUND` | 任务不存在 | 404 |
| `PROFILE_NOT_FOUND` | 画像不存在 | 404 |
| `BROWSER_NOT_FOUND` | 浏览器不存在 | 404 |
| `ADSPOWER_CONNECTION_FAILED` | AdsPower Browser 连接失败 | 503 |
| `PROXY_NOT_CONFIGURED` | 代理未配置 | 400 |
| `BROWSER_LAUNCH_FAILED` | 浏览器启动失败 | 500 |
| `INTERNAL_ERROR` | 内部错误 | 500 |

### 7.3 重试策略

| 操作 | 重试次数 | 重试间隔 | 退避策略 |
|------|----------|----------|----------|
| AdsPower API 调用 | 3 | 2s, 5s, 10s | 指数退避 |
| 代理获取 | 3 | 1s, 2s, 5s | 线性退避 |
| 浏览器启动 | 2 | 5s, 10s | 固定间隔 |
| 页面加载 | 2 | 5s, 10s | 固定间隔 |

---

## 九、实时更新机制

### 8.1 Server-Sent Events (SSE)

后端推送事件类型：

```typescript
// 任务状态更新
interface TaskUpdateEvent {
  type: 'task_update';
  data: {
    task_id: number;
    status: TaskStatus;
  };
}

// 浏览器状态更新
interface BrowserUpdateEvent {
  type: 'browser_update';
  data: {
    task_id: number;
    browser_id: number;
    status: BrowserStatus;
  };
}

// 新日志
interface LogEvent {
  type: 'log';
  data: LogEntry;
}

// 系统状态
interface SystemEvent {
  type: 'system';
  data: {
    message: string;
    level: 'info' | 'warning' | 'error';
  };
}
```

### 8.2 前端订阅机制

```typescript
// 使用 EventSource 订阅 SSE
const eventSource = new EventSource('/api/v1/events');

// 监听任务更新
eventSource.addEventListener('task_update', (event) => {
  const data = JSON.parse(event.data);
  taskStore.updateTask(data);
});

// 监听浏览器更新
eventSource.addEventListener('browser_update', (event) => {
  const data = JSON.parse(event.data);
  browserStore.updateBrowser(data);
});

// 监听日志
eventSource.addEventListener('log', (event) => {
  const data = JSON.parse(event.data);
  logStore.addLog(data);
});
```

---

## 十、配置管理

### 9.1 配置文件结构

**配置文件位置：** `config/config.yaml`

```yaml
# AdsPower Browser 配置
adspower:
  api_url: "http://localhost:50325"
  user_id: ""  # AdsPower 用户 ID
  max_profiles: 20
  launch_timeout: 60  # 秒

# 代理配置 (cliproxy)
# 注意：代理账号密码从 cliproxy 后台获取后手动配置
proxy:
  enabled: true
  countries:
    - code: "US"
      protocol: "socks5"
      host: "us.cliproxy.io"
      port: 3010
      username: "ms3s1187407-region-US-sid-fd8sgJpL-t"
      password: "saduc9xx"
    - code: "DE"
      protocol: "socks5"
      host: "de.cliproxy.io"
      port: 3010
      username: "ms3s1187407-region-DE-sid-xxx-t"
      password: "xxxx"
    # 支持更多国家...
  timeout: 30
  retry_times: 3

# VLM 配置 (阿里百炼)
vlm:
  provider: "aliyun"
  api_url: "https://dashscope.aliyuncs.com/compatible-mode/v1"
  api_key: ""  # 需要用户填写
  model: "qwen-vl-plus"
  timeout: 60

# 应用配置
app:
  http_port: 7898
  log_level: "INFO"
  max_concurrent_browsers: 5
  browser_launch_delay: 2  # 浏览器启动间隔（秒）

# 数据库配置
database:
  path: "data/survey_assistant.db"
```

### 9.2 代理配置管理

用户可在 UI 中灵活配置代理，支持：

- 添加/编辑/删除代理配置
- 按国家配置多组代理
- 测试代理连接
- 查看代理使用状态

**代理配置界面设计：**

```
┌─────────────────────────────────────────────────────────────────┐
│  代理配置                                         [添加代理]    │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │ 国家      │ 协议  │ 主机           │ 端口 │ 状态   │ 操作  ││
│  ├─────────────────────────────────────────────────────────────┤│
│  │ 🇺🇸 美国  │ socks5│ us.cliproxy.io │ 3010 │ 可用   │编辑 删除││
│  │ 🇩🇪 德国  │ socks5│ de.cliproxy.io │ 3010 │ 可用   │编辑 删除││
│  │ 🇨🇳 中国  │ socks5│ cn.cliproxy.io │ 3010 │ 可用   │编辑 删除││
│  │ 🇬🇧 英国  │ socks5│ gb.cliproxy.io │ 3010 │ 待测试 │编辑 删除││
│  └─────────────────────────────────────────────────────────────┘│
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 9.3 配置加密

敏感配置（API Token、API Key 等）存储时加密：

```python
# 使用 Fernet 对称加密
from cryptography.fernet import Fernet

# 生成密钥（首次启动时）
key = Fernet.generate_key()
# 存储到系统密钥链或本地文件

# 加密
cipher = Fernet(key)
encrypted = cipher.encrypt(api_token.encode())

# 解密
decrypted = cipher.decrypt(encrypted).decode()
```

---

## 十一、验收标准（第一阶段）

### 10.1 功能验收

| 序号 | 功能点 | 验收标准 |
|------|--------|----------|
| 1 | 创建任务 | 能成功创建任务，数据库正确记录 |
| 2 | 任务列表 | 能正确展示所有任务，支持分页和筛选 |
| 3 | 浏览器启动 | 能成功启动指定数量的浏览器 |
| 4 | 代理配置 | 浏览器使用正确的代理国家 |
| 5 | 打开 URL | 浏览器自动打开指定问卷链接 |
| 6 | 浏览器状态 | 能实时显示浏览器运行状态 |
| 7 | 截图功能 | 能获取浏览器截图 |
| 8 | 关闭浏览器 | 能手动关闭指定浏览器 |
| 9 | 取消任务 | 能取消运行中的任务 |
| 10 | 日志查看 | 能实时查看操作日志 |

### 10.2 性能验收

| 指标 | 标准 |
|------|------|
| 5 个浏览器并发启动 | < 120 秒 |
| API 响应时间 | < 500ms |
| 页面加载时间 | < 2 秒 |
| 内存占用（5 浏览器） | < 2GB |

### 10.3 稳定性验收

| 场景 | 预期行为 |
|------|----------|
| AdsPower Browser 未启动 | 提示用户并引导启动 |
| 代理未配置 | 阻止任务创建，提示配置代理 |
| 代理连接失败 | 自动重试，失败后标记代理并提示 |
| 浏览器崩溃 | 记录错误状态，允许手动重试 |
| 网络断开 | 提示用户，尝试自动恢复 |

---

## 十二、Windows 打包发布

### 11.1 打包工具

使用 `electron-builder` 进行 Windows 打包：

```bash
# 安装依赖
npm install --save-dev electron-builder

# 打包命令
npm run build:win
```

### 11.2 打包配置

**`electron-builder.yml`：**

```yaml
appId: com.surveyassistant.app
productName: Survey Assistant
copyright: Copyright © 2026

directories:
  output: dist
  buildResources: build

files:
  - dist-electron/**/*
  - dist-python/**/*
  - "!node_modules/**/*"

win:
  target:
    - target: nsis
      arch:
        - x64
  artifactName: "${productName}-Setup-${version}.${ext}"

nsis:
  oneClick: false
  perMachine: false
  allowToChangeInstallationDirectory: true
  createDesktopShortcut: true
  createStartMenuShortcut: true
  shortcutName: Survey Assistant

extraResources:
  - from: python/
    to: python/
    filter:
      - "**/*"
```

### 11.3 安装包输出

打包完成后生成：
- `Survey-Assistant-Setup-1.0.0.exe` - Windows 安装包
- `Survey-Assistant-Setup-1.0.0.exe.blockmap` - 更新块映射

### 11.4 自动更新配置（可选）

```yaml
publish:
  provider: generic
  url: https://your-update-server.com/releases/
```

### 11.5 发布流程

1. 开发完成并测试通过
2. 更新版本号 `package.json` 中的 `version`
3. 执行 `npm run build:win`
4. 上传安装包到发布服务器
5. 用户下载安装包或自动更新

---

## 十三、后续阶段规划（参考）

### 第二阶段：Playwright 接管

- 实现 Playwright 通过 CDP 连接 AdsPower Browser
- 支持页面截图、DOM 解析、元素操作
- 建立基础的自动化控制能力

### 第三阶段：VLM 集成

- 集成阿里百炼 VLM API
- 实现问卷页面截图 + DOM 分析
- 生成结构化问卷数据

### 第四阶段：AI 答题

- 根据用户画像生成答案
- 自动填写问卷
- 自动提交

### 第五阶段：行为模拟

- 鼠标轨迹模拟
- 阅读时间模拟
- 滚动行为模拟
- 风控规避策略

---

## 附录

### A. 支持的国家列表

| 代码 | 名称 | 旗帜 |
|------|------|------|
| US | 美国 | 🇺🇸 |
| DE | 德国 | 🇩🇪 |
| CN | 中国 | 🇨🇳 |
| GB | 英国 | 🇬🇧 |
| JP | 日本 | 🇯🇵 |
| KR | 韩国 | 🇰🇷 |
| FR | 法国 | 🇫🇷 |
| CA | 加拿大 | 🇨🇦 |
| AU | 澳大利亚 | 🇦🇺 |
| BR | 巴西 | 🇧🇷 |
| IN | 印度 | 🇮🇳 |
| IT | 意大利 | 🇮🇹 |
| ES | 西班牙 | 🇪🇸 |
| MX | 墨西哥 | 🇲🇽 |
| NL | 荷兰 | 🇳🇱 |
| PL | 波兰 | 🇵🇱 |
| SE | 瑞典 | 🇸🇪 |
| CH | 瑞士 | 🇨🇭 |
| TR | 土耳其 | 🇹🇷 |
| RU | 俄罗斯 | 🇷🇺 |

### B. 术语表

| 术语 | 说明 |
|------|------|
| Profile | AdsPower Browser 的浏览器配置文件 |
| CDP | Chrome DevTools Protocol，浏览器调试协议 |
| SSE | Server-Sent Events，服务器推送事件 |
| WS Endpoint | WebSocket 端点，用于 CDP 连接 |
| 画像 | 用户画像，用于生成符合特定人群特征的答案 |
