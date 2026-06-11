# -*- coding: utf-8 -*-
"""
Octo Browser 本地 API 客户端（one-time 模式）。

API 规范来源：docs/octo 全文文档.json
本地服务地址：http://localhost:58888
无需认证，直接调用。
"""
import aiohttp
import json
from typing import Any, Dict, Optional

from loguru import logger


class OctoClient:
    """Octo Browser 本地 API 客户端。"""

    DEFAULT_BASE_URL = "http://localhost:58888"

    def __init__(self, base_url: str = DEFAULT_BASE_URL, timeout: int = 60) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._session: Optional[aiohttp.ClientSession] = None

    async def _request(self, method: str, path: str, json: Any = None) -> Dict[str, Any]:
        """通用请求封装。"""
        if self._session is None:
            self._session = aiohttp.ClientSession()
        url = f"{self.base_url}{path}"
        logger.info(f"[OctoClient] {method} {url}")
        try:
            async with self._session.request(
                method, url, json=json, timeout=aiohttp.ClientTimeout(total=self.timeout)
            ) as resp:
                text = await resp.text()
                logger.info(f"[OctoClient] {method} {url} -> {resp.status}")
                try:
                    parsed = await resp.json()
                    # /api/profiles/active 返回数组，包装为 dict 以保持返回类型一致
                    if isinstance(parsed, list):
                        return {"_http_code": resp.status, "data": parsed}
                    return {"_http_code": resp.status, **parsed}
                except Exception:
                    return {"_http_code": resp.status, "_raw": text}
        except aiohttp.ClientError as exc:
            logger.error(f"[OctoClient] 请求失败 {method} {url}: {exc}")
            return {"_http_code": -1, "error": str(exc)}

    async def one_time_start(
        self,
        profile_data: Dict[str, Any],
        *,
        headless: bool = False,
        debug_port: bool = True,
        flags: Optional[list] = None,
        timeout: int = 60,
    ) -> Dict[str, Any]:
        """
        启动一个 one-time 临时浏览器会话。

        参数:
            profile_data: profile_data 对象，含 fingerprint / proxy / start_pages 等
            headless: 是否无头
            debug_port: 是否返回 debug_port
            flags: 附加启动参数
            timeout: 超时秒数

        响应示例:
            {
                "uuid": "9a906e7d45124e6fb37388633277c22f",
                "state": "STARTED",
                "ws_endpoint": "ws://127.0.0.1:63269/devtools/browser/...",
                "debug_port": "63269",
                "one_time": true,
                "browser_pid": 4684,
            }
        """
        payload: Dict[str, Any] = {
            "profile_data": profile_data,
            "headless": headless,
            "debug_port": debug_port,
            "flags": flags or [],
            "timeout": timeout,
        }
        logger.info(f"[OctoClient] one_time_start payload: {json.dumps(payload, ensure_ascii=False)}")
        return await self._request("POST", "/api/profiles/one_time/start", json=payload)

    async def stop(self, uuid: str) -> Dict[str, Any]:
        """
        停止运行中的浏览器会话。

        响应示例：{"msg": "Profile stopped"}
        """
        return await self._request("POST", "/api/profiles/stop", json={"uuid": uuid})

    async def active(self) -> Dict[str, Any]:
        """
        获取当前所有活跃的浏览器会话（含 one-time）。

        响应示例：
            [
                {
                    "uuid": "...",
                    "state": "STARTED",
                    "ws_endpoint": "ws://127.0.0.1:55834/devtools/browser/...",
                    "debug_port": "55834",
                    "one_time": true,
                    ...
                }
            ]
        """
        return await self._request("GET", "/api/profiles/active")

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
