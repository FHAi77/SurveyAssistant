# -*- coding: utf-8 -*-
"""
任务管理 API 路由

作者: zhandi1949@gmail.com wx:fhai7890

提供任务的增删改查和启动控制接口
"""
import json
import time
from datetime import datetime
from typing import Optional
import asyncio
import aiosqlite
import traceback
from fastapi import APIRouter, HTTPException, Query, Depends

from loguru import logger
from core.database import get_db
from core.license import license_client
from core.browser.browser_manager import browser_manager
from core.adspower.manager import adspower_manager
from core.engine.window_manager import get_window_manager
from schemas.task import TaskCreate, TaskUpdate, TaskResponse, TaskListResponse
from core.engine.database_migration import ensure_automation_config
from core.engine.window_keeper import window_keeper, launch_windows_for_task, classify_launch_error as _classify_launch_error




router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("")
async def get_tasks(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: aiosqlite.Connection = Depends(get_db)
):
    """获取任务列表"""
    # 获取总数
    async with db.execute("SELECT COUNT(*) FROM tasks") as cursor:
        row = await cursor.fetchone()
        total = row[0] if row else 0
    
    # 计算分页
    offset = (page - 1) * page_size
    total_pages = (total + page_size - 1) // page_size if total > 0 else 0
    
    # 查询任务列表
    active_provider = await browser_manager.get_active_provider()
    items = []
    async with db.execute(
        """
        SELECT t.id, t.name, t.url, t.count, t.country, t.profile_id, t.proxy_id,
               t.os_type, t.error_message, t.created_at, t.updated_at,
               p.name as proxy_name, t.maintain_count, t.keep_running
        FROM tasks t
        LEFT JOIN proxies p ON t.proxy_id = p.id
        ORDER BY t.created_at DESC
        LIMIT ? OFFSET ?
        """,
        (page_size, offset)
    ) as cursor:
        async for row in cursor:
            # 查询该任务的运行中浏览器数量
            async with db.execute(
                "SELECT COUNT(*) FROM browsers WHERE task_id = ? AND status = 'running'",
                (row[0],)
            ) as browser_cursor:
                browser_row = await browser_cursor.fetchone()
                running_windows = browser_row[0] if browser_row else 0

            # 查询该任务的总浏览器数量
            async with db.execute(
                "SELECT COUNT(*) FROM browsers WHERE task_id = ?",
                (row[0],)
            ) as browser_cursor:
                browser_row = await browser_cursor.fetchone()
                total_windows = browser_row[0] if browser_row else 0

            items.append({
                "id": row[0],
                "name": row[1],
                "url": row[2],
                "count": row[3],
                "country": row[4],
                "profile_id": row[5],
                "proxy_id": row[6],
                "os_type": row[7],
                "error_message": row[8],
                "created_at": row[9],
                "updated_at": row[10],
                "proxy_name": row[11],
                "maintain_count": row[12] if row[12] is not None else 1,
                "keep_running": row[13] or 0,
                "total_windows": total_windows,
                "running_windows": running_windows,
                "browser_provider": active_provider,
            })
    
    return {
        "success": True,
        "data": {
            "items": items,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages
        }
    }


