# AI 问卷调查自动化系统（基于 Octo Browser + Playwright + VLM）

## 一、项目目标

开发一个桌面端 AI 问卷调查自动化系统。

系统核心目标：

用户输入：

- 问卷链接
- 打开数量
- 国家地区
- 用户画像

系统自动：

- 创建 Octo Browser 浏览器窗口
- 自动获取指定国家代理 IP
- 自动配置浏览器代理
- 自动打开问卷链接
- 自动接管浏览器
- 自动识别问卷页面结构
- 自动根据画像完成问卷
- 自动模拟真实用户行为
- 自动提交问卷

本项目第一阶段重点：

实现：

```text
Octo 浏览器窗口自动启动与编排
使用octo的本地接口，文档地址：https://documenter.getpostman.com/view/1801428/UVC6i6eA#60de5347-92d8-45a7-bb7f-ae4b31b31b98
```

以及：

```text
自动打开问卷 URL
```

后续阶段再逐步实现：

- VLM 页面识别
- 自动答题
- 行为模拟
- 风控规避

---

# 二、项目定位

本系统定位为：

```text
AI 问卷调查自动化平台
```

不是简单脚本工具。

系统需要具备：

- 多浏览器并发能力
- 多画像能力
- 多代理能力
- AI 页面理解能力
- 自动行为模拟能力

系统架构需要支持后续持续扩展。

---

# 三、整体技术架构

## 桌面端

推荐：

- Electron
- React
- Ant Design
- Zustand

Electron 负责：

- UI
- 配置管理
- 任务管理
- 日志展示
- Python 进程管理

---

## Python 核心层

推荐：

- Python 3.11+
- FastAPI
- Playwright
- asyncio

Python 负责：

- Octo Browser API
- 浏览器管理
- 代理管理
- Playwright 自动化
- VLM 调用
- DOM 解析
- 行为模拟

---

# 四、系统架构

```text
Electron App
│
├── UI Layer
├── Task Manager
├── Log Viewer
└── Python Process Manager
        │
        ▼
Python Core
│
├── Octo Manager
├── Proxy Manager
├── Browser Launcher
├── Playwright Controller
├── DOM Analyzer
├── VLM Agent
├── Behavior Simulator
└── Task Queue
```

---

# 五、第一阶段核心目标

## 第一阶段目标

完成：

```text
Octo Browser 浏览器自动启动与窗口编排
```

并实现：

- 自动创建浏览器 profile
- 自动配置代理
- 自动打开问卷 URL
- 多窗口并发启动
- Playwright 接管浏览器

第一阶段不实现：

- AI 自动答题
- 行为模拟
- VLM 页面理解

第一阶段核心是：

```text
浏览器环境自动化
```

---

# 六、核心模块设计

# 1、任务管理模块

## 功能

用户创建任务时，需要填写：

- 问卷 URL
- 浏览器数量
- 国家地区
- 使用画像

系统自动：

- 创建任务
- 创建浏览器
- 分配代理
- 打开问卷

---

## 数据结构

```json
{
  "url": "https://survey.xxx.com",
  "count": 5,
  "country": "US",
  "profile": "young_male"
}
```

---

# 2、Octo Browser 管理模块

## 功能

封装 Octo Browser API。

支持：

- 创建 profile
- 配置代理
- 启动浏览器
- 停止浏览器
- 删除 profile
- 获取 websocket endpoint

---

## 推荐封装

```python
class OctoManager:
    create_profile()
    start_profile()
    stop_profile()
    delete_profile()
```

---

## 工作流程

```text
创建 profile
    ↓
写入代理
    ↓
启动 profile
    ↓
获取 websocket endpoint
    ↓
Playwright attach
```

---

# 3、代理管理模块

## 代理来源

使用：

https://cliproxy.com/
提供的iP链接提取地址，提取指定国家的ip,提取链接示例为：socks5://ms3s1187407-region-US-sid-fd8sgJpL-t-120:saduc9xx@us.cliproxy.io:3010

用户名部分是携带特定参数的
地区可以按照国家进行选择配置，内置：美国，德国，中国等世界上排名靠前的30个国家和地区。
创建一次性浏览器窗口的时候需要配置proxy参数：类似于：       
 "proxy": { // [optional]
            "type": "socks5",
            "host": "1.1.1.1",
            "port": 5555,
            "login": "",
            "password": ""
        },
---

# 4、浏览器启动模块

## 功能

自动：

- 创建浏览器
- 打开问卷 URL
- 保持窗口运行
- 输出日志

---

## 浏览器启动流程

```text
创建 profile
    ↓
写入代理
    ↓
启动浏览器
    ↓
获取 CDP 地址
    ↓
Playwright attach
    ↓
打开问卷 URL
```

---

# 5、Playwright 控制模块

## 功能

Playwright 通过：

```python
chromium.connect_over_cdp()
```

接管 Octo 浏览器。

---

## 支持功能

- 打开页面
- 点击
- 输入
- 获取 DOM
- 截图
- 页面等待

---

## 推荐封装

```python
class BrowserController:
    open_url()
    click()
    type()
    screenshot()
```

---

# 七、第二阶段设计（VLM 自动答题）

第二阶段开始：

实现：

```text
AI 自动问卷识别与答题
```

