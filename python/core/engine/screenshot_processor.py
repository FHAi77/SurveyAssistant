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


class ScreenshotProcessor:
    """截图处理器"""

    def __init__(self, debug_dir: Optional[Path] = None, task_id: int = 0, profile_id: str = ""):
        self.debug_dir = debug_dir
        self.task_id = task_id
        self.profile_id = profile_id
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        if self.debug_dir:
            self.debug_dir.mkdir(parents=True, exist_ok=True)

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
        """
        device_pixel_ratio = 1.0
        try:
            device_pixel_ratio = await page.evaluate("() => window.devicePixelRatio || 1.0")
        except Exception:
            pass

        if is_mobile_mode:
            try:
                await page.set_viewport_size({"width": 430, "height": 932})
                await page.evaluate(
                    "() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))"
                )
            except Exception:
                pass

        # 禁用动画
        await self._disable_animations(page)

        # 拦截字体请求
        await self._intercept_fonts(page)

        # 移除 HTML/BODY 高度约束（允许 full_page 截取完整内容）
        await self._fix_page_height(page)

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
    ) -> Tuple[bytes, str, float, int, int]:
        """压缩并保存截图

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
            filename = f"screenshot_{self.task_id}_{self.profile_id}_{self.timestamp}.jpg"
            save_path = self.debug_dir / filename
            save_path.write_bytes(compressed)
            save_path_str = str(save_path)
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
    compressed, save_path, scale, ow, oh = processor.compress_and_save(raw_bytes)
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
