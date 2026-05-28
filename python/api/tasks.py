# -*- coding: utf-8 -*-
"""
任务管理 API 路由

作者: zhandi1949@gmail.com wx:fhai7890

提供任务的创建、查询、更新、删除等 RESTful 接口
"""
import math
import traceback
import aiosqlite
from datetime import datetime
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from sse_starlette.sse import EventSourceResponse

from core.config import settings
from core.database import CREATE_TABLES_SQL
from schemas.task import TaskCreate, TaskUpdate, TaskStartRequest, TaskResponse, TaskListResponse, BrowserInfo

router = APIRouter(prefix="/tasks", tags=["tasks"])

# SSE 事件订阅者列表
log_subscribers: list = []


async def get_db():
    """获取数据库连接"""
    db_path = settings.database.path
    db_path.parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        yield db


@router.post("", response_model=dict)
async def create_task(task: TaskCreate):
    """创建新任务"""
    import logging
    import traceback
    logger = logging.getLogger(__name__)

    logger.info(f"收到创建任务请求: name={task.name}, url={task.url}, proxy_url={task.proxy_url}")

    try:
        db_path = Path(settings.database.path) if isinstance(settings.database.path, str) else settings.database.path
        db_path.parent.mkdir(parents=True, exist_ok=True)

        async with aiosqlite.connect(db_path) as db:
            db.row_factory = aiosqlite.Row

            # 检查 tasks 表是否存在
            cursor = await db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='tasks'"
            )
            table_exists = await cursor.fetchone()

            if not table_exists:
                # 创建 tasks 表
                await db.execute("""
                    CREATE TABLE tasks (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        name TEXT NOT NULL,
                        url TEXT NOT NULL,
                        proxy_url TEXT,
                        status TEXT NOT NULL DEFAULT 'pending',
                        error_message TEXT,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                await db.commit()
                logger.info("已创建 tasks 表")

            # 插入任务记录
            logger.info(f"准备插入数据: name={task.name}, url={task.url}, proxy_url={task.proxy_url}")
            cursor = await db.execute(
                """INSERT INTO tasks (name, url, proxy_url, status, created_at, updated_at)
                   VALUES (?, ?, ?, 'pending', datetime('now'), datetime('now'))""",
                (task.name, task.url, task.proxy_url)
            )
            await db.commit()
            task_id = cursor.lastrowid
            logger.info(f"任务已插入，ID: {task_id}")

            # 获取创建的任务
            cursor = await db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
            row = await cursor.fetchone()
            logger.info(f"查询任务结果: {dict(row) if row else 'None'}")

            return {
                "success": True,
                "data": dict(row),
                "message": "任务创建成功"
            }
    except Exception as e:
        tb = traceback.format_exc()
        logger.error(f"创建任务失败: {e}\n{tb}")
        raise HTTPException(
            status_code=500,
            detail={
                "message": str(e),
                "error_type": type(e).__name__,
                "traceback": tb
            }
        )


@router.get("", response_model=dict)
async def list_tasks(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = None,
    order_by: str = "created_at",
    order_dir: str = "desc"
):
    """获取任务列表（支持分页和筛选）"""
    db_path = settings.database.path

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row

        # 构建查询条件
        where_clause = ""
        params = []
        if status:
            where_clause = "WHERE status = ?"
            params.append(status)

        # 获取总数
        cursor = await db.execute(
            f"SELECT COUNT(*) as count FROM tasks {where_clause}",
            params
        )
        total = (await cursor.fetchone())["count"]

        # 获取分页数据
        offset = (page - 1) * page_size
        order_dir = "DESC" if order_dir.lower() == "desc" else "ASC"
        cursor = await db.execute(
            f"""SELECT * FROM tasks {where_clause}
                ORDER BY {order_by} {order_dir}
                LIMIT ? OFFSET ?""",
            params + [page_size, offset]
        )
        rows = await cursor.fetchall()

        # 获取每个任务的浏览器信息
        items = []
        for row in rows:
            task = dict(row)
            # 获取浏览器列表
            cursor = await db.execute(
                "SELECT * FROM browsers WHERE task_id = ? ORDER BY id",
                (task["id"],)
            )
            browser_rows = await cursor.fetchall()
            task["browsers"] = [dict(b) for b in browser_rows]
            items.append(task)

        total_pages = math.ceil(total / page_size) if total > 0 else 1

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


@router.get("/{task_id}", response_model=dict)
async def get_task(task_id: int):
    """获取任务详情"""
    db_path = settings.database.path

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row

        # 获取任务信息
        cursor = await db.execute(
            "SELECT * FROM tasks WHERE id = ?",
            (task_id,)
        )
        row = await cursor.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="任务不存在")

        task = dict(row)

        # 获取浏览器列表
        cursor = await db.execute(
            "SELECT * FROM browsers WHERE task_id = ? ORDER BY id",
            (task_id,)
        )
        browser_rows = await cursor.fetchall()
        task["browsers"] = [dict(b) for b in browser_rows]

        return {
            "success": True,
            "data": task
        }


@router.post("/{task_id}/cancel", response_model=dict)
async def cancel_task(task_id: int):
    """取消任务"""
    db_path = settings.database.path

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row

        # 检查任务是否存在
        cursor = await db.execute(
            "SELECT * FROM tasks WHERE id = ?",
            (task_id,)
        )
        row = await cursor.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="任务不存在")

        task = dict(row)

        # 只能取消运行中的任务
        if task["status"] != "running":
            raise HTTPException(status_code=400, detail="只能取消运行中的任务")

        # 更新任务状态
        await db.execute(
            """UPDATE tasks
               SET status = 'cancelled', updated_at = datetime('now')
               WHERE id = ?""",
            (task_id,)
        )
        await db.commit()

        # 关闭所有关联的浏览器
        cursor = await db.execute(
            "SELECT * FROM browsers WHERE task_id = ? AND status = 'running'",
            (task_id,)
        )
        browsers = await cursor.fetchall()

        for browser in browsers:
            # 这里应该调用浏览器关闭逻辑
            await db.execute(
                """UPDATE browsers
                   SET status = 'closed', closed_at = datetime('now')
                   WHERE id = ?""",
                (browser["id"],)
            )
        await db.commit()

        return {
            "success": True,
            "message": "任务已取消"
        }


@router.post("/{task_id}/stop", response_model=dict)
async def stop_task(task_id: int):
    """停止任务 - 关闭所有该任务的窗口"""
    import logging
    logger = logging.getLogger(__name__)
    db_path = settings.database.path

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row

        # 检查任务是否存在
        cursor = await db.execute(
            "SELECT * FROM tasks WHERE id = ?",
            (task_id,)
        )
        row = await cursor.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="任务不存在")

        task = dict(row)

        # 获取所有运行中的窗口
        cursor = await db.execute(
            "SELECT * FROM browsers WHERE task_id = ? AND status = 'running'",
            (task_id,)
        )
        running_browsers = [dict(row) for row in await cursor.fetchall()]

        logger.info(f"停止任务 {task_id}，关闭 {len(running_browsers)} 个窗口")

        # TODO: 调用 Octo Browser API 关闭每个窗口
        for browser in running_browsers:
            # 这里应该调用 octo_manager 关闭窗口
            logger.info(f"关闭窗口: id={browser['id']}, octo_window_id={browser.get('octo_window_id')}")

        # 更新所有运行中窗口的状态为 stopped
        await db.execute(
            """UPDATE browsers
               SET status = 'stopped', closed_at = datetime('now')
               WHERE task_id = ? AND status = 'running'""",
            (task_id,)
        )

        # 更新任务状态
        await db.execute(
            """UPDATE tasks
               SET status = 'stopped', updated_at = datetime('now')
               WHERE id = ?""",
            (task_id,)
        )
        await db.commit()

        return {
            "success": True,
            "message": f"任务已停止，关闭了 {len(running_browsers)} 个窗口",
            "data": {
                "stopped_windows": len(running_browsers)
            }
        }


@router.post("/{task_id}/start", response_model=dict)
async def start_task(task_id: int, request: TaskStartRequest):
    """启动任务 - 创建并启动指定数量的窗口"""
    import logging
    logger = logging.getLogger(__name__)
    db_path = settings.database.path
    
    # 导入 OctoManager
    from core.octo.manager import octo_manager, parse_proxy_url

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row

        # 检查任务是否存在
        cursor = await db.execute(
            "SELECT * FROM tasks WHERE id = ?",
            (task_id,)
        )
        row = await cursor.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="任务不存在")

        task = dict(row)
        count = request.count
        task_url = task.get("url", "")
        proxy_url = task.get("proxy_url")

        logger.info(f"启动任务 {task_id}，创建 {count} 个窗口，URL: {task_url}")

        # 创建并启动浏览器窗口
        created_windows = []
        failed_windows = []
        
        for i in range(count):
            try:
                # 1. 先创建数据库记录
                cursor = await db.execute(
                    """INSERT INTO browsers (task_id, status, proxy_url)
                       VALUES (?, 'starting', ?)""",
                    (task_id, proxy_url)
                )
                window_id = cursor.lastrowid
                logger.info(f"创建窗口记录: id={window_id}")

                # 2. 调用 Octo Browser API 创建并启动一次性窗口
                # 解析代理
                proxy = parse_proxy_url(proxy_url) if proxy_url else None
                if proxy:
                    logger.info(f"窗口 {window_id} 使用代理: {proxy['host']}:{proxy['port']}")

                # 构建 profile_data
                profile_data = {
                    "fingerprint": {
                        "os": "win",
                        "os_version": "11"
                    },
                    "start_pages": [task_url] if task_url else []
                }
                if proxy:
                    profile_data["proxy"] = proxy

                # 调用 Octo API 创建并启动窗口
                logger.info(f"调用 Octo API: profile_data={profile_data}")
                result = await octo_manager.client.profiles_one_time_start(
                    profile_data=profile_data,
                    headless=False,
                    debug_port=True,
                    timeout=settings.octo.launch_timeout
                )
                logger.info(f"Octo API 返回: {result}")

                if "error" in result:
                    error_msg = result.get("error", "未知错误")
                    response_text = result.get("response_text", "")
                    
                    # 检查是否是订阅问题
                    if "upgrade" in error_msg.lower() or "plan" in error_msg.lower() or "subscription" in error_msg.lower():
                        error_msg = "Octo Browser API 需要付费订阅。请升级您的 Octo Browser 订阅计划以启用 API 功能。"
                        logger.error(f"窗口 {window_id} 启动失败: {error_msg}")
                        await db.execute(
                            """UPDATE browsers 
                               SET status = 'error', error_message = ?
                               WHERE id = ?""",
                            (error_msg, window_id)
                        )
                        failed_windows.append({"id": window_id, "error": error_msg})
                        continue
                    
                    # 检查是否是代理错误，如果是则尝试不使用代理
                    if proxy and ("proxy_error" in response_text or "proxy" in error_msg.lower()):
                        logger.warning(f"窗口 {window_id} 代理连接失败，尝试不使用代理: {error_msg}")
                        
                        # 移除代理重新尝试
                        profile_data_no_proxy = {
                            "fingerprint": {
                                "os": "win",
                                "os_version": "11"
                            },
                            "start_pages": [task_url] if task_url else []
                        }
                        
                        result = await octo_manager.client.profiles_one_time_start(
                            profile_data=profile_data_no_proxy,
                            headless=False,
                            debug_port=True,
                            timeout=settings.octo.launch_timeout
                        )
                        logger.info(f"Octo API 重试返回: {result}")
                        
                        if "error" not in result:
                            logger.info(f"窗口 {window_id} 不使用代理启动成功")
                            # 更新数据库，清除代理信息
                            await db.execute(
                                """UPDATE browsers SET proxy_url = NULL WHERE id = ?""",
                                (window_id,)
                            )
                        else:
                            error_msg = result.get("error", "未知错误")
                    
                    if "error" in result:
                        # 启动失败
                        logger.error(f"窗口 {window_id} 启动失败: {error_msg}")
                        await db.execute(
                            """UPDATE browsers 
                               SET status = 'error', error_message = ?
                               WHERE id = ?""",
                            (error_msg, window_id)
                        )
                        failed_windows.append({"id": window_id, "error": error_msg})
                        continue
                else:
                    # 启动成功
                    octo_window_id = result.get("uuid")
                    ws_endpoint = result.get("ws_endpoint")
                    debug_port = result.get("debug_port")
                    
                    logger.info(f"窗口 {window_id} 启动成功: uuid={octo_window_id}, ws={ws_endpoint}")
                    
                    # 更新数据库记录
                    await db.execute(
                        """UPDATE browsers 
                           SET status = 'running',
                               octo_window_id = ?,
                               ws_endpoint = ?,
                               debug_port = ?,
                               started_at = datetime('now')
                           WHERE id = ?""",
                        (octo_window_id, ws_endpoint, debug_port, window_id)
                    )
                    
                    # 添加到活跃浏览器管理
                    from core.octo.manager import BrowserInstance
                    from datetime import datetime
                    instance = BrowserInstance(
                        id=window_id,
                        task_id=task_id,
                        profile_uuid=octo_window_id,
                        debug_port=str(debug_port) if debug_port else None,
                        ws_endpoint=ws_endpoint,
                        status="running"
                    )
                    instance.started_at = datetime.utcnow()
                    octo_manager.active_browsers[window_id] = instance
                    
                    created_windows.append({
                        "id": window_id,
                        "octo_window_id": octo_window_id,
                        "ws_endpoint": ws_endpoint
                    })
                    
            except Exception as e:
                logger.error(f"创建窗口时出错: {e}")
                if window_id:
                    await db.execute(
                        """UPDATE browsers 
                           SET status = 'error', error_message = ?
                           WHERE id = ?""",
                        (str(e), window_id)
                    )
                    failed_windows.append({"id": window_id, "error": str(e)})

        await db.commit()

        # 更新任务状态
        if created_windows:
            await db.execute(
                """UPDATE tasks 
                   SET status = 'running', updated_at = datetime('now')
                   WHERE id = ?""",
                (task_id,)
            )
            await db.commit()

        return {
            "success": len(failed_windows) == 0,
            "message": f"成功创建 {len(created_windows)} 个窗口，失败 {len(failed_windows)} 个",
            "data": {
                "task_id": task_id,
                "window_count": count,
                "success_count": len(created_windows),
                "failed_count": len(failed_windows),
                "windows": created_windows,
                "failed": failed_windows
            }
        }


@router.put("/{task_id}", response_model=dict)
async def update_task(task_id: int, task_update: TaskUpdate):
    """更新任务"""
    import logging
    logger = logging.getLogger(__name__)
    db_path = settings.database.path
    
    logger.info(f"收到更新请求: task_id={task_id}, name={task_update.name}, url={task_update.url}, proxy_url={task_update.proxy_url}")

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row

        # 检查任务是否存在
        cursor = await db.execute(
            "SELECT * FROM tasks WHERE id = ?",
            (task_id,)
        )
        row = await cursor.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="任务不存在")

        task = dict(row)
        logger.info(f"原任务数据: {task}")

        # 不能修改运行中的任务
        if task["status"] == "running":
            raise HTTPException(status_code=400, detail="不能修改运行中的任务")

        # 构建更新字段
        update_fields = []
        params = []

        if task_update.name is not None:
            update_fields.append("name = ?")
            params.append(task_update.name)
        if task_update.url is not None:
            update_fields.append("url = ?")
            params.append(task_update.url)
        # 处理 proxy_url：空字符串表示清空（设为 NULL），非空字符串更新值
        if task_update.proxy_url is not None:
            update_fields.append("proxy_url = ?")
            # 空字符串转为 None（NULL），非空字符串保留原值
            proxy_value = task_update.proxy_url if task_update.proxy_url.strip() else None
            params.append(proxy_value)
            logger.info(f"更新 proxy_url: '{task_update.proxy_url}' -> {proxy_value}")
        
        if not update_fields:
            return {
                "success": True,
                "message": "没有需要更新的字段"
            }
        
        update_fields.append("updated_at = datetime('now')")
        params.append(task_id)

        # 执行更新
        sql = f"UPDATE tasks SET {', '.join(update_fields)} WHERE id = ?"
        logger.info(f"执行 SQL: {sql}, params={params}")
        await db.execute(sql, params)
        await db.commit()

        logger.info(f"任务 {task_id} 已更新")

        # 获取更新后的任务
        cursor = await db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
        updated_row = await cursor.fetchone()
        updated_task = dict(updated_row)
        logger.info(f"更新后任务数据: {updated_task}")

        return {
            "success": True,
            "data": updated_task,
            "message": "任务更新成功"
        }


# ============== Browser Window Management ==============

@router.post("/{task_id}/browsers/{browser_id}/stop", response_model=dict)
async def stop_browser(task_id: int, browser_id: int):
    """停止窗口"""
    import logging
    logger = logging.getLogger(__name__)
    db_path = settings.database.path

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row

        # 检查窗口是否存在
        cursor = await db.execute(
            "SELECT * FROM browsers WHERE id = ? AND task_id = ?",
            (browser_id, task_id)
        )
        row = await cursor.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="窗口不存在")

        browser = dict(row)

        # 只能停止运行中的窗口
        if browser["status"] != "running":
            raise HTTPException(status_code=400, detail="只能停止运行中的窗口")

        # TODO: 调用 Octo Browser API 关闭窗口

        # 更新窗口状态
        await db.execute(
            """UPDATE browsers
               SET status = 'stopped', closed_at = datetime('now')
               WHERE id = ?""",
            (browser_id,)
        )
        await db.commit()

        logger.info(f"窗口 {browser_id} 已停止")

        return {
            "success": True,
            "message": "窗口已停止"
        }


@router.post("/{task_id}/browsers/{browser_id}/restart", response_model=dict)
async def restart_browser(task_id: int, browser_id: int):
    """重启窗口 - 使用相同参数创建新窗口"""
    import logging
    logger = logging.getLogger(__name__)
    db_path = settings.database.path

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row

        # 检查窗口是否存在
        cursor = await db.execute(
            "SELECT * FROM browsers WHERE id = ? AND task_id = ?",
            (browser_id, task_id)
        )
        row = await cursor.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="窗口不存在")

        browser = dict(row)

        # 只能重启已停止的窗口
        if browser["status"] not in ['stopped', 'error']:
            raise HTTPException(status_code=400, detail="只能重启已停止的窗口")

        # 创建新窗口记录，使用相同参数
        cursor = await db.execute(
            """INSERT INTO browsers (task_id, status, proxy_url, profile_data, started_at)
               VALUES (?, 'created', ?, ?, datetime('now'))""",
            (task_id, browser.get("proxy_url"), browser.get("profile_data"))
        )
        new_browser_id = cursor.lastrowid
        await db.commit()

        # TODO: 调用 Octo Browser API 启动新窗口

        logger.info(f"窗口 {browser_id} 已重启，新窗口ID: {new_browser_id}")

        return {
            "success": True,
            "message": "窗口已重启",
            "data": {
                "new_browser_id": new_browser_id
            }
        }


@router.get("/{task_id}/browsers", response_model=dict)
async def get_task_browsers(task_id: int):
    """获取任务的所有窗口"""
    db_path = settings.database.path

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row

        # 检查任务是否存在
        cursor = await db.execute(
            "SELECT * FROM tasks WHERE id = ?",
            (task_id,)
        )
        if not await cursor.fetchone():
            raise HTTPException(status_code=404, detail="任务不存在")

        # 获取所有窗口
        cursor = await db.execute(
            """SELECT * FROM browsers WHERE task_id = ? ORDER BY id DESC""",
            (task_id,)
        )
        browsers = [dict(row) for row in await cursor.fetchall()]

        return {
            "success": True,
            "data": {
                "items": browsers,
                "total": len(browsers)
            }
        }


@router.delete("/{task_id}", response_model=dict)
async def delete_task(task_id: int):
    """删除任务"""
    db_path = settings.database.path

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row

        # 检查任务是否存在
        cursor = await db.execute(
            "SELECT * FROM tasks WHERE id = ?",
            (task_id,)
        )
        row = await cursor.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="任务不存在")

        task = dict(row)

        # 不能删除运行中的任务
        if task["status"] == "running":
            raise HTTPException(status_code=400, detail="不能删除运行中的任务")

        # 删除关联的浏览器记录
        await db.execute(
            "DELETE FROM browsers WHERE task_id = ?",
            (task_id,)
        )

        # 删除任务
        await db.execute(
            "DELETE FROM tasks WHERE id = ?",
            (task_id,)
        )
        await db.commit()

        return {
            "success": True,
            "message": "任务已删除"
        }
