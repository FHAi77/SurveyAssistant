# -*- coding: utf-8 -*-
"""
截图处理器 - 页面截图服务

功能：
- 完整页面截图（支持长问卷）
- CSS 注入禁用动画，防止截图等待
- 字体请求拦截，防止 fonts.ready 阻塞
- MD5 缓存，支持 VLM 结果复用
"""
import asyncio
import base64
import hashlib
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple

from core.database import get_db_directory

from loguru import logger
from playwright.async_api import Page

# 字体 URL 拦截正则
_FONT_URL_PATTERN = re.compile(r".*\.(?:woff2|woff|ttf|otf|svg)(\?.*)?$", re.IGNORECASE)


@dataclass
class ScreenshotConfig:
    """截图配置"""
    max_edge: int = 10000
    quality: int = 70


@dataclass
class ScreenshotResult:
    """截图结果"""
    raw_bytes: bytes
    compressed_bytes: bytes
    md5: str
    original_width: int
    original_height: int
    scaled_width: int
    scaled_height: int
    scale_ratio: float
    device_pixel_ratio: float
    saved_path: str


class TargetClosedError(Exception):
    """Page/Context/Browser 已关闭（CDP 连接断开）"""
    pass


class ScreenshotProcessor:
    """截图处理器"""

    def __init__(self, debug_dir: Optional[Path] = None, task_id: int = 0, profile_id: str = ""):
        # 默认落盘到数据库目录下的 version/{raw,compressed}
        self.debug_dir = debug_dir or (get_db_directory() / "version")
        self.task_id = task_id
        self.profile_id = profile_id
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        if self.debug_dir:
            self.debug_dir.mkdir(parents=True, exist_ok=True)

    def _is_target_closed(self, exc: Exception) -> bool:
        """判断是否为连接断开类错误"""
        err_str = str(exc)
        return any(x in err_str for x in [
            "TargetClosedError",
            "Target page, context or browser has been closed",
            "Protocol error",
            "WebSocket",
            "Connection closed",
        ])

    async def capture_screenshot(
        self,
        page: Page,
        is_mobile_mode: bool = False,
    ) -> Tuple[Optional[bytes], Optional[str], float]:
        """截取页面截图

        Args:
            page: Playwright Page 对象
            is_mobile_mode: 是否为手机模式

        Returns:
            (截图字节, 错误信息, devicePixelRatio)
            错误信息以 "CONNECTION_LOST:" 开头时表示 CDP 连接已断开
        """
        device_pixel_ratio = 1.0
        connection_lost = False

        try:
            device_pixel_ratio = await page.evaluate("() => window.devicePixelRatio || 1.0")
        except Exception as e:
            if self._is_target_closed(e):
                logger.warning(f"[ScreenshotProcessor] devicePixelRatio 查询失败，CDP 连接已断开")
                connection_lost = True
            else:
                logger.debug(f"[ScreenshotProcessor] devicePixelRatio 查询失败: {e}")

        if is_mobile_mode and not connection_lost:
            try:
                await page.set_viewport_size({"width": 430, "height": 932})
                await page.evaluate(
                    "() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))"
                )
            except Exception as e:
                if self._is_target_closed(e):
                    logger.warning("[ScreenshotProcessor] set_viewport_size 失败，CDP 连接已断开")
                    connection_lost = True
                else:
                    logger.debug(f"[ScreenshotProcessor] set_viewport_size 失败: {e}")

        # CDP 连接已断开，直接返回连接丢失错误
        if connection_lost:
            return None, "CONNECTION_LOST:CDP 连接已断开，浏览器窗口可能已关闭", device_pixel_ratio

        # 禁用动画
        try:
            await self._disable_animations(page)
        except Exception as e:
            if self._is_target_closed(e):
                return None, "CONNECTION_LOST:CDP 连接已断开", device_pixel_ratio

        # 拦截字体请求
        try:
            await self._intercept_fonts(page)
        except Exception as e:
            if self._is_target_closed(e):
                return None, "CONNECTION_LOST:CDP 连接已断开", device_pixel_ratio

        # 移除 HTML/BODY 高度约束（允许 full_page 截取完整内容）
        try:
            await self._fix_page_height(page)
        except Exception as e:
            if self._is_target_closed(e):
                return None, "CONNECTION_LOST:CDP 连接已断开", device_pixel_ratio

        img_bytes = None
        screen_err = None

        # 尝试 full_page=True
        for attempt in range(2):
            if attempt == 1:
                try:
                    await page.wait_for_load_state("networkidle", timeout=1000)
                except Exception:
                    pass
            try:
                img_bytes = await page.screenshot(
                    type="png",
                    full_page=True,
                    timeout=4500,
                    animations="disabled",
                )
                screen_err = None
                logger.info(f"[ScreenshotProcessor] full_page 截图成功，字节数={len(img_bytes)}")
                break
            except Exception as e:
                screen_err = e
                if self._is_target_closed(e):
                    logger.warning(f"[ScreenshotProcessor] CDP 连接已断开，跳过截图: {repr(e)}")
                    return None, "CONNECTION_LOST:CDP 连接已断开", device_pixel_ratio
                logger.warning(f"[ScreenshotProcessor] full_page 截图失败 (attempt {attempt+1}): {repr(e)}")

        # 降级：视口截图
        if img_bytes is None:
            try:
                img_bytes = await page.screenshot(
                    type="png",
                    full_page=False,
                    timeout=3000,
                    animations="disabled",
                )
                screen_err = None
                logger.info("[ScreenshotProcessor] 降级为视口截图")
            except Exception as e:
                screen_err = e
                if self._is_target_closed(e):
                    return None, "CONNECTION_LOST:CDP 连接已断开", device_pixel_ratio
                logger.error(f"[ScreenshotProcessor] 视口截图也失败: {repr(e)}")

        return img_bytes, str(screen_err) if screen_err else None, device_pixel_ratio

    async def _disable_animations(self, page: Page) -> None:
        """注入 CSS 禁用动画"""
        try:
            await page.evaluate("""() => {
                if (window._animations_disabled) return;
                window._animations_disabled = true;
                const style = document.createElement('style');
                style.id = '_sa_disable_animations';
                style.textContent = `
                    *, *::before, *::after {
                        animation-duration: 0.001ms !important;
                        animation-iteration-count: 1 !important;
                        transition-duration: 0.001ms !important;
                        transition-delay: 0ms !important;
                    }
                `;
                (document.head || document.documentElement).appendChild(style);
            }""")
        except Exception as e:
            logger.debug(f"[ScreenshotProcessor] 禁用动画失败: {e}")

    async def _intercept_fonts(self, page: Page) -> None:
        """拦截字体请求，防止 fonts.ready 阻塞"""
        try:
            async def _empty_font_response(route):
                await route.fulfill(status=200, content_type="font/woff2", body=b"")
            await page.route(_FONT_URL_PATTERN, _empty_font_response)
        except Exception as e:
            logger.debug(f"[ScreenshotProcessor] 字体拦截失败: {e}")

    async def _fix_page_height(self, page: Page) -> None:
        """移除高度约束，允许页面展开"""
        try:
            await page.evaluate("""() => {
                const html = document.documentElement;
                const body = document.body;
                if (!window._orig_css_heights) {
                    window._orig_css_heights = {
                        html_h: html.style.height,
                        html_minH: html.style.minHeight,
                        body_h: body.style.height,
                        body_minH: body.style.minHeight,
                    };
                }
                html.style.height = 'auto';
                html.style.minHeight = '0';
                body.style.height = 'auto';
                body.style.minHeight = '0';
            }""")
            await page.evaluate(
                "() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))"
            )
        except Exception as e:
            logger.debug(f"[ScreenshotProcessor] 修复页面高度失败: {e}")

    def compute_md5(self, img_bytes: bytes) -> str:
        """计算图片 MD5"""
        return hashlib.md5(img_bytes).hexdigest()

    def compress_and_save(
        self,
        img_bytes: bytes,
        max_edge: int = 10000,
        quality: int = 70,
        md5: Optional[str] = None,
    ) -> Tuple[bytes, str, float, int, int]:
        """压缩并保存截图

        标注前原图保存到 version/raw，标注后压缩图保存到 version/compressed。

        Returns:
            (压缩数据, 保存路径, 缩放比, 原始宽, 原始高)
        """
        from PIL import Image
        import io

        img = Image.open(io.BytesIO(img_bytes))
        original_width, original_height = img.size

        # 计算缩放比
        scale = 1.0
        if max(original_width, original_height) > max_edge:
            scale = max_edge / max(original_width, original_height)
            new_width = int(original_width * scale)
            new_height = int(original_height * scale)
            img = img.resize((new_width, new_height), Image.LANCZOS)

        # 保存为 JPEG
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=quality)
        compressed = buf.getvalue()

        # 保存文件
        if self.debug_dir:
            file_hash = md5 or self.compute_md5(img_bytes)
            base_name = f"screenshot_{self.task_id}_{self.profile_id}_{self.timestamp}_{file_hash}"

            raw_dir = self.debug_dir / "raw"
            compressed_dir = self.debug_dir / "compressed"
            raw_dir.mkdir(parents=True, exist_ok=True)
            compressed_dir.mkdir(parents=True, exist_ok=True)

            raw_path = raw_dir / f"{base_name}.png"
            compressed_path = compressed_dir / f"{base_name}.jpg"

            raw_path.write_bytes(img_bytes)
            compressed_path.write_bytes(compressed)

            logger.info(
                f"[ScreenshotProcessor] 截图已落盘: raw={raw_path}, compressed={compressed_path}"
            )
            save_path_str = str(compressed_path)
        else:
            save_path_str = ""

        return compressed, save_path_str, scale, original_width, original_height

    def to_base64(self, img_bytes: bytes) -> str:
        """转为 base64"""
        return base64.b64encode(img_bytes).decode("utf-8")


async def capture_and_process_screenshot(
    page: Page,
    task_id: int,
    profile_id: str,
    is_mobile_mode: bool = False,
    debug_dir: Optional[Path] = None,
) -> dict:
    """便捷函数：截图 + 处理 + 返回结构化结果

    Returns:
        包含 img_b64 / screenshot_md5 / original_width / original_height 等字段
    """
    processor = ScreenshotProcessor(debug_dir=debug_dir, task_id=task_id, profile_id=profile_id)

    raw_bytes, err, dpr = await processor.capture_screenshot(page, is_mobile_mode)
    if err or not raw_bytes:
        return {"ok": False, "error": err or "截图失败"}

    md5 = processor.compute_md5(raw_bytes)
    compressed, save_path, scale, ow, oh = processor.compress_and_save(raw_bytes, md5=md5)
    img_b64 = processor.to_base64(compressed)

    return {
        "ok": True,
        "raw_bytes": raw_bytes,
        "compressed_bytes": compressed,
        "img_b64": img_b64,
        "screenshot_md5": md5,
        "original_width": ow,
        "original_height": oh,
        "scale_ratio": scale,
        "device_pixel_ratio": dpr,
        "saved_path": save_path,
    }
