# -*- coding: utf-8 -*-
"""
窗口管理器 - 多窗口线程管理

管理所有自动化窗口线程，提供启动/停止/暂停/恢复能力。
"""
import aiosqlite
import asyncio
import sys
import threading
import uuid
from typing import Any, Dict, List, Optional

from loguru import logger


def _resolve_db_path() -> str:
    """解析 DB 路径。复用统一数据库路径逻辑。"""
    from core.database import db_path
    return str(db_path)


def _update_browser_db_status(browser_id: int, automation_status: str,
                               current_state: str = "") -> None:
    """同步写 DB 的 automation_status 和 current_state（供线程调用）。

    DB 可能正被 API 请求/其它引擎线程写入，这里只做尽力而为的状态同步，
    写失败仅记录日志，绝不向上抛异常（否则批量关闭会被锁冲突打断）。
    """
    import sqlite3
    db_path = _resolve_db_path()
    conn = None
    try:
        conn = sqlite3.connect(db_path, timeout=10)
        conn.execute("PRAGMA busy_timeout=10000")
        conn.execute(
            "UPDATE browsers SET automation_status=?, current_state=? WHERE id=?",
            (automation_status, current_state, browser_id)
        )
        conn.commit()
    except Exception as e:
        logger.warning(f"[WindowManager] 更新窗口状态失败 browser={browser_id}: {e}")
    finally:
        if conn is not None:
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
        automation_enabled: bool = True,
        config: Optional[Dict[str, Any]] = None,
        browser=None,
    ) -> Dict[str, Any]:
        """启动自动化引擎。automation_enabled 强制从 DB 读取，覆盖调用方传入的值。

        task_prompt / auto_stop_keywords 一律从 task_automation_configs 读取。
        如果调用方未提供 page，则由引擎线程自行在其内部事件循环中创建 Playwright
        CDP 连接，避免跨线程使用 Playwright 对象导致死锁。
        """
        from core.database import db_path, _configure_db

        # 读取 per-window 开关 + 任务级自动化配置
        automation_config_row = None
        async with aiosqlite.connect(db_path) as db:
            await _configure_db(db)
            async with db.execute(
                "SELECT automation_enabled FROM browsers WHERE id = ?",
                (browser_id,)
            ) as cursor:
                row = await cursor.fetchone()
                if row is not None and row[0] is not None:
                    automation_enabled = bool(row[0])

            # 读取任务级自动化配置
            async with db.execute(
                """SELECT enable_automation, enable_vision_cache, max_retries,
                           random_delay_min, random_delay_max, click_retry_times,
                           page_load_timeout, next_button_timeout, element_stable_duration,
                           page_stable_max_wait, page_stable_duration, captcha_threshold,
                           save_original_screenshot, enable_click_execution, screenshot_quality,
                           auto_restart_keywords, max_restart_count,
                           task_prompt, persona_prompt, auto_stop_keywords
                   FROM task_automation_configs WHERE task_id = ?""",
                (task_id,),
            ) as cursor:
                automation_config_row = await cursor.fetchone()

        with self._lock_inner:
            if browser_id in self._engines:
                logger.warning(f"[WindowManager] 引擎已存在 browser={browser_id}，先停止")
                if not await self.stop_browser(browser_id):
                    return {
                        "ok": False,
                        "browser_id": browser_id,
                        "reason": "旧引擎未在 10s 内停止，请稍后重试",
                    }
                # 保险：再次确认旧引擎已被移除
                if browser_id in self._engines:
                    return {
                        "ok": False,
                        "browser_id": browser_id,
                        "reason": "旧引擎未能完全停止",
                    }

            from core.engine.survey_engine import (
                EngineConfig,
                SurveyEngineThread,
            )
            from core.engine.database_migration import keywords_to_regex

            # 基础配置
            cfg_kwargs = {
                "enable_automation": automation_enabled,
                "enable_vision_cache": config.get("enable_vision_cache", True) if config else True,
            }

            task_prompt_val = ""
            persona_prompt_val = ""
            auto_stop_keywords_raw = ""
            if automation_config_row:
                try:
                    (db_enable_automation, db_enable_vision_cache, db_max_retries,
                     db_random_delay_min, db_random_delay_max, db_click_retry_times,
                     db_page_load_timeout, db_next_button_timeout, db_element_stable_duration,
                     db_page_stable_max_wait, db_page_stable_duration, db_captcha_threshold,
                     db_save_original_screenshot, db_enable_click_execution, db_screenshot_quality,
                     db_auto_restart_keywords, db_max_restart_count,
                     db_task_prompt, db_persona_prompt, db_auto_stop_keywords) = automation_config_row
                except ValueError:
                    logger.warning(f"[WindowManager] 自动化配置行解析失败 task={task_id}")
                    automation_ctrl_cfg = {}
                else:
                    task_prompt_val = db_task_prompt or ""
                    persona_prompt_val = db_persona_prompt or ""
                    auto_stop_keywords_raw = db_auto_stop_keywords or ""
                    cfg_kwargs.update({
                        "enable_automation": bool(db_enable_automation) and automation_enabled,
                        "enable_vision_cache": bool(db_enable_vision_cache),
                        "max_retries": db_max_retries,
                        "random_delay_range": (db_random_delay_min, db_random_delay_max),
                        "save_original_screenshot": bool(db_save_original_screenshot),
                        "enable_click_execution": bool(db_enable_click_execution),
                        "screenshot_quality": db_screenshot_quality,
                        "auto_restart_keywords": db_auto_restart_keywords or "",
                        "max_restart_count": db_max_restart_count,
                        "captcha_threshold": float(db_captcha_threshold) if db_captcha_threshold else 3.0,
                        "page_stable_max_wait": int(db_page_stable_max_wait) if db_page_stable_max_wait else 15,
                        "page_stable_duration": int(db_page_stable_duration) if db_page_stable_duration else 1,
                        "task_prompt": task_prompt_val,
                        "persona_prompt": persona_prompt_val,
                    })

                    automation_ctrl_cfg = {
                        "click_retry_times": db_click_retry_times,
                        "page_load_timeout": db_page_load_timeout,
                        "next_button_timeout": db_next_button_timeout,
                        "element_stable_duration": db_element_stable_duration,
                    }
            else:
                automation_ctrl_cfg = {}

            cfg = EngineConfig(**cfg_kwargs)

            # 把换行/竖线分隔的关键词归一化为正则字符串
            auto_stop_keywords_regex = keywords_to_regex(auto_stop_keywords_raw)

            thread = SurveyEngineThread(
                task_id=task_id,
                browser_id=browser_id,
                page=page,
                ws_endpoint=ws_endpoint,
                slot_id=slot_id,
                config=cfg,
                auto_stop_keywords=auto_stop_keywords_regex,
                automation_ctrl_cfg=automation_ctrl_cfg,
            )

            # 先将引擎注册到 _engines，再启动线程，避免线程内部调用 WindowManager
            # 时找不到自身记录；若 start() 失败再清理。
            self._engines[browser_id] = {
                "task_id": task_id,
                "browser_id": browser_id,
                "slot_id": slot_id,
                "thread": thread,
                "ws_endpoint": ws_endpoint,
                "status": "running",
            }

            # 如果调用方传入了 browser 对象，仍由 WindowManager 统一管理生命周期
            if browser:
                self._playwright_browsers[browser_id] = browser

            try:
                thread.start()
            except Exception as e:
                logger.error(f"[WindowManager] 启动引擎线程失败 browser={browser_id}: {e}")
                self._engines.pop(browser_id, None)
                self._playwright_browsers.pop(browser_id, None)
                return {"ok": False, "browser_id": browser_id, "reason": f"启动线程失败: {e}"}

            logger.info(f"[WindowManager] 引擎已启动 task={task_id} browser={browser_id} slot={slot_id}")
            return {"ok": True, "browser_id": browser_id, "slot_id": slot_id}

    async def stop_browser(self, browser_id: int) -> bool:
        """停止单个窗口

        如果引擎已不在 _engines 中（例如后端重启、线程已自然退出或之前停止超时），
        仍然将 DB 状态重置为 idle，避免前端出现“停止自动化”按钮但无法停止的僵尸状态。
        """
        with self._lock_inner:
            if browser_id not in self._engines:
                logger.warning(
                    f"[WindowManager] 引擎不存在 browser={browser_id}，视为已停止，重置 DB 状态"
                )
                info = None
            else:
                info = self._engines[browser_id]

        if info is None:
            # 同步 sqlite 写可能因锁等待较久，放到线程里避免阻塞事件循环
            await asyncio.to_thread(_update_browser_db_status, browser_id, "idle", "")
            return True

        with self._lock_inner:
            thread = info["thread"]
            info["status"] = "stopping"

        try:
            thread.stop()
            thread.join(timeout=10)
            if thread.is_alive():
                logger.error(
                    f"[WindowManager] 引擎未在 10s 内停止 browser={browser_id}，保留追踪记录"
                )
                return False
        except Exception as e:
            logger.error(f"[WindowManager] 停止引擎失败 browser={browser_id}: {e}")
            return False

        with self._lock_inner:
            pw_browser = self._playwright_browsers.pop(browser_id, None)
            self._engines.pop(browser_id, None)

        if pw_browser:
            try:
                await pw_browser.close()
            except Exception as e:
                logger.warning(f"[WindowManager] 关闭 Playwright browser 失败 browser={browser_id}: {e}")

        await asyncio.to_thread(_update_browser_db_status, browser_id, "idle", "")
        logger.info(f"[WindowManager] 引擎已停止 browser={browser_id}")
        return True

    def get_engine_info(self, browser_id: int) -> Optional[Dict[str, Any]]:
        """返回引擎快照（未运行时返回 None），用于关键词重启后恢复自动化。"""
        with self._lock_inner:
            info = self._engines.get(browser_id)
            if not info:
                return None
            return {
                "task_id": info.get("task_id"),
                "slot_id": info.get("slot_id"),
                "ws_endpoint": info.get("ws_endpoint"),
                "status": info.get("status"),
            }

    async def reconnect_cdp(
        self,
        browser_id: int,
    ) -> Optional[str]:
        """CDP 连接断开时查询最新的 ws_endpoint。

        实际的 Playwright 连接重建由引擎线程自己完成，以保证 Playwright 对象在创建它
        的事件循环中使用，避免跨线程使用导致死锁。

        Returns:
            新的 ws_endpoint 字符串，失败返回 None
        """
        import asyncio as _asyncio

        logger.warning(f"[WindowManager] reconnect_cdp: 开始查询 ws_endpoint browser={browser_id}")

        with self._lock_inner:
            if browser_id not in self._engines:
                logger.warning(f"[WindowManager] reconnect_cdp: 引擎不存在 browser={browser_id}")
                return None

            info = self._engines[browser_id]
            old_ws = info.get("ws_endpoint", "")

        profile_id = ""
        provider = "adspower"
        try:
            conn = await asyncio.wait_for(
                aiosqlite.connect(_resolve_db_path()), timeout=5.0
            )
            try:
                async with conn.execute(
                    "SELECT profile_uuid, provider FROM browsers WHERE id = ?",
                    (browser_id,),
                ) as cursor:
                    row = await cursor.fetchone()
                    if not row:
                        logger.warning(f"[WindowManager] reconnect_cdp: 未找到浏览器记录 browser={browser_id}")
                        return None
                    profile_id = row[0]
                    provider = row[1] or "adspower"
            finally:
                await conn.close()
        except _asyncio.TimeoutError:
            logger.warning(f"[WindowManager] reconnect_cdp: 数据库连接超时 browser={browser_id}")
            return None
        except Exception as e:
            logger.warning(f"[WindowManager] reconnect_cdp: 数据库连接失败 browser={browser_id}: {e}")
            return None

        logger.info(f"[WindowManager] reconnect_cdp: 准备查询 ws_endpoint browser={browser_id} profile={profile_id} provider={provider} old_ws={old_ws}")

        # 获取新的 ws_endpoint（带超时）
        new_ws_endpoint = None
        try:
            from core.browser.browser_manager import BrowserManager

            browser_manager = BrowserManager()

            # 使用 asyncio.wait_for 为 API 查询设置超时
            new_ws_endpoint = await asyncio.wait_for(
                browser_manager.get_running_ws_endpoint(
                    browser_id=browser_id,
                    profile_id=profile_id,
                    provider=provider,
                ),
                timeout=15.0,
            )
        except _asyncio.TimeoutError:
            logger.warning(f"[WindowManager] reconnect_cdp: 查询 ws_endpoint 超时（15s）browser={browser_id}")
            return None
        except Exception as e:
            logger.warning(f"[WindowManager] reconnect_cdp: 查询 ws_endpoint 异常 browser={browser_id}: {e}")
            return None

        if not new_ws_endpoint:
            logger.warning(f"[WindowManager] reconnect_cdp: 无法获取新的 ws_endpoint browser={browser_id}")
            return None

        if new_ws_endpoint == old_ws:
            logger.warning(f"[WindowManager] reconnect_cdp: ws_endpoint 未变化，可能是临时抖动，等待后重试 browser={browser_id}")
            await asyncio.sleep(2)

        logger.info(f"[WindowManager] reconnect_cdp: 获取到新 ws_endpoint browser={browser_id} ws={new_ws_endpoint}")

        # 更新引擎信息中的 ws_endpoint，由引擎线程完成实际重连
        with self._lock_inner:
            if browser_id in self._engines:
                self._engines[browser_id]["ws_endpoint"] = new_ws_endpoint

        return new_ws_endpoint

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
