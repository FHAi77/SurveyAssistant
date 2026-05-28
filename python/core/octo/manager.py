# -*- coding: utf-8 -*-
"""
Octo Browser 浏览器管理器

作者: zhandi1949@gmail.com wx:fhai7890

协调浏览器操作的中央管理器
"""
import asyncio
import logging
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime

from core.octo.client import OctoClient
from core.config import settings

logger = logging.getLogger(__name__)


def parse_proxy_url(proxy_url: str) -> Optional[Dict[str, Any]]:
    """
    解析代理连接字符串
    格式: host:port:username:password
    返回 Octo 代理配置格式
    """
    if not proxy_url or not proxy_url.strip():
        return None
    
    parts = proxy_url.split(':')
    if len(parts) != 4:
        logger.warning(f"代理格式错误，应为 host:port:username:password: {proxy_url}")
        return None
    
    try:
        host, port_str, username, password = parts
        port = int(port_str)
        
        # Octo Browser 使用 socks5 代理类型
        return {
            "type": "socks5",
            "host": host,
            "port": port,
            "login": username,
            "password": password
        }
    except (ValueError, IndexError) as e:
        logger.warning(f"解析代理失败: {proxy_url}, 错误: {e}")
        return None


@dataclass
class BrowserInstance:
    """浏览器实例数据类"""
    id: int
    task_id: int
    profile_uuid: Optional[str] = None
    debug_port: Optional[str] = None
    ws_endpoint: Optional[str] = None
    status: str = "created"
    country: Optional[str] = None
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None


