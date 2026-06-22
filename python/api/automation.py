# -*- coding: utf-8 -*-
"""
自动化 API 路由

提供自动化任务控制接口。
"""
import asyncio
from typing import Optional

import aiosqlite
from fastapi import APIRouter, Body, Depends, HTTPException
from loguru import logger
from core.database import get_db
from core.engine.window_manager import get_window_manager
from core.engine.database_migration import get_history_answers, get_persona

router = APIRouter(prefix="/automation", tags=["automation"])


@router.post("/start")
async def start_automation(
    task_id: int = Body(...),
    browser_ids: list[int] = Body(...),
    db: aiosqlite.Connection = Depends(get_db),
):
    """启动自动化答题（按窗口粒度控制，每窗口独立判断 automation_enabled）"""
    wm = get_window_manager()

    # task_prompt / auto_stop_keywords 由 window_manager.start_engine 自行从
    # task_automation_configs 读取，此处不再从 tasks 表取。
    async with db.execute(
        "SELECT id FROM tasks WHERE id = ?",
        (task_id,)
    ) as cursor:
        if not await cursor.fetchone():
            raise HTTPException(status_code=404, detail="任务不存在")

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

        # 不再自动进行窗口画像；必须先生成画像才能启动自动化
        slot_id = str(browser_id)
        existing_persona = await get_persona(task_id, slot_id)
        if not existing_persona:
            results.append({"browser_id": browser_id, "ok": False, "reason": "请先为该窗口生成画像"})
            continue

        try:

            start_result = await wm.start_engine(
                task_id=task_id,
                browser_id=browser_id,
                page=None,
                ws_endpoint=ws_endpoint,
                slot_id=slot_id,
                automation_enabled=bool(automation_enabled),
                config={"enable_vision_cache": True},
            )

            if not start_result.get("ok"):
                reason = start_result.get("reason", "未知错误")
                logger.error(f"[Automation] 启动失败 browser={browser_id}: {reason}")
                results.append({"browser_id": browser_id, "ok": False, "reason": reason})
                continue

            await db.execute(
                "UPDATE browsers SET automation_status=?, session_id=?, slot_id=? WHERE id=?",
                ("running", slot_id, slot_id, browser_id)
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
        if ok:
            return {"success": True, "message": "已停止"}
        return {"success": False, "message": "引擎未在 10s 内停止，请稍后重试"}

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


@router.get("/sessions/browser/{browser_id}/steps")
async def get_browser_session_steps(
    browser_id: int,
    db: aiosqlite.Connection = Depends(get_db),
):
    """获取指定浏览器当前会话的所有步骤（窗口自动化日志）

    browsers.session_id 存储的是 slot_id，需要通过 slot_id
    关联到 automation_sessions.session_id 再查询 steps。
    """
    async with db.execute(
        "SELECT session_id FROM browsers WHERE id = ?",
        (browser_id,),
    ) as cursor:
        row = await cursor.fetchone()
        if not row or not row[0]:
            return {"success": True, "data": {"steps": []}}
        slot_id = row[0]

    async with db.execute(
        "SELECT session_id FROM automation_sessions WHERE slot_id = ? ORDER BY started_at DESC LIMIT 1",
        (slot_id,),
    ) as cursor:
        row = await cursor.fetchone()
        if not row or not row[0]:
            return {"success": True, "data": {"steps": []}}
        session_id = row[0]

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


@router.get("/sessions/browser/{browser_id}/answers")
async def get_browser_session_answers(
    browser_id: int,
    db: aiosqlite.Connection = Depends(get_db),
):
    """获取指定浏览器在自动化过程中填写过的历史答案"""
    async with db.execute(
        "SELECT task_id, session_id FROM browsers WHERE id = ?",
        (browser_id,),
    ) as cursor:
        row = await cursor.fetchone()
        if not row or not row[0]:
            raise HTTPException(status_code=404, detail="浏览器记录不存在")
        task_id, slot_id = row[0], row[1] or str(browser_id)

    answers = await get_history_answers(task_id, slot_id)
    return {"success": True, "data": {"answers": answers}}

