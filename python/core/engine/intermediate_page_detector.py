# -*- coding: utf-8 -*-
"""
中间页面探测器 - 页面稳定性检测

多级检测策略：
- Level 1: 网络状态（document.readyState）
- Level 2: DOM 加载指示器（spinner / loading class）
- Level 3: 文本内容关键词（"加载中"/"感谢"/"错误"等）
- Level 4: HTML hash 稳定性（DOM 不变化持续 1s+）
"""
import asyncio
import time
from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable, Dict, Optional, Tuple

from loguru import logger
from playwright.async_api import Page

# page.evaluate / page.content 的超时上限（秒）
EVALUATE_TIMEOUT = 2.0


async def _safe_evaluate(page: Page, expression: str, timeout: float = EVALUATE_TIMEOUT) -> Optional[Any]:
    """对 page.evaluate() 包装超时，防止浏览器卡死"""
    try:
        return await asyncio.wait_for(page.evaluate(expression), timeout=timeout)
    except asyncio.TimeoutError:
        logger.debug("[PageDetector] page.evaluate() 超时，判定为页面卡死")
        return None
    except Exception as e:
        logger.debug(f"[PageDetector] page.evaluate() 异常: {e}")
        return None


async def _safe_content(page: Page, timeout: float = EVALUATE_TIMEOUT) -> Optional[str]:
    """对 page.content() 包装超时"""
    try:
        return await asyncio.wait_for(page.content(), timeout=timeout)
    except asyncio.TimeoutError:
        logger.debug("[PageDetector] page.content() 超时，判定为页面卡死")
        return None
    except Exception as e:
        logger.debug(f"[PageDetector] page.content() 异常: {e}")
        return None


class PageState(Enum):
    """页面状态枚举"""
    UNKNOWN = "unknown"
    LOADING = "loading"           # 加载中
    TRANSITION = "transition"     # 页面跳转过渡
    STABLE = "stable"             # 稳定问卷页
    NOTICE = "notice"             # 提醒/公告页
    ERROR = "error"               # 错误页
    COMPLETION = "completion"      # 完成页
    CHROME_ERROR = "chrome_error" # Chrome 错误页


# Chrome 错误页面关键词
CHROME_ERROR_KEYWORDS = [
    "ERR_CONNECTION_REFUSED", "ERR_CONNECTION_TIMED_OUT", "ERR_NAME_NOT_RESOLVED",
    "ERR_INTERNET_DISCONNECTED", "ERR_NETWORK_IO_SUSPENDED", "ERR_NETWORK_CHANGED",
    "ERR_PROXY_CONNECTION_FAILED", "DNS_PROBE_FINISHED_NXDOMAIN",
    "DNS_PROBE_FINISHED_BAD_CONFIG", "无法访问此网站", "未连接到互联网",
    "此网页无法正常运作", "err_name_not_resolved", "err_connection_timed_out",
    "err_connection_refused", "connection timed out", "no internet",
    "no internet connection", "check your internet connection",
    "your internet is not working", "ERR_EMPTY_RESPONSE", "ERR_CONNECTION_RESET",
    "ERR_SSL_PROTOCOL_ERROR", "ERR_CERT_DATE_INVALID", "ERR_CERT_COMMON_NAME_INVALID",
    "ERR_TUNNEL_CONNECTION_FAILED", "ERR_SOCKS_CONNECTION_FAILED",
    "无法显示此网页", "找不到该网页", "net::ERR_", "status: failed",
    "failed to load", "could not connect", "connection refused",
    "site can't be reached", "took too long to respond",
    "the page is not working", "the connection was reset", "server not found",
    "too many redirects", "bad gateway", "service unavailable",
    "gateway timeout", "503 error", "502 error", "500 error",
    "404 not found", "400 bad request", "access denied", "forbidden",
    "unauthorized", "ssl error", "secure connection failed",
]

# 加载中关键词
LOADING_KEYWORDS = ["加载中", "loading", "加载中...", "正在加载", "加载中，请稍候",
                    "loading...", "please wait", "加载", "读取中"]

