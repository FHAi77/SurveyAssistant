# -*- coding: utf-8 -*-
"""
日志管理 API 路由

提供日志的查询、创建和 SSE 流式推送接口
"""
import asyncio
import json
from datetime import datetime, timezone
from typing import Optional

import aiosqlite
from fastapi import APIRouter, Query
from sse_starlette.sse import EventSourceResponse

from core.config import settings

router = APIRouter(prefix="/logs", tags=["logs"])

# SSE 事件队列（延迟初始化，避免模块导入时无 event loop）
_log_queue: asyncio.Queue | None = None


def _get_log_queue() -> asyncio.Queue:
    """获取日志队列（首次访问时创建）"""
    global _log_queue
    if _log_queue is None:
        _log_queue = asyncio.Queue()
    return _log_queue


@router.get("")
async def get_logs(
    task_id: Optional[int] = None,
    browser_id: Optional[int] = None,
    level: Optional[str] = None,
    since: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=1000),
):
    """获取日志列表（支持筛选和分页）"""
    db_path = settings.database.path

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA journal_mode=WAL")
        await db.execute("PRAGMA busy_timeout=10000")

        conditions = []
        params = []

        if task_id is not None:
            conditions.append("task_id = ?")
            params.append(task_id)
        if browser_id is not None:
            conditions.append("browser_id = ?")
            params.append(browser_id)
        if level:
            conditions.append("level = ?")
            params.append(level.upper())
        if since:
            conditions.append("created_at > ?")
            params.append(since)

        where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""

        cursor = await db.execute(
            f"SELECT COUNT(*) as count FROM logs {where_clause}",
            params,
        )
        total = (await cursor.fetchone())["count"]

        offset = (page - 1) * page_size
        cursor = await db.execute(
            f"""SELECT * FROM logs {where_clause}
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?""",
            params + [page_size, offset],
        )
        rows = await cursor.fetchall()

        logs = []
        for row in rows:
            log = dict(row)
            if log.get("metadata"):
                try:
                    log["metadata"] = json.loads(log["metadata"])
                except json.JSONDecodeError:
                    pass
            logs.append(log)

        return {
            "success": True,
            "data": {
                "items": logs,
                "total": total,
                "page": page,
                "page_size": page_size,
            },
        }


@router.post("", )
async def create_log(
    level: str,
    message: str,
    task_id: Optional[int] = None,
    browser_id: Optional[int] = None,
    metadata: Optional[str] = None,
):
    """创建日志条目"""
    from pathlib import Path

    db_path = Path(settings.database.path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA journal_mode=WAL")
        await db.execute("PRAGMA busy_timeout=10000")
        cursor = await db.execute(
            """INSERT INTO logs (task_id, browser_id, level, message, metadata, created_at)
               VALUES (?, ?, ?, ?, ?, datetime('now'))""",
            (task_id, browser_id, level.upper(), message, metadata),
        )
        await db.commit()
        log_id = cursor.lastrowid

        cursor = await db.execute("SELECT * FROM logs WHERE id = ?", (log_id,))
        row = await cursor.fetchone()

        log = dict(row)
        if log.get("metadata"):
            try:
                log["metadata"] = json.loads(log["metadata"])
            except json.JSONDecodeError:
                pass

        await _get_log_queue().put(log)

        return {
            "success": True,
            "data": log,
        }


async def log_event_generator():
    """SSE 事件生成器 - 用于日志流式推送"""
    queue = _get_log_queue()
    while True:
        try:
            log = await asyncio.wait_for(queue.get(), timeout=30)
            yield {
                "event": "log",
                "data": json.dumps(log),
            }
        except asyncio.TimeoutError:
            yield {
                "event": "heartbeat",
                "data": json.dumps(
                    {"timestamp": datetime.now(timezone.utc).isoformat()}
                ),
            }


@router.get("/stream")
async def stream_logs():
    """SSE 日志流接口"""
    return EventSourceResponse(log_event_generator())
