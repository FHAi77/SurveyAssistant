# -*- coding: utf-8 -*-
"""
Octo Browser Local Client API 客户端

作者: zhandi1949@gmail.com wx:fhai7890

文档: docs/octo-localclientapi.md

API 端点与方法的对应关系：
- GET  /api/profiles/active       -> profiles_active()
- POST /api/profiles/start        -> profiles_start()
- POST /api/profiles/stop         -> profiles_stop()
- POST /api/profiles/force_stop   -> profiles_force_stop()
- POST /api/auth/login            -> auth_login()
- POST /api/auth/logout           -> auth_logout()
- GET  /api/update                -> update()
- POST /api/update                -> update()
- GET  /api/username              -> username()
- POST /api/profiles/one_time/start -> profiles_one_time_start()
- POST /api/profiles/password     -> profiles_password()
- DELETE /api/profiles/password   -> profiles_password_delete()
"""
import httpx
import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class OctoClient:
    """
    Octo Browser Local Client API 客户端

    方法名与 API 端点保持一致
    """

    def __init__(self, api_url: str = "http://localhost:58888"):
        self.api_url = api_url.rstrip("/")
        self.client = httpx.AsyncClient(timeout=60.0)

    async def close(self):
        """关闭 HTTP 客户端"""
        await self.client.aclose()

    async def _request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        """
        通用请求方法

        参数:
            method: HTTP 方法 (GET, POST, DELETE 等)
            endpoint: API 端点路径
            **kwargs: 其他传递给 httpx 请求的参数

        返回:
            响应 JSON 数据
        """
        url = f"{self.api_url}{endpoint}"
        logger.info(f"Octo API 请求: {method} {url}")
        try:
            # 设置 30 秒超时
            response = await self.client.request(method, url, timeout=30.0, **kwargs)
            response.raise_for_status()
            data = response.json()
            logger.info(f"Octo API 响应: {data}")
            return data
        except httpx.TimeoutException as e:
            logger.error(f"请求超时: {e}")
            return {"error": "请求 Octo Browser 超时，请检查 Octo Browser 是否已启动", "timeout": True}
        except httpx.ConnectError as e:
            logger.error(f"连接失败: {e}")
            return {"error": "无法连接到 Octo Browser，请检查 Octo Browser 是否已启动", "connection_error": True}
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP {e.response.status_code}: {e.response.text}")
            return {"error": str(e), "status_code": e.response.status_code, "response_text": e.response.text}
        except httpx.HTTPError as e:
            logger.error(f"请求失败: {e}")
            return {"error": str(e)}
        except Exception as e:
            logger.error(f"请求异常: {e}")
            return {"error": f"请求异常: {str(e)}"}

    # ==================== Profiles API ====================

    async def profiles_active(self) -> List[Dict[str, Any]]:
        """
        GET /api/profiles/active
        获取当前设备上已启动的 Profile 列表

        返回:
            活跃 Profile 列表
        """
        result = await self._request("GET", "/api/profiles/active")
        if isinstance(result, list):
            return result
        return []

    async def profiles_start(
        self,
        uuid: str,
        headless: bool = False,
        debug_port: bool = True,
        only_local: bool = True,
        flags: Optional[List[str]] = None,
        timeout: int = 120,
        password: str = "",
        profile_data: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        POST /api/profiles/start
        启动已存在的 Profile

        参数:
            uuid: Profile UUID
            headless: 是否无头模式
            debug_port: 是否启用调试端口，true 则自动选择空闲端口，也可指定端口号 1024-65534
            only_local: 是否仅允许本地连接
            flags: 额外的 Chromium 启动参数
            timeout: 启动超时时间（秒），使用慢代理时可能需要增加
            password: Profile 密码（可选）
            profile_data: 启动时覆盖的 Profile 配置

        返回:
            启动响应
        """
        payload = {
            "uuid": uuid,
            "headless": headless,
            "debug_port": debug_port,
            "only_local": only_local,
            "flags": flags or [],
            "timeout": timeout
        }
        if password:
            payload["password"] = password
        if profile_data:
            payload["profile_data"] = profile_data

        return await self._request("POST", "/api/profiles/start", json=payload)

    async def profiles_stop(self, uuid: str) -> Dict[str, Any]:
        """
        POST /api/profiles/stop
        停止运行中的 Profile

        参数:
            uuid: Profile UUID

        返回:
            停止响应
        """
        return await self._request("POST", "/api/profiles/stop", json={"uuid": uuid})

    async def profiles_force_stop(self, uuid: str) -> Dict[str, Any]:
        """
        POST /api/profiles/force_stop
        强制停止运行中的 Profile（需要 Octo Browser 1.7+）

        参数:
            uuid: Profile UUID

        返回:
            停止响应
        """
        return await self._request("POST", "/api/profiles/force_stop", json={"uuid": uuid})

    async def profiles_one_time_start(
        self,
        profile_data: Optional[Dict[str, Any]] = None,
        headless: bool = False,
        debug_port: bool = True,
        flags: Optional[List[str]] = None,
        timeout: int = 60
    ) -> Dict[str, Any]:
        """
        POST /api/profiles/one_time/start
        启动一次性 Profile（关闭后自动删除）

        参数:
            profile_data: Profile 配置，包含 fingerprint, proxy, cookies 等
            headless: 是否无头模式
            debug_port: 是否启用调试端口
            flags: 额外的 Chromium 启动参数
            timeout: 启动超时时间（秒）

        返回:
            启动响应，包含 uuid, ws_endpoint, debug_port 等
        """
        payload = {
            "profile_data": profile_data or {},
            "headless": headless,
            "debug_port": debug_port,
            "flags": flags or [],
            "timeout": timeout
        }

        return await self._request("POST", "/api/profiles/one_time/start", json=payload)

    async def profiles_password(self, uuid: str, password: str) -> Dict[str, Any]:
        """
        POST /api/profiles/password
        设置 Profile 密码

        参数:
            uuid: Profile UUID
            password: 新密码（至少 4 个字符）

        返回:
            设置响应
        """
        if len(password) < 4:
            return {"error": "Password must be at least 4 characters"}
        return await self._request("POST", "/api/profiles/password", json={
            "uuid": uuid,
            "password": password
        })

    async def profiles_password_delete(self, uuid: str, password: str) -> Dict[str, Any]:
        """
        DELETE /api/profiles/password
        删除 Profile 密码

        参数:
            uuid: Profile UUID
            password: 当前密码

        返回:
            删除响应
        """
        return await self._request("DELETE", "/api/profiles/password", json={
            "uuid": uuid,
            "password": password
        })

    # ==================== Auth API ====================

    async def auth_login(self, email: str, password: str) -> Dict[str, Any]:
        """
        POST /api/auth/login
        登录 Octo Browser（需要 Octo Browser 1.8.0+）

        参数:
            email: 邮箱地址
            password: 密码

        返回:
            登录响应
        """
        return await self._request("POST", "/api/auth/login", json={
            "email": email,
            "password": password
        })

    async def auth_logout(self) -> Dict[str, Any]:
        """
        POST /api/auth/logout
        登出 Octo Browser（需要 Octo Browser 1.8.0+）

        返回:
            登出响应
        """
        return await self._request("POST", "/api/auth/logout")

    # ==================== Update API ====================

    async def update(self) -> Dict[str, Any]:
        """
        GET /api/update - 获取客户端版本信息
        POST /api/update - 更新客户端

        返回:
            版本信息或更新响应
        """
        return await self._request("GET", "/api/update")

    async def update_do(self) -> Dict[str, Any]:
        """
        POST /api/update
        执行客户端更新

        返回:
            更新响应
        """
        return await self._request("POST", "/api/update")

    # ==================== User API ====================

    async def username(self) -> str:
        """
        GET /api/username
        获取当前用户名

        返回:
            用户名
        """
        result = await self._request("GET", "/api/username")
        if isinstance(result, str):
            return result
        return ""


# ==================== 便捷函数 ====================

async def launch_one_time_browser(
    proxy: Optional[Dict[str, Any]] = None,
    fingerprint: Optional[Dict[str, Any]] = None,
    headless: bool = False,
    timeout: int = 60
) -> Dict[str, Any]:
    """
    便捷函数：启动一次性浏览器窗口

    参数:
        proxy: 代理配置 {"type": "socks5", "host": "xxx", "port": 1234, "login": "user", "password": "pass"}
        fingerprint: 指纹配置
        headless: 是否无头模式
        timeout: 超时时间

    返回:
        启动响应
    """
    profile_data = {}

    if fingerprint:
        profile_data["fingerprint"] = fingerprint
    else:
        profile_data["fingerprint"] = {
            "os": "win",
            "os_version": "11"
        }

    if proxy:
        profile_data["proxy"] = proxy

    client = OctoClient()
    try:
        return await client.profiles_one_time_start(
            profile_data=profile_data,
            headless=headless,
            debug_port=True,
            timeout=timeout
        )
    finally:
        await client.close()


async def launch_profile(
    uuid: str,
    proxy: Optional[Dict[str, Any]] = None,
    headless: bool = False,
    timeout: int = 120
) -> Dict[str, Any]:
    """
    便捷函数：通过 UUID 启动 Profile

    参数:
        uuid: Profile UUID
        proxy: 代理配置
        headless: 是否无头模式
        timeout: 超时时间

    返回:
        启动响应
    """
    profile_data = None
    if proxy:
        profile_data = {"proxy": proxy}

    client = OctoClient()
    try:
        return await client.profiles_start(
            uuid=uuid,
            headless=headless,
            debug_port=True,
            timeout=timeout,
            profile_data=profile_data
        )
    finally:
        await client.close()


async def stop_profile(uuid: str) -> bool:
    """
    便捷函数：停止 Profile

    参数:
        uuid: Profile UUID

    返回:
        是否成功
    """
    client = OctoClient()
    try:
        result = await client.profiles_stop(uuid)
        return "error" not in result
    finally:
        await client.close()


# 导出默认实例
default_client = OctoClient()
