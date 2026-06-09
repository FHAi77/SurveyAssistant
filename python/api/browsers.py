# -*- coding: utf-8 -*-
"""
浏览器管理 API 路由

作者: zhandi1949@gmail.com wx:fhai7890

提供浏览器实例的管理接口
"""
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
import aiosqlite
import asyncio

from core.database import get_db
from core.browser.browser_manager import browser_manager
from core.engine.window_manager import get_window_manager

router = APIRouter(prefix="/browsers", tags=["browsers"])


class BrowserDelete(BaseModel):
    browser_id: int


@router.get("")
async def get_browsers():
    """获取浏览器列表（由 tasks/{id} 提供，这里仅占位）"""
    return {
        "success": True,
        "data": {"items": [], "total": 0}
    }


@router.get("/{browser_id}")
async def get_browser(browser_id: int, db: aiosqlite.Connection = Depends(get_db)):
    """获取单个浏览器详情"""
    async with db.execute(
        "SELECT id, task_id, profile_uuid, status, started_at, closed_at FROM browsers WHERE id = ?",
        (browser_id,)
    ) as cursor:
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="浏览器记录不存在")

    return {
        "success": True,
        "data": {
            "id": row[0],
            "task_id": row[1],
            "adspower_profile_id": row[2],
            "status": row[3],
            "started_at": row[4],
            "closed_at": row[5],
        }
    }


@router.post("/{browser_id}/close")
async def close_browser(browser_id: int, db: aiosqlite.Connection = Depends(get_db)):
    """
    关闭单个浏览器：
    1. 先停止自动化引擎（如有）
    2. 调用当前 active provider 的 stop 接口关闭浏览器进程
    3. 更新 DB 记录状态为 closed，automation_status 为 idle
    """
    async with db.execute(
        "SELECT id, profile_uuid, status, provider FROM browsers WHERE id = ?",
        (browser_id,)
    ) as cursor:
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="浏览器记录不存在")

    browser_id_db, profile_uuid, current_status, provider = row[0], row[1], row[2], (row[3] or "adspower")

    # 1. 停止自动化引擎（如有）
    wm = get_window_manager()
    await wm.stop_browser(browser_id)

    if current_status != "running":
        return {
            "success": True,
            "data": {"browser_id": browser_id, "closed": False, "reason": "not_running"}
        }

    if profile_uuid:
        try:
            await browser_manager.get_provider(provider).stop(browser_id, profile_uuid)
        except Exception as e:
            raise HTTPException(status_code=502, detail=f"关闭浏览器失败: {e}")

    await db.execute(
        "UPDATE browsers SET status = 'closed', closed_at = CURRENT_TIMESTAMP, "
        "automation_status = 'idle', current_state = '' WHERE id = ?",
        (browser_id,)
    )
    await db.commit()

    return {
        "success": True,
        "data": {"browser_id": browser_id, "closed": True}
    }


@router.post("/{browser_id}/screenshot")
async def take_screenshot(browser_id: int):
    """浏览器截图（占位，后续接入 CDP）"""
    return {
        "success": True,
        "data": {
            "browser_id": browser_id,
            "message": "截图功能待实现"
        }
    }


@router.delete("/{browser_id}")
async def delete_browser(browser_id: int, db: aiosqlite.Connection = Depends(get_db)):
    """
    删除浏览器记录（物理删除）：
    1. 先停止自动化引擎
    2. 再删除记录
    """
    async with db.execute("SELECT id FROM browsers WHERE id = ?", (browser_id,)) as cursor:
        if not await cursor.fetchone():
            raise HTTPException(status_code=404, detail="浏览器记录不存在")

    # 停止引擎
    wm = get_window_manager()
    await wm.stop_browser(browser_id)

    await db.execute("DELETE FROM browsers WHERE id = ?", (browser_id,))
    await db.commit()

    return {
        "success": True,
        "data": {"browser_id": browser_id, "deleted": True}
    }


@router.delete("/by-task/{task_id}")
async def delete_browsers_by_task(task_id: int, db: aiosqlite.Connection = Depends(get_db)):
    """
    删除指定任务的所有浏览器记录：
    1. 先停止自动化引擎
    2. 再关闭各浏览器（按各记录 provider 路由）
    3. 最后删除本地 DB 记录
    """
    async with db.execute("SELECT id FROM tasks WHERE id = ?", (task_id,)) as cursor:
        if not await cursor.fetchone():
            raise HTTPException(status_code=404, detail="任务不存在")

    async with db.execute(
        "SELECT id, profile_uuid, provider FROM browsers WHERE task_id = ?",
        (task_id,)
    ) as cursor:
        browsers = await cursor.fetchall()

    wm = get_window_manager()
    closed_count = 0
    for idx, row in enumerate(browsers):
        browser_id_row, profile_uuid, provider = row[0], row[1], (row[2] or "adspower")
        # 1. 停止引擎
        await wm.stop_browser(browser_id_row)
        if profile_uuid:
            try:
                await browser_manager.get_provider(provider).stop(browser_id_row, profile_uuid)
            except Exception:
                pass
        # 2. 更新 DB 状态
        await db.execute(
            "UPDATE browsers SET status = 'closed', automation_status = 'idle', "
            "current_state = '', closed_at = CURRENT_TIMESTAMP WHERE id = ?",
            (browser_id_row,)
        )
        closed_count += 1
        if idx < len(browsers) - 1:
            await asyncio.sleep(0.8)

    await db.execute("DELETE FROM browsers WHERE task_id = ?", (task_id,))
    await db.commit()

    return {
        "success": True,
        "data": {"task_id": task_id, "deleted_count": closed_count}
    }
