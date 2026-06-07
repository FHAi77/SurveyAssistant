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
from core.adspower.manager import adspower_manager

router = APIRouter(prefix="/browsers", tags=["browsers"])


class BrowserDelete(BaseModel):
    browser_id: int


@router.get("", response_model=dict)
async def get_browsers():
    """获取浏览器列表（由 tasks/{id} 提供，这里仅占位）"""
    return {
        "success": True,
        "data": {"items": [], "total": 0}
    }


@router.get("/{browser_id}", response_model=dict)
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


@router.post("/{browser_id}/close", response_model=dict)
async def close_browser(browser_id: int, db: aiosqlite.Connection = Depends(get_db)):
    """
    关闭单个浏览器：
    1. 调用 AdsPower API 关闭浏览器进程
    2. 更新 DB 记录状态为 closed
    """
    async with db.execute(
        "SELECT id, profile_uuid, status FROM browsers WHERE id = ?",
        (browser_id,)
    ) as cursor:
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="浏览器记录不存在")

    profile_uuid = row[1]
    current_status = row[2]

    if current_status != "running":
        return {
            "success": True,
            "data": {"browser_id": browser_id, "closed": False, "reason": "not_running"}
        }

    if profile_uuid:
        try:
            await adspower_manager.client.profile_stop(profile_uuid)
        except Exception as e:
            raise HTTPException(status_code=502, detail=f"AdsPower 关闭失败: {e}")

    await db.execute(
        "UPDATE browsers SET status = 'closed', closed_at = CURRENT_TIMESTAMP WHERE id = ?",
        (browser_id,)
    )
    await db.commit()

    return {
        "success": True,
        "data": {"browser_id": browser_id, "closed": True}
    }


@router.post("/{browser_id}/screenshot", response_model=dict)
async def take_screenshot(browser_id: int):
    """浏览器截图（占位，后续接入 CDP）"""
    return {
        "success": True,
        "data": {
            "browser_id": browser_id,
            "message": "截图功能待实现"
        }
    }


@router.delete("/{browser_id}", response_model=dict)
async def delete_browser(browser_id: int, db: aiosqlite.Connection = Depends(get_db)):
    """
    删除浏览器记录（物理删除）
    """
    async with db.execute("SELECT id FROM browsers WHERE id = ?", (browser_id,)) as cursor:
        if not await cursor.fetchone():
            raise HTTPException(status_code=404, detail="浏览器记录不存在")

    await db.execute("DELETE FROM browsers WHERE id = ?", (browser_id,))
    await db.commit()

    return {
        "success": True,
        "data": {"browser_id": browser_id, "deleted": True}
    }


@router.delete("/by-task/{task_id}", response_model=dict)
async def delete_browsers_by_task(task_id: int, db: aiosqlite.Connection = Depends(get_db)):
    """
    删除指定任务的所有浏览器记录：
    1. 先关闭仍在运行的 AdsPower 窗口
    2. 再删除本地 DB 记录
    """
    async with db.execute("SELECT id FROM tasks WHERE id = ?", (task_id,)) as cursor:
        if not await cursor.fetchone():
            raise HTTPException(status_code=404, detail="任务不存在")

    async with db.execute(
        "SELECT id, profile_uuid FROM browsers WHERE task_id = ?",
        (task_id,)
    ) as cursor:
        browsers = await cursor.fetchall()

    closed_count = 0
    for idx, row in enumerate(browsers):
        browser_id, profile_uuid = row[0], row[1]
        if profile_uuid:
            try:
                await adspower_manager.client.profile_stop(profile_uuid)
            except Exception:
                pass
        if browser_id:
            try:
                await db.execute(
                    "UPDATE browsers SET status = 'closed', closed_at = CURRENT_TIMESTAMP WHERE id = ?",
                    (browser_id,)
                )
            except Exception:
                pass
        closed_count += 1
        if idx < len(browsers) - 1:
            await asyncio.sleep(0.8)

    await db.execute("DELETE FROM browsers WHERE task_id = ?", (task_id,))
    await db.commit()

    return {
        "success": True,
        "data": {"task_id": task_id, "deleted_count": closed_count}
    }
