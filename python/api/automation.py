# -*- coding: utf-8 -*-
"""
自动化 API 路由

提供自动化任务控制接口。
"""
import asyncio
import uuid
from typing import Optional

import aiosqlite
from fastapi import APIRouter, Body, Depends, HTTPException
from loguru import logger
from core.database import get_db
from core.engine.window_manager import get_window_manager

router = APIRouter(prefix="/automation", tags=["automation"])


@router.post("/start")
async def start_automation(
    task_id: int = Body(...),
    browser_ids: list[int] = Body(...),
    db: aiosqlite.Connection = Depends(get_db),
):
    """启动自动化答题（按窗口粒度控制，每窗口独立判断 automation_enabled）"""
    wm = get_window_manager()

    async with db.execute(
        "SELECT task_prompt, auto_stop_keywords FROM tasks WHERE id = ?",
        (task_id,)
    ) as cursor:
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="任务不存在")

    task_prompt = row[0] or ""
    auto_stop_keywords = row[1] or ""

    results = []
    for browser_id in browser_ids:
        async with db.execute(
            "SELECT ws_endpoint, profile_uuid, automation_enabled FROM browsers WHERE id = ? AND task_id = ?",
            (browser_id, task_id)
        ) as cursor:
            brow = await cursor.fetchone()
            if not brow:
                results.append({"browser_id": browser_id, "ok": False, "reason": "浏览器不存在"})
                continue

        ws_endpoint = brow[0] or ""
        automation_enabled = brow[2] if brow[2] is not None else 1

        if not automation_enabled:
            results.append({"browser_id": browser_id, "ok": False, "reason": "该窗口未启用自动化"})
            continue

        if not ws_endpoint:
            results.append({"browser_id": browser_id, "ok": False, "reason": "浏览器 ws_endpoint 不存在"})
            continue

        try:
            from playwright.async_api import async_playwright
            async with async_playwright() as p:
                browser = await p.chromium.connect_over_cdp(ws_endpoint)
                context = browser.contexts[0]
                if not context.pages:
                    results.append({"browser_id": browser_id, "ok": False, "reason": "无页面"})
                    continue

                page = context.pages[-1]
                slot_id = str(uuid.uuid4())[:8]

                await wm.start_engine(
                    task_id=task_id,
                    browser_id=browser_id,
                    page=page,
                    ws_endpoint=ws_endpoint,
                    slot_id=slot_id,
                    automation_enabled=bool(automation_enabled),
                    config={"enable_vision_cache": True},
                    auto_stop_keywords=auto_stop_keywords,
                )

                await db.execute(
                    "UPDATE browsers SET automation_status=?, session_id=? WHERE id=?",
                    ("running", slot_id, browser_id)
                )
                await db.commit()

                results.append({
                    "browser_id": browser_id,
                    "ok": True,
                    "slot_id": slot_id,
                    "session_id": slot_id,
                })

        except Exception as e:
            logger.error(f"[Automation] 启动失败 browser={browser_id}: {e}")
            results.append({"browser_id": browser_id, "ok": False, "reason": str(e)})

    return {"success": True, "data": {"task_id": task_id, "results": results}}


@router.post("/pause")
async def pause_automation(
    task_id: Optional[int] = Body(default=None),
    browser_id: Optional[int] = Body(default=None),
):
    """暂停自动化"""
    wm = get_window_manager()

    if browser_id:
        ok = wm.pause_browser(browser_id)
        return {"success": ok, "message": "已暂停" if ok else "引擎不存在"}

    if task_id:
        statuses = wm.get_all_browsers_status(task_id)
        paused = 0
        for st in statuses:
            if wm.pause_browser(st["browser_id"]):
                paused += 1
        return {"success": True, "message": f"已暂停 {paused} 个窗口"}

    raise HTTPException(status_code=400, detail="必须提供 task_id 或 browser_id")


