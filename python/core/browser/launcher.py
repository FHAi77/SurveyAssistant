# -*- coding: utf-8 -*-
"""
浏览器启动器和 Playwright 控制器

作者: zhandi1949@gmail.com wx:fhai7890

通过 Octo 启动浏览器并使用 Playwright 进行控制
"""
import asyncio
import logging
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class BrowserLauncher:
    """通过 Octo 处理浏览器启动"""

    def __init__(self, octo_manager):
        self.octo_manager = octo_manager

    async def launch(
        self,
        browser_id: int,
        task_id: int,
        country: str,
        url: Optional[str] = None,
        proxy_config: Optional[Dict[str, Any]] = None
    ):
        """启动浏览器实例"""
        return await self.octo_manager.launch_browser(
            browser_id=browser_id,
            task_id=task_id,
            country=country,
            url=url,
            proxy_config=proxy_config
        )


class PlaywrightController:
    """使用 Playwright 控制浏览器"""

    def __init__(self):
        self.playwright = None
        self.browser = None

    async def connect(self, ws_endpoint: str):
        """
        通过 WebSocket 连接到浏览器

        参数:
            ws_endpoint: 来自 Octo 的 WebSocket 端点
        """
        try:
            from playwright.async_api import async_playwright

            if not self.playwright:
                self.playwright = await async_playwright().start()

            self.browser = await self.playwright.chromium.connect_over_cdp(ws_endpoint)
            logger.info(f"已通过 CDP 连接到浏览器: {ws_endpoint}")

        except Exception as e:
            logger.error(f"通过 CDP 连接失败: {e}")
            raise

    async def open_url(self, url: str):
        """在已连接的浏览器中打开 URL"""
        if not self.browser:
            raise RuntimeError("浏览器未连接")

        context = await self.browser.new_context()
        page = await context.new_page()
        await page.goto(url)
        logger.info(f"已打开 URL: {url}")
        return page

    async def close(self):
        """关闭 Playwright 连接"""
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()
