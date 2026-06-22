# -*- coding: utf-8 -*-
"""
视觉分析 API 路由

提供截图 + VLM 识别 + LLM 答案生成 + 可选自动化执行。
"""
import asyncio
from datetime import datetime
from typing import Optional

import aiosqlite
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from loguru import logger
from core.database import get_db
from core.engine.answer_generator import AnswerGenerator
from core.engine.automation_controller import AutomationConfig, AutomationController
from core.engine.coordinate_corrector import dispatch_bbox_correction
from core.engine.coordinate_transformer import CoordinateTransformer
from core.engine.database_migration import get_history_answers, get_persona
from core.browser.browser_manager import get_active_browser_config
from core.engine.screenshot_processor import capture_and_process_screenshot
from core.engine.survey_engine import _select_work_page
from core.engine.vision_analyzer import VisionAnalyzer

router = APIRouter(prefix="/vision", tags=["vision"])


class VisionAnalyzeRequest(BaseModel):
    task_id: int
    browser_id: int
    skip_automation: bool = False
    task_context: Optional[str] = None


@router.post("/analyze")
async def analyze_vision(
    request: VisionAnalyzeRequest,
    db: aiosqlite.Connection = Depends(get_db),
):
    """截图 + VLM 识别 + LLM 答案生成 + 可选自动化执行"""
    # 查询浏览器 ws_endpoint
    async with db.execute(
        "SELECT ws_endpoint FROM browsers WHERE id = ? AND task_id = ?",
        (request.browser_id, request.task_id),
    ) as cursor:
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="浏览器不存在")

    ws_endpoint = row[0] or ""
    if not ws_endpoint:
        raise HTTPException(status_code=400, detail="浏览器未连接")

    # 查询任务配置（task_prompt 来自 task_automation_configs，enable_vision_cache 兼容旧字段）
    async with db.execute(
        """SELECT tac.task_prompt, t.enable_vision_cache
           FROM tasks t
           LEFT JOIN task_automation_configs tac ON tac.task_id = t.id
           WHERE t.id = ?""",
        (request.task_id,),
    ) as cursor:
        task_row = await cursor.fetchone()

    task_prompt = (task_row[0] or "") if task_row else ""
    enable_cache = bool(task_row[1]) if task_row else True

    try:
        from playwright.async_api import async_playwright
    except ImportError:
        raise HTTPException(status_code=500, detail="Playwright 未安装")

    try:
        async with async_playwright() as p:
            browser = await p.chromium.connect_over_cdp(ws_endpoint)
            context = browser.contexts[0]

            # 等待第二个 tab 出现，避免只选到启动页
            for _ in range(30):
                if len(context.pages) >= 2:
                    break
                await asyncio.sleep(0.1)

            if not context.pages:
                return {"ok": False, "error": "无页面"}

            # 读取启动页 URL 并排除，选择任务页面
            active_config = await get_active_browser_config()
            defaults = active_config.get("default_launch_config") or {}
            start_page_url = defaults.get("start_page") or "https://ipinfo.io/json"
            page = _select_work_page(context.pages, exclude_url=start_page_url)

            # 截图
            screenshot_result = await capture_and_process_screenshot(
                page,
                task_id=request.task_id,
                profile_id=str(request.browser_id),
            )

            if not screenshot_result.get("ok"):
                return {"ok": False, "error": screenshot_result.get("error", "截图失败")}

            # VLM 识别
            analyzer = VisionAnalyzer(enable_cache=enable_cache)
            vision_data = await analyzer.analyze_page(
                page,
                task_id=request.task_id,
                profile_id=str(request.browser_id),
                screenshot_result=screenshot_result,
                task_prompt=task_prompt or request.task_context or "",
            )

            if not vision_data.get("controls"):
                return {
                    "ok": True,
                    "url": page.url,
                    "screenshot_md5": screenshot_result["screenshot_md5"],
                    "controls": [],
                    "automation_executed": False,
                }

            # 坐标转换
            transformer = CoordinateTransformer(
                original_width=screenshot_result["original_width"],
                original_height=screenshot_result["original_height"],
                scale_ratio=screenshot_result.get("scale_ratio", 1.0),
                device_pixel_ratio=screenshot_result.get("device_pixel_ratio", 1.0),
            )

            controls = transformer.transform_controls(vision_data["controls"])
            next_button_bbox = transformer.transform_next_button(
                vision_data.get("next_button_bbox")
            )

            # DOM 坐标修正
            controls = await dispatch_bbox_correction(
                controls, page, screenshot_result, enable=True
            )

            # LLM 答案生成
            generator = AnswerGenerator()
            if generator.api_key:
                persona = await get_persona(
                    request.task_id, f"browser_{request.browser_id}"
                ) or {}
                profile_context = AnswerGenerator.format_profile_context(persona)
                history = await get_history_answers(
                    request.task_id, f"browser_{request.browser_id}"
                )
                history_context = AnswerGenerator.format_history_context(history)
                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                seed = f"{request.task_id}_{request.browser_id}_{screenshot_result['screenshot_md5'][:8]}"

                controls, _ = await generator.generate_answers(
                    controls,
                    profile_context=profile_context,
                    task_context=task_prompt or "",
                    history_context=history_context,
                    seed=seed,
                    now=now,
                )

            automation_result = None
            page_advanced = False

            # 自动化执行
            if not request.skip_automation and controls:
                controller = AutomationController(
                    page, AutomationConfig(enable_automation=True)
                )
                original_url = page.url
                original_questions = [
                    c.get("question_text", "") for c in controls[:10]
                ]

                await controller.auto_answer_controls(controls)

                if next_button_bbox:
                    await controller.click_next_button(
                        {"bbox": next_button_bbox, "text": vision_data.get("next_button_text", ""),}
                    )

                await asyncio.sleep(1.5)
                page_advanced, reason = await controller.verify_page_advanced(
                    original_url, original_questions, timeout=15000
                )
                automation_result = {"success": page_advanced, "reason": reason}

            return {
                "ok": True,
                "url": page.url,
                "screenshot_md5": screenshot_result["screenshot_md5"],
                "vision": {
                    "controls": controls,
                    "page_text": vision_data.get("page_text", ""),
                    "next_button_bbox": next_button_bbox,
                    "next_button_text": vision_data.get("next_button_text", ""),
                    "has_next": vision_data.get("has_next", True),
                },
                "automation_result": automation_result,
                "automation_executed": not request.skip_automation,
                "page_advanced": page_advanced,
            }

    except Exception as e:
        logger.error(f"[Vision] 分析失败: {e}")
        return {"ok": False, "error": str(e)}