# 完成页关键词
COMPLETION_KEYWORDS = ["感谢", "完成", "已提交", "提交成功", "谢谢", "thank you",
                        "survey completed", "completed", "已答完", "答题完成",
                        "submit success", "submission received"]

# 错误页关键词
ERROR_KEYWORDS = ["错误", "error", "出错了", "页面错误", "系统错误", "抱歉"]


@dataclass
class DetectionResult:
    """检测结果"""
    state: PageState
    reason: str
    details: Dict[str, Any]


class IntermediatePageDetector:
    """中间页面探测器"""

    DEFAULT_MAX_WAIT_TIME = 15.0
    DEFAULT_CHECK_INTERVAL = 1.0
    DEFAULT_STABLE_THRESHOLD = 1.0
    DEFAULT_MIN_CONTENT_LENGTH = 50

    def __init__(
        self,
        max_wait_time: float = DEFAULT_MAX_WAIT_TIME,
        check_interval: float = DEFAULT_CHECK_INTERVAL,
        stable_threshold: float = DEFAULT_STABLE_THRESHOLD,
        min_content_length: int = DEFAULT_MIN_CONTENT_LENGTH,
    ):
        self.max_wait_time = max_wait_time
        self.check_interval = check_interval
        self.stable_threshold = stable_threshold
        self.min_content_length = min_content_length
        self._last_html_hash: Optional[int] = None
        self._stable_start_time: Optional[float] = None

    async def detect(self, page: Page) -> DetectionResult:
        """检测当前页面状态"""
        try:
            result = await self._check_network_state(page)
            if result:
                return result

            result = await self._check_dom_state(page)
            if result:
                return result

            result = await self._check_text_content(page)
            if result:
                return result

            result = await self._check_stability(page)
            if result:
                return result

            return DetectionResult(state=PageState.STABLE, reason="页面内容稳定", details={})
        except Exception as e:
            logger.error(f"[PageDetector] 检测异常: {e}")
            return DetectionResult(state=PageState.UNKNOWN, reason=str(e), details={})

    async def _check_network_state(self, page: Page) -> Optional[DetectionResult]:
        """Level 1: 网络状态检测"""
        try:
            ready_state = await _safe_evaluate(page, "() => document.readyState")
            if ready_state == "loading":
                return DetectionResult(
                    state=PageState.LOADING,
                    reason="document.readyState = loading",
                    details={"readyState": ready_state},
                )
        except Exception:
            pass
        return None

    async def _check_dom_state(self, page: Page) -> Optional[DetectionResult]:
        """Level 2: DOM 状态检测（loading 指示器）"""
        try:
            has_loading = await _safe_evaluate(page, """() => {
                const loaders = document.querySelectorAll(
                    '[class*="loading"], [class*="spinner"], [class*="loader"], ' +
                    '[id*="loading"], [id*="spinner"], [role="progressbar"], ' +
                    '[class*="LOADING"], [class*="LOADER"], .loading-mask, .spinner'
                );
                let visibleCount = 0;
                for (const el of loaders) {
                    const style = window.getComputedStyle(el);
                    if (style.display !== 'none' && style.visibility !== 'hidden' && parseFloat(style.opacity) > 0) {
                        visibleCount++;
                    }
                }
                return visibleCount;
            }""")
            if has_loading and has_loading > 0:
                return DetectionResult(
                    state=PageState.LOADING,
                    reason="检测到加载指示器",
                    details={"loader_count": has_loading},
                )
        except Exception:
            pass
        return None

    async def _check_text_content(self, page: Page) -> Optional[DetectionResult]:
        """Level 3: 文本内容关键词检测"""
        try:
            body_text = await _safe_evaluate(page, """() => {
                const body = document.body;
                if (!body) return '';
                const clone = body.cloneNode(true);
                const scripts = clone.querySelectorAll('script, style, noscript, iframe');
                scripts.forEach(el => el.remove());
                return clone.innerText || clone.textContent || '';
            }""")
            if not body_text:
                return None

            text_lower = body_text.lower()[:2000]  # 只检查前 2000 字符

            # Chrome 错误页（最高优先级）
            for kw in CHROME_ERROR_KEYWORDS:
                if kw.lower() in text_lower:
                    return DetectionResult(
                        state=PageState.CHROME_ERROR,
                        reason=f"检测到 Chrome 错误: {kw}",
                        details={"keyword": kw},
                    )

            # 完成页
            for kw in COMPLETION_KEYWORDS:
                if kw in body_text:
                    return DetectionResult(
                        state=PageState.COMPLETION,
                        reason=f"检测到完成页: {kw}",
                        details={"keyword": kw},
                    )

            # 错误页
            for kw in ERROR_KEYWORDS:
                if kw in body_text:
                    return DetectionResult(
                        state=PageState.ERROR,
                        reason=f"检测到错误页: {kw}",
                        details={"keyword": kw},
                    )

            # 加载中
            for kw in LOADING_KEYWORDS:
                if kw.lower() in text_lower:
                    return DetectionResult(
                        state=PageState.LOADING,
                        reason=f"检测到加载中: {kw}",
                        details={"keyword": kw},
                    )

        except Exception:
            pass
        return None

    async def _check_stability(self, page: Page) -> Optional[DetectionResult]:
        """Level 4: 稳定性检测（HTML hash 对比）"""
        try:
            html_hash = await _safe_evaluate(page, """() => {
                // 简单 hash：取 body.innerText 前 3000 字符
                const text = (document.body ? (document.body.innerText || document.body.textContent || '') : '');
                let hash = 0;
                const s = text.substring(0, 3000);
                for (let i = 0; i < s.length; i++) {
                    const ch = s.charCodeAt(i);
                    hash = ((hash << 5) - hash) + ch;
                    hash = hash & hash;
                }
                return hash;
            }""")

            if html_hash is None:
                return DetectionResult(state=PageState.UNKNOWN, reason="无法获取页面 hash", details={})

            if self._last_html_hash is None:
                self._last_html_hash = html_hash
                self._stable_start_time = time.time()
                return DetectionResult(
                    state=PageState.TRANSITION,
                    reason="首次采样，等待稳定",
                    details={"hash": html_hash},
                )

            if html_hash != self._last_html_hash:
                # 页面内容变化，重置稳定性计时
                self._last_html_hash = html_hash
                self._stable_start_time = time.time()
                return DetectionResult(
                    state=PageState.TRANSITION,
                    reason="页面内容正在变化",
                    details={"hash": html_hash},
                )

            # 内容未变，检查稳定时长
            if self._stable_start_time is not None:
                stable_duration = time.time() - self._stable_start_time
                if stable_duration >= self.stable_threshold:
                    return None  # 稳定，交给上层处理

            return DetectionResult(
                state=PageState.TRANSITION,
                reason=f"等待稳定 ({(time.time() - self._stable_start_time):.1f}s)",
                details={"hash": html_hash, "stable_for": time.time() - self._stable_start_time},
            )
        except Exception:
            pass
        return None

    async def wait_for_stable(
        self,
        page: Page,
        on_transition_callback: Optional[Callable[[DetectionResult], None]] = None,
    ) -> Tuple[DetectionResult, bool]:
        """等待页面稳定

        Returns:
            (最终检测结果, 是否等待了（True=正常等待结束，False=超时）)
        """
        start_time = time.time()
        waited = False

        while time.time() - start_time < self.max_wait_time:
            result = await self.detect(page)

            if result.state == PageState.STABLE:
                return result, waited

            if result.state in (PageState.COMPLETION, PageState.CHROME_ERROR, PageState.ERROR):
                return result, waited

            if on_transition_callback:
                on_transition_callback(result)

            waited = True
            await asyncio.sleep(self.check_interval)

        # 超时
        return DetectionResult(
            state=PageState.UNKNOWN,
            reason=f"等待超时（{self.max_wait_time}s）",
            details={},
        ), waited

    def reset(self) -> None:
        """重置历史状态"""
        self._last_html_hash = None
        self._stable_start_time = None
