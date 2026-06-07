# -*- coding: utf-8 -*-
"""
窗口管理器 - 多窗口线程管理

管理所有自动化窗口线程，提供启动/停止/暂停/恢复能力。
"""
import asyncio
import logging
import threading
import uuid
from typing import Any, Dict, List, Optional

from loguru import logger

logger = logging.getLogger(__name__)


def _resolve_db_path() -> str:
    """解析 DB 路径。以本文件位置向上 4 层到达项目根，再拼接相对路径。"""
    import os
    from core.config import settings
    db_path = settings.database.path
    if os.path.isabs(db_path):
        return db_path
    # window_manager.py 在 python/core/engine/，往上 4 层到项目根
    cur = os.path.abspath(__file__)       # python/core/engine/window_manager.py
    for _ in range(4):
        cur = os.path.dirname(cur)         # python/core/ → python/ → 项目根
    return os.path.join(cur, db_path)      # 项目根 + data/survey_assistant.db


def _update_browser_db_status(browser_id: int, automation_status: str,
                               current_state: str = "") -> None:
    """同步写 DB 的 automation_status 和 current_state（供线程调用）"""
    import sqlite3
    db_path = _resolve_db_path()
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            "UPDATE browsers SET automation_status=?, current_state=? WHERE id=?",
            (automation_status, current_state, browser_id)
        )
        conn.commit()
    finally:
        conn.close()


class WindowManager:
    """窗口管理器（单例）"""

    _instance: Optional["WindowManager"] = None
    _lock = threading.Lock()

    def __init__(self):
        self._engines: Dict[int, Dict[str, Any]] = {}  # browser_id → engine info
        self._lock_inner = threading.RLock()
        self._playwright_browsers: Dict[int, Any] = {}  # CDP 连接

    @classmethod
    def get_instance(cls) -> "WindowManager":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    async def start_engine(
        self,
        task_id: int,
        browser_id: int,
        page,
        ws_endpoint: str,
        slot_id: str,
        config: Optional[Dict[str, Any]] = None,
        auto_stop_keywords: str = "",
    ) -> Dict[str, Any]:
        """启动自动化引擎"""
        with self._lock_inner:
            if browser_id in self._engines:
                logger.warning(f"[WindowManager] 引擎已存在 browser={browser_id}，先停止")
                await self.stop_browser(browser_id)

            from core.engine.survey_engine import (
                EngineConfig,
                SurveyEngineThread,
            )

            cfg = EngineConfig(
                enable_automation=config.get("enable_automation", True) if config else True,
                enable_vision_cache=config.get("enable_vision_cache", True) if config else True,
                auto_stop_keywords=auto_stop_keywords,
            )

            thread = SurveyEngineThread(
                task_id=task_id,
                browser_id=browser_id,
                page=page,
                ws_endpoint=ws_endpoint,
                slot_id=slot_id,
                config=cfg,
                auto_stop_keywords=auto_stop_keywords,
            )

            thread.start()

            self._engines[browser_id] = {
                "task_id": task_id,
                "browser_id": browser_id,
                "slot_id": slot_id,
                "thread": thread,
                "ws_endpoint": ws_endpoint,
                "status": "running",
            }

            logger.info(f"[WindowManager] 引擎已启动 task={task_id} browser={browser_id} slot={slot_id}")
            return {"ok": True, "browser_id": browser_id, "slot_id": slot_id}

    async def stop_browser(self, browser_id: int) -> bool:
        """停止单个窗口"""
        with self._lock_inner:
            if browser_id not in self._engines:
                logger.warning(f"[WindowManager] 引擎不存在 browser={browser_id}")
                return False

            info = self._engines[browser_id]
            thread = info["thread"]
            info["status"] = "stopping"

        try:
            thread.stop()
            thread.join(timeout=10)
        except Exception as e:
            logger.error(f"[WindowManager] 停止引擎失败 browser={browser_id}: {e}")
            return False

        with self._lock_inner:
            self._engines.pop(browser_id, None)
            self._playwright_browsers.pop(browser_id, None)

        _update_browser_db_status(browser_id, "idle", "")
        logger.info(f"[WindowManager] 引擎已停止 browser={browser_id}")
        return True

    async def stop_task(self, task_id: int) -> Dict[str, int]:
        """停止任务的所有窗口"""
        with self._lock_inner:
            targets = [
                bid for bid, info in self._engines.items()
                if info["task_id"] == task_id
            ]

        stopped = 0
        for bid in targets:
            if await self.stop_browser(bid):
                stopped += 1

        return {"stopped": stopped, "total": len(targets)}

    def pause_browser(self, browser_id: int) -> bool:
        """暂停浏览器"""
        with self._lock_inner:
            if browser_id not in self._engines:
                return False
            self._engines[browser_id]["thread"].pause()
            self._engines[browser_id]["status"] = "paused"
        _update_browser_db_status(browser_id, "paused", "")
        logger.info(f"[WindowManager] 暂停 browser={browser_id}")
        return True

    def resume_browser(self, browser_id: int) -> bool:
        """恢复浏览器"""
        with self._lock_inner:
            if browser_id not in self._engines:
                return False
            self._engines[browser_id]["thread"].resume()
            self._engines[browser_id]["status"] = "running"
        _update_browser_db_status(browser_id, "running", "")
        logger.info(f"[WindowManager] 恢复 browser={browser_id}")
        return True

    def get_browser_status(self, browser_id: int) -> Optional[Dict[str, Any]]:
        """获取单个浏览器状态"""
        with self._lock_inner:
            if browser_id not in self._engines:
                return None
            return self._engines[browser_id]["thread"].get_status()

    def get_all_browsers_status(self, task_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """获取所有浏览器状态"""
        with self._lock_inner:
            if task_id is not None:
                targets = [
                    (bid, info) for bid, info in self._engines.items()
                    if info["task_id"] == task_id
                ]
            else:
                targets = list(self._engines.items())

            return [info["thread"].get_status() for _, info in targets]

    async def close_all(self) -> None:
        """关闭所有窗口"""
        with self._lock_inner:
            browser_ids = list(self._engines.keys())

        for bid in browser_ids:
            await self.stop_browser(bid)

        logger.info("[WindowManager] 所有窗口已关闭")


# 全局单例
_window_manager: Optional[WindowManager] = None


def get_window_manager() -> WindowManager:
    global _window_manager
    if _window_manager is None:
        _window_manager = WindowManager()
    return _window_manager
