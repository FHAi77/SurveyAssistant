# -*- coding: utf-8 -*-
"""
人工介入 API 路由

提供人工介入请求/恢复接口。
"""
import logging
import uuid
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from core.engine.human_intervention_manager import HumanInterventionManager

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/human", tags=["human"])

# 全局干预管理器注册表（keyed by task_id）
_intervention_managers: dict[int, HumanInterventionManager] = {}


def get_intervention_manager(task_id: int) -> HumanInterventionManager:
    """获取或创建任务对应的干预管理器"""
    if task_id not in _intervention_managers:
        _intervention_managers[task_id] = HumanInterventionManager()
    return _intervention_managers[task_id]


class HumanCallbackRequest(BaseModel):
    task_id: int
    intervention_id: str
    action: str  # resume / skip_page / abort


@router.post("/callback")
async def human_callback(request: HumanCallbackRequest):
    """前端处理完人工介入后回调"""
    allowed_actions = {"resume", "skip_page", "abort"}
    if request.action not in allowed_actions:
        raise HTTPException(status_code=400, detail=f"无效的 action: {request.action}")

    mgr = get_intervention_manager(request.task_id)
    ok = mgr.resolve(request.intervention_id, request.action)

    if not ok:
        raise HTTPException(status_code=404, detail="介入请求不存在或已处理")

    logger.info(f"[HumanAPI] 介入已解决 task={request.task_id} id={request.intervention_id} action={request.action}")
    return {
        "success": True,
        "message": f"已处理 action={request.action}",
        "intervention_id": request.intervention_id,
    }


@router.get("/pending")
async def get_pending_interventions(task_id: Optional[int] = None):
    """获取待处理的人工介入列表"""
    pending = []

    if task_id is not None:
        managers = [get_intervention_manager(task_id)]
    else:
        managers = list(_intervention_managers.values())

    for mgr in managers:
        for iv in mgr.get_pending():
            pending.append(mgr.get_status(iv.id))

    return {
        "success": True,
        "data": {
            "pending": pending,
            "count": len(pending),
        }
    }


@router.post("/request")
async def create_intervention_request(task_id: int, slot_id: str, session_id: str, reason: str, screenshot_b64: str = ""):
    """内部接口：创建人工介入请求（由 Engine 调用）"""
    mgr = get_intervention_manager(task_id)
    iv_id = str(uuid.uuid4())
    mgr.request_intervention(
        task_id=task_id,
        slot_id=slot_id,
        session_id=session_id,
        reason=reason,
        screenshot_b64=screenshot_b64,
    )
    # 重新获取（request_intervention 会重新生成 iv_id）
    pending = mgr.get_pending()
    if pending:
        latest = pending[-1]
        return {
            "success": True,
            "data": {
                "intervention_id": latest.id,
                "task_id": task_id,
                "slot_id": slot_id,
                "reason": reason,
                "status": "pending",
            }
        }
    return {"success": False, "message": "创建失败"}


@router.get("/status/{intervention_id}")
async def get_intervention_status(intervention_id: str, task_id: int):
    """查询单个介入请求的状态"""
    mgr = get_intervention_manager(task_id)
    status = mgr.get_status(intervention_id)
    if status is None:
        raise HTTPException(status_code=404, detail="介入请求不存在")
    return {"success": True, "data": status}
