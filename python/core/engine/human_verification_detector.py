# -*- coding: utf-8 -*-
"""
人机验证检测器 - 检测验证码、滑块等

触发条件（置信度 >= 3 → 判定为验证码）：
- 强信号（权重 3）：滑块拖动 / 拼图 / "i am not a robot"
- 中等信号（权重 2）：验证码 / 人机验证 / 安全检查
- 控件类型信号：captcha / slider / geetest
- 页面特征信号
"""
import json
from typing import Any, Dict, Optional

from loguru import logger


class HumanVerificationDetector:
    """人机验证检测器"""

    # 强信号关键词（权重 3）
    STRONG_KEYWORDS = [
        "i am not a robot", "i'm not a robot", "not a robot",
        "点击验证", "请点击", "滑动验证", "滑动解锁",
        "滑块验证", "拖动滑块", "拼图验证", "拼图解锁",
        "验证滑动", "向右滑动", "向左滑动",
        "geetest", "geetest", "极验",
        "Nacaptcha", "nvcaptcha",
        "智能验证", "行为验证",
        "slider captcha", "puzzle captcha",
        "drag the", "drag to", "slide to",
        "turnstile", "cloudflare", "cf-challenge",
        "hcaptcha", "hCaptcha",
    ]

    # 中等信号关键词（权重 2）
    MEDIUM_KEYWORDS = [
        "验证码", "人机验证", "人机校验", "安全验证",
        "安全检查", "身份验证", "身份校验",
        "captcha", "CAPTCHA",
        "安全验证", "安全检测",
        "请在下方", "请完成验证",
    ]

    # 控件类型关键词（权重 3）
    CONTROL_CLASSES = [
        "captcha", "slider", "slider-captcha", "geetest",
        "nvcaptcha", "nvcaptcha", "n-code", "ncaptcha",
        "hcaptcha", "cf-challenge", "cf-turnstile",
        "slider-puzzle", "puzzle", "slider-wrapper",
    ]

    def __init__(self, threshold: float = 3.0):
        self.threshold = threshold

    async def detect(self, page) -> tuple[bool, Dict[str, Any]]:
        """检测页面是否包含人机验证（仅考虑可见元素/文本）

        Returns:
            (is_verification_page, details)
        """
        try:
            page_text = await self._get_page_text(page)
            page_html = await self._get_page_html(page)
            control_classes = await self._get_captcha_classes(page)

            confidence = 0
            matched = []

            # 控件类型检测（权重 3），仅可见控件
            for cls in control_classes:
                if any(kw in cls.lower() for kw in CONTROL_CLASSES):
                    confidence += 3
                    matched.append(f"control:{cls}")

            # 强信号关键词（权重 3），仅可见文本
            for kw in self.STRONG_KEYWORDS:
                if await self._has_visible_keyword(page, kw):
                    confidence += 3
                    matched.append(f"strong:{kw}")
                    break

            # 中等信号关键词（权重 2），仅可见文本
            for kw in self.MEDIUM_KEYWORDS:
                if await self._has_visible_keyword(page, kw):
                    confidence += 2
                    matched.append(f"medium:{kw}")
                    break

            details = {
                "confidence": confidence,
                "threshold": self.threshold,
                "matched": matched[:5],
                "is_verification": confidence >= self.threshold,
            }

            if details["is_verification"]:
                logger.warning(f"[HumanVerification] 检测到人机验证页: {matched[:3]}")

            return details["is_verification"], details

        except Exception as e:
            logger.error(f"[HumanVerification] 检测失败: {e}")
            return False, {"confidence": 0, "error": str(e)}

    async def _get_page_text(self, page) -> str:
        """获取页面文本"""
        try:
            return await page.evaluate("""() => {
                const body = document.body;
                if (!body) return '';
                const clone = body.cloneNode(true);
                const rm = clone.querySelectorAll('script, style, noscript, iframe, svg');
                rm.forEach(el => el.remove());
                return (clone.innerText || clone.textContent || '').substring(0, 3000);
            }""") or ""
        except Exception:
            return ""

    async def _get_page_html(self, page) -> str:
        """获取页面 HTML（截取 body 内容）"""
        try:
            return await page.evaluate("""() => {
                const body = document.body;
                if (!body) return '';
                return body.innerHTML.substring(0, 5000);
            }""") or ""
        except Exception:
            return ""

    def _is_visible_js(self) -> str:
        """返回判断元素是否可见的 JS 函数体（供 evaluate 注入）"""
        return """
            function isVisible(el) {
                if (!el) return false;
                const style = window.getComputedStyle(el);
                if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
                    return false;
                }
                const rect = el.getBoundingClientRect();
                if (rect.width === 0 || rect.height === 0) return false;
                return true;
            }
        """

    async def _has_visible_keyword(self, page, keyword: str) -> bool:
        """检查页面中是否存在可见的指定关键词"""
        try:
            js = self._is_visible_js()
            script = """
            () => {
                __IS_VISIBLE_JS__
                const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null, false);
                const kw = __KEYWORD__;
                const kwLower = kw.toLowerCase();
                let node;
                while (node = walker.nextNode()) {
                    if (node.textContent.toLowerCase().includes(kwLower)) {
                        let el = node.parentElement;
                        while (el && el !== document.body) {
                            if (!isVisible(el)) break;
                            el = el.parentElement;
                        }
                        if (el === document.body) return true;
                    }
                }
                return false;
            }
            """
            script = script.replace("__IS_VISIBLE_JS__", js)
            script = script.replace("__KEYWORD__", json.dumps(keyword))
            return await page.evaluate(script)
        except Exception:
            return False

    async def _get_captcha_classes(self, page) -> list:
        """获取可疑 captcha 类名（仅可见元素）"""
        try:
            js = self._is_visible_js()
            return await page.evaluate("""() => {
                """ + js + """
                const selectors = '[class*="captcha"], [class*="slider"], [class*="geetest"], ' +
                                  '[id*="captcha"], [id*="slider"], [id*="geetest"], ' +
                                  '[class*="challenge"], [class*="turnstile"], [class*="hcaptcha"]';
                const els = document.querySelectorAll(selectors);
                for (const el of els) {
                    if (isVisible(el)) {
                        return [el.className, el.id].filter(Boolean);
                    }
                }
                return [];
            }""") or []
        except Exception:
            return []
