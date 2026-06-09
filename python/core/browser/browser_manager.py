# -*- coding: utf-8 -*-
"""
全局浏览器配置与 provider 管理。

为"全局单浏览器模式"提供统一配置读写、连接测试、切换保护与
provider 路由入口。当前优先兼容 AdsPower，并预留 Octo one-time 扩展位。
"""
import aiosqlite
import asyncio
import json
import logging
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from core.adspower.manager import adspower_manager
from core.browser.octo_client import OctoClient
from core.database import db_path

logger = logging.getLogger(__name__)

SUPPORTED_BROWSER_PROVIDERS = {"adspower", "octo_one_time"}

DEFAULT_ACTIVE_BROWSER_CONFIG = {
    "provider": "adspower",
    "enabled": True,
    "connection_config": {
        "api_url": "http://localhost:50325",
        "api_key": "",
        "max_profiles": 20,
        "launch_timeout": 120,
    },
    "default_launch_config": {
        "headless": False,
        "delete_cache": True,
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

    def to_dict(self) -> Dict[str, Any]:
        return {
            "proxy_id": self.proxy_id,
            "protocol": self.protocol,
            "host": self.host,
            "port": self.port,
            "username": self.username,
            "password": self.password,
            "adspower_proxy_id": self.adspower_proxy_id,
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
        "max_profiles": int(current.get("max_profiles") or 20),
        "launch_timeout": int(current.get("launch_timeout") or 120),
    }


def _normalize_octo_connection_config(config: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    current = (config or {}).copy()
    return {
        "api_url": current.get("api_url") or "http://localhost:58888",
        "email": current.get("email") or "",
        "api_token": current.get("api_token") or "",
        "country_strategy": current.get("country_strategy") or "ip",
    }


def _normalize_connection_config(provider: str, config: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """按 provider 类型分别规范化 connection_config，避免跨 provider 字段污染。"""
    if provider == "octo_one_time":
        return _normalize_octo_connection_config(config)
    return _normalize_adspower_connection_config(config)


def _normalize_launch_defaults(config: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    current = (config or {}).copy()
    return {
        "headless": bool(current.get("headless", False)),
        "delete_cache": bool(current.get("delete_cache", True)),
    }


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
        adspower_manager.client.api_url = api_url.rstrip("/")
        adspower_manager.client.api_key = api_key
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
        adspower_manager.client.api_url = api_url.rstrip("/")
        adspower_manager.client.api_key = api_key

        defaults = request.default_launch_config or {}
        delete_cache = defaults.get("delete_cache", True)
        headless = defaults.get("headless", False)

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
                os_type=request.os_type or "",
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
            adspower_manager.client.api_url = "http://localhost:50325"
            adspower_manager.client.api_key = ""
            api_config = await get_active_browser_config()
            conn_cfg = api_config.get("connection_config") or {}
            adspower_manager.client.api_url = (conn_cfg.get("api_url") or "http://localhost:50325").rstrip("/")
            adspower_manager.client.api_key = conn_cfg.get("api_key") or ""
            return await adspower_manager.stop_browser(browser_id)
        except Exception:
            return False


class OctoOneTimeProvider:
    """
    Octo one-time 实现：使用 Octo 桌面客户端本地 API。

    API 端点：http://localhost:58888
    认证方式：email + api_token 登录（一次性，后续请求自动带 cookie）
    启动模式：POST /api/profiles/one_time/start 返回 ws_endpoint / debug_port
    关闭模式：POST /api/profiles/stop
    """

    provider = "octo_one_time"

    def _build_octo_fingerprint(
        self,
        os_type: str,
        country: str,
        connection_config: Dict[str, Any],
    ) -> Dict[str, Any]:
        """根据 os_type / country / connection_config 组装 Octo fingerprint 对象。"""
        # 映射内部 os_type → Octo os 字段
        os_map = {
            "Windows": "win",
            "Mac OS X": "mac",
            "Android": "android",
            "iOS": "ios",
            "Linux": "linux",
        }
        # 映射 country → screen / languages / timezone / geolocation 策略
        country_strategy = connection_config.get("country_strategy", "ip")

        fp = {
            "os": os_map.get(os_type, "win"),
        }
        # languages/时区/地理位置默认跟随 IP
        fp["languages"] = {"type": country_strategy}
        fp["timezone"] = {"type": country_strategy}
        fp["geolocation"] = {"type": country_strategy}
        fp["webrtc"] = {"type": country_strategy}
        return fp

    def _build_octo_proxy(self, proxy_config: ProxyConfig) -> Optional[Dict[str, Any]]:
        """把统一 ProxyConfig 映射为 Octo proxy 对象。"""
        if not proxy_config.host:
            return None
        return {
            "type": proxy_config.protocol or "http",
            "host": proxy_config.host,
            "port": int(proxy_config.port) if proxy_config.port else 80,
            "login": proxy_config.username,
            "password": proxy_config.password,
        }

    async def health_check(self, connection_config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Octo 健康检查：尝试用 email + api_token 登录。

        连接配置需要包含：
        - api_url: Octo 桌面客户端本地地址（默认 http://localhost:58888）
        - email: Octo 账号邮箱
        - api_token: Octo API Token
        """
        api_url = (connection_config or {}).get("api_url") or "http://localhost:58888"
        email = (connection_config or {}).get("email") or ""
        api_token = (connection_config or {}).get("api_token") or ""

        if not api_url:
            return {
                "ok": False,
                "provider": self.provider,
                "message": "请先填写 Octo 本地服务地址（默认 http://localhost:58888）",
            }
        if not email or not api_token:
            return {
                "ok": False,
                "provider": self.provider,
                "message": "请先填写 Octo 账号邮箱和 API Token",
            }

        client = OctoClient(base_url=api_url)
        try:
            result = await client.login(email=email, api_token=api_token)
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
                    "message": f"Octo 登录失败：{msg}",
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
            country=request.country,
            connection_config=connection_config,
        )

        # 组装 profile_data
        profile_data: Dict[str, Any] = {"fingerprint": fingerprint}

        # 代理（可选）
        octo_proxy = self._build_octo_proxy(request.proxy_config)
        if octo_proxy:
            profile_data["proxy"] = octo_proxy

        # 启动页（可选）
        if request.task_url:
            profile_data["start_pages"] = [request.task_url]

        # 启动参数
        headless = defaults.get("headless", False)
        debug_port = defaults.get("debug_port", True)
        timeout = int(defaults.get("timeout", 60))

        client = OctoClient(base_url=api_url)
        try:
            raw = await client.one_time_start(
                profile_data=profile_data,
                headless=headless,
                debug_port=debug_port,
                timeout=timeout,
            )
            await client.close()

            http_code = raw.get("_http_code", -1)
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

        except Exception as exc:
            await client.close()
            return LaunchResult(
                ok=False,
                browser_id=request.browser_id,
                status="error",
                error_message=f"Octo 启动异常：{exc}",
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
        """
        if not profile_id:
            return True
        try:
            config = await get_active_browser_config()
            conn_cfg = config.get("connection_config") or {}
            api_url = (conn_cfg or {}).get("api_url") or "http://localhost:58888"
            client = OctoClient(base_url=api_url)
            try:
                await client.login(
                    email=conn_cfg.get("email") or "",
                    api_token=conn_cfg.get("api_token") or "",
                )
            except Exception:
                pass
            raw = await client.stop(uuid=profile_id)
            await client.close()
            return raw.get("_http_code") == 200
        except Exception:
            return False


# ── BrowserManager ────────────────────────────────────────────────────────────

class BrowserManager:
    def __init__(self) -> None:
        self._providers = {
            "adspower": AdsPowerProvider(),
            "octo_one_time": OctoOneTimeProvider(),
        }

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
                proxy.username = row[3] or ""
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
        2. 组装 LaunchRequest
        3. 调用对应 provider.launch()
        4. 更新 browsers 表快照字段
        5. 返回 LaunchResult
        """
        active_provider = await self.get_active_provider()
        provider_instance = self.get_provider(active_provider)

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

        # 写入快照字段到 DB
        conn = await aiosqlite.connect(db_path)
        try:
            await asyncio.sleep(0)  # 让出控制权
            await conn.execute(
                """
                UPDATE browsers SET
                    status = ?,
                    ws_endpoint = ?,
                    provider = ?,
                    proxy_snapshot = ?,
                    fingerprint_snapshot = ?,
                    provider_response = ?
                WHERE id = ?
                """,
                (
                    result.status,
                    result.ws_endpoint,
                    result.provider,
                    json.dumps(result.proxy_snapshot, ensure_ascii=False),
                    json.dumps(result.fingerprint_snapshot, ensure_ascii=False),
                    json.dumps(result.provider_response, ensure_ascii=False),
                    browser_id,
                ),
            )
            await conn.commit()
        finally:
            await conn.close()

        return result


browser_manager = BrowserManager()
