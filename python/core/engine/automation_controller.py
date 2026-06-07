# -*- coding: utf-8 -*-
"""
自动化控制器 - 控件点击/填写执行

功能：
- 单选/多选/下拉/文本输入/批量输入/矩阵题 点击执行
- 推进按钮点击 + 页面推进验证
- 随机延迟，模拟人工操作节奏
"""
import asyncio
import logging
import random
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from loguru import logger
from playwright.async_api import Page

logger = logging.getLogger(__name__)


@dataclass
class AutomationConfig:
    """自动化配置"""
    enable_automation: bool = True
    click_retry_times: int = 3
    click_retry_delays: List[int] = field(default_factory=lambda: [500, 1000, 2000])
    page_load_timeout: int = 30000
    network_idle_timeout: int = 15000
    next_button_timeout: int = 15000
    random_delay_range: Tuple[int, int] = (500, 1500)
    element_stable_duration: int = 1000
    element_check_interval: int = 500


class AutomationController:
    """自动化执行控制器"""

    CLICK_MARKER_ID = "sa-click-marker-"

    def __init__(
        self,
        page: Page,
        config: Optional[AutomationConfig] = None,
        browser_id: Optional[str] = None,
    ):
        self.page = page
        self.config = config or AutomationConfig()
        self.browser_id = browser_id or ""
        self._click_counter = 0
        self._filled_controls: set = set()

    # ─────────────────────────────────────────────────────────────────────────
    # 公开 API
    # ─────────────────────────────────────────────────────────────────────────

    async def auto_answer_controls(
        self,
        controls: List[Dict[str, Any]],
    ) -> Tuple[bool, Optional[str]]:
        """自动填写控件

        Returns:
            (是否全部成功, 错误信息)
        """
        if not self.config.enable_automation:
            return True, None

        # 按页面顺序答题（从上到下）
        controls_sorted = sorted(
            controls,
            key=lambda c: c.get("bbox", [0, 0, 0, 0])[1],
        )

        for ctrl in controls_sorted:
            ctrl_id = ctrl.get("control_id", "")
            if ctrl_id in self._filled_controls:
                continue

            kind = ctrl.get("kind", "")
            answer = ctrl.get("recommended_answer")

            if answer is None:
                continue

            # 随机延迟
            await self._random_delay()

            success = False
            try:
                if kind == "single_choice":
                    success = await self._handle_single_choice(ctrl)
                elif kind == "multi_choice":
                    success = await self._handle_multi_choice(ctrl)
                elif kind in ("text_input", "textarea"):
                    success = await self.fill_text(ctrl, str(answer))
                elif kind == "dropdown":
                    success = await self._handle_dropdown(ctrl)
                elif kind in ("batch_text_input", "batch_textarea"):
                    success = await self._handle_batch_text(ctrl)
                elif kind in ("single_choice_matrix", "multi_choice_matrix", "rating_matrix"):
                    success = await self._handle_matrix(ctrl)
                elif kind == "rating":
                    success = await self._handle_rating(ctrl)
                elif kind == "slider":
                    success = await self._handle_slider(ctrl)
                else:
                    logger.debug(f"[Automation] 未知控件类型: {kind}")

                if success:
                    self._filled_controls.add(ctrl_id)

            except Exception as e:
                logger.warning(f"[Automation] 控件 {ctrl_id} 执行失败: {e}")

        return True, None

    async def fill_text(self, ctrl: Dict[str, Any], text: str) -> bool:
        """填写文本控件"""
        bbox = ctrl.get("bbox", [])
        if not bbox:
            return False

        x, y = self._bbox_center(bbox)
        try:
            # 点击激活输入框
            await self._scroll_into_view(x, y)
            await self.page.mouse.click(x, y)
            await asyncio.sleep(0.15)

            # 清空现有内容
            await self.page.keyboard.press("Control+a")
            await self.page.keyboard.press("Backspace")

            # 逐字输入（模拟人工）
            for ch in text:
                await self.page.keyboard.type(ch, delay=random.uniform(30, 80))
                await asyncio.sleep(random.uniform(0.02, 0.05))

            await self._show_click_marker(int(x), int(y), f"输入: {text[:15]}")
            return True

        except Exception as e:
            logger.warning(f"[Automation] 填写文本失败: {e}")
            return False

    async def click_next_button(
        self,
        button_info: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """点击推进按钮

        Args:
            button_info: 可选，包含 bbox/text 的按钮信息
        """
        if button_info and button_info.get("bbox"):
            bbox = button_info["bbox"]
            x, y = self._bbox_center(bbox)
            text = button_info.get("text", "")
            return await self._click_at_position(x, y, f"推进: {text}")

        # 兜底：DOM 查找
        button = await self._find_next_button()
        if button:
            x, y = self._bbox_center(button.get("bbox", []))
            return await self._click_at_position(x, y, "推进(兜底)")

        logger.warning("[Automation] 未找到推进按钮")
        return False

    async def verify_page_advanced(
        self,
        original_url: str,
        original_question_texts: List[str],
        timeout: int = 10000,
    ) -> Tuple[bool, Optional[str]]:
        """验证页面是否推进成功

        Returns:
            (是否推进成功, 原因)
        """
        start = asyncio.get_event_loop().time()
        check_interval = 0.5

        while asyncio.get_event_loop().time() - start < timeout / 1000:
            # 检查 URL
            try:
                current_url = self.page.url
                if current_url != original_url:
                    return True, f"URL 变化: {original_url} → {current_url}"
            except Exception:
                pass

            # 检查页面内容
            try:
                body_text = await self.page.evaluate(
                    "() => (document.body ? (document.body.innerText || document.body.textContent || '') : '').substring(0, 500)"
                ) or ""

                # 原页面内容消失
                disappeared = sum(1 for qt in original_question_texts if qt not in body_text)
                if disappeared >= min(2, len(original_question_texts)):
                    return True, "原页面题干已消失"

                # 新内容出现
                if any(kw in body_text for kw in ["下一步", "下一页", "提交", "感谢", "完成"]):
                    return True, "检测到推进关键词"

            except Exception:
                pass

            await asyncio.sleep(check_interval)

        return False, "页面推进验证超时"

    async def wait_for_page_ready(self) -> bool:
        """等待页面完全就绪"""
        try:
            await self.page.wait_for_load_state("domcontentloaded", timeout=self.config.page_load_timeout)
        except Exception:
            pass

        try:
            await self.page.wait_for_load_state("networkidle", timeout=self.config.network_idle_timeout)
        except Exception:
            pass

        return True

    # ─────────────────────────────────────────────────────────────────────────
    # 题型处理
    # ─────────────────────────────────────────────────────────────────────────

    async def _handle_single_choice(self, ctrl: Dict[str, Any]) -> bool:
        """处理单选题"""
        answer = ctrl.get("recommended_answer")
        options = ctrl.get("options", [])

        # 找到匹配选项
        for opt in options:
            if str(opt.get("label", "")) == str(answer):
                bbox = opt.get("bbox", [])
                if bbox:
                    x, y = self._bbox_center(bbox)
                    desc = f"单选: {answer}"
                    return await self._click_at_position(x, y, desc)

        # 如果答案直接是 bbox
        if isinstance(answer, list) and len(answer) >= 4:
            x, y = self._bbox_center(answer)
            return await self._click_at_position(x, y, f"单选(直接): {answer}")

        return False

    async def _handle_multi_choice(self, ctrl: Dict[str, Any]) -> bool:
        """处理多选题"""
        answers = ctrl.get("recommended_answer", [])
        if not isinstance(answers, list):
            answers = [answers]

        options = ctrl.get("options", [])
        success_count = 0

        for ans in answers:
            for opt in options:
                if str(opt.get("label", "")) == str(ans):
                    bbox = opt.get("bbox", [])
                    if bbox:
                        x, y = self._bbox_center(bbox)
                        if await self._click_at_position(x, y, f"多选: {ans}"):
                            success_count += 1
                        await asyncio.sleep(random.uniform(0.1, 0.3))

        return success_count == len(answers)

    async def _handle_dropdown(self, ctrl: Dict[str, Any]) -> bool:
        """处理下拉框"""
        bbox = ctrl.get("bbox", [])
        if not bbox:
            return False

        x, y = self._bbox_center(bbox)

        # 点击展开下拉框
        await self._scroll_into_view(x, y)
        await self.page.mouse.click(x, y)
        await asyncio.sleep(0.3)

        # 找到并点击选项
        answer = str(ctrl.get("recommended_answer", ""))
        found = await self._select_dropdown_option(answer)
        return found

    async def _select_dropdown_option(self, label: str) -> bool:
        """在下拉框中查找并选择选项"""
        try:
            # 等待选项出现
            await asyncio.sleep(0.2)

            # 通用选项定位
            option_locator = self.page.locator(f"[role='option'], [role='listbox'] option, select option").filter(has_text=label)
            count = await option_locator.count()
            if count > 0:
                await option_locator.first.click()
                return True

        except Exception as e:
            logger.debug(f"[Automation] 下拉框选项选择失败: {e}")

        return False

    async def _handle_batch_text(self, ctrl: Dict[str, Any]) -> bool:
        """处理批量文本输入"""
        options = ctrl.get("options", [])
        answers = ctrl.get("recommended_answer", [])

        if not isinstance(answers, list):
            answers = [answers] if answers else []

        for i, opt in enumerate(options):
            if i >= len(answers):
                break

            bbox = opt.get("bbox", [])
            if not bbox:
                continue

            x, y = self._bbox_center(bbox)
            text = str(answers[i] or "")

            await self._scroll_into_view(x, y)
            await self.page.mouse.click(x, y)
            await asyncio.sleep(0.15)

            await self.page.keyboard.press("Control+a")
            await self.page.keyboard.press("Backspace")

            for ch in text:
                await self.page.keyboard.type(ch, delay=random.uniform(30, 80))

            await asyncio.sleep(random.uniform(0.1, 0.2))

        return True

    async def _handle_matrix(self, ctrl: Dict[str, Any]) -> bool:
        """处理矩阵题（每行作为独立控件）"""
        answer = ctrl.get("recommended_answer")
        options = ctrl.get("options", [])

        if isinstance(answer, list):
            # 多选矩阵：多个选项
            answers = answer
        elif answer:
            answers = [answer]
        else:
            answers = []

        success_count = 0
        for ans in answers:
            for opt in options:
                if str(opt.get("label", "")) == str(ans):
                    bbox = opt.get("bbox", [])
                    if bbox:
                        x, y = self._bbox_center(bbox)
                        if await self._click_at_position(x, y, f"矩阵: {ans}"):
                            success_count += 1
                        await asyncio.sleep(random.uniform(0.1, 0.3))

        return success_count > 0

    async def _handle_rating(self, ctrl: Dict[str, Any]) -> bool:
        """处理评分题"""
        return await self._handle_single_choice(ctrl)

    async def _handle_slider(self, ctrl: Dict[str, Any]) -> bool:
        """处理滑块题"""
        bbox = ctrl.get("bbox", [])
        answer = ctrl.get("recommended_answer", "")
        if not bbox:
            return False

        # 拖动滑块到对应位置
        x1, y1, x2, y2 = bbox[0], bbox[1], bbox[2], bbox[3]
        slider_x = (x1 + x2) / 2
        slider_y = (y1 + y2) / 2

        try:
            await self._scroll_into_view(slider_x, slider_y)
            await self.page.mouse.click(slider_x, slider_y)
            await asyncio.sleep(0.1)

            # 根据答案值点击对应位置（简化处理）
            if isinstance(answer, (int, float)):
                rect = await self.page.evaluate("""() => {
                    const el = document.activeElement || document.querySelector('[type="range"], input[type="range"]');
                    if (!el) return null;
                    const r = el.getBoundingClientRect();
                    return { x: r.left, y: r.top, w: r.width };
                }""")
                if rect:
                    target_x = rect["x"] + rect["w"] * float(answer) / 10
                    await self.page.mouse.click(target_x, rect["y"])

            return True
        except Exception as e:
            logger.warning(f"[Automation] 滑块操作失败: {e}")
            return False

    # ─────────────────────────────────────────────────────────────────────────
    # 核心操作
    # ─────────────────────────────────────────────────────────────────────────

    async def _click_at_position(
        self,
        x: float,
        y: float,
        description: str = "",
        retry: int = 2,
    ) -> bool:
        """在绝对坐标点击"""
        for attempt in range(retry + 1):
            try:
                await self._scroll_into_view(x, y)
                await self.page.mouse.click(x, y)
                await self._show_click_marker(int(x), int(y), description)
                return True
            except Exception as e:
                delay = self.config.click_retry_delays[attempt] if attempt < len(self.config.click_retry_delays) else 1000
                logger.debug(f"[Automation] 点击失败 (attempt {attempt+1}): {e}, 等待 {delay}ms")
                await asyncio.sleep(delay / 1000)

        return False

    async def _scroll_into_view(self, x: float, y: float) -> float:
        """滚动元素到视口内，返回实际偏移"""
        try:
            result = await self.page.evaluate("""async (px, py) => {
                const scrollX = window.scrollX;
                const scrollY = window.scrollY;
                const vpW = window.innerWidth;
                const vpH = window.innerHeight;

                // 目标元素的绝对位置
                const absX = px + scrollX;
                const absY = py + scrollY;

                // 计算需要滚动的量
                let scrollByX = 0;
                let scrollByY = 0;

                if (absY > scrollY + vpH - 50) {
                    scrollByY = absY - scrollY - vpH + 100;
                } else if (absY < scrollY + 50) {
                    scrollByY = absY - scrollY - 50;
                }

                if (scrollByY !== 0) {
                    window.scrollBy({ left: 0, top: scrollByY, behavior: 'smooth' });
                    await new Promise(r => setTimeout(r, 300));
                }

                return { scrollByX, scrollByY, scrollY: window.scrollY };
            }""", x, y)
            return result.get("scrollY", 0) if result else 0
        except Exception as e:
            logger.debug(f"[Automation] 滚动失败: {e}")
            return 0

    async def _find_next_button(self) -> Optional[Dict[str, Any]]:
        """兜底查找推进按钮"""
        keywords = [
            "下一步", "下一页", "提交", "继续", "next", "submit", "continue",
            "next step", "next page", "submit survey",
            "提交问卷", "完成答题",
        ]

        try:
            result = await self.page.evaluate("""() => {
                const buttons = document.querySelectorAll(
                    'button, input[type="submit"], input[type="button"], a[role="button"], ' +
                    '[class*="btn"][class*="next"], [class*="btn"][class*="submit"], ' +
                    '[class*="button"][class*="next"], [class*="next-btn"], ' +
                    '[class*="submit-btn"], .btn-next, .btn-submit, .next-btn, .submit-btn'
                );

                let best = null;
                let bestScore = 0;

                const inViewport = (el) => {
                    const rect = el.getBoundingClientRect();
                    return rect.top < window.innerHeight && rect.bottom > 0;
                };

                for (const btn of buttons) {
                    const text = (btn.innerText || btn.value || btn.title || '').trim();
                    const style = window.getComputedStyle(btn);
                    if (!text || style.display === 'none' || style.visibility === 'hidden') continue;

                    let score = 0;
                    const lower = text.toLowerCase();

                    // 视口内优先
                    if (inViewport(btn)) score += 5;

                    // 关键词匹配
                    const kws = ['下一步','下一页','提交','继续','next','submit','continue','next step','next page'];
                    for (const kw of kws) {
                        if (lower.includes(kw.toLowerCase())) { score += 10; break; }
                    }

                    // 页面下方优先
                    const rect = btn.getBoundingClientRect();
                    score += rect.top / 100;

                    // 按钮面积
                    score += (rect.width * rect.height) / 10000;

                    if (score > bestScore) {
                        bestScore = score;
                        const dpr = window.devicePixelRatio || 1;
                        best = {
                            text,
                            bbox: [
                                rect.left / dpr,
                                rect.top / dpr,
                                rect.right / dpr,
                                rect.bottom / dpr,
                            ],
                            score,
                        };
                    }
                }

                return best;
            }""")

            if result and result.get("bbox"):
                return result

        except Exception as e:
            logger.debug(f"[Automation] 推进按钮兜底查找失败: {e}")

        return None

    # ─────────────────────────────────────────────────────────────────────────
    # 工具方法
    # ─────────────────────────────────────────────────────────────────────────

    def _bbox_center(self, bbox: List[float]) -> Tuple[float, float]:
        """获取 bbox 中心"""
        if not bbox or len(bbox) < 4:
            return 0, 0
        x1, y1, x2, y2 = bbox[0], bbox[1], bbox[2], bbox[3]
        return (x1 + x2) / 2, (y1 + y2) / 2

    async def _random_delay(self) -> None:
        """随机延迟"""
        mn, mx = self.config.random_delay_range
        await asyncio.sleep(random.uniform(mn / 1000, mx / 1000))

    async def _show_click_marker(self, x: int, y: int, description: str = "") -> None:
        """在页面上显示点击标记"""
        self._click_counter += 1
        marker_id = f"{self.CLICK_MARKER_ID}{self._click_counter}"
        safe_desc = description.replace("'", "\\'").replace("\n", " ").strip()[:50]

        try:
            await self.page.evaluate(f"""() => {{
                document.querySelectorAll('[id^="{self.CLICK_MARKER_ID}"]').forEach(el => el.remove());
                const marker = document.createElement('div');
                marker.id = '{marker_id}';
                marker.style.cssText = 'position:fixed;left:{x}px;top:{y}px;transform:translate(-50%,-50%);pointer-events:none;z-index:99999;width:40px;height:40px;border:3px solid #ff4757;border-radius:50%;';
                const dot = document.createElement('div');
                dot.style.cssText = 'position:absolute;width:12px;height:12px;background:#ff4757;border-radius:50%;top:50%;left:50%;transform:translate(-50%,-50%);box-shadow:0 0 8px rgba(255,71,87,.8);';
                marker.appendChild(dot);
                const label = document.createElement('div');
                label.style.cssText = 'position:absolute;top:28px;left:50%;transform:translateX(-50%);background:rgba(0,0,0,.8);color:white;padding:2px 6px;border-radius:4px;font-size:11px;white-space:nowrap;';
                label.textContent = '{safe_desc}';
                marker.appendChild(label);
                document.body.appendChild(marker);
                setTimeout(() => marker.remove(), 2000);
            }}""")
        except Exception:
            pass