@router.post("/resume")
async def resume_automation(
    task_id: Optional[int] = Body(default=None),
    browser_id: Optional[int] = Body(default=None),
):
    """恢复自动化"""
    wm = get_window_manager()

    if browser_id:
        ok = wm.resume_browser(browser_id)
        return {"success": ok, "message": "已恢复" if ok else "引擎不存在"}

    if task_id:
        statuses = wm.get_all_browsers_status(task_id)
        resumed = 0
        for st in statuses:
            if wm.resume_browser(st["browser_id"]):
                resumed += 1
        return {"success": True, "message": f"已恢复 {resumed} 个窗口"}

    raise HTTPException(status_code=400, detail="必须提供 task_id 或 browser_id")


@router.post("/stop")
async def stop_automation(
    task_id: Optional[int] = Body(default=None),
    browser_id: Optional[int] = Body(default=None),
):
    """停止自动化"""
    wm = get_window_manager()

    if browser_id:
        ok = await wm.stop_browser(browser_id)
        return {"success": ok, "message": "已停止" if ok else "引擎不存在"}

    if task_id:
        result = await wm.stop_task(task_id)
        return {"success": True, "message": f"已停止 {result['stopped']} 个窗口"}

    raise HTTPException(status_code=400, detail="必须提供 task_id 或 browser_id")


@router.get("/status")
async def get_automation_status(
    task_id: Optional[int] = None,
    browser_id: Optional[int] = None,
):
    """获取自动化状态（GET 请求使用 query params）"""
    wm = get_window_manager()

    if browser_id:
        status = wm.get_browser_status(browser_id)
        if not status:
            raise HTTPException(status_code=404, detail="引擎不存在")
        return {"success": True, "data": status}

    if task_id:
        statuses = wm.get_all_browsers_status(task_id)
        return {"success": True, "data": {"task_id": task_id, "browsers": statuses}}

    raise HTTPException(status_code=400, detail="必须提供 task_id 或 browser_id")


@router.get("/sessions")
async def list_sessions(
    task_id: Optional[int] = None,
    status: Optional[str] = None,
    db: aiosqlite.Connection = Depends(get_db),
):
    """获取自动化会话列表"""
    conditions = []
    params = []

    if task_id is not None:
        conditions.append("task_id = ?")
        params.append(task_id)
    if status:
        conditions.append("status = ?")
        params.append(status)

    where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""

    async with db.execute(
        f"""SELECT session_id, task_id, slot_id, run_id, status,
                   started_at, ended_at, error_message
            FROM automation_sessions {where_clause}
            ORDER BY started_at DESC LIMIT 200""",
        params,
    ) as cursor:
        rows = await cursor.fetchall()

    sessions = []
    for row in rows:
        sessions.append({
            "session_id": row[0],
            "task_id": row[1],
            "slot_id": row[2],
            "run_id": row[3],
            "status": row[4],
            "started_at": row[5],
            "ended_at": row[6],
            "error_message": row[7],
        })

    return {"success": True, "data": {"sessions": sessions}}


@router.get("/sessions/{session_id}/steps")
async def get_session_steps(
    session_id: str,
    db: aiosqlite.Connection = Depends(get_db),
):
    """获取指定会话的所有步骤"""
    async with db.execute(
        """SELECT id, session_id, step_index, state, image_path,
                  llm_json, actions_json, result_json, created_at
           FROM automation_steps
           WHERE session_id = ?
           ORDER BY step_index ASC""",
        (session_id,),
    ) as cursor:
        rows = await cursor.fetchall()

    steps = []
    for row in rows:
        steps.append({
            "id": row[0],
            "session_id": row[1],
            "step_index": row[2],
            "state": row[3],
            "image_path": row[4],
            "llm_json": row[5],
            "actions_json": row[6],
            "result_json": row[7],
            "created_at": row[8],
        })

    return {"success": True, "data": {"steps": steps}}
