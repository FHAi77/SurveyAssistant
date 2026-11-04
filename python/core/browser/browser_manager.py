# -*- coding: utf-8 -*-
"""
全局浏览器配置与 provider 管理。

为"全局单浏览器模式"提供统一配置读写、连接测试、切换保护与
provider 路由入口。当前优先兼容 AdsPower，并预留 Octo one-time 扩展位。
"""
import aiohttp
import aiosqlite
import asyncio
import json
import random
import string
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse


def randomize_proxy_username(username: str) -> str:
    """
    处理特定格式的代理用户名，将 -sid- 和 -t- 之间的部分替换为等长随机字符串。
    
    格式示例: ms3s1187407-region-US-st-Alabama-city-Montgomery-sid-H7YKJV05-t-50
              在发起代理前，将 -sid- 之后、-t- 之前的 H7YKJV05 替换为等长随机字符串
    
    Args:
        username: 原始代理用户名
        
    Returns:
        处理后的用户名，如果格式不匹配则返回原始用户名
    """
    if not username or '-sid-' not in username:
        return username
    
    # 查找 -sid- 和 -t- 的位置
    sid_index = username.find('-sid-')
    t_index = username.find('-t-', sid_index)
    
    if sid_index == -1 or t_index == -1:
        return username
    
    # 提取需要替换的部分
    start = sid_index + 5  # 跳过 "-sid-"
    end = t_index
    
    if start >= end:
        return username
    
    # 生成等长的随机字符串（包含大小写字母和数字）
    length = end - start
    random_str = ''.join(random.choices(string.ascii_letters + string.digits, k=length))
    
    # 替换
    new_username = username[:start] + random_str + username[end:]
    
    return new_username

from loguru import logger
from core.adspower.manager import adspower_manager, DESKTOP_SCREEN_WIDTH, DESKTOP_SCREEN_HEIGHT
from core.browser.octo_client import OctoClient
from core.database import db_path


SUPPORTED_BROWSER_PROVIDERS = {"adspower", "octo_one_time"}

DEFAULT_ACTIVE_BROWSER_CONFIG = {
    "provider": "adspower",
    "enabled": True,
    "connection_config": {
        "api_url": "http://localhost:50325",
        "api_key": "",
        "launch_timeout": 120,
    },
    "default_launch_config": {
        "delete_cache": True,
        "debug_port": True,   # Octo 需要
        "timeout": 60,
        "desktop_width_ratio": 66.7,   # 窗口宽度比例(%)，基于 1920x1080
        "desktop_height_ratio": 80,    # 窗口高度比例(%)，基于 1920x1080
    },
    "last_healthcheck_status": "unknown",
    "last_healthcheck_message": "未检查",
    "last_healthcheck_at": None,
    "updated_at": None,
}


# ── 统一数据结构 ──────────────────────────────────────────────────────────────

@dataclass
class ProxyConfig:
    """统一代理参数对象。任务级参数经过 resolve 后存于此结构，供各 provider 消费。"""
    proxy_id: Optional[int] = None
    protocol: str = ""
    host: str = ""
    port: str = ""
    username: str = ""
    password: str = ""
    adspower_proxy_id: str = ""
    proxy_soft: str = "other"  # AdsPower 代理软件类型，使用 user_proxy_config 方式

    def to_dict(self) -> Dict[str, Any]:
        return {
            "proxy_id": self.proxy_id,
            "protocol": self.protocol,
            "host": self.host,
            "port": self.port,
            "username": self.username,
            "password": self.password,
            "adspower_proxy_id": self.adspower_proxy_id,
            "proxy_soft": self.proxy_soft,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "ProxyConfig":
        return cls(
            proxy_id=d.get("proxy_id"),
            protocol=d.get("protocol") or "",
            host=d.get("host") or "",
            port=str(d.get("port") or ""),
            username=d.get("username") or "",
            password=d.get("password") or "",
            adspower_proxy_id=d.get("adspower_proxy_id") or "",
            proxy_soft=d.get("proxy_soft") or "other",
        )


@dataclass
class LaunchRequest:
    """启动请求的统一结构。BrowserManager 组装后交由对应 provider 执行。"""
    browser_id: int
    task_id: int
    country: str = "US"
    os_type: str = ""
    task_url: str = ""
    proxy_config: ProxyConfig = field(default_factory=ProxyConfig)
    default_launch_config: Dict[str, Any] = field(default_factory=dict)
    # AdsPower 专用（Octo 不使用）
    profile_id: str = ""
    profile_name: str = ""
    # 快照用
    provider: str = "adspower"


@dataclass
class LaunchResult:
    """启动结果的统一返回结构。"""
    ok: bool
    browser_id: int
    profile_id: str = ""
    status: str = ""
    ws_endpoint: str = ""
    debug_port: str = ""
    error_message: str = ""
    provider: str = "adspower"
    provider_response: Dict[str, Any] = field(default_factory=dict)
    proxy_snapshot: Dict[str, Any] = field(default_factory=dict)
    fingerprint_snapshot: Dict[str, Any] = field(default_factory=dict)
    provider_config_snapshot: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "browser_id": self.browser_id,
            "profile_id": self.profile_id,
            "status": self.status,
            "ws_endpoint": self.ws_endpoint,
            "debug_port": self.debug_port,
            "error_message": self.error_message,
            "provider": self.provider,
        }


@dataclass
class BrowserSession:
    """运行中的浏览器会话。"""
    browser_id: int
    task_id: int
    provider: str
    profile_id: str
    session_id: str = ""
    ws_endpoint: str = ""
    debug_port: str = ""
    status: str = "running"


# ── 数据库读写 ────────────────────────────────────────────────────────────────

