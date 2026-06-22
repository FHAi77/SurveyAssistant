# -*- coding: utf-8 -*-
"""
问卷自动化引擎 - 主循环调度器

每个窗口 = 一个 SurveyEngine 实例，运行在独立线程中。
主循环：页面稳定性检测 → 截图 → VLM识别 → 坐标转换/修正 → LLM答案生成 → 自动化执行 → 验证推进
"""
import asyncio
import json
import re
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from loguru import logger

from core.engine.answer_generator import AnswerGenerator
from core.engine.automation_controller import AutomationConfig, AutomationController
from core.engine.coordinate_corrector import dispatch_bbox_correction
from core.engine.coordinate_transformer import CoordinateTransformer
from core.engine.database_migration import (
    create_automation_session,
    get_history_answers,
    get_persona,
    save_confirmed_answer,
    save_persona,
    update_session_status,
)
from core.engine.human_intervention_manager import HumanInterventionManager
from core.engine.human_verification_detector import HumanVerificationDetector
from core.engine.intermediate_page_detector import (
    DetectionResult,
    IntermediatePageDetector,
    PageState,
)
from core.engine.persona_generator import PersonaGenerator
from core.engine.screenshot_processor import capture_and_process_screenshot
from core.engine.vision_analyzer import VisionAnalyzer


def _select_work_page(
    pages: List[Any], exclude_url: Optional[str] = None
) -> Optional[Any]:
    """选择自动化操作的目标页面

    指纹浏览器通常会先打开一个启动页/配置页 tab，问卷目标页面在第二个 tab。
    因此取启动页之后的第一个页面；若只有一个页面则取该页面。

    如果提供了 exclude_url，则优先选择 url 不等于该值的 tab，避免选到启动页。
    """
    if not pages:
        return None
    try:
        urls = [getattr(p, "url", "") for p in pages]
    except Exception:
        urls = []

    if exclude_url:
        for idx, p in enumerate(pages):
            p_url = urls[idx] if idx < len(urls) else getattr(p, "url", "")
            if p_url != exclude_url:
                logger.info(
                    f"[_select_work_page] 排除启动页 {exclude_url}，"
                    f"选择第 {idx + 1} 个 tab: {urls}"
                )
                return p
        logger.warning(
            f"[_select_work_page] 所有 tab 均与启动页 {exclude_url} 相同，"
            f"回退到默认选择: {urls}"
        )

    if len(pages) >= 2:
        logger.info(f"[_select_work_page] 选择第 2 个 tab 作为工作页面: {urls}")
        return pages[1]
    logger.info(f"[_select_work_page] 仅有一个 tab，选择该页面: {urls}")
    return pages[0]


@dataclass
class EngineConfig:
    """引擎配置"""
    enable_automation: bool = True
    enable_vision_cache: bool = True
    max_retries: int = 3
    auto_stop_keywords: str = ""
    random_delay_range: Tuple[int, int] = (500, 2000)
    save_original_screenshot: bool = False
    enable_click_execution: bool = True
    screenshot_quality: int = 70
    auto_restart_keywords: str = ""
    max_restart_count: int = 5
    captcha_threshold: float = 3.0
    page_stable_max_wait: int = 15
    page_stable_duration: int = 1
    task_prompt: str = ""
    persona_prompt: str = ""


@dataclass
class EngineState:
    """引擎状态"""
    status: str = "idle"       # idle / running / paused / completed / failed
    current_page_url: str = ""
    current_state: str = ""     # screenshot / vision / answer / automation / waiting
    human_intervention_count: int = 0
    steps_completed: int = 0
    error_message: str = ""


