# -*- coding: utf-8 -*-
"""
自动化配置 API 路由

提供任务级自动化配置的增删改查接口。
"""
from typing import Optional
import aiosqlite
from fastapi import APIRouter, HTTPException, Depends

from loguru import logger
from core.database import get_db
from core.engine.database_migration import (
    ensure_automation_config,
    get_automation_config,
    update_automation_config,
    _DEFAULT_AUTOMATION_CONFIG,
)
from schemas.task import AutomationConfigUpdate, AutomationConfigResponse

router = APIRouter(prefix="/tasks", tags=["automation-config"])


@router.get("/{task_id}/automation-config")
async def get_task_automation_config(task_id: int, db: aiosqlite.Connection = Depends(get_db)):
    """获取任务的自动化配置"""
    # 先检查任务是否存在
    async with db.execute("SELECT id FROM tasks WHERE id = ?", (task_id,)) as cursor:
        if not await cursor.fetchone():
            raise HTTPException(status_code=404, detail="任务不存在")

    config = await ensure_automation_config(task_id)
    return {"success": True, "data": config}


@router.put("/{task_id}/automation-config")
async def update_task_automation_config(
    task_id: int,
    update: AutomationConfigUpdate,
    db: aiosqlite.Connection = Depends(get_db),
):
    """更新任务的自动化配置（部分更新）"""
    # 先检查任务是否存在
    async with db.execute("SELECT id FROM tasks WHERE id = ?", (task_id,)) as cursor:
        if not await cursor.fetchone():
            raise HTTPException(status_code=404, detail="任务不存在")

    # 提取已设置的字段
    updates = {k: v for k, v in update.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=400, detail="没有提供要更新的字段")

    try:
        config = await update_automation_config(task_id, updates)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    logger.info(f"[AutomationConfig] 任务 {task_id} 自动化配置已更新: {list(updates.keys())}")
    return {"success": True, "data": config}


@router.post("/{task_id}/automation-config/reset")
async def reset_task_automation_config(task_id: int, db: aiosqlite.Connection = Depends(get_db)):
    """重置任务的自动化配置为默认值"""
    async with db.execute("SELECT id FROM tasks WHERE id = ?", (task_id,)) as cursor:
        if not await cursor.fetchone():
            raise HTTPException(status_code=404, detail="任务不存在")

        # 删除旧记录并插入默认配置
        await db.execute(
            "DELETE FROM task_automation_configs WHERE task_id = ?", (task_id,)
        )
        cols = ", ".join(_DEFAULT_AUTOMATION_CONFIG.keys())
        placeholders = ", ".join(["?"] * len(_DEFAULT_AUTOMATION_CONFIG))
        await db.execute(
            f"INSERT INTO task_automation_configs (task_id, {cols}) VALUES (?, {placeholders})",
            (task_id, *_DEFAULT_AUTOMATION_CONFIG.values()),
        )
        await db.commit()

        async with db.execute(
            "SELECT * FROM task_automation_configs WHERE task_id = ?", (task_id,)
        ) as cursor:
            row = await cursor.fetchone()
            config = dict(row) if row else {}

    logger.info(f"[AutomationConfig] 任务 {task_id} 自动化配置已重置为默认")
    return {"success": True, "data": config}


@router.get("/automation-config/default")
async def get_default_automation_config():
    """获取默认自动化配置值"""
    return {"success": True, "data": _DEFAULT_AUTOMATION_CONFIG}