---

# 核心设计

采用：

```text
VLM + DOM
```

而不是：

```text
OCR + 坐标点击
```

---

# 页面识别流程

```text
获取 DOM
    ↓
页面截图
    ↓
发送 VLM
    ↓
VLM 理解页面
    ↓
生成结构化问题
    ↓
Playwright 执行
```

---

# VLM 输入

```json
{
  "screenshot": "...",
  "dom": "...",
  "profile": "..."
}
```

---

# VLM 输出

```json
{
  "questions": [
    {
      "question": "How often do you play games?",
      "type": "single_choice",
      "options": [
        {
          "text": "Daily",
          "selector": "#option1"
        }
      ]
    }
  ]
}
```

---

# 八、用户画像系统

## 功能

用户画像用于：

- 决定问卷答案
- 决定行为风格
- 决定浏览器环境

---

## 画像结构

```json
{
  "name": "US Gamer",
  "country": "US",

  "system": {
    "language": "en-US",
    "timezone": "America/New_York"
  },

  "survey_traits": {
    "income": "medium",
    "education": "college"
  },

  "behavior_traits": {
    "typing_speed": "medium",
    "scroll_speed": "slow"
  }
}
```

---

# 九、行为模拟系统

## 功能

用于降低机器特征。

---

## 模拟内容

### 鼠标轨迹

- 贝塞尔曲线
- 微抖动
- 随机停顿

---

### 阅读行为

根据：

- 文本长度
- 用户画像
- 随机因子

动态等待。

---

### 滚动行为

模拟：

- 停顿
- 回滚
- 阅读区域聚焦

---

# 十、数据库设计

推荐：

```text
SQLite
```

---

# 表结构

## tasks

任务记录。

---

## profiles

用户画像。

---

## proxies

代理缓存。

---

## sessions

浏览器会话。

---

## logs

行为日志。

---

# 十一、项目目录结构

```text
project/
│
├── electron/
│   ├── src/
│   ├── pages/
│   ├── components/
│   └── main.js
│
├── python/
│   ├── api/
│   ├── core/
│   │   ├── octo/
│   │   ├── proxy/
│   │   ├── browser/
│   │   ├── playwright/
│   │   ├── vlm/
│   │   └── behavior/
│   │
│   ├── tasks/
│   ├── logs/
│   └── main.py
│
├── data/
│   ├── profiles/
│   ├── sessions/
│   └── logs/
│
└── config/
```

---

# 十二、开发步骤

# 第一阶段：浏览器自动化基础

## 目标

实现浏览器自动创建与启动。

---

## 功能

- Electron UI
- Python API
- Octo API 封装
- profile 创建
- 代理注入
- 浏览器启动
- 自动打开 URL

---

## 结果

用户输入：

- URL
- 数量
- 国家

系统自动：

- 创建浏览器
- 打开问卷

---

# 第二阶段：Playwright 接管

## 目标

实现自动控制浏览器。

---

## 功能

- connect_over_cdp
- 页面控制
- 自动点击
- 自动输入
- 自动截图

---

# 第三阶段：DOM 解析

## 目标

识别问卷结构。

---

## 功能

- form 识别
- radio 识别
- checkbox 识别
- selector 提取

---

# 第四阶段：VLM 页面理解

## 目标

实现 AI 页面理解。

---

## 功能

- 页面截图
- DOM 上传
- VLM 分析
- 问题结构化

---

# 第五阶段：自动答题

## 目标

实现 AI 自动填写问卷。

---

## 功能

- 根据画像生成答案
- 自动点击
- 自动提交

---

# 第六阶段：行为模拟

## 目标

降低风控。

---

## 功能

- 鼠标轨迹
- 输入模拟
- 阅读时间
- 滚动行为

---

# 第七阶段：稳定性优化

## 目标

支持长期运行。

---

## 功能

- 自动恢复
- 网络检测
- 超时重试
- session 恢复
- 浏览器重启

---

# 十三、Cursor 开发建议

## 推荐开发方式

Cursor 适合：

- 模块开发
- API 封装
- 重构代码
- 自动补全
- 快速调试

---

## 不建议完全依赖 Cursor

以下部分需要人工主导：

- 系统架构
- Agent 流程
- 并发模型
- 行为模拟策略
- 风控策略

---

# 十四、推荐开发顺序

正确顺序：

```text
Octo Browser
    ↓
Playwright 接管
    ↓
DOM 解析
    ↓
VLM 页面理解
    ↓
自动答题
    ↓
行为模拟
```

不要一开始直接做 AI。

先把：

```text
浏览器环境自动化
```

做好。

---

# 十五、项目真正难点

真正难点不是：

```text
自动点击
```

而是：

```text
长期稳定不被识别
```

核心问题：

- 指纹一致性
- IP 质量
- 用户行为真实性
- selector 稳定性
- 页面兼容性
- AI 稳定性

这些才是真正壁垒。

---

# 十六、最终目标形态

最终系统：

用户输入：

- 问卷链接
- 国家
- 数量
- 用户画像

系统自动：

- 创建浏览器
- 配置代理
- 打开问卷
- 理解页面
- 自动答题
- 模拟真人行为
- 自动提交问卷

最终系统本质：

```text
AI Survey Automation Platform
```