async def _get_settings_connection() -> aiosqlite.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = await aiosqlite.connect(db_path)
    conn.row_factory = aiosqlite.Row
    await conn.execute("PRAGMA busy_timeout=10000")
    # journal_mode 是数据库文件的持久属性（database.py 初始化时已设置），
    # 每次连接重复执行会在其它连接已打开时阻塞约 5s（sqlite 连接超时），
    # 直接拖慢窗口启动/关闭。这里不再重复设置。
    await conn.execute(
        """
        CREATE TABLE IF NOT EXISTS app_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    await conn.commit()
    return conn


async def _get_setting(conn: aiosqlite.Connection, key: str) -> Any:
    async with conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)) as cursor:
        row = await cursor.fetchone()
        if not row:
            return None
        try:
            return json.loads(row["value"])
        except json.JSONDecodeError:
            return row["value"]


async def _set_setting(conn: aiosqlite.Connection, key: str, value: Any) -> None:
    await conn.execute(
        """
        INSERT OR REPLACE INTO app_settings (key, value, updated_at)
        VALUES (?, ?, datetime('now'))
        """,
        (key, json.dumps(value, ensure_ascii=False)),
    )


def _normalize_adspower_connection_config(config: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    current = (config or {}).copy()
    return {
        "api_url": current.get("api_url") or "http://localhost:50325",
        "api_key": current.get("api_key") or "",
        "launch_timeout": int(current.get("launch_timeout") or 120),
    }


def _normalize_octo_connection_config(config: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    current = (config or {}).copy()
    return {
        "api_url": current.get("api_url") or "http://localhost:58888",
        "launch_timeout": int(current.get("launch_timeout") or 60),
    }


def _normalize_connection_config(provider: str, config: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """按 provider 类型分别规范化 connection_config，避免跨 provider 字段污染。"""
    if provider == "octo_one_time":
        return _normalize_octo_connection_config(config)
    return _normalize_adspower_connection_config(config)


def _normalize_launch_defaults(config: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    current = config or {}
    return {
        "headless": bool(current.get("headless", False)),
        "delete_cache": bool(current.get("delete_cache", True)),
        "debug_port": bool(current.get("debug_port", True)),   # Octo 需要
        "timeout": int(current.get("timeout", 60)),             # Octo 需要
        "start_page": current.get("start_page") or "https://ipinfo.io/json",  # Octo 启动页 URL，默认检测 IP
        "webrtc_mode": "disabled" if current.get("webrtc_mode") == "disabled" else "ip",
        "desktop_width_ratio": min(max(float(current.get("desktop_width_ratio") or 66.7), 50.0), 90.0),
        "desktop_height_ratio": min(max(float(current.get("desktop_height_ratio") or 80), 50.0), 80.0),
    }


def _get_host_dpi_scale() -> float:
    """
    宿主机 DPI 缩放（125% → 1.25）。

    AdsPower 的 screen_resolution 是物理像素，而 Chrome 的 --window-size 用 DIP
    （受系统缩放影响），不换算会让窗口高度贴近甚至超出可用屏幕高度。
    """
    # DPI-unaware 进程调用 GetDpiForSystem 会固定返回 96，优先读注册表实际缩放
    try:
        import winreg
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, r"Control Panel\Desktop\WindowMetrics"
        ) as key:
            dpi, _ = winreg.QueryValueEx(key, "AppliedDPI")
        if dpi:
            return float(dpi) / 96.0
    except Exception:
        pass
    try:
        import ctypes
        dpi = int(ctypes.windll.user32.GetDpiForSystem())
        if dpi > 0:
            return dpi / 96.0
    except Exception:
        pass
    return 1.0


def _calculate_window_size(launch_config: Dict[str, Any]) -> tuple:
    """
    按指纹中声明的虚拟分辨率（1920x1080）计算浏览器窗口大小。

    不再使用宿主显示器尺寸：宿主分辨率不同会让同一任务在不同机器上
    得到完全不同的窗口/视口尺寸，与指纹里的 screen_resolution 对不上。

    参数:
        launch_config: 启动配置，包含 desktop_width_ratio, desktop_height_ratio

    返回:
        (width, height) 元组，单位为 DIP
    """
    try:
        width_ratio = float(launch_config.get("desktop_width_ratio") or 66.7)
    except (TypeError, ValueError):
        width_ratio = 66.7
    try:
        height_ratio = float(launch_config.get("desktop_height_ratio") or 80)
    except (TypeError, ValueError):
        height_ratio = 80

    # 限制在合理区间，避免窗口宽/高贴近屏幕边缘导致视口尺寸异常
    width_ratio = min(max(width_ratio, 50.0), 90.0)
    height_ratio = min(max(height_ratio, 50.0), 80.0)

    scale = _get_host_dpi_scale()
    return (
        max(800, int(DESKTOP_SCREEN_WIDTH * width_ratio / 100 / scale)),
        max(600, int(DESKTOP_SCREEN_HEIGHT * height_ratio / 100 / scale)),
    )


def _build_config_payload(
    provider: str,
    connection_config: Optional[Dict[str, Any]] = None,
    default_launch_config: Optional[Dict[str, Any]] = None,
    health_status: str = "unknown",
    health_message: str = "未检查",
    health_at: Optional[str] = None,
    updated_at: Optional[str] = None,
) -> Dict[str, Any]:
    data = deepcopy(DEFAULT_ACTIVE_BROWSER_CONFIG)
    data["provider"] = provider
    data["connection_config"] = _normalize_connection_config(provider, connection_config)
    data["default_launch_config"] = _normalize_launch_defaults(default_launch_config)
    data["last_healthcheck_status"] = health_status
    data["last_healthcheck_message"] = health_message
    data["last_healthcheck_at"] = health_at
    data["updated_at"] = updated_at
    return data


async def ensure_active_browser_settings() -> Dict[str, Any]:
    conn = await _get_settings_connection()
    try:
        provider = await _get_setting(conn, "active_browser_provider")
        connection_config = await _get_setting(conn, "active_browser_connection_config")
        default_launch_config = await _get_setting(conn, "active_browser_launch_defaults")
        health_status = await _get_setting(conn, "browser_last_health_status")
        health_message = await _get_setting(conn, "browser_last_health_message")
        health_at = await _get_setting(conn, "browser_last_healthcheck_at")
        updated_at = await _get_setting(conn, "browser_updated_at")

        if not provider:
            legacy_adspower = await _get_setting(conn, "adspower") or {}
            payload = _build_config_payload(
                provider="adspower",
                connection_config=legacy_adspower,
                default_launch_config=None,
                health_status=health_status or "unknown",
                health_message=health_message or "未检查",
                health_at=health_at,
                updated_at=updated_at,
            )
            await save_active_browser_settings(payload, conn=conn)
            return payload

        return _build_config_payload(
            provider=provider,
            connection_config=connection_config,
            default_launch_config=default_launch_config,
            health_status=health_status or "unknown",
            health_message=health_message or "未检查",
            health_at=health_at,
            updated_at=updated_at,
        )
    finally:
        await conn.close()


async def get_active_browser_config() -> Dict[str, Any]:
    return await ensure_active_browser_settings()


async def save_active_browser_settings(
    config: Dict[str, Any],
    conn: Optional[aiosqlite.Connection] = None,
) -> Dict[str, Any]:
    owns_conn = conn is None
    connection = conn or await _get_settings_connection()
    try:
        payload = _build_config_payload(
            provider=config.get("provider") or "adspower",
            connection_config=config.get("connection_config"),
            default_launch_config=config.get("default_launch_config"),
            health_status=config.get("last_healthcheck_status") or "unknown",
            health_message=config.get("last_healthcheck_message") or "未检查",
            health_at=config.get("last_healthcheck_at"),
            updated_at=config.get("updated_at"),
        )
        await _set_setting(connection, "active_browser_provider", payload["provider"])
        await _set_setting(connection, "active_browser_connection_config", payload["connection_config"])
        await _set_setting(connection, "active_browser_launch_defaults", payload["default_launch_config"])
        await _set_setting(connection, "browser_last_health_status", payload["last_healthcheck_status"])
        await _set_setting(connection, "browser_last_health_message", payload["last_healthcheck_message"])
        await _set_setting(connection, "browser_last_healthcheck_at", payload["last_healthcheck_at"])
        await _set_setting(connection, "browser_updated_at", payload["updated_at"])
        await connection.commit()
        return payload
    finally:
        if owns_conn:
            await connection.close()


async def has_running_browsers() -> bool:
    conn = await aiosqlite.connect(db_path)
    # journal_mode 为持久属性，无需每次连接重复设置（见 _get_settings_connection）
    await conn.execute("PRAGMA busy_timeout=10000")
    try:
        async with conn.execute(
            "SELECT COUNT(*) FROM browsers WHERE status = 'running' OR automation_status IN ('running', 'paused', 'waiting_human')"
        ) as cursor:
            row = await cursor.fetchone()
            return bool(row and row[0] > 0)
    finally:
        await conn.close()


# ── Provider 层 ───────────────────────────────────────────────────────────────

class BrowserProviderError(Exception):
    """统一 browser provider 相关异常。"""

class AdsPowerProvider:
    """AdsPower 实现：对内复用现有稳定逻辑，对外暴露统一 launch/stop 接口。"""

    provider = "adspower"

    async def health_check(self, connection_config: Dict[str, Any]) -> Dict[str, Any]:
        api_url = (connection_config or {}).get("api_url") or "http://localhost:50325"
        api_key = (connection_config or {}).get("api_key") or ""
        launch_timeout = int((connection_config or {}).get("launch_timeout") or 120)
        adspower_manager.client.configure(api_url=api_url, api_key=api_key, timeout=launch_timeout)
        connected = await adspower_manager.health_check()
        return {
            "ok": bool(connected),
            "provider": self.provider,
            "message": "连接成功" if connected else "连接失败，请确认 AdsPower 已启动且 API 地址可访问",
        }

    async def launch(self, request: LaunchRequest, connection_config: Dict[str, Any]) -> LaunchResult:
        """通过 AdsPower 启动一个浏览器窗口，返回统一 LaunchResult。"""
        api_url = (connection_config or {}).get("api_url") or "http://localhost:50325"
        api_key = (connection_config or {}).get("api_key") or ""
        launch_timeout = int((connection_config or {}).get("launch_timeout") or 120)
        adspower_manager.client.configure(api_url=api_url, api_key=api_key, timeout=launch_timeout)

        defaults = request.default_launch_config or {}
        # 默认保留 profile 的浏览状态（cookie / 历史 / 本地存储），
        # 只有显式配置 delete_cache=true 时才每次清空，避免每次启动都是全新设备
        delete_cache = bool(defaults.get("delete_cache", False))
        # 无头模式跟随启动配置，默认 False（有头），否则 AdsPower 窗口不可见
        headless = bool(defaults.get("headless", False))

        # 计算窗口大小
        window_width, window_height = _calculate_window_size(defaults)
        launch_args = [f"--window-size={window_width},{window_height}"]
        logger.info(
            f"[AdsPowerProvider] 窗口大小: {window_width}x{window_height}, "
            f"headless={headless}"
        )

        try:
            instance = await adspower_manager.launch_profile(
                browser_id=request.browser_id,
                task_id=request.task_id,
                profile_id=request.profile_id,
                country=request.country or "US",
                headless=headless,
                delete_cache=delete_cache,
                task_url=request.task_url,
                proxy_type=request.proxy_config.protocol,
                proxy_host=request.proxy_config.host,
                proxy_port=request.proxy_config.port,
                proxy_user=request.proxy_config.username,
                proxy_password=request.proxy_config.password,
                proxyid=request.proxy_config.adspower_proxy_id,
                proxy_soft=request.proxy_config.proxy_soft,
                os_type=request.os_type or "",
                launch_args=launch_args,
                webrtc_mode=defaults.get("webrtc_mode") or "ip",
            )
            return LaunchResult(
                ok=True,
                browser_id=request.browser_id,
                profile_id=instance.profile_id or request.profile_id,
                status=instance.status or "running",
                ws_endpoint=instance.ws_endpoint or "",
                debug_port=instance.debug_port or "",
                error_message="",
                provider=self.provider,
                provider_response={
                    "status": instance.status,
                    "debug_port": instance.debug_port,
                    "ws_endpoint": instance.ws_endpoint,
                },
                proxy_snapshot=request.proxy_config.to_dict(),
                fingerprint_snapshot={"os_type": request.os_type, "country": request.country},
                provider_config_snapshot=connection_config,
            )
        except Exception as exc:
            return LaunchResult(
                ok=False,
                browser_id=request.browser_id,
                profile_id=request.profile_id,
                status="error",
                error_message=str(exc),
                provider=self.provider,
                provider_response={"error": str(exc)},
                proxy_snapshot=request.proxy_config.to_dict(),
                fingerprint_snapshot={"os_type": request.os_type, "country": request.country},
                provider_config_snapshot=connection_config,
            )

    async def stop(self, browser_id: int, profile_id: str) -> bool:
        """通过 AdsPower 关闭浏览器窗口。"""
        try:
            # 切换到 AdsPower 配置（避免前序 Octo 调用留下的 URL 污染 adspower_manager.client）
            api_config = await get_active_browser_config()
            conn_cfg = api_config.get("connection_config") or {}
            adspower_manager.client.configure(
                api_url=(conn_cfg.get("api_url") or "http://localhost:50325"),
                api_key=conn_cfg.get("api_key") or "",
                timeout=int(conn_cfg.get("launch_timeout") or 120),
            )
            if await adspower_manager.stop_browser(browser_id):
                return True
            # 后端重启后 active_browsers 已为空，但 AdsPower 里窗口可能仍在运行，
            # 此时直接按 profile_id 调关闭接口（2011005 = 环境未运行，视为已关闭）
            if profile_id:
                result = await adspower_manager.client.profile_stop(profile_id)
                if not isinstance(result, dict):
                    return False
                code = result.get("code", -1)
                msg = str(result.get("msg") or "").lower()
                if code in (0, 2011005):
                    return True
                # 环境本来就没开（重复关闭/已在外部关闭）同样视为成功
                return any(k in msg for k in ("not open", "not running", "不存在"))
            return False
        except Exception as e:
            logger.warning(
                f"[AdsPowerProvider] 关闭环境失败 browser={browser_id} "
                f"profile={profile_id}: {e}"
            )
            return False


class OctoOneTimeProvider:
    """
    Octo one-time 实现：使用 Octo 桌面客户端本地 API。

    API 端点：http://localhost:58888
    认证方式：无（直接调用，本地进程通信）
    启动模式：POST /api/profiles/one_time/start 返回 ws_endpoint / debug_port
    关闭模式：POST /api/profiles/stop
    """

    provider = "octo_one_time"

    def _build_octo_fingerprint(
        self,
        os_type: str,
        webrtc_mode: str = "ip",
    ) -> Dict[str, Any]:
        """
        根据 os_type 组装 Octo fingerprint 对象，生成随机但合理的指纹参数。

        每次启动都会生成不同的指纹，避免被网站检测到是同一个浏览器。
        webrtc_mode: ip 用代理 IP 替换 / disabled 禁用
        """
        # Octo 只支持 win / mac / android，不支持 iOS / Linux / Android (Android 直接映射)
        os_map = {
            "Windows": "win",
            "Mac OS X": "mac",
            "Android": "android",
            "iOS": "mac",      # iOS 浏览器与 macOS 同引擎/UA，映射为 mac
            "Linux": "mac",    # Octo 不支持 Linux，降级为 mac
        }
        os_value = os_map.get(os_type, "win")

        # 随机化参数
        # Chrome 版本范围（最近两年的稳定版本）
        chrome_versions = [
            "131.0.0.0", "130.0.0.0", "129.0.0.0", "128.0.0.0",
            "127.0.0.0", "126.0.0.0", "125.0.0.0", "124.0.0.0",
        ]
        # Windows 版本（Octo 支持的格式）
        win_versions = ["10", "11"]
        # macOS 版本（Octo 支持的格式：10_15_5）
        mac_versions = [
            "10_15_7", "10_15_6", "10_15_5", "10_15_4",
            "10_14_6", "10_14_5", "10_14_4",
            "10_13_6", "10_13_5",
        ]
        # 屏幕分辨率（Octo 支持的有效分辨率）
        # Windows 常见分辨率
        win_screens = [
            "1920x1080", "1366x768", "1536x864",
            "1440x900", "1280x720", "1600x900",
        ]
        # macOS 常见分辨率
        mac_screens = [
            "1440x900", "1512x982", "1680x1050",
            "1920x1080", "2560x1440", "2880x1800",
        ]
        # CPU 核心数（合理的模拟值）
        cpu_cores = [2, 4, 6, 8, 12, 16]
        # 内存大小（GB）
        ram_sizes = [4, 8, 16, 32]

        chrome_version = random.choice(chrome_versions)

        if os_value == "win":
            os_version = random.choice(win_versions)
            # Octo 的 os_arch 只支持 x86 或 arm，Windows 应该是 x86
            os_arch = "x86"
            user_agent = (
                f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                f"AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{chrome_version} "
                f"Safari/537.36"
            )
            screen = random.choice(win_screens)
            # Windows 系统内存通常更大
            ram = random.choice([8, 16, 32])
        elif os_value == "mac":
            os_version = random.choice(mac_versions)
            os_arch = random.choice(["x86", "arm"])
            user_agent = (
                f"Mozilla/5.0 (Macintosh; Intel Mac OS X {os_version}) "
                f"AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{chrome_version} "
                f"Safari/537.36"
            )
            screen = random.choice(mac_screens)
            # macOS 系统内存通常为 8/16/32GB
            ram = random.choice([8, 16])
        else:  # android
            # Octo 对 Android 有严格的设备型号和版本对应关系
            # 参考文档：每个设备型号只支持特定的 Android 版本
            android_devices = [
                {"model": "M2102J20SG", "os_version": "12", "screen": "393x851"},
                {"model": "M2007J20CG", "os_version": "12", "screen": "360x760"},
                {"model": "21051182G", "os_version": "13", "screen": "412x915"},
                {"model": "SM-T970", "os_version": "13", "screen": "1280x800"},
                {"model": "SM-M526B", "os_version": "13", "screen": "390x844"},
                {"model": "moto g32", "os_version": "13", "screen": "414x896"},
                {"model": "Pixel 6", "os_version": "13", "screen": "392x846"},
                {"model": "Pixel 7", "os_version": "13", "screen": "412x915"},
                {"model": "SM-G991B", "os_version": "12", "screen": "360x780"},
                {"model": "SM-G998B", "os_version": "12", "screen": "390x844"},
            ]
            device_info = random.choice(android_devices)
            os_version = device_info["os_version"]
            device_model = device_info["model"]
            screen = device_info["screen"]
            # Android 架构
            os_arch = "arm"
            # Android 用户代理
            user_agent = (
                f"Mozilla/5.0 (Linux; Android {os_version}; {device_model}) "
                f"AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{chrome_version} "
                f"Mobile Safari/537.36"
            )
            # Android 设备内存必须符合 Octo 要求：2, 4, 8, 12, 16, 24, 32, 36, 48, 64, 128
            ram = random.choice([4, 8, 12, 16])

        # 构建基础fingerprint
        fingerprint = {
            "os": os_value,
            "os_version": os_version,
            "user_agent": user_agent,
            "screen": screen,
            "languages": {"type": "ip"},
            "timezone": {"type": "ip"},
            "geolocation": {"type": "ip"},
            "webrtc": {"type": "ip" if webrtc_mode == "ip" else "disabled"},
            "cpu": random.choice(cpu_cores),
            "ram": ram,
            "noise": {
                "webgl": random.choice([True, False]),
                "canvas": random.choice([True, False]),
                "audio": random.choice([True, False]),
                "client_rects": random.choice([True, False]),
            },
            "dns": "1.1.1.1",
            "media_devices": {
                "video_in": random.choice([0, 1, 2]),
                "audio_in": random.choice([0, 1]),
                "audio_out": random.choice([1, 2]),
            },
        }
        
        # 只有非Android系统才添加os_arch字段（Octo对Android不要求os_arch）
        if os_value != "android":
            fingerprint["os_arch"] = os_arch
        
        return fingerprint

    def _build_octo_proxy(self, proxy_config: ProxyConfig) -> Optional[Dict[str, Any]]:
        """
        把统一 ProxyConfig 映射为 Octo proxy 对象。

        兼容 host 字段包含完整 URL（含嵌入式凭据）的情况，
        例如 host = "http://user:pass@host:port"。
        """
        if not proxy_config.host:
            return None

        # 如果 host 包含完整 URL（含嵌入式凭据），优先从 URL 中提取
        # 否则用 proxy_config 中的分离字段
        parsed = urlparse(proxy_config.host)

        # 实际主机名：去掉 user:pass@ 前缀
        actual_host = parsed.hostname or proxy_config.host
        # 端口：URL 中的端口优先
        actual_port = parsed.port or (int(proxy_config.port) if proxy_config.port else 80)
        # 协议：URL scheme > proxy_config.protocol > 默认 http
        actual_type = parsed.scheme or proxy_config.protocol or "http"
        # 凭据：URL 嵌入式 > proxy_config 中的分离字段
        raw_login = parsed.username or proxy_config.username or ""
        actual_password = parsed.password or proxy_config.password or ""

        # 对用户名应用 sid 随机化（同时处理 URL 嵌入式和分离字段两种情况）
        actual_login = randomize_proxy_username(raw_login)

        octo_proxy: Dict[str, Any] = {
            "type": actual_type,
            "host": actual_host,
            "port": actual_port,
        }
        if actual_login:
            octo_proxy["login"] = actual_login
        if actual_password:
            octo_proxy["password"] = actual_password

        return octo_proxy

    async def health_check(self, connection_config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Octo 健康检查：直接调用 /api/profiles/active，无需认证。

        连接配置只需包含：
        - api_url: Octo 桌面客户端本地地址（默认 http://localhost:58888）
        """
        api_url = (connection_config or {}).get("api_url") or "http://localhost:58888"

        if not api_url:
            return {
                "ok": False,
                "provider": self.provider,
                "message": "请先填写 Octo 本地服务地址（默认 http://localhost:58888）",
            }

        client = OctoClient(base_url=api_url)
        try:
            # 直接调用 /api/profiles/active，若能响应则说明客户端运行正常
            result = await client._request("GET", "/api/profiles/active")
            http_code = result.get("_http_code", -1)
            await client.close()
            if http_code == 200:
                return {
                    "ok": True,
                    "provider": self.provider,
                    "message": "Octo 连接成功",
                }
            else:
                msg = result.get("error") or result.get("msg") or f"HTTP {http_code}"
                return {
                    "ok": False,
                    "provider": self.provider,
                    "message": f"Octo 响应异常：{msg}",
                }
        except Exception as exc:
            await client.close()
            return {
                "ok": False,
                "provider": self.provider,
                "message": f"无法连接到 Octo 本地服务，请确认 Octo 桌面客户端已启动：{exc}",
            }

    async def launch(self, request: LaunchRequest, connection_config: Dict[str, Any]) -> LaunchResult:
        """
        通过 Octo one-time API 启动临时浏览器会话。

        流程：
        1. 组装 profile_data（含 fingerprint / proxy / start_pages）
        2. POST /api/profiles/one_time/start
        3. 提取 ws_endpoint / debug_port / uuid
        """
        api_url = (connection_config or {}).get("api_url") or "http://localhost:58888"
        defaults = request.default_launch_config or {}

        # 组装 fingerprint
        fingerprint = self._build_octo_fingerprint(
            os_type=request.os_type,
            webrtc_mode=defaults.get("webrtc_mode") or "ip",
        )

        # 组装 profile_data
        profile_data: Dict[str, Any] = {"fingerprint": fingerprint}

        # 代理（可选）
        octo_proxy = self._build_octo_proxy(request.proxy_config)
        if octo_proxy:
            profile_data["proxy"] = octo_proxy

        # 启动页：使用 Octo 的 start_pages 参数直接打开配置的启动页
        # 这样可以避免默认打开空白页后再通过 CDP 打开页面
        config_start_page = defaults.get("start_page", "")
        if config_start_page:
            profile_data["start_pages"] = [config_start_page]

        # 计算窗口大小并添加到启动参数
        window_width, window_height = _calculate_window_size(defaults)
        logger.info(f"[OctoOneTimeProvider] 窗口大小: {window_width}x{window_height}")
        flags = [f"--window-size={window_width},{window_height}"]

        # 启动参数
        headless = defaults.get("headless", False)
        debug_port = defaults.get("debug_port", True)
        timeout = int(defaults.get("timeout", 60))
        http_timeout = int(connection_config.get("launch_timeout", 60))

        client = OctoClient(base_url=api_url, timeout=http_timeout)
        try:
            logger.info(f"[OctoOneTimeProvider] launch profile_data: {json.dumps(profile_data, ensure_ascii=False)}")
            raw = await client.one_time_start(
                profile_data=profile_data,
                headless=headless,
                debug_port=debug_port,
                timeout=timeout,
                flags=flags,
            )
            await client.close()

            http_code = raw.get("_http_code", -1)
            logger.info(
                f"[OctoOneTimeProvider] launch raw response | "
                f"browser_id={request.browser_id} http_code={http_code} "
                f"uuid={raw.get('uuid')} ws_endpoint={raw.get('ws_endpoint')} "
                f"debug_port={raw.get('debug_port')} state={raw.get('state')}"
            )

            if http_code != 200:
                error_msg = raw.get("error") or raw.get("msg") or f"HTTP {http_code}"
                return LaunchResult(
                    ok=False,
                    browser_id=request.browser_id,
                    status="error",
                    error_message=f"Octo 启动失败：{error_msg}",
                    provider=self.provider,
                    provider_response=raw,
                    proxy_snapshot=request.proxy_config.to_dict(),
                    fingerprint_snapshot=fingerprint,
                    provider_config_snapshot=connection_config,
                )

            uuid = raw.get("uuid", "")
            ws_endpoint = raw.get("ws_endpoint", "")
            debug_port_val = str(raw.get("debug_port", ""))
            state = raw.get("state", "")

            # 兜底：Octo 有时不在响应里返回 ws_endpoint，改从 active 列表轮询
            if not ws_endpoint and uuid:
                logger.warning(
                    f"[OctoOneTimeProvider] ws_endpoint 为空，轮询 /api/profiles/active 获取 | uuid={uuid}"
                )
                active_client = OctoClient(base_url=api_url, timeout=http_timeout)
                for attempt in range(8):
                    await asyncio.sleep(1.5)
                    active_raw = await active_client.active()
                    await active_client.close()
                    http_code_active = active_raw.get("_http_code", -1)
                    if http_code_active == 200:
                        profiles = active_raw.get("data") or []
                        if isinstance(profiles, list):
                            for profile in profiles:
                                if profile.get("uuid") == uuid:
                                    ws_endpoint = profile.get("ws_endpoint", "")
                                    debug_port_val = str(profile.get("debug_port", ""))
                                    logger.info(
                                        f"[OctoOneTimeProvider] 轮询成功 uuid={uuid} "
                                        f"ws_endpoint={ws_endpoint} debug_port={debug_port_val}"
                                    )
                                    break
                            if ws_endpoint:
                                break
                    elif http_code_active != 200:
                        logger.warning(
                            f"[OctoOneTimeProvider] 轮询失败 http_code={http_code_active} "
                            f"attempt={attempt + 1}/8"
                        )
                if not ws_endpoint:
                    logger.error(
                        f"[OctoOneTimeProvider] 轮询8次仍未获取到 ws_endpoint | uuid={uuid}"
                    )

            # 启动成功后，通过 CDP 打开任务链接（如果有的话）
            # 启动页已经通过 start_pages 参数打开，这里只打开任务链接
            if ws_endpoint and request.task_url:
                try:
                    from core.adspower.manager import open_url_in_new_tab
                    
                    logger.info(
                        f"[OctoOneTimeProvider] 准备通过 CDP 打开任务链接 | "
                        f"browser_id={request.browser_id} ws_endpoint={ws_endpoint} "
                        f"task_url={request.task_url}"
                    )
                    
                    # 等待浏览器完全启动
                    await asyncio.sleep(0.5)
                    
                    # 打开任务链接
                    success = await open_url_in_new_tab(ws_endpoint, request.task_url, timeout=20.0)
                    if success:
                        logger.info(
                            f"[OctoOneTimeProvider] 已通过 CDP 打开任务链接 | "
                            f"browser_id={request.browser_id} url={request.task_url}"
                        )
                    else:
                        logger.warning(
                            f"[OctoOneTimeProvider] CDP 打开任务链接失败 | "
                            f"browser_id={request.browser_id} url={request.task_url}"
                        )
                except Exception as e:
                    logger.warning(
                        f"[OctoOneTimeProvider] CDP 打开任务链接异常 | "
                        f"browser_id={request.browser_id} error={e}"
                    )
            return LaunchResult(
                ok=True,
                browser_id=request.browser_id,
                profile_id=uuid,
                status=state.lower() if state else "running",
                ws_endpoint=ws_endpoint,
                debug_port=debug_port_val,
                error_message="",
                provider=self.provider,
                provider_response=raw,
                proxy_snapshot=request.proxy_config.to_dict(),
                fingerprint_snapshot=fingerprint,
                provider_config_snapshot=connection_config,
            )

        except asyncio.TimeoutError:
            await client.close()
            err_detail = f"启动超时（{timeout}s），Octo 客户端未在规定时间内响应。请检查：1) Octo 桌面客户端是否已启动；2) 本地 API 地址（{api_url}）是否正确；3) 网络连接是否正常。"
            logger.error(
                f"[OctoOneTimeProvider] launch TIMEOUT | browser_id={request.browser_id} "
                f"timeout={timeout}s api_url={api_url}"
            )
            return LaunchResult(
                ok=False,
                browser_id=request.browser_id,
                status="error",
                error_message=err_detail,
                provider=self.provider,
                provider_response={"error": "timeout", "timeout": True, "detail": err_detail},
                proxy_snapshot=request.proxy_config.to_dict(),
                fingerprint_snapshot=fingerprint,
                provider_config_snapshot=connection_config,
            )
        except aiohttp.ClientError as exc:
            await client.close()
            err_detail = f"无法连接到 Octo 本地服务（{api_url}）：{exc}。请确认 Octo 桌面客户端已启动。"
            logger.error(
                f"[OctoOneTimeProvider] launch CONNECTION ERROR | browser_id={request.browser_id} "
                f"exc={exc} api_url={api_url}"
            )
            return LaunchResult(
                ok=False,
                browser_id=request.browser_id,
                status="error",
                error_message=err_detail,
                provider=self.provider,
                provider_response={"error": "connection_error", "exc": str(exc), "detail": err_detail},
                proxy_snapshot=request.proxy_config.to_dict(),
                fingerprint_snapshot=fingerprint,
                provider_config_snapshot=connection_config,
            )
        except Exception as exc:
            await client.close()
            err_detail = f"Octo 启动异常：{exc}"
            logger.error(
                f"[OctoOneTimeProvider] launch EXCEPTION | browser_id={request.browser_id} "
                f"exc={exc} api_url={api_url}"
            )
            return LaunchResult(
                ok=False,
                browser_id=request.browser_id,
                status="error",
                error_message=err_detail,
                provider=self.provider,
                provider_response={"exception": str(exc)},
                proxy_snapshot=request.proxy_config.to_dict(),
                fingerprint_snapshot=fingerprint,
                provider_config_snapshot=connection_config,
            )

    async def stop(self, browser_id: int, profile_id: str) -> bool:
        """
        通过 Octo stop 接口关闭 one-time 会话。

        参数 profile_id 即 Octo 返回的 uuid。
        placeholder 时（octo_one_time_N）从 provider_response 列兜底取真实 uuid。
        """
        if not profile_id:
            return True
        try:
            config = await get_active_browser_config()
            conn_cfg = config.get("connection_config") or {}
            api_url = (conn_cfg or {}).get("api_url") or "http://localhost:58888"
            http_timeout = int((conn_cfg or {}).get("launch_timeout", 60))
            stop_id = profile_id
            # placeholder 兜底
            if profile_id.startswith("octo_one_time_"):
                stop_id = await self._resolve_real_uuid(profile_id, config.get("connection_config") or {})
            client = OctoClient(base_url=api_url, timeout=http_timeout)
            raw = await client.stop(uuid=stop_id)
            await client.close()
            return raw.get("_http_code") == 200
        except Exception:
            return False

    async def _resolve_real_uuid(self, placeholder: str, connection_config: Dict[str, Any]) -> str:
        """从 /api/profiles/active 列表中找匹配的 one-time profile 的真实 uuid。"""
        api_url = (connection_config or {}).get("api_url") or "http://localhost:58888"
        http_timeout = int((connection_config or {}).get("launch_timeout", 60))
        client = OctoClient(base_url=api_url, timeout=http_timeout)
        try:
            raw = await client.active()
            await client.close()
            if raw.get("_http_code") == 200:
                profiles = raw.get("data") or []
                if isinstance(profiles, list):
                    for p in profiles:
                        if p.get("one_time") and placeholder.startswith("octo_one_time_"):
                            return p.get("uuid", placeholder)
            return placeholder
        except Exception:
            return placeholder


# ── BrowserManager ────────────────────────────────────────────────────────────

class BrowserManager:
    def __init__(self) -> None:
        self._providers = {
            "adspower": AdsPowerProvider(),
            "octo_one_time": OctoOneTimeProvider(),
        }
        # 任务级桥接服务: browser_id -> TaskProxyBridge
        self._task_bridges: Dict[int, Any] = {}

    def get_provider(self, provider: str):
        instance = self._providers.get(provider)
        if not instance:
            raise BrowserProviderError(f"不支持的浏览器类型: {provider}")
        return instance

    async def get_active_provider(self) -> str:
        config = await get_active_browser_config()
        return config["provider"]

    async def get_active_config(self) -> Dict[str, Any]:
        return await get_active_browser_config()

    async def get_running_ws_endpoint(
        self, browser_id: int, profile_id: str, provider: str
    ) -> Optional[str]:
        """获取运行中窗口的最新 ws_endpoint。

        CDP 连接断开时，通过浏览器 provider API 查询当前运行状态，
        获取最新的 ws_endpoint 用于重连。

        Args:
            browser_id: 数据库中 browsers 表的 ID
            profile_id: provider 返回的 profile ID / uuid
            provider: 浏览器类型（adspower / octo_one_time）

        Returns:
            ws_endpoint 字符串，失败返回 None
        """
        if not profile_id:
            logger.warning(f"[BrowserManager] get_running_ws_endpoint: profile_id 为空")
            return None

        try:
            config = await get_active_browser_config()
            conn_cfg = config.get("connection_config") or {}

            if provider == "octo_one_time":
                api_url = (conn_cfg or {}).get("api_url") or "http://localhost:58888"
                http_timeout = int((conn_cfg or {}).get("launch_timeout", 60))
                client = OctoClient(base_url=api_url, timeout=http_timeout)
                try:
                    raw = await client.active()
                    await client.close()
                    if raw.get("_http_code") == 200:
                        profiles = raw.get("data") or []
                        if isinstance(profiles, list):
                            for p in profiles:
                                if p.get("uuid") == profile_id:
                                    ws = p.get("ws_endpoint", "")
                                    if ws:
                                        logger.info(
                                            f"[BrowserManager] Octo 获取 ws_endpoint 成功 "
                                            f"browser_id={browser_id} uuid={profile_id} ws={ws}"
                                        )
                                        return ws
                    logger.warning(
                        f"[BrowserManager] Octo 未找到运行中的 profile "
                        f"browser_id={browser_id} uuid={profile_id}"
                    )
                    return None
                except Exception as e:
                    logger.warning(
                        f"[BrowserManager] Octo 查询失败 "
                        f"browser_id={browser_id} error={e}"
                    )
                    return None

            elif provider == "adspower":
                api_url = (conn_cfg or {}).get("api_url") or "http://localhost:50325"
                api_key = (conn_cfg or {}).get("api_key") or ""
                launch_timeout = int((conn_cfg or {}).get("launch_timeout") or 120)
                adspower_manager.client.configure(
                    api_url=api_url, api_key=api_key, timeout=launch_timeout
                )

                try:
                    active_profiles = await adspower_manager.client.profile_active()
                    for p in active_profiles:
                        if p.get("profile_id") == profile_id:
                            ws = p.get("ws_endpoint", "")
                            if ws:
                                logger.info(
                                    f"[BrowserManager] AdsPower 获取 ws_endpoint 成功 "
                                    f"browser_id={browser_id} profile_id={profile_id} ws={ws}"
                                )
                                return ws
                    logger.warning(
                        f"[BrowserManager] AdsPower 未找到运行中的 profile "
                        f"browser_id={browser_id} profile_id={profile_id}"
                    )
                    return None
                except Exception as e:
                    logger.warning(
                        f"[BrowserManager] AdsPower 查询失败 "
                        f"browser_id={browser_id} error={e}"
                    )
                    return None

            else:
                logger.warning(
                    f"[BrowserManager] 不支持的 provider {provider} "
                    f"browser_id={browser_id}"
                )
                return None

        except Exception as e:
            logger.error(
                f"[BrowserManager] get_running_ws_endpoint 异常 "
                f"browser_id={browser_id} provider={provider} error={e}"
            )
            return None

    async def ensure_adspower_active(self) -> Dict[str, Any]:
        config = await self.get_active_config()
        provider = config.get("provider")
        if provider != "adspower":
            raise BrowserProviderError(
                f"当前启用的指纹浏览器是 {provider}，暂不支持通过现有 AdsPower 链路启动任务"
            )
        return config

    async def resolve_proxy_config(self, db: aiosqlite.Connection, proxy_id: Optional[int]) -> ProxyConfig:
        proxy = ProxyConfig(proxy_id=proxy_id)
        if not proxy_id:
            return proxy

        async with db.execute(
            "SELECT protocol, host, port, username, password, adspower_proxy_id FROM proxies WHERE id = ? AND is_active = 1",
            (proxy_id,),
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                proxy.protocol = row[0] or ""
                proxy.host = row[1] or ""
                proxy.port = str(row[2]) if row[2] else ""
                proxy.username = randomize_proxy_username(row[3] or "")
                proxy.password = row[4] or ""
                proxy.adspower_proxy_id = row[5] or ""
        return proxy

    async def test_connection(self, provider: str, connection_config: Dict[str, Any]) -> Dict[str, Any]:
        provider_instance = self.get_provider(provider)
        return await provider_instance.health_check(connection_config or {})

    async def switch_active_provider(
        self,
        provider: str,
        connection_config: Optional[Dict[str, Any]],
        default_launch_config: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        if provider not in SUPPORTED_BROWSER_PROVIDERS:
            raise BrowserProviderError(f"不支持的浏览器类型: {provider}")

        if await has_running_browsers():
            return {
                "success": False,
                "message": "当前存在运行中的任务或浏览器窗口，请先停止后再切换指纹浏览器",
            }

        test_result = await self.test_connection(provider, connection_config or {})
        if not test_result.get("ok"):
            return {
                "success": False,
                "message": test_result.get("message") or "连接测试失败",
                "health": test_result,
            }

        now = datetime.utcnow().isoformat()
        saved = await save_active_browser_settings(
            {
                "provider": provider,
                "connection_config": connection_config,
                "default_launch_config": default_launch_config,
                "last_healthcheck_status": "healthy",
                "last_healthcheck_message": test_result.get("message") or "连接成功",
                "last_healthcheck_at": now,
                "updated_at": now,
            }
        )
        return {
            "success": True,
            "message": "浏览器切换成功",
            "data": saved,
        }

    async def launch_for_task(
        self,
        browser_id: int,
        task_id: int,
        profile_id: str,
        country: str,
        os_type: str,
        task_url: str,
        proxy_config: ProxyConfig,
        connection_config: Dict[str, Any],
        default_launch_config: Dict[str, Any],
    ) -> LaunchResult:
        """
        统一启动入口：从 BrowserManager 出向 provider 发起启动，返回统一 LaunchResult。

        流程：
        1. 读取当前 active provider
        2. 检查上游代理配置，如需桥接则修改代理配置
        3. 组装 LaunchRequest
        4. 调用对应 provider.launch()
        5. 更新 browsers 表快照字段
        6. 返回 LaunchResult
        """
        active_provider = await self.get_active_provider()
        provider_instance = self.get_provider(active_provider)

        # ── 双层代理桥接逻辑 ──────────────────────────────────────────────────
        # 获取系统级第一层代理配置
        from core.proxy import get_first_layer_config
        first_layer = await get_first_layer_config()
        first_layer_enabled = first_layer.get("enabled", False)
        first_layer_host = first_layer.get("host", "")
        first_layer_port = first_layer.get("port", 0)

        # 判断任务是否配置了代理
        task_has_proxy = bool(proxy_config.host and proxy_config.port)

        if task_has_proxy and first_layer_enabled and first_layer_host and first_layer_port:
            # 场景1: 任务有代理 + 系统启用了上游代理 -> 双层代理桥接
            logger.info(
                "[BrowserManager] 双层代理桥接 | "
                f"browser_id={browser_id} | "
                f"第一层={first_layer_host}:{first_layer_port} | "
                f"第二层={proxy_config.host}:{proxy_config.port}"
            )

            # 构建第二层代理配置
            second_layer = {
                "protocol": proxy_config.protocol or "socks5",
                "host": proxy_config.host,
                "port": int(proxy_config.port) if proxy_config.port else 0,
                "username": proxy_config.username or None,
                "password": proxy_config.password or None,
            }
            # 创建并启动任务级桥接服务
            try:
                from core.proxy import TaskProxyBridge
                bridge = TaskProxyBridge(first_layer, second_layer)
                bridge_port = await bridge.start()
                self._task_bridges[browser_id] = bridge

                # 修改浏览器代理配置为桥接服务地址
                proxy_config = ProxyConfig(
                    proxy_id=proxy_config.proxy_id,
                    protocol="http",
                    host="127.0.0.1",
                    port=str(bridge_port),
                    username="",
                    password="",
                    adspower_proxy_id=proxy_config.adspower_proxy_id,
                )
                logger.info(
                    f"[BrowserManager] 桥接服务已启动 | "
                    f"browser_id={browser_id} port={bridge_port}"
                )
            except Exception as e:
                logger.error(
                    f"[BrowserManager] 桥接服务启动失败 | "
                    f"browser_id={browser_id} error={e}"
                )
                # 桥接失败则回退到直接使用任务代理
        elif task_has_proxy:
            # 场景2: 任务有代理但系统未启用上游代理 -> 直接使用任务代理
            logger.info(
                "[BrowserManager] 单层代理模式 | "
                f"browser_id={browser_id} proxy={proxy_config.host}:{proxy_config.port}"
            )
        else:
            # 场景3: 任务无代理 -> 直接访问
            logger.info(
                "[BrowserManager] 无代理模式 | "
                f"browser_id={browser_id}"
            )

        logger.info(
            "[BrowserManager] launch_for_task | "
            f"browser_id={browser_id} task_id={task_id} "
            f"provider={active_provider} profile_id={profile_id} "
            f"country={country} os_type={os_type} "
            f"proxy={proxy_config.host}:{proxy_config.port}"
        )

        request = LaunchRequest(
            browser_id=browser_id,
            task_id=task_id,
            country=country,
            os_type=os_type,
            task_url=task_url,
            proxy_config=proxy_config,
            default_launch_config=default_launch_config,
            profile_id=profile_id,
            provider=active_provider,
        )

        result = await provider_instance.launch(request, connection_config)

        if result.ok:
            logger.info(
                "[BrowserManager] launch OK | "
                f"browser_id={browser_id} provider={result.provider} "
                f"ws_endpoint={result.ws_endpoint} debug_port={result.debug_port}"
            )
        else:
            logger.error(
                "[BrowserManager] launch FAIL | "
                f"browser_id={browser_id} provider={active_provider} "
                f"error={result.error_message} "
                f"provider_response={json.dumps(result.provider_response, ensure_ascii=False)}"
            )

        # 注意：不再在此处开新连接写 DB（避免与外层 Depends(get_db) 连接竞争 WAL 写锁）
        # 快照字段由调用方（tasks.py start_task）用自己持有的 db 连接统一写入

        return result

    async def stop_browser(
        self, browser_id: int, profile_id: str, provider: str
    ) -> bool:
        """统一关闭浏览器入口：先停止桥接服务，再关闭浏览器窗口。

        适配 AdsPower 和 Octo 两种 provider。
        """
        # 1. 停止该任务对应的桥接服务
        bridge = self._task_bridges.pop(browser_id, None)
        if bridge:
            try:
                await bridge.stop()
                logger.info(
                    f"[BrowserManager] 桥接服务已停止 | browser_id={browser_id}"
                )
            except Exception as e:
                logger.error(
                    f"[BrowserManager] 桥接服务停止失败 | "
                    f"browser_id={browser_id} error={e}"
                )

        # 2. 调用 provider 关闭浏览器
        try:
            provider_instance = self.get_provider(provider)
            return await provider_instance.stop(browser_id, profile_id)
        except Exception as e:
            logger.error(
                f"[BrowserManager] 关闭浏览器失败 | "
                f"browser_id={browser_id} provider={provider} error={e}"
            )
            return False


browser_manager = BrowserManager()