class OctoManager:
    """Octo Browser 操作管理器"""

    def __init__(self):
        self.client = OctoClient(api_url=settings.octo.api_url)
        self.active_browsers: Dict[int, BrowserInstance] = {}
        self._lock = asyncio.Lock()

    async def close(self):
        """关闭所有资源"""
        await self.client.close()

    async def health_check(self) -> bool:
        """
        检查 Octo Browser 是否运行中

        通过调用 /api/update 端点判断
        """
        try:
            result = await self.client.update()
            # 无 error 说明浏览器已启动
            return "error" not in result
        except Exception:
            return False

    async def get_active_profiles(self) -> List[Dict[str, Any]]:
        """获取所有活跃的 Profile"""
        return await self.client.profiles_active()

    async def launch_one_time_browser(
        self,
        browser_id: int,
        task_id: int,
        country: str,
        proxy_url: Optional[str] = None,
        fingerprint: Optional[Dict[str, Any]] = None,
        headless: bool = False
    ) -> BrowserInstance:
        """
        启动一次性浏览器窗口

        参数:
            browser_id: 数据库浏览器 ID
            task_id: 数据库任务 ID
            country: 国家代码
            proxy_url: 代理连接字符串 (格式: host:port:username:password)
            fingerprint: 指纹配置
            headless: 是否无头模式

        返回:
            浏览器实例
        """
        async with self._lock:
            instance = BrowserInstance(
                id=browser_id,
                task_id=task_id,
                status="starting",
                country=country
            )

            try:
                logger.info(f"正在启动一次性窗口: browser_id={browser_id}, task_id={task_id}, country={country}")

                # 解析代理 URL
                proxy = parse_proxy_url(proxy_url) if proxy_url else None
                if proxy:
                    logger.info(f"使用代理: {proxy['host']}:{proxy['port']}")

                # 构建 profile_data
                profile_data = {}
                if fingerprint:
                    profile_data["fingerprint"] = fingerprint
                else:
                    profile_data["fingerprint"] = {"os": "win", "os_version": "11"}
                if proxy:
                    profile_data["proxy"] = proxy

                # 调用 API
                result = await self.client.profiles_one_time_start(
                    profile_data=profile_data,
                    headless=headless,
                    debug_port=True,
                    timeout=settings.octo.launch_timeout
                )

                if "error" not in result:
                    instance.profile_uuid = result.get("uuid")
                    instance.debug_port = result.get("debug_port")
                    instance.ws_endpoint = result.get("ws_endpoint")
                    instance.status = "running"
                    instance.started_at = datetime.utcnow()
                    logger.info(f"一次性窗口已启动: uuid={instance.profile_uuid}, ws={instance.ws_endpoint}")
                else:
                    instance.status = "error"
                    instance.error_message = result.get("error")
                    logger.error(f"启动失败: {instance.error_message}")
                    raise Exception(instance.error_message)

            except Exception as e:
                instance.status = "error"
                instance.error_message = str(e)
                logger.error(f"启动异常: {e}")
                raise
            finally:
                self.active_browsers[browser_id] = instance

            return instance

    async def launch_profile(
        self,
        browser_id: int,
        task_id: int,
        profile_uuid: str,
        country: str,
        proxy_url: Optional[str] = None,
        headless: bool = False
    ) -> BrowserInstance:
        """
        启动已存在的 Profile

        参数:
            browser_id: 数据库浏览器 ID
            task_id: 数据库任务 ID
            profile_uuid: Profile UUID
            country: 国家代码
            proxy_url: 代理连接字符串 (格式: host:port:username:password)
            headless: 是否无头模式

        返回:
            浏览器实例
        """
        async with self._lock:
            instance = BrowserInstance(
                id=browser_id,
                task_id=task_id,
                profile_uuid=profile_uuid,
                status="starting",
                country=country
            )

            try:
                logger.info(f"正在启动 Profile: browser_id={browser_id}, profile_uuid={profile_uuid}")

                # 解析代理 URL
                proxy = parse_proxy_url(proxy_url) if proxy_url else None
                if proxy:
                    logger.info(f"使用代理: {proxy['host']}:{proxy['port']}")

                profile_data = None
                if proxy:
                    profile_data = {"proxy": proxy}

                result = await self.client.profiles_start(
                    uuid=profile_uuid,
                    headless=headless,
                    debug_port=True,
                    timeout=settings.octo.launch_timeout,
                    profile_data=profile_data
                )

                if "error" not in result:
                    instance.debug_port = result.get("debug_port")
                    instance.ws_endpoint = result.get("ws_endpoint")
                    instance.status = "running"
                    instance.started_at = datetime.utcnow()
                    logger.info(f"Profile 已启动: uuid={instance.profile_uuid}, ws={instance.ws_endpoint}")
                else:
                    instance.status = "error"
                    instance.error_message = result.get("error")
                    logger.error(f"启动失败: {instance.error_message}")
                    raise Exception(instance.error_message)

            except Exception as e:
                instance.status = "error"
                instance.error_message = str(e)
                logger.error(f"启动异常: {e}")
                raise
            finally:
                self.active_browsers[browser_id] = instance

            return instance

    async def stop_browser(self, browser_id: int) -> bool:
        """
        停止浏览器窗口

        参数:
            browser_id: 浏览器 ID

        返回:
            是否成功
        """
        async with self._lock:
            if browser_id not in self.active_browsers:
                logger.warning(f"浏览器 {browser_id} 不存在")
                return False

            instance = self.active_browsers[browser_id]

            try:
                if instance.profile_uuid:
                    result = await self.client.profiles_stop(instance.profile_uuid)
                    if "error" not in result:
                        instance.status = "closed"
                        instance.closed_at = datetime.utcnow()
                        logger.info(f"浏览器 {browser_id} 已停止")
                        return True
                    else:
                        logger.warning(f"停止失败: {result.get('error')}")
                        return False
                else:
                    instance.status = "closed"
                    instance.closed_at = datetime.utcnow()
                    return True

            except Exception as e:
                logger.error(f"停止浏览器 {browser_id} 时出错: {e}")
                return False

    async def force_stop_browser(self, browser_id: int) -> bool:
        """
        强制停止浏览器窗口

        参数:
            browser_id: 浏览器 ID

        返回:
            是否成功
        """
        async with self._lock:
            if browser_id not in self.active_browsers:
                return False

            instance = self.active_browsers[browser_id]

            try:
                if instance.profile_uuid:
                    result = await self.client.profiles_force_stop(instance.profile_uuid)
                    if "error" not in result:
                        instance.status = "force_stopped"
                        instance.closed_at = datetime.utcnow()
                        return True
                return False
            except Exception as e:
                logger.error(f"强制停止失败: {e}")
                return False

    async def get_browser(self, browser_id: int) -> Optional[BrowserInstance]:
        """根据 ID 获取浏览器实例"""
        return self.active_browsers.get(browser_id)

    async def get_all_browsers(self) -> List[BrowserInstance]:
        """获取所有活跃的浏览器实例"""
        return list(self.active_browsers.values())

    async def launch_browser(
        self,
        browser_id: int,
        task_id: int,
        country: str,
        profile_uuid: Optional[str] = None,
        proxy_url: Optional[str] = None,
        url: Optional[str] = None,
        headless: bool = False
    ) -> BrowserInstance:
        """
        统一启动浏览器方法

        参数:
            browser_id: 数据库浏览器 ID
            task_id: 数据库任务 ID
            country: 国家代码
            profile_uuid: 可选的 Profile UUID，不提供则创建一次性窗口
            proxy_url: 代理连接字符串 (格式: host:port:username:password)
            url: 启动后打开的 URL
            headless: 是否无头模式

        返回:
            浏览器实例
        """
        if profile_uuid:
            # 启动已存在的 Profile
            instance = await self.launch_profile(
                browser_id=browser_id,
                task_id=task_id,
                profile_uuid=profile_uuid,
                country=country,
                proxy_url=proxy_url,
                headless=headless
            )
        else:
            # 启动一次性窗口
            instance = await self.launch_one_time_browser(
                browser_id=browser_id,
                task_id=task_id,
                country=country,
                proxy_url=proxy_url,
                headless=headless
            )
        
        # 如果指定了 URL，可以通过 Playwright 打开
        if url and instance.ws_endpoint:
            logger.info(f"浏览器已启动，可通过 WebSocket 打开 URL: {url}")
        
        return instance


# 全局管理器实例
octo_manager = OctoManager()