@router.post("")
async def create_task(task: TaskCreate, db: aiosqlite.Connection = Depends(get_db)):
    """创建任务"""
    license_info = license_client.get_license_info()
    if not license_info["is_activated"] or license_info["is_expired"]:
        raise HTTPException(
            status_code=403,
            detail={
                "error_type": "LICENSE_REQUIRED",
                "message": "需要有效授权才能创建任务，请先购买授权"
            }
        )

    cursor = await db.execute(
        """
        INSERT INTO tasks (name, url, count, country, proxy_id, os_type,
                           enable_vision_cache, maintain_count)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (task.name, task.url, task.count, task.country, task.proxy_id, task.os_type,
         task.enable_vision_cache, task.maintain_count)
    )
    task_id = cursor.lastrowid
    await db.commit()

    # 自动创建默认自动化配置
    try:
        await ensure_automation_config(task_id)
    except Exception as e:
        logger.warning(f"[create_task] 创建默认自动化配置失败 task={task_id}: {e}")

    # 获取创建的任务（含代理名称）
    active_provider = await browser_manager.get_active_provider()
    async with db.execute(
        """
        SELECT t.id, t.name, t.url, t.count, t.country, t.profile_id, t.proxy_id,
               t.os_type, t.error_message, t.created_at, t.updated_at,
               p.name as proxy_name, t.maintain_count, t.keep_running
        FROM tasks t
        LEFT JOIN proxies p ON t.proxy_id = p.id
        WHERE t.id = ?
        """,
        (task_id,)
    ) as cursor:
        row = await cursor.fetchone()
        if row:
            return {
                "success": True,
                "data": {
                    "id": row[0],
                    "name": row[1],
                    "url": row[2],
                    "count": row[3],
                    "country": row[4],
                    "profile_id": row[5],
                    "proxy_id": row[6],
                    "os_type": row[7],
                    "error_message": row[8],
                    "created_at": row[9],
                    "updated_at": row[10],
                    "proxy_name": row[11],
                    "maintain_count": row[12] if row[12] is not None else 1,
                    "keep_running": row[13] or 0,
                    "total_windows": 0,
                    "running_windows": 0,
                    "browser_provider": active_provider,
                }
            }

    return {"success": False, "message": "创建任务失败"}


@router.get("/{task_id}")
async def get_task(task_id: int, db: aiosqlite.Connection = Depends(get_db)):
    """获取任务详情"""
    async with db.execute(
        """
        SELECT t.id, t.name, t.url, t.count, t.country, t.profile_id, t.proxy_id,
               t.os_type, t.error_message, t.created_at, t.updated_at,
               p.name as proxy_name, t.maintain_count, t.keep_running
        FROM tasks t
        LEFT JOIN proxies p ON t.proxy_id = p.id
        WHERE t.id = ?
        """,
        (task_id,)
    ) as cursor:
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="任务不存在")

        # 查询浏览器列表
        active_provider = await browser_manager.get_active_provider()
        browsers = []
        async with db.execute(
                """
                SELECT id, profile_uuid, status, started_at, closed_at, ws_endpoint,
                       automation_status, current_state, human_intervention_count,
                       automation_enabled
                FROM browsers WHERE task_id = ?
                """,
                (task_id,)
            ) as browser_cursor:
            async for browser_row in browser_cursor:
                browsers.append({
                    "id": browser_row[0],
                    "adspower_profile_id": browser_row[1],
                    "status": browser_row[2],
                    "started_at": browser_row[3],
                    "closed_at": browser_row[4],
                    "ws_endpoint": browser_row[5],
                    "automation_status": browser_row[6] or "idle",
                    "current_state": browser_row[7] or "",
                    "human_intervention_count": browser_row[8] or 0,
                    "automation_enabled": browser_row[9] if browser_row[9] is not None else 1,
                })

        # 计算运行中和总数
        running_windows = sum(1 for b in browsers if b["status"] == "running")

        return {
            "success": True,
            "data": {
                "id": row[0],
                "name": row[1],
                "url": row[2],
                "count": row[3],
                "country": row[4],
                "profile_id": row[5],
                "proxy_id": row[6],
                "os_type": row[7],
                "error_message": row[8],
                "created_at": row[9],
                "updated_at": row[10],
                "proxy_name": row[11],
                "maintain_count": row[12] if row[12] is not None else 1,
                "keep_running": row[13] or 0,
                "total_windows": len(browsers),
                "running_windows": running_windows,
                "browser_provider": active_provider,
                "browsers": browsers
            }
        }


@router.put("/{task_id}")
async def update_task(task_id: int, task: TaskUpdate, db: aiosqlite.Connection = Depends(get_db)):
    """更新任务"""
    # 检查任务是否存在
    async with db.execute("SELECT id FROM tasks WHERE id = ?", (task_id,)) as cursor:
        if not await cursor.fetchone():
            raise HTTPException(status_code=404, detail="任务不存在")
    
    # 构建更新字段
    updates = []
    params = []
    
    if task.name is not None:
        updates.append("name = ?")
        params.append(task.name)
    if task.url is not None:
        updates.append("url = ?")
        params.append(task.url)

    # 处理代理更新：proxy_id=0 表示清除代理（不使用），None 表示不修改
    if "proxy_id" in task.model_fields_set:
        updates.append("proxy_id = ?")
        params.append(None if task.proxy_id == 0 else task.proxy_id)

    if task.os_type is not None:
        updates.append("os_type = ?")
        params.append(task.os_type)

    if task.maintain_count is not None:
        updates.append("maintain_count = ?")
        params.append(task.maintain_count)

    if updates:
        updates.append("updated_at = CURRENT_TIMESTAMP")
        params.append(task_id)

        await db.execute(
            f"UPDATE tasks SET {', '.join(updates)} WHERE id = ?",
            params
        )
        await db.commit()

    # 返回更新后的任务
    return await get_task(task_id, db)


@router.delete("/{task_id}")
async def delete_task(task_id: int, db: aiosqlite.Connection = Depends(get_db)):
    """删除任务"""
    # 检查任务是否存在
    async with db.execute("SELECT id FROM tasks WHERE id = ?", (task_id,)) as cursor:
        if not await cursor.fetchone():
            raise HTTPException(status_code=404, detail="任务不存在")

    # 先停止窗口自动维持，避免删除过程中补窗
    await window_keeper.stop(task_id)
    
    # 删除关联的浏览器记录
    await db.execute("DELETE FROM browsers WHERE task_id = ?", (task_id,))
    
    # 删除任务
    await db.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    await db.commit()
    
    return {
        "success": True,
        "message": f"任务 {task_id} 已删除"
    }


@router.post("/{task_id}/start")
async def start_task(task_id: int, body: dict = None, db: aiosqlite.Connection = Depends(get_db)):
    """
    启动任务：优先复用已有的空闲窗口，不够时再新建。

    复用逻辑：
    1. 查 DB 中 task 关联的窗口，选出 status != 'running' 的空闲记录
    2. 查 AdsPower 当前活跃的 profile 列表
    3. 空闲记录中 profile_uuid 在活跃列表里的 -> 直接启动并更新 DB
    4. 不够 count 时新建并启动
    """
    license_info = license_client.get_license_info()
    if not license_info["is_activated"] or license_info["is_expired"]:
        raise HTTPException(
            status_code=403,
            detail={
                "error_type": "LICENSE_REQUIRED",
                "message": "需要有效授权才能启动任务，请先购买授权"
            }
        )

    count = (body or {}).get("count", 1)
    body_os_type = (body or {}).get("os_type") or ""

    # 查询任务
    async with db.execute("SELECT id FROM tasks WHERE id = ?", (task_id,)) as cursor:
        if not await cursor.fetchone():
            raise HTTPException(status_code=404, detail="任务不存在")

    # 启动逻辑与 WindowKeeper 共用（优先复用已关闭窗口，不够再新建）
    result = await launch_windows_for_task(db, task_id, count, body_os_type)
    return {"success": True, "data": {"task_id": task_id, **result}}


@router.post("/{task_id}/keep/start")
async def keep_start(task_id: int, db: aiosqlite.Connection = Depends(get_db)):
    """
    启动窗口自动维持：立即把窗口补齐到任务的 maintain_count，
    之后运行中窗口被关闭时自动补充新窗口，直到手动停止。
    """
    license_info = license_client.get_license_info()
    if not license_info["is_activated"] or license_info["is_expired"]:
        raise HTTPException(
            status_code=403,
            detail={
                "error_type": "LICENSE_REQUIRED",
                "message": "需要有效授权才能启动任务，请先购买授权"
            }
        )

    async with db.execute(
        "SELECT maintain_count FROM tasks WHERE id = ?", (task_id,)
    ) as cursor:
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="任务不存在")

    maintain_count = row[0] or 1
    await db.execute(
        "UPDATE tasks SET keep_running = 1, error_message = NULL, "
        "updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (task_id,)
    )
    await db.commit()

    # 启动后台维持协程（首个检查立即执行，本轮即开始补窗）
    await window_keeper.start(task_id)

    return {
        "success": True,
        "data": {
            "task_id": task_id,
            "keep_running": True,
            "maintain_count": maintain_count,
        }
    }


@router.post("/{task_id}/keep/stop")
async def keep_stop(task_id: int, db: aiosqlite.Connection = Depends(get_db)):
    """停止窗口自动维持（不关闭已开启的窗口）。"""
    async with db.execute("SELECT id FROM tasks WHERE id = ?", (task_id,)) as cursor:
        if not await cursor.fetchone():
            raise HTTPException(status_code=404, detail="任务不存在")

    await window_keeper.stop(task_id)
    await db.execute(
        "UPDATE tasks SET keep_running = 0, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (task_id,)
    )
    await db.commit()

    return {
        "success": True,
        "data": {"task_id": task_id, "keep_running": False}
    }


@router.post("/{task_id}/stop")
async def stop_task(task_id: int, db: aiosqlite.Connection = Depends(get_db)):
    """停止任务"""
    async with db.execute("SELECT id FROM tasks WHERE id = ?", (task_id,)) as cursor:
        if not await cursor.fetchone():
            raise HTTPException(status_code=404, detail="任务不存在")

    # 先停止窗口自动维持，否则窗口刚关完又会被自动补起来
    await window_keeper.stop(task_id)
    await db.execute("UPDATE tasks SET keep_running = 0 WHERE id = ?", (task_id,))
    await db.commit()

    async with db.execute(
        "SELECT id, profile_uuid FROM browsers WHERE task_id = ? AND status = 'running'",
        (task_id,)
    ) as cursor:
        running = await cursor.fetchall()

    active_config = await browser_manager.get_active_config()
    provider = active_config.get("provider", "adspower")
    wm = get_window_manager()
    failed_stops = []
    closed_ids = []
    stopped_profiles = set()
    last_provider_call = 0.0
    # 注意：循环内不要写 DB。aiosqlite 在第一次 DML 时会开启隐式事务，
    # 并一直持有 WAL 写锁到 commit；期间 wm.stop_browser / provider.stop
    # 内部新建的 sqlite 连接会等 10s 后报 database is locked，
    # 导致批量关闭极慢且全部失败。因此先完成所有关闭动作，最后一次性写库。
    for row in running:
        browser_id, profile_uuid = row[0], row[1]
        # 1. 先停止引擎（失败不应中断整个批量关闭）
        try:
            await wm.stop_browser(browser_id)
        except Exception as e:
            logger.warning(f"[stop_task {task_id}] 停止引擎异常 browser={browser_id}: {e}")
        # 2. 调用 provider 关闭浏览器窗口
        # 同一条历史数据里可能有多个窗口记录指向同一个 profile（启动复用留下的），
        # 每个 profile 只需要关闭一次；AdsPower 还有约 1 次/秒的频率限制。
        if profile_uuid and profile_uuid not in stopped_profiles:
            stopped_profiles.add(profile_uuid)
            gap = time.monotonic() - last_provider_call
            if gap < 1.1:
                await asyncio.sleep(1.1 - gap)
            try:
                ok = await browser_manager.stop_browser(browser_id, profile_uuid, provider)
                if not ok:
                    failed_stops.append({
                        "browser_id": browser_id,
                        "profile_uuid": profile_uuid,
                        "reason": "provider.close 返回失败",
                    })
            except Exception as e:
                # stop 接口调用异常（网络等），仍然标记关闭（防止前台无法再次操作）
                failed_stops.append({
                    "browser_id": browser_id,
                    "profile_uuid": profile_uuid,
                    "reason": str(e),
                })
                logger.warning(f"[stop_task {task_id}] 关闭窗口异常: {e}")
            finally:
                last_provider_call = time.monotonic()
        closed_ids.append(browser_id)

    # 3. 所有关闭动作完成后再统一写库（单一事务，不再与 provider 调用竞争写锁）
    for browser_id in closed_ids:
        await db.execute(
            "UPDATE browsers SET status = 'closed', closed_at = CURRENT_TIMESTAMP, "
            "automation_status = 'idle', current_state = '' WHERE id = ?",
            (browser_id,)
        )
    await db.execute(
        "UPDATE tasks SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (task_id,)
    )
    await db.commit()

    return {
        "success": True,
        "data": {
            "task_id": task_id,
            "stopped": True,
            "closed_count": len(running) - len(failed_stops),
            "failed_stops": failed_stops,
        }
    }
