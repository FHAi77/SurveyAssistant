# Survey Assistant

AI 问卷调查自动化平台 - 基于 Octo Browser + Playwright + VLM

## 项目概述

Survey Assistant 是一个桌面端 AI 问卷调查自动化系统，可以帮助用户自动化完成问卷调查任务。

### 核心功能

- **多浏览器并发管理**: 使用 Octo Browser 同时管理多个浏览器实例
- **智能代理配置**: 自动配置不同国家的代理 IP
- **Playwright 自动化**: 通过 CDP 协议接管浏览器进行自动化操作
- **AI 页面理解**: 集成 VLM 进行问卷页面分析和理解
- **用户画像系统**: 支持配置不同的用户画像以生成合适的答案

## 技术架构

```
Electron App
│
├── UI Layer (React + Ant Design)
├── Task Manager
├── Log Viewer
└── Python Process Manager
        │
        ▼
Python Core
│
├── FastAPI (REST API)
├── SQLite (Database)
├── Octo Manager
├── Proxy Manager
├── Browser Launcher
├── Playwright Controller
└── VLM Agent
```

## 项目结构

```
SurveyAssistant/
├── electron/              # Electron 前端应用
│   ├── src/
│   │   ├── main.js       # Electron 主进程
│   │   └── preload.js     # 预加载脚本
│   ├── public/
│   │   ├── index.html     # 主页面
│   │   └── app.js         # 前端应用逻辑
│   └── package.json
│
├── python/                # Python 后端服务
│   ├── main.py           # FastAPI 入口
│   ├── api/              # API 路由
│   │   ├── tasks.py
│   │   ├── browsers.py
│   │   ├── profiles.py
│   │   ├── logs.py
│   │   └── settings.py
│   ├── core/             # 核心模块
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── models.py
│   │   ├── octo/         # Octo Browser 封装
│   │   ├── browser/      # 浏览器管理
│   │   └── vlm/         # VLM 集成
│   ├── schemas/          # Pydantic 模型
│   └── requirements.txt

├── data/                 # 数据目录
│   └── survey_assistant.db
│
└── docs/                 # 文档
    ├── PRD.md
    └── UI-Functional-Design.md
```

## 环境要求

- Python 3.11+
- Node.js 18+
- Octo Browser (本地已安装)
- Windows 10/11

## 安装步骤

### 1. 克隆项目

```bash
git clone <repository-url>
cd SurveyAssistant
```

### 2. 安装 Python 依赖

```bash
cd python
pip install -r requirements.txt
playwright install chromium
```

### 3. 安装 Node.js 依赖

```bash
cd electron
npm install
```

### 4. 配置

复制配置文件模板并填写您的配置：

```bash
cp config/.env.example config/.env
```

编辑 `config/config.yaml` 配置代理信息：

```yaml
proxy:
  enabled: true
  countries:
    - code: "US"
      protocol: "socks5"
      host: "us.cliproxy.io"
      port: 3010
      username: "your-username"
      password: "your-password"
```

### 5. 启动 Octo Browser

确保 Octo Browser 已启动并运行在 `http://localhost:58888`

### 6. 运行应用

#### 方式一：独立运行

**启动 Python 后端：**
```bash
cd python
python main.py
```

**启动 Electron 前端：**
```bash
cd electron
npm run dev
```

#### 方式二：通过 Electron 运行（推荐）

```bash
cd electron
npm run dev
```

Electron 会自动启动 Python 后端进程。

## API 接口

服务启动后访问: http://localhost:7898

### 端点列表

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/v1/health | 健康检查 |
| GET | /api/v1/countries | 支持的国家列表 |
| POST | /api/v1/tasks | 创建任务 |
| GET | /api/v1/tasks | 获取任务列表 |
| GET | /api/v1/tasks/{id} | 获取任务详情 |
| POST | /api/v1/tasks/{id}/cancel | 取消任务 |
| DELETE | /api/v1/tasks/{id} | 删除任务 |
| GET | /api/v1/profiles | 获取画像列表 |
| POST | /api/v1/profiles | 创建画像 |
| GET | /api/v1/browsers/launch | 启动浏览器 |
| POST | /api/v1/browsers/{id}/close | 关闭浏览器 |
| GET | /api/v1/logs | 获取日志 |
| GET | /api/v1/logs/stream | 日志流 (SSE) |

详见 API 文档: http://localhost:7898/docs

## 开发

### 项目启动（开发模式）

```bash
# Terminal 1: 启动 Python 后端
cd python
python main.py

# Terminal 2: 启动 Electron
cd electron
npm run dev
```

### 构建 Windows 安装包

```bash
cd electron
npm run build:win
```

构建完成后，安装包位于 `electron/dist/` 目录。

## 配置说明

### Octo Browser

Octo Browser 需要在本地安装并启动。API 地址默认: `http://localhost:58888`

### 代理配置

系统使用 cliproxy 提供的代理服务。从 cliproxy 后台获取代理账号密码后，配置到 `config.yaml` 中。

### VLM 配置

如需使用 AI 自动答题功能，需要配置阿里百炼 API：

1. 获取阿里百炼 API Key
2. 填写到 `config.yaml` 的 `vlm.api_key` 字段
3. 模型名称默认为 `qwen-vl-plus`

## 常见问题

### Octo Browser 连接失败

1. 确保 Octo Browser 已安装并启动
2. 检查 API 地址配置是否正确
3. 查看 Octo Browser 日志

### 代理连接超时

1. 检查代理账号是否有效
2. 确认代理配置信息正确
3. 检查网络连接

### Python 进程无法启动

1. 确认 Python 版本 >= 3.11
2. 检查依赖是否安装完整
3. 查看日志输出

## 许可证

MIT License

## 联系方式

如有问题，请提交 Issue。
