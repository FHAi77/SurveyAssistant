# -*- coding: utf-8 -*-
"""
浏览器管理 API 路由

作者: zhandi1949@gmail.com wx:fhai7890

提供浏览器实例的管理接口
"""
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from loguru import logger
import aiosqlite
import asyncio
import time

from core.database import get_db
from core.browser.browser_manager import browser_manager
from core.engine.window_manager import get_window_manager
from core.engine.window_keeper import window_keeper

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

    # 1. 停止自动化引擎（如有）；状态同步失败不应阻止关闭浏览器
    wm = get_window_manager()
    try:
        await wm.stop_browser(browser_id)
    except Exception as e:
        logger.warning(f"[close_browser] 停止引擎异常 browser={browser_id}: {e}")

    if current_status != "running":
        return {
            "success": True,
            "data": {"browser_id": browser_id, "closed": False, "reason": "not_running"}
        }

    if profile_uuid:
        try:
            await browser_manager.stop_browser(browser_id, profile_uuid, provider)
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


# 注意：/by-task/{task_id} 必须注册在 /{browser_id} 之前，
# 否则 Starlette 会先命中 /{browser_id}（"by-task" 不是整数）直接返回 422。
@router.delete("/by-task/{task_id}")
async def delete_browsers_by_task(task_id: int, db: aiosqlite.Connection = Depends(get_db)):
    """
    删除指定任务的所有浏览器记录：
    1. 先停止自动化引擎
    2. 再关闭仍在运行的浏览器（每个 profile 只关一次）
    3. 最后一次性删除本地 DB 记录

    注意：循环内不要写 DB。aiosqlite 在第一次 DML 时会开启隐式事务，
    并一直持有 WAL 写锁到 commit；期间 wm.stop_browser / provider.stop
    内部新建的 sqlite 连接会等 10s 后报 database is locked。
    """
    async with db.execute("SELECT id FROM tasks WHERE id = ?", (task_id,)) as cursor:
        if not await cursor.fetchone():
            raise HTTPException(status_code=404, detail="任务不存在")

    # 先停止窗口自动维持，否则记录删完后会被立刻补回（前端也会禁用该按钮）
    await window_keeper.stop(task_id)
    await db.execute("UPDATE tasks SET keep_running = 0 WHERE id = ?", (task_id,))
    await db.commit()

    async with db.execute(
        "SELECT id, profile_uuid, provider, status FROM browsers WHERE task_id = ?",
        (task_id,)
    ) as cursor:
        browsers = await cursor.fetchall()

    wm = get_window_manager()
    stopped_profiles = set()
    last_provider_call = 0.0
    for row in browsers:
        browser_id_row, profile_uuid, provider = row[0], row[1], (row[2] or "adspower")
        status = row[3] if len(row) > 3 else ""
        # 1. 停止引擎（单个失败不应中断整个删除流程）
        try:
            await wm.stop_browser(browser_id_row)
        except Exception as e:
            logger.warning(
                f"[delete_browsers_by_task {task_id}] 停止引擎异常 browser={browser_id_row}: {e}"
            )
        # 2. 只对仍在运行的窗口调 provider 关闭；同一 profile 只关一次；
        #    AdsPower 有约 1 次/秒的频率限制，需要限速
        if profile_uuid and status == "running" and profile_uuid not in stopped_profiles:
            stopped_profiles.add(profile_uuid)
            gap = time.monotonic() - last_provider_call
            if gap < 1.1:
                await asyncio.sleep(1.1 - gap)
            try:
                await browser_manager.stop_browser(browser_id_row, profile_uuid, provider)
            except Exception as e:
                logger.warning(
                    f"[delete_browsers_by_task {task_id}] 关闭窗口异常 browser={browser_id_row}: {e}"
                )
            finally:
                last_provider_call = time.monotonic()

    # 3. 所有关闭动作完成后再一次性删除记录（单一事务，不与 provider 调用竞争写锁）
    await db.execute("DELETE FROM browsers WHERE task_id = ?", (task_id,))
    await db.commit()

    return {
        "success": True,
        "data": {"task_id": task_id, "deleted_count": len(browsers)}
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