class SurveyEngine:
    """问卷自动化引擎"""

    def __init__(
        self,
        task_id: int,
        browser_id: int,
        page,
        ws_endpoint: str,
        slot_id: str,
        config: Optional[EngineConfig] = None,
        auto_stop_keywords: str = "",
        automation_ctrl_cfg: Optional[Dict[str, Any]] = None,
        thread: Optional[Any] = None,
    ):
        self.task_id = task_id
        self.browser_id = browser_id
        self.page = page
        self.ws_endpoint = ws_endpoint
        self.slot_id = slot_id
        self.config = config or EngineConfig()
        self.auto_stop_keywords = auto_stop_keywords or ""
        self.automation_ctrl_cfg = automation_ctrl_cfg or {}
        self._thread = thread
        # 编译停止关键词正则
        self._stop_keywords_re: Optional[re.Pattern] = None
        if self.auto_stop_keywords:
            try:
                self._stop_keywords_re = re.compile(self.auto_stop_keywords)
            except re.error:
                logger.warning(f"[SurveyEngine] 无效的停止关键词正则: {self.auto_stop_keywords}")
                self._stop_keywords_re = None

        self.state = EngineState()
        self.session_id = str(uuid.uuid4())
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._running = False
        self.step_index = 0

        # 子服务
        self.page_detector = IntermediatePageDetector()
        self.vision_analyzer = VisionAnalyzer()
        self.answer_generator = AnswerGenerator()
        self.persona_generator = PersonaGenerator()
        self.human_detector = HumanVerificationDetector()
        self.human_mgr = HumanInterventionManager()

        # 自动化配置
        ac_kwargs = {
            "enable_automation": self.config.enable_automation and self.config.enable_click_execution,
            "random_delay_range": self.config.random_delay_range,
        }
        ac_kwargs.update(self.automation_ctrl_cfg)
        self.automation_config = AutomationConfig(**ac_kwargs)

        logger.info(f"[SurveyEngine] 初始化 task={task_id} slot={slot_id} session={self.session_id}")

    def _check_auto_stop(self, page_text: str) -> bool:
        """检查是否命中自动停止关键词"""
        if not self._stop_keywords_re or not page_text:
            return False
        return bool(self._stop_keywords_re.search(page_text))

    async def run(self) -> Dict[str, Any]:
        """运行自动化主循环"""
        self._running = True
        self.state.status = "running"

        # 创建会话记录
        await create_automation_session(self.task_id, self.slot_id, self.session_id)

        try:
            # 生成画像（每个窗口独立画像）
            await self._ensure_persona()

            while self._running:
                if self._stop_event.is_set():
                    break

                # 暂停支持
                if self._pause_event.is_set():
                    self.state.current_state = "waiting"
                    await asyncio.sleep(1)
                    continue

                # 主循环迭代
                step_result = await self._run_step()
                self.state.steps_completed += 1

                if step_result.get("should_stop"):
                    break

        except Exception as e:
            logger.error(f"[SurveyEngine] 主循环异常: {e}")
            self.state.status = "failed"
            self.state.error_message = str(e)
            await update_session_status(self.session_id, "failed")

        finally:
            self._running = False
            self.state.status = "completed"
            await update_session_status(self.session_id, "completed")

        return {
            "session_id": self.session_id,
            "status": self.state.status,
            "steps_completed": self.state.steps_completed,
        }

    async def _reconnect_page(self) -> bool:
        """尝试重新建立 CDP 连接并更新 self.page

        由 WindowManager 查询新的 ws_endpoint，再由本引擎所在的线程创建 Playwright
        连接，避免跨线程使用 Playwright 对象。
        """
        if self._thread is None:
            logger.error(f"[SurveyEngine] 未绑定引擎线程，无法重连 browser={self.browser_id}")
            return False

        from core.engine.window_manager import get_window_manager

        wm = get_window_manager()
        new_ws_endpoint = await wm.reconnect_cdp(browser_id=self.browser_id)
        if not new_ws_endpoint:
            logger.warning(f"[SurveyEngine] 无法获取新的 ws_endpoint，重连失败 browser={self.browser_id}")
            return False

        new_page = await self._thread.reconnect_cdp(new_ws_endpoint)
        if not new_page:
            logger.warning(f"[SurveyEngine] 引擎线程重连失败 browser={self.browser_id}")
            return False

        self.page = new_page
        self.ws_endpoint = new_ws_endpoint
        logger.info(f"[SurveyEngine] CDP 重连成功 browser={self.browser_id}")
        return True

    async def _run_step(self) -> Dict[str, Any]:
        """执行单个步骤，并在结束时持久化步骤日志"""
        self.step_index += 1
        self._current_step_log = {
            "state": self.state.current_state or "running",
            "image_path": "",
            "llm_json": None,
            "actions_json": None,
            "result_json": None,
        }

        try:
            result = await self._run_step_inner()
            self._current_step_log["result_json"] = result
            return result
        except Exception as e:
            logger.exception(f"[SurveyEngine] 步骤执行异常: {e}")
            self._current_step_log["result_json"] = {"error": str(e)}
            raise
        finally:
            self._save_automation_step(
                state=self._current_step_log["state"] or self.state.current_state or "unknown",
                image_path=self._current_step_log["image_path"],
                llm_json=self._current_step_log["llm_json"],
                actions_json=self._current_step_log["actions_json"],
                result_json=self._current_step_log["result_json"],
            )

    async def _run_step_inner(self) -> Dict[str, Any]:
        """执行单个步骤核心逻辑"""
        result = {"should_stop": False}

        # 连接检测：如果 CDP 连接已断开，尝试重连
        try:
            await self.page.evaluate("() => 1")
        except Exception as e:
            err_str = str(e)
            if any(x in err_str for x in ["TargetClosedError", "WebSocket", "Protocol error", "Connection closed"]):
                logger.warning(f"[SurveyEngine] CDP 连接已断开（预检测）: {err_str}")
                if await self._reconnect_page():
                    await asyncio.sleep(1)
                else:
                    logger.warning(f"[SurveyEngine] CDP 重连失败，停止引擎")
                    result["should_stop"] = True
                    return result

        # 1. 页面稳定性检测
        self.state.current_state = "detecting"
        detection, waited = await self.page_detector.wait_for_stable(self.page)

        if detection.state == PageState.COMPLETION:
            logger.info("[SurveyEngine] 检测到完成页，停止自动化")
            result["should_stop"] = True
            return result

        if detection.state == PageState.CHROME_ERROR:
            logger.error("[SurveyEngine] 检测到 Chrome 错误页")
            result["should_stop"] = True
            return result

        if detection.state == PageState.ERROR:
            logger.warning(f"[SurveyEngine] 检测到错误页: {detection.reason}")
            result["should_stop"] = True
            return result

        if detection.state == PageState.LOADING:
            logger.info(f"[SurveyEngine] 页面加载中，等待... ({detection.reason})")
            await asyncio.sleep(2)
            return result

        # 2. 截图
        self.state.current_state = "screenshot"
        screenshot_result = await capture_and_process_screenshot(
            self.page,
            task_id=self.task_id,
            profile_id=self.slot_id,
        )

        if not screenshot_result.get("ok"):
            error = screenshot_result.get("error", "")
            if error.startswith("CONNECTION_LOST:"):
                logger.warning(f"[SurveyEngine] CDP 连接已断开，尝试重连: {error}")
                if await self._reconnect_page():
                    await asyncio.sleep(1)
                    return result
                else:
                    logger.warning(f"[SurveyEngine] CDP 重连失败，停止引擎")
                    result["should_stop"] = True
                    return result
            logger.warning(f"[SurveyEngine] 截图失败: {error}")
            await asyncio.sleep(3)
            return result

        self._current_step_log["image_path"] = screenshot_result.get("saved_path", "")

        # 3. 人机验证检测
        is_verification, hv_details = await self.human_detector.detect(self.page)
        if is_verification:
            logger.warning(f"[SurveyEngine] 检测到人机验证: {hv_details.get('matched', [])}")
            self.state.human_intervention_count += 1
            self.state.current_state = "human_intervention"
            self.state.status = "waiting_human"
            # 同步 DB，让前端轮询到 waiting_human 状态并弹出人工介入提示
            self._update_db_automation_status("waiting_human", "human_intervention")

            screenshot_b64 = screenshot_result.get("img_b64", "")
            iv_id = self.human_mgr.request_intervention(
                task_id=self.task_id,
                slot_id=self.slot_id,
                session_id=self.session_id,
                reason=f"检测到人机验证: {hv_details.get('matched', ['未知'])[0]}",
                screenshot_b64=screenshot_b64,
            )

            resolution = await self.human_mgr.wait_for_resolution(iv_id)
            # 介入结束后恢复 running 状态
            self.state.status = "running"
            self._update_db_automation_status("running", "")
            if resolution in ("abort", "timeout"):
                result["should_stop"] = True
                return result

            self.page_detector.reset()
            return result

        # 4. VLM 视觉识别
        self.state.current_state = "vision"
        task_prompt_val = self.config.task_prompt or ""
        vision_data = await self.vision_analyzer.analyze_page(
            self.page,
            task_id=self.task_id,
            profile_id=self.slot_id,
            screenshot_result=screenshot_result,
            task_prompt=task_prompt_val,
        )
        self._current_step_log["llm_json"] = vision_data

        if not vision_data.get("controls"):
            logger.warning("[SurveyEngine] VLM 未识别到控件，可能页面已推进或异常")
            result["should_stop"] = True
            return result

        # 检查自动停止关键词（基于 page_text）
        page_text = vision_data.get("page_text", "")
        if self._check_auto_stop(page_text):
            logger.info(f"[SurveyEngine] 命中自动停止关键词，停止自动化 (page_text: {page_text[:50]})")
            result["should_stop"] = True
            return result

        # 5. 坐标转换
        transformer = CoordinateTransformer(
            original_width=screenshot_result["original_width"],
            original_height=screenshot_result["original_height"],
            scale_ratio=screenshot_result.get("scale_ratio", 1.0),
            device_pixel_ratio=screenshot_result.get("device_pixel_ratio", 1.0),
        )

        controls = transformer.transform_controls(vision_data["controls"])
        next_button_bbox = transformer.transform_next_button(vision_data.get("next_button_bbox"))

        # 6. DOM 坐标修正
        controls = await dispatch_bbox_correction(
            controls,
            self.page,
            screenshot_result,
            enable=True,
        )

        # 7. LLM 答案生成
        self.state.current_state = "answer"
        controls_with_answers, _ = await self._generate_answers(controls)
        self._current_step_log["actions_json"] = controls_with_answers

        # 8. 自动化执行
        if self.config.enable_automation:
            self.state.current_state = "automation"
            controller = AutomationController(
                self.page,
                config=self.automation_config,
                browser_id=str(self.browser_id),
            )

            original_url = self.page.url
            original_questions = [c.get("question_text", "") for c in controls_with_answers[:10]]

            await controller.auto_answer_controls(controls_with_answers)

            has_next = vision_data.get("has_next", True)
            if has_next and next_button_bbox:
                await controller.click_next_button({
                    "bbox": next_button_bbox,
                    "text": vision_data.get("next_button_text", ""),
                })

            if has_next:
                await asyncio.sleep(1.5)
                advanced, reason = await controller.verify_page_advanced(
                    original_url, original_questions, timeout=15000
                )
                logger.info(f"[SurveyEngine] 页面推进验证: {advanced} - {reason}")
                if not advanced:
                    logger.warning("[SurveyEngine] 页面推进失败，尝试兜底查找推进按钮")
                    await controller.click_next_button()

            await self._save_answers(
                controls_with_answers,
                page_key=screenshot_result["screenshot_md5"],
            )

        self.page_detector.reset()
        return result

    async def _ensure_persona(self) -> None:
        """确保画像已存在（不再自动进行窗口画像）"""
        persona = await get_persona(self.task_id, self.slot_id)
        if persona is None:
            logger.warning(
                f"[SurveyEngine] 窗口缺少画像 task={self.task_id} slot={self.slot_id}，"
                f"请先为该窗口生成画像后再启动自动化"
            )

    async def _generate_answers(self, controls: List[Dict]) -> Tuple[List[Dict], Dict]:
        """生成答案"""
        if not self.answer_generator.api_key:
            return controls, {}

        persona = await get_persona(self.task_id, self.slot_id) or {}
        profile_context = AnswerGenerator.format_profile_context(persona)

        history = await get_history_answers(self.task_id, self.slot_id)
        history_context = AnswerGenerator.format_history_context(history)

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        seed = f"{self.task_id}_{self.slot_id}_{uuid.uuid4().hex[:8]}"

        return await self.answer_generator.generate_answers(
            controls,
            profile_context=profile_context,
            task_context=self.config.task_prompt or "",
            history_context=history_context,
            seed=seed,
            now=now,
        )

    async def _save_answers(self, controls: List[Dict], page_key: str) -> None:
        """保存已确认答案"""
        for ctrl in controls:
            answer = ctrl.get("recommended_answer")
            if answer is None:
                continue

            if isinstance(answer, list):
                answer = ", ".join(str(a) for a in answer)
            else:
                answer = str(answer)

            await save_confirmed_answer(
                task_id=self.task_id,
                slot_id=self.slot_id,
                page_key=page_key,
                question_key=ctrl.get("control_id", ""),
                question_text=ctrl.get("question_text", ""),
                answer_text=answer,
            )

    def stop(self) -> None:
        """停止引擎"""
        self._stop_event.set()
        self._running = False
        logger.info(f"[SurveyEngine] 停止请求 task={self.task_id} slot={self.slot_id}")

    def pause(self) -> None:
        """暂停引擎"""
        self._pause_event.set()
        self.state.status = "paused"
        logger.info(f"[SurveyEngine] 暂停 task={self.task_id} slot={self.slot_id}")

    def resume(self) -> None:
        """恢复引擎"""
        self._pause_event.clear()
        self.state.status = "running"
        logger.info(f"[SurveyEngine] 恢复 task={self.task_id} slot={self.slot_id}")

    def _update_db_automation_status(self, automation_status: str, current_state: str) -> None:
        """同步 automation_status 和 current_state 到 DB"""
        import sqlite3
        from core.engine.window_manager import _resolve_db_path
        try:
            db_path = _resolve_db_path()
            conn = sqlite3.connect(db_path, timeout=10)
            conn.execute("PRAGMA busy_timeout=10000")
            try:
                conn.execute(
                    "UPDATE browsers SET automation_status=?, current_state=? WHERE id=?",
                    (automation_status, current_state, self.browser_id)
                )
                conn.commit()
            finally:
                conn.close()
        except Exception:
            pass

    def _save_automation_step(
        self,
        state: str,
        image_path: str = "",
        llm_json: Any = None,
        actions_json: Any = None,
        result_json: Any = None,
    ) -> None:
        """将单个自动化步骤持久化到 automation_steps 表"""
        import sqlite3
        from core.engine.window_manager import _resolve_db_path
        try:
            db_path = _resolve_db_path()
            conn = sqlite3.connect(db_path, timeout=10)
            conn.execute("PRAGMA busy_timeout=10000")
            try:
                conn.execute(
                    """INSERT INTO automation_steps
                       (session_id, step_index, state, image_path, llm_json, actions_json, result_json)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        self.session_id,
                        self.step_index,
                        state,
                        image_path or "",
                        json.dumps(llm_json, ensure_ascii=False, default=str) if llm_json is not None else "",
                        json.dumps(actions_json, ensure_ascii=False, default=str) if actions_json is not None else "",
                        json.dumps(result_json, ensure_ascii=False, default=str) if result_json is not None else "",
                    )
                )
                conn.commit()
                logger.debug(f"[SurveyEngine] 已保存步骤日志 step={self.step_index} state={state}")
            finally:
                conn.close()
        except Exception as e:
            logger.warning(f"[SurveyEngine] 保存步骤日志失败: {e}")

    def get_status(self) -> Dict[str, Any]:
        """获取引擎状态，同时同步到 DB"""
        import sqlite3
        from core.engine.window_manager import _resolve_db_path
        status = {
            "task_id": self.task_id,
            "browser_id": self.browser_id,
            "slot_id": self.slot_id,
            "session_id": self.session_id,
            "status": self.state.status,
            "current_state": self.state.current_state,
            "human_intervention_count": self.state.human_intervention_count,
            "steps_completed": self.state.steps_completed,
            "error_message": self.state.error_message,
            "human_mgr": self.human_mgr,
        }
        # 同步到 DB（automation_status 由 WindowManager 在状态变更时更新）
        try:
            db_path = _resolve_db_path()
            conn = sqlite3.connect(db_path, timeout=10)
            conn.execute("PRAGMA busy_timeout=10000")
            try:
                conn.execute(
                    "UPDATE browsers SET current_state=?, human_intervention_count=? WHERE id=?",
                    (self.state.current_state, self.state.human_intervention_count, self.browser_id)
                )
                conn.commit()
            finally:
                conn.close()
        except Exception:
            pass
        return status


# ──────────────────────────────────────────────────────────────────────────────
# 线程包装器
# ──────────────────────────────────────────────────────────────────────────────

class SurveyEngineThread(threading.Thread):
    """引擎线程包装器

    Playwright 对象必须在创建它的事件循环（即本线程）中使用，
    因此如果调用方没有传入 page，则由本线程自行创建 CDP 连接并管理生命周期。
    """

    def __init__(
        self,
        task_id: int,
        browser_id: int,
        page,
        ws_endpoint: str,
        slot_id: str,
        config: Optional[EngineConfig] = None,
        auto_stop_keywords: str = "",
        automation_ctrl_cfg: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(daemon=True)
        self.task_id = task_id
        self.browser_id = browser_id
        self.page = page
        self.ws_endpoint = ws_endpoint
        self.slot_id = slot_id
        self.config = config
        self.auto_stop_keywords = auto_stop_keywords
        self.automation_ctrl_cfg = automation_ctrl_cfg or {}
        self.loop: asyncio.AbstractEventLoop = None
        self._stop_event = threading.Event()
        self._engine: Optional[SurveyEngine] = None
        self._playwright: Optional[Any] = None
        self._browser: Optional[Any] = None
        self._own_connection: bool = page is None

    def run(self) -> None:
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        try:
            # 如果调用方未提供 page，在本线程内创建 Playwright CDP 连接，
            # 避免跨线程使用 Playwright 对象导致死锁或卡死。
            if self.page is None:
                if not self.loop.run_until_complete(self._create_cdp_connection()):
                    logger.error(
                        f"[SurveyEngineThread] 无法创建 CDP 连接，引擎退出 "
                        f"browser={self.browser_id} ws={self.ws_endpoint}"
                    )
                    return

            engine = SurveyEngine(
                task_id=self.task_id,
                browser_id=self.browser_id,
                page=self.page,
                ws_endpoint=self.ws_endpoint,
                slot_id=self.slot_id,
                config=self.config,
                auto_stop_keywords=self.auto_stop_keywords,
                automation_ctrl_cfg=self.automation_ctrl_cfg,
                thread=self,
            )
            self._engine = engine
            self.loop.run_until_complete(engine.run())
        finally:
            # 关闭由本线程创建的 Playwright 连接
            if self._own_connection:
                self.loop.run_until_complete(self._close_cdp_connection())
            # 引擎退出时将 automation_status 写回 idle
            self._write_db_status("idle", "")
            self.loop.close()

    async def _get_start_page_url(self) -> Optional[str]:
        """读取当前激活浏览器配置中的启动页 URL（默认 https://ipinfo.io/json）"""
        try:
            from core.browser.browser_manager import get_active_browser_config

            config = await get_active_browser_config()
            defaults = config.get("default_launch_config") or {}
            return defaults.get("start_page") or "https://ipinfo.io/json"
        except Exception as e:
            logger.debug(f"[SurveyEngineThread] 读取启动页 URL 失败，使用默认值: {e}")
            return "https://ipinfo.io/json"

    async def _create_cdp_connection(self) -> bool:
        """在本线程的事件循环中创建 Playwright CDP 连接"""
        from playwright.async_api import async_playwright

        logger.info(
            f"[SurveyEngineThread] 创建 CDP 连接 browser={self.browser_id} ws={self.ws_endpoint}"
        )
        try:
            self._playwright = await async_playwright().start()
            self._browser = await self._playwright.chromium.connect_over_cdp(self.ws_endpoint)
            context = self._browser.contexts[0]

            # 指纹浏览器启动后，任务链接的新标签页可能比 CDP 连接稍晚创建，
            # 短暂等待第二个 tab 出现，避免选到启动页/配置页。
            for _ in range(30):
                if len(context.pages) >= 2:
                    break
                await asyncio.sleep(0.1)

            if not context.pages:
                logger.error(f"[SurveyEngineThread] CDP 连接无可用页面 browser={self.browser_id}")
                await self._browser.close()
                await self._playwright.stop()
                self._browser = None
                self._playwright = None
                return False

            # 读取当前配置的启动页 URL，选择 tab 时排除该页面
            start_page_url = await self._get_start_page_url()
            self.page = _select_work_page(context.pages, exclude_url=start_page_url)
            logger.info(
                f"[SurveyEngineThread] CDP 连接成功 browser={self.browser_id} "
                f"pages={len(context.pages)} selected_url={getattr(self.page, 'url', '')}"
            )
            return True
        except Exception as e:
            logger.error(f"[SurveyEngineThread] CDP 连接失败 browser={self.browser_id}: {e}")
            if self._browser:
                try:
                    await self._browser.close()
                except Exception:
                    pass
                self._browser = None
            if self._playwright:
                try:
                    await self._playwright.stop()
                except Exception:
                    pass
                self._playwright = None
            return False

    async def _close_cdp_connection(self) -> None:
        """关闭本线程创建的 Playwright CDP 连接"""
        if self._browser:
            try:
                await self._browser.close()
            except Exception as e:
                logger.debug(f"[SurveyEngineThread] 关闭 browser 失败: {e}")
            self._browser = None
        if self._playwright:
            try:
                await self._playwright.stop()
            except Exception as e:
                logger.debug(f"[SurveyEngineThread] 关闭 playwright 失败: {e}")
            self._playwright = None
        logger.info(f"[SurveyEngineThread] CDP 连接已关闭 browser={self.browser_id}")

    async def reconnect_cdp(self, new_ws_endpoint: str) -> Optional[Any]:
        """在本线程中重新建立 CDP 连接并返回新的 page"""
        from playwright.async_api import async_playwright

        logger.warning(
            f"[SurveyEngineThread] 开始重连 browser={self.browser_id} ws={new_ws_endpoint}"
        )

        # 关闭旧连接
        if self._browser:
            try:
                await self._browser.close()
            except Exception:
                pass
        if self._playwright:
            try:
                await self._playwright.stop()
            except Exception:
                pass

        try:
            self._playwright = await async_playwright().start()
            self._browser = await self._playwright.chromium.connect_over_cdp(new_ws_endpoint)
            contexts = self._browser.contexts
            if not contexts:
                logger.error(f"[SurveyEngineThread] 重连后无可用上下文 browser={self.browser_id}")
                await self._browser.close()
                await self._playwright.stop()
                return None
            context = contexts[0]

            # 同初始连接，等待第二个标签页出现
            for _ in range(30):
                if len(context.pages) >= 2:
                    break
                await asyncio.sleep(0.1)

            if not context.pages:
                logger.error(f"[SurveyEngineThread] 重连后无可用页面 browser={self.browser_id}")
                await self._browser.close()
                await self._playwright.stop()
                return None

            start_page_url = await self._get_start_page_url()
            self.page = _select_work_page(context.pages, exclude_url=start_page_url)
            self.ws_endpoint = new_ws_endpoint
            logger.info(
                f"[SurveyEngineThread] 重连成功 browser={self.browser_id} "
                f"pages={len(context.pages)} selected_url={getattr(self.page, 'url', '')}"
            )
            return self.page
        except Exception as e:
            logger.error(f"[SurveyEngineThread] 重连失败 browser={self.browser_id}: {e}")
            return None

    def get_browser(self) -> Optional[Any]:
        """获取本线程持有的 Playwright Browser 对象"""
        return self._browser

    def _write_db_status(self, automation_status: str, current_state: str) -> None:
        """引擎退出时更新 DB"""
        import sqlite3
        from core.engine.window_manager import _resolve_db_path
        try:
            db_path = _resolve_db_path()
            conn = sqlite3.connect(db_path, timeout=10)
            conn.execute("PRAGMA busy_timeout=10000")
            try:
                conn.execute(
                    "UPDATE browsers SET automation_status=?, current_state=? WHERE id=?",
                    (automation_status, current_state, self.browser_id)
                )
                conn.commit()
            finally:
                conn.close()
        except Exception:
            pass

    def stop(self) -> None:
        if self._engine:
            self._engine.stop()

    def pause(self) -> None:
        if self._engine:
            self._engine.pause()

    def resume(self) -> None:
        if self._engine:
            self._engine.resume()

    def get_status(self) -> Dict[str, Any]:
        if self._engine:
            return self._engine.get_status()
        return {
            "task_id": self.task_id,
            "browser_id": self.browser_id,
            "slot_id": self.slot_id,
            "status": "idle",
        }
