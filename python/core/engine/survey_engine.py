# -*- coding: utf-8 -*-
"""
问卷自动化引擎 - 主循环调度器

每个窗口 = 一个 SurveyEngine 实例，运行在独立线程中。
主循环：页面稳定性检测 → 截图 → VLM识别 → 坐标转换/修正 → LLM答案生成 → 自动化执行 → 验证推进
"""
import asyncio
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
    intervention_timeout: int = 600
    auto_resume_on_timeout: bool = False
    page_stable_max_wait: int = 15
    page_stable_duration: int = 1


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
    ):
        self.task_id = task_id
        self.browser_id = browser_id
        self.page = page
        self.ws_endpoint = ws_endpoint
        self.slot_id = slot_id
        self.config = config or EngineConfig()
        self.auto_stop_keywords = auto_stop_keywords or ""
        self.automation_ctrl_cfg = automation_ctrl_cfg or {}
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

    async def _run_step(self) -> Dict[str, Any]:
        """执行单个步骤"""
        result = {"should_stop": False}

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
            logger.warning(f"[SurveyEngine] 截图失败: {screenshot_result.get('error')}")
            await asyncio.sleep(3)
            return result

        # 3. 人机验证检测
        is_verification, hv_details = await self.human_detector.detect(self.page)
        if is_verification:
            logger.warning(f"[SurveyEngine] 检测到人机验证: {hv_details.get('matched', [])}")
            self.state.human_intervention_count += 1
            self.state.current_state = "human_intervention"

            screenshot_b64 = screenshot_result.get("img_b64", "")
            iv_id = self.human_mgr.request_intervention(
                task_id=self.task_id,
                slot_id=self.slot_id,
                session_id=self.session_id,
                reason=f"检测到人机验证: {hv_details.get('matched', ['未知'])[0]}",
                screenshot_b64=screenshot_b64,
            )

            resolution = await self.human_mgr.wait_for_resolution(iv_id)
            if resolution in ("abort", "timeout"):
                result["should_stop"] = True
                return result

            self.page_detector.reset()
            return result

        # 4. VLM 视觉识别
        self.state.current_state = "vision"
        task_prompt_val = ""
        vision_data = await self.vision_analyzer.analyze_page(
            self.page,
            task_id=self.task_id,
            profile_id=self.slot_id,
            screenshot_result=screenshot_result,
            task_prompt=task_prompt_val,
        )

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
        """确保画像已生成"""
        persona = await get_persona(self.task_id, self.slot_id)
        if persona is None:
            logger.info(f"[SurveyEngine] 生成画像 task={self.task_id} slot={self.slot_id}")
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            seed = f"{self.task_id}_{self.slot_id}_{self.session_id}"
            task_prompt_val = ""

            persona, _ = await self.persona_generator.generate_persona(
                task_prompt=task_prompt_val,
                seed=seed,
                now=now,
            )
            await save_persona(self.task_id, self.slot_id, persona)
            logger.info(
                f"[SurveyEngine] 画像已生成: "
                f"{persona.get('性别', '')}{persona.get('年龄', '')}岁"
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
            task_context="",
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
    """引擎线程包装器"""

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

    def run(self) -> None:
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        try:
            engine = SurveyEngine(
                task_id=self.task_id,
                browser_id=self.browser_id,
                page=self.page,
                ws_endpoint=self.ws_endpoint,
                slot_id=self.slot_id,
                config=self.config,
                auto_stop_keywords=self.auto_stop_keywords,
                automation_ctrl_cfg=self.automation_ctrl_cfg,
            )
            self._engine = engine
            self.loop.run_until_complete(engine.run())
        finally:
            # 引擎退出时将 automation_status 写回 idle
            self._write_db_status("idle", "")
            self.loop.close()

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
