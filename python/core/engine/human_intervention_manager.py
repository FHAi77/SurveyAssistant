# -*- coding: utf-8 -*-
"""
人工介入管理器 - 请求/恢复人工介入

触发条件：
- 人机验证页（滑块/captcha）
- 控件识别为空且无推进按钮
- 自动化失败率过高
- 页面加载超时
- 自定义停止关键词命中
"""
import asyncio
import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from loguru import logger

logger = logging.getLogger(__name__)


@dataclass
class InterventionRequest:
    """人工介入请求"""
    id: str
    task_id: int
    slot_id: str
    session_id: str
    reason: str
    screenshot_b64: str = ""
    status: str = "pending"  # pending / resolved / cancelled
    created_at: float = field(default_factory=time.time)
    resolved_at: Optional[float] = None
    resolution: str = ""  # resume / skip_page / abort


class HumanInterventionManager:
    """人工介入管理器"""

    def __init__(self, timeout: float = 600.0):
        """
        Args:
            timeout: 人工介入超时时间（秒），默认 10 分钟
        """
        self.timeout = timeout
        self._pending: Dict[str, InterventionRequest] = {}
        self._notify_callback: Optional[Callable[..., Any]] = None
        self._event = asyncio.Event()

    def set_notify_callback(self, callback: Callable[..., Any]) -> None:
        """设置通知回调（通知前端弹出介入弹窗）"""
        self._notify_callback = callback

    def request_intervention(
        self,
        task_id: int,
        slot_id: str,
        session_id: str,
        reason: str,
        screenshot_b64: str = "",
    ) -> str:
        """发起人工介入请求

        Returns:
            intervention_id
        """
        intervention_id = str(uuid.uuid4())
        req = InterventionRequest(
            id=intervention_id,
            task_id=task_id,
            slot_id=slot_id,
            session_id=session_id,
            reason=reason,
            screenshot_b64=screenshot_b64,
            status="pending",
        )
        self._pending[intervention_id] = req
        self._event.set()

        logger.warning(f"[HumanIntervention] 请求人工介入: {intervention_id} - {reason}")

        # 通知前端
        if self._notify_callback:
            try:
                self._notify_callback(req)
            except Exception as e:
                logger.error(f"[HumanIntervention] 通知回调失败: {e}")

        return intervention_id

    async def wait_for_resolution(self, intervention_id: str) -> str:
        """等待人工介入解决

        Args:
            intervention_id: 介入请求 ID

        Returns:
            resolution: 'resume' / 'skip_page' / 'abort' / 'timeout'
        """
        start = time.time()
        check_interval = 1.0

        while time.time() - start < self.timeout:
            req = self._pending.get(intervention_id)
            if req is None:
                logger.warning(f"[HumanIntervention] 介入请求不存在: {intervention_id}")
                return "abort"

            if req.status != "pending":
                logger.info(f"[HumanIntervention] 介入已解决: {intervention_id} → {req.resolution}")
                return req.resolution

            await asyncio.sleep(check_interval)

        # 超时
        logger.warning(f"[HumanIntervention] 介入超时: {intervention_id}")
        self._pending[intervention_id].status = "resolved"
        self._pending[intervention_id].resolution = "timeout"
        self._pending[intervention_id].resolved_at = time.time()
        return "timeout"

    def resolve(self, intervention_id: str, resolution: str) -> bool:
        """解决人工介入（由 API 调用）"""
        req = self._pending.get(intervention_id)
        if req is None:
            logger.warning(f"[HumanIntervention] 介入请求不存在，无法解决: {intervention_id}")
            return False

        req.status = "resolved"
        req.resolution = resolution
        req.resolved_at = time.time()
        self._event.set()
        logger.info(f"[HumanIntervention] 介入已解决: {intervention_id} → {resolution}")
        return True

    def cancel(self, intervention_id: str) -> bool:
        """取消人工介入"""
        req = self._pending.get(intervention_id)
        if req is None:
            return False

        req.status = "cancelled"
        req.resolution = "cancelled"
        req.resolved_at = time.time()
        self._event.set()
        return True

    def get_pending(self) -> List[InterventionRequest]:
        """获取所有待处理介入请求"""
        return [r for r in self._pending.values() if r.status == "pending"]

    def get_status(self, intervention_id: str) -> Optional[Dict[str, Any]]:
        """获取介入状态"""
        req = self._pending.get(intervention_id)
        if req is None:
            return None

        return {
            "id": req.id,
            "task_id": req.task_id,
            "slot_id": req.slot_id,
            "session_id": req.session_id,
            "reason": req.reason,
            "status": req.status,
            "resolution": req.resolution,
            "created_at": req.created_at,
            "resolved_at": req.resolved_at,
            "age_seconds": time.time() - req.created_at,
        }
