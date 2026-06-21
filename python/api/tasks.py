# -*- coding: utf-8 -*-
"""
任务管理 API 路由

作者: zhandi1949@gmail.com wx:fhai7890

提供任务的增删改查和启动控制接口
"""
from datetime import datetime
from typing import Optional
import asyncio
import aiosqlite
from fastapi import APIRouter, HTTPException, Query, Depends

from loguru import logger
from core.database import get_db
from core.license import license_client
from core.browser.browser_manager import browser_manager
from core.adspower.manager import adspower_manager
from core.engine.window_manager import get_window_manager
from schemas.task import TaskCreate, TaskUpdate, TaskResponse, TaskListResponse, TaskStartRequest, BrowserInfo
from core.engine.database_migration import ensure_automation_config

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
               t.os_type, t.status, t.error_message, t.created_at, t.updated_at,
               t.task_prompt, t.auto_stop_keywords,
               p.name as proxy_name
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
                "status": row[8],
                "error_message": row[9],
                "created_at": row[10],
                "updated_at": row[11],
                "task_prompt": row[12] or "",
                "auto_stop_keywords": row[13] or "",
                "proxy_name": row[14],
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
        INSERT INTO tasks (name, url, count, country, proxy_id, os_type, status,
                           task_prompt, enable_vision_cache, auto_stop_keywords)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (task.name, task.url, task.count, task.country, task.proxy_id, task.os_type, 'pending',
         task.task_prompt, task.enable_vision_cache, task.auto_stop_keywords)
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
               t.os_type, t.status, t.error_message, t.created_at, t.updated_at,
               p.name as proxy_name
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
                    "status": row[8],
                    "error_message": row[9],
                    "created_at": row[10],
                    "updated_at": row[11],
                    "proxy_name": row[12],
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
               t.os_type, t.status, t.error_message, t.created_at, t.updated_at,
               t.task_prompt, t.auto_stop_keywords,
               p.name as proxy_name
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
                "status": row[8],
                "error_message": row[9],
                "created_at": row[10],
                "updated_at": row[11],
                "task_prompt": row[12] or "",
                "auto_stop_keywords": row[13] or "",
                "proxy_name": row[14],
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
    if task.status is not None:
        updates.append("status = ?")
        params.append(task.status)
    
    # 处理代理更新：proxy_id=0 表示清除代理（不使用），None 表示不修改
    if "proxy_id" in task.model_fields_set:
        updates.append("proxy_id = ?")
        params.append(None if task.proxy_id == 0 else task.proxy_id)

    if task.os_type is not None:
        updates.append("os_type = ?")
        params.append(task.os_type)
    if task.task_prompt is not None:
        updates.append("task_prompt = ?")
        params.append(task.task_prompt)
    if task.auto_stop_keywords is not None:
        updates.append("auto_stop_keywords = ?")
        params.append(task.auto_stop_keywords)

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
    async with db.execute(
        "SELECT id, name, url, country, proxy_id, os_type FROM tasks WHERE id = ?",
        (task_id,)
    ) as cursor:
        task_row = await cursor.fetchone()
        if not task_row:
            raise HTTPException(status_code=404, detail="任务不存在")

    task_name, task_url, country, proxy_id, os_type = task_row[1], task_row[2], task_row[3], task_row[4], task_row[5]

    # 查代理详情（完整配置，同步到 profile）
    from core.browser.browser_manager import ProxyConfig
    proxy_config = await browser_manager.resolve_proxy_config(db, proxy_id)
    proxy_type = proxy_config.protocol
    proxy_host = proxy_config.host
    proxy_port = proxy_config.port
    proxy_user = proxy_config.username
    proxy_password = proxy_config.password
    proxyid = proxy_config.adspower_proxy_id
    proxy_soft = proxy_config.proxy_soft

    # 获取当前 active provider
    active_config = await browser_manager.get_active_config()
    provider = active_config.get("provider", "adspower")
    active_conn_cfg = active_config.get("connection_config") or {}
    active_launch_cfg = active_config.get("default_launch_config") or {}

    reused, failed_reuse, created, failed_new = [], [], [], []

    if provider == "adspower":
        # ── AdsPower 路径 ──────────────────────────────────────────────────────
        all_profiles = await adspower_manager.get_all_profiles()
        all_profile_ids = {p.get("profile_id") for p in all_profiles if p.get("profile_id")}

        # 查 DB 中该 task 的空闲窗口（状态非 running 且有 profile_uuid）
        idle_records = []
        async with db.execute(
            """
            SELECT id, profile_uuid FROM browsers
            WHERE task_id = ? AND status != 'running' AND profile_uuid IS NOT NULL AND profile_uuid != ''
            """,
            (task_id,)
        ) as cursor:
            async for row in cursor:
                idle_records.append({"id": row[0], "profile_uuid": row[1]})

        logger.info(
            f"[start_task {task_id}] DB idle records: {idle_records}, "
            f"AdsPower profiles ({len(all_profile_ids)}): {all_profile_ids}"
        )

        # 复用：仅复用 DB 中该任务的 idle 记录，最多复用 count 个
        reuse_list = [
            r for r in idle_records
            if r["profile_uuid"] in all_profile_ids
        ][:count]

        # 从 AdsPower 中选未在本任务使用过的 profile 复用
        db_task_profile_ids = set()
        async with db.execute(
            "SELECT profile_uuid FROM browsers WHERE task_id = ? AND profile_uuid IS NOT NULL AND profile_uuid != ''",
            (task_id,)
        ) as cursor:
            async for row in cursor:
                db_task_profile_ids.add(row[0])

        reuse_from_existing = [
            p for p in all_profiles
            if p.get("profile_id") and p["profile_id"] not in db_task_profile_ids
        ]

        remaining = max(count - len(reuse_list), 0)
        reuse_from_existing = reuse_from_existing[:remaining]
        need_new = max(count - len(reuse_list) - len(reuse_from_existing), 0)
        logger.info(
            f"[start_task {task_id}] count={count}, reuse_list={len(reuse_list)}, "
            f"reuse_from_existing={len(reuse_from_existing)}, need_new={need_new}"
        )

    else:
        # ── Octo one-time 路径 ─────────────────────────────────────────────────
        # Octo one-time 模式每次启动都是全新的临时会话，不支持复用
        # 每次都需要新建，不进行任何复用操作
        all_profile_ids: set = set()
        idle_records: list = []
        reuse_list: list = []  # Octo 不支持复用，始终为空
        reuse_from_existing: list = []  # Octo 不支持从现有 Profile 复用
        need_new = count  # Octo 每次都需要新建
        all_profiles: list = []

        logger.info(f"[start_task {task_id}] Octo mode | 每次启动全新会话，需要新建 {count} 个窗口")

    # 更新任务状态
    await db.execute(
        "UPDATE tasks SET status = 'running', updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (task_id,)
    )
    await db.commit()

    # ── 复用已有窗口：启动并更新 DB ──────────────────────────────────────────
    for rec in reuse_list:
        browser_id, profile_id = rec["id"], rec["profile_uuid"]
        try:
            result = await browser_manager.launch_for_task(
                browser_id=browser_id,
                task_id=task_id,
                profile_id=profile_id,
                country=country or "US",
                os_type=body_os_type or os_type or "",
                task_url=task_url,
                proxy_config=proxy_config,
                connection_config=active_conn_cfg,
                default_launch_config=active_launch_cfg,
            )
            ws = result.ws_endpoint
            started = datetime.utcnow().isoformat()
            await db.execute(
                "UPDATE browsers SET status = ?, ws_endpoint = ?, started_at = ?, profile_uuid = ? WHERE id = ?",
                ('running', ws, started, result.profile_id or profile_id, browser_id)
            )
            await db.commit()
            reused.append({"browser_id": browser_id, "profile_id": result.profile_id, "status": "running"})
        except Exception as e:
            failed_reuse.append({"browser_id": browser_id, "profile_id": profile_id, "reason": str(e)})

    # ── 复用 AdsPower 中已有的 Profile（仅 AdsPower）：先建 DB 记录，再启动 ──
    for prof in reuse_from_existing:
        profile_id = prof["profile_id"]
        try:
            cursor = await db.execute(
                """
                INSERT INTO browsers (task_id, profile_uuid, status, started_at)
                VALUES (?, ?, 'pending', NULL)
                """,
                (task_id, profile_id)
            )
            db_browser_id = cursor.lastrowid

            result = await browser_manager.launch_for_task(
                browser_id=db_browser_id,
                task_id=task_id,
                profile_id=profile_id,
                country=country or "US",
                os_type=body_os_type or os_type or "",
                task_url=task_url,
                proxy_config=proxy_config,
                connection_config=active_conn_cfg,
                default_launch_config=active_launch_cfg,
            )
            ws = result.ws_endpoint
            started = datetime.utcnow().isoformat()
            await db.execute(
                "UPDATE browsers SET status = ?, ws_endpoint = ?, started_at = ?, profile_uuid = ? WHERE id = ?",
                ('running', ws, started, result.profile_id, db_browser_id)
            )
            await db.commit()
            reused.append({"browser_id": db_browser_id, "profile_id": result.profile_id, "status": "running"})
        except Exception as e:
            failed_reuse.append({"profile_id": profile_id, "reason": str(e)})

    # ── 新建窗口 ─────────────────────────────────────────────────────────────
    reused_from_limit, failed_new_from_limit = [], []
    for i in range(max(need_new, 0)):
        profile_name = f"{task_name}_win{i + 1}"
        try:
            if provider == "adspower":
                # AdsPower：先创建 Profile，再启动
                create_result = await adspower_manager.create_profile(
                    name=profile_name,
                    country=country or "US",
                    proxy_type=proxy_type,
                    proxy_host=proxy_host,
                    proxy_port=proxy_port,
                    proxy_user=proxy_user,
                    proxy_password=proxy_password,
                    proxyid=proxyid,
                    proxy_soft=proxy_soft,
                    os_type=body_os_type or os_type or "",
                    no_proxy=(not bool(proxyid)),
                    remark=f"任务 {task_id} 第 {i + 1} 个窗口",
                )
                logger.info(f"[start_task {task_id}] create_result: {create_result}")
                if create_result.get("code") != 0:
                    errmsg = create_result.get("msg", "")
                    if "limit" in errmsg.lower() or "exceed" in errmsg.lower():
                        candidates = [
                            p for p in all_profiles
                            if p.get("profile_id") and p["profile_id"] not in {
                                r["profile_uuid"] for r in idle_records
                            }
                        ]
                        if not candidates:
                            candidates = all_profiles
                        target = candidates[i % len(candidates)]

                        cursor = await db.execute(
                            """
                            INSERT INTO browsers (task_id, profile_uuid, status, started_at)
                            VALUES (?, ?, 'pending', NULL)
                            """,
                            (task_id, target["profile_id"])
                        )
                        db_browser_id = cursor.lastrowid
                        await db.commit()

                        result = await browser_manager.launch_for_task(
                            browser_id=db_browser_id,
                            task_id=task_id,
                            profile_id=target["profile_id"],
                            country=country or "US",
                            os_type=body_os_type or os_type or "",
                            task_url=task_url,
                            proxy_config=proxy_config,
                            connection_config=active_conn_cfg,
                            default_launch_config=active_launch_cfg,
                        )
                        ws = result.ws_endpoint
                        started = datetime.utcnow().isoformat()
                        await db.execute(
                            "UPDATE browsers SET status = ?, ws_endpoint = ?, started_at = ? WHERE id = ?",
                            ('running', ws, started, db_browser_id)
                        )
                        await db.commit()
                        reused_from_limit.append({
                            "browser_id": db_browser_id,
                            "profile_id": target["profile_id"],
                            "status": "running",
                        })
                    else:
                        failed_new.append({"index": i + 1, "reason": errmsg})
                    continue

                profile_id = create_result.get("data", {}).get("profile_id")
                if not profile_id:
                    failed_new.append({"index": i + 1, "reason": "响应中无 profile_id"})
                    continue

                cursor = await db.execute(
                    """
                    INSERT INTO browsers (task_id, profile_uuid, status, started_at)
                    VALUES (?, ?, 'pending', NULL)
                    """,
                    (task_id, profile_id)
                )
                db_browser_id = cursor.lastrowid

                result = await browser_manager.launch_for_task(
                    browser_id=db_browser_id,
                    task_id=task_id,
                    profile_id=profile_id,
                    country=country or "US",
                    os_type=body_os_type or os_type or "",
                    task_url=task_url,
                    proxy_config=proxy_config,
                    connection_config=active_conn_cfg,
                    default_launch_config=active_launch_cfg,
                )
                ws = result.ws_endpoint
                started = datetime.utcnow().isoformat()
                await db.execute(
                    "UPDATE browsers SET status = ?, ws_endpoint = ?, started_at = ? WHERE id = ?",
                    ('running', ws, started, db_browser_id)
                )
                await db.commit()
                created.append({"browser_id": db_browser_id, "profile_id": profile_id, "status": "running"})

            else:
                # Octo one-time：直接创建 DB 记录并启动（无 Profile 创建步骤）
                cursor = await db.execute(
                    """
                    INSERT INTO browsers (task_id, profile_uuid, status, started_at)
                    VALUES (?, ?, 'pending', NULL)
                    """,
                    (task_id, f"octo_one_time_{i + 1}")
                )
                db_browser_id = cursor.lastrowid
                await db.commit()

                result = await browser_manager.launch_for_task(
                    browser_id=db_browser_id,
                    task_id=task_id,
                    profile_id=f"octo_one_time_{i + 1}",
                    country=country or "US",
                    os_type=body_os_type or os_type or "",
                    task_url=task_url,
                    proxy_config=proxy_config,
                    connection_config=active_conn_cfg,
                    default_launch_config=active_launch_cfg,
                )
                ws = result.ws_endpoint
                started = datetime.utcnow().isoformat()
                await db.execute(
                    "UPDATE browsers SET status = ?, ws_endpoint = ?, started_at = ?, profile_uuid = ? WHERE id = ?",
                    ('running', ws, started, result.profile_id, db_browser_id)
                )
                await db.commit()
                created.append({"browser_id": db_browser_id, "profile_id": result.profile_id, "status": "running"})

        except Exception as e:
            failed_new.append({"index": i + 1, "reason": str(e)})

    return {
        "success": True,
        "data": {
            "task_id": task_id,
            "provider": provider,
            "count": count,
            "reused": reused,
            "failed_reuse": failed_reuse,
            "created": created,
            "failed_new": failed_new,
            "reused_from_limit": reused_from_limit,
            "failed_new_from_limit": failed_new_from_limit,
        }
    }


