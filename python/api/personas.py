# -*- coding: utf-8 -*-
"""
画像管理 API 路由

提供画像生成和查询接口。
"""
import logging
from datetime import datetime

from fastapi import APIRouter, HTTPException

from core.engine.database_migration import get_persona, save_persona
from core.engine.persona_generator import PersonaGenerator

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/personas", tags=["personas"])


@router.post("/generate")
async def generate_persona(
    task_id: int,
    slot_id: str,
    requirements: str = "",
):
    """生成用户画像（前端手动触发）"""
    try:
        generator = PersonaGenerator()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        seed = f"manual_{task_id}_{slot_id}_{now}"

        persona, error = await generator.generate_persona(
            task_prompt=requirements,
            seed=seed,
            now=now,
        )

        if persona:
            await save_persona(task_id, slot_id, persona)
            return {
                "success": True,
                "data": {
                    "task_id": task_id,
                    "slot_id": slot_id,
                    "persona": persona,
                }
            }
        else:
            return {
                "success": False,
                "message": f"画像生成失败: {error}",
            }

    except Exception as e:
        logger.error(f"[PersonasAPI] 生成画像异常: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("")
async def get_persona_endpoint(task_id: int, slot_id: str):
    """获取指定任务+窗口的画像"""
    persona = await get_persona(task_id, slot_id)
    if persona is None:
        raise HTTPException(status_code=404, detail="画像不存在")
    return {
        "success": True,
        "data": {
            "task_id": task_id,
            "slot_id": slot_id,
            "persona": persona,
        }
    }
