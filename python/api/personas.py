# -*- coding: utf-8 -*-
"""
画像管理 API 路由

提供画像生成和查询接口。
"""
import json
from datetime import datetime
from typing import Optional

import aiosqlite
from fastapi import APIRouter, Body, Depends, HTTPException
from loguru import logger

from core.browser.browser_manager import get_active_browser_config
from core.database import db_path, get_db
from core.engine.database_migration import get_automation_config, get_persona, save_persona
from core.engine.persona_generator import PersonaGenerator

router = APIRouter(prefix="/personas", tags=["personas"])


async def _get_browser_ws_endpoint(browser_id: int) -> Optional[str]:
    """查询浏览器 CDP ws_endpoint"""
    try:
        async with aiosqlite.connect(db_path) as db:
            await db.execute("PRAGMA journal_mode=WAL")
            await db.execute("PRAGMA busy_timeout=10000")
            async with db.execute(
                "SELECT ws_endpoint FROM browsers WHERE id = ?", (browser_id,)
            ) as cursor:
                row = await cursor.fetchone()
                return row[0] if row else None
    except Exception as e:
        logger.warning(f"[PersonasAPI] 查询浏览器 ws_endpoint 失败: {e}")
        return None


async def _read_startup_page_content(
    ws_endpoint: str, start_page_url: str
) -> Optional[str]:
    """通过 CDP 连接浏览器，读取启动页返回的原始内容"""
    from playwright.async_api import async_playwright

    page = None
    page_to_close = False
    try:
        async with async_playwright() as p:
            browser = await p.chromium.connect_over_cdp(ws_endpoint)
            context = browser.contexts[0]

            for p in context.pages:
                if p.url == start_page_url or p.url.startswith(start_page_url):
                    page = p
                    break

            if page is None:
                page = await context.new_page()
                await page.goto(start_page_url)
                page_to_close = True
            else:
                # 复用已有启动页，刷新获取最新内容
                await page.reload(wait_until="networkidle")

            await page.wait_for_load_state("networkidle")
            content = await page.evaluate(
                "async () => await fetch(location.href).then(r => r.text())"
            )
            return content
    except Exception as e:
        logger.warning(f"[PersonasAPI] 读取启动页内容失败: {e}")
        return None
    finally:
        if page_to_close and page:
            try:
                await page.close()
            except Exception:
                pass


def _format_startup_context(content: str) -> str:
    """将启动页返回的 JSON 格式化为基础信息上下文"""
    if not content:
        return "无基础信息"
    try:
        data = json.loads(content)
        parts = []
        for key in ["country", "region", "city", "org", "postal", "timezone"]:
            value = data.get(key)
            if value:
                parts.append(f"{key}: {value}")
        if parts:
            return "浏览器启动页返回的基础信息：" + "; ".join(parts)
    except Exception:
        pass
    return f"浏览器启动页返回内容：{content[:500]}"


async def _get_start_page_url() -> str:
    """读取当前激活浏览器配置中的启动页 URL"""
    try:
        config = await get_active_browser_config()
        defaults = config.get("default_launch_config") or {}
        return defaults.get("start_page") or "https://ipinfo.io/json"
    except Exception as e:
        logger.debug(f"[PersonasAPI] 读取启动页 URL 失败，使用默认值: {e}")
        return "https://ipinfo.io/json"


@router.post("/generate")
async def generate_persona(
    task_id: int = Body(...),
    slot_id: str = Body(...),
    requirements: str = Body(default=""),
):
    """生成用户画像（前端手动触发）"""
    try:
        generator = PersonaGenerator()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        seed = f"manual_{task_id}_{slot_id}_{now}"

        persona, error = await generator.generate_persona(
            task_prompt=requirements,
            seed=seed,
            now=now,
        )

        if persona:
            await save_persona(task_id, slot_id, persona)
            return {
                "success": True,
                "data": {
                    "task_id": task_id,
                    "slot_id": slot_id,
                    "persona": persona,
                }
            }
        else:
            return {
                "success": False,
                "message": f"画像生成失败: {error}",
            }

    except Exception as e:
        logger.error(f"[PersonasAPI] 生成画像异常: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/generate-for-window")
async def generate_persona_for_window(
    task_id: int = Body(...),
    browser_id: int = Body(...),
    requirements: str = Body(default=""),
    db: aiosqlite.Connection = Depends(get_db),
):
    """为指定浏览器窗口生成样本画像

    - requirements 为空时，使用任务级自动化配置中的画像要求。
    - requirements 不为空时，窗口级要求优先于任务级要求。
    """
    async with db.execute(
        "SELECT task_id FROM browsers WHERE id = ?", (browser_id,)
    ) as cursor:
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="浏览器记录不存在")
        if row[0] != task_id:
            raise HTTPException(status_code=400, detail="浏览器不属于该任务")

    slot_id = str(browser_id)
    task_config = await get_automation_config(task_id) or {}

    # 读取浏览器启动页内容作为基础信息上下文
    startup_content = None
    ws_endpoint = await _get_browser_ws_endpoint(browser_id)
    if ws_endpoint:
        start_page_url = await _get_start_page_url()
        raw_content = await _read_startup_page_content(ws_endpoint, start_page_url)
        if raw_content:
            startup_content = _format_startup_context(raw_content)
            logger.info(
                f"[PersonasAPI] browser={browser_id} 启动页内容: {startup_content[:200]}"
            )

    try:
        generator = PersonaGenerator()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        seed = f"window_{task_id}_{browser_id}_{now}"

        persona, error = await generator.generate_persona(
            task_prompt=task_config.get("task_prompt", ""),
            persona_prompt=task_config.get("persona_prompt", ""),
            window_prompt=requirements,
            basic_info_context=startup_content,
            seed=seed,
            now=now,
        )

        if persona:
            await save_persona(task_id, slot_id, persona)
            return {
                "success": True,
                "data": {
                    "task_id": task_id,
                    "browser_id": browser_id,
                    "slot_id": slot_id,
                    "persona": persona,
                }
            }
        else:
            return {
                "success": False,
                "message": f"画像生成失败: {error}",
            }

    except Exception as e:
        logger.error(f"[PersonasAPI] 窗口画像生成异常: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("")
async def get_persona_endpoint(task_id: int, slot_id: str):
    """获取指定任务+窗口的画像"""
    persona = await get_persona(task_id, slot_id)
    if persona is None:
        raise HTTPException(status_code=404, detail="画像不存在")
    return {
        "success": True,
        "data": {
            "task_id": task_id,
            "slot_id": slot_id,
            "persona": persona,
        }
    }