@router.post("/{task_id}/stop")
async def stop_task(task_id: int, db: aiosqlite.Connection = Depends(get_db)):
    """停止任务"""
    async with db.execute("SELECT id FROM tasks WHERE id = ?", (task_id,)) as cursor:
        if not await cursor.fetchone():
            raise HTTPException(status_code=404, detail="任务不存在")

    async with db.execute(
        "SELECT id, profile_uuid FROM browsers WHERE task_id = ? AND status = 'running'",
        (task_id,)
    ) as cursor:
        running = await cursor.fetchall()

    active_config = await browser_manager.get_active_config()
    provider = active_config.get("provider", "adspower")
    wm = get_window_manager()
    failed_stops = []
    for idx, row in enumerate(running):
        browser_id, profile_uuid = row[0], row[1]
        # 1. 先停止引擎
        await wm.stop_browser(browser_id)
        if profile_uuid:
            try:
                ok = await browser_manager.stop_browser(browser_id, profile_uuid, provider)
                # 无论 provider.stop() 成功与否，都更新 DB 状态（浏览器要么已关，要么已在外部关闭）
                await db.execute(
                    "UPDATE browsers SET status = 'closed', closed_at = CURRENT_TIMESTAMP, "
                    "automation_status = 'idle', current_state = '' WHERE id = ?",
                    (browser_id,)
                )
                if not ok:
                    failed_stops.append({
                        "browser_id": browser_id,
                        "profile_uuid": profile_uuid,
                        "reason": "provider.close 返回失败，浏览器可能已在外部关闭",
                    })
            except Exception as e:
                # stop 接口调用异常（网络等），仍然标记关闭（防止前台无法再次操作）
                await db.execute(
                    "UPDATE browsers SET status = 'closed', closed_at = CURRENT_TIMESTAMP, "
                    "automation_status = 'idle', current_state = '' WHERE id = ?",
                    (browser_id,)
                )
                failed_stops.append({
                    "browser_id": browser_id,
                    "profile_uuid": profile_uuid,
                    "reason": str(e),
                })
                logger.warning(f"[stop_task {task_id}] 关闭窗口异常: {e}")
        else:
            await db.execute(
                "UPDATE browsers SET status = 'closed', closed_at = CURRENT_TIMESTAMP, "
                "automation_status = 'idle', current_state = '' WHERE id = ?",
                (browser_id,)
            )
        if idx < len(running) - 1:
            await asyncio.sleep(0.8)

    await db.execute(
        "UPDATE tasks SET status = 'waiting', updated_at = CURRENT_TIMESTAMP WHERE id = ?",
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
