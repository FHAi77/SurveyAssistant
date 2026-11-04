# -*- coding: utf-8 -*-
"""
重启关键词巡检（Restart Keyword Watcher）

作者: zhandi1949@gmail.com wx:fhai7890

职责：
1. 对配置了「重启关键词」的任务，周期性巡检其运行中窗口的所有标签页
   （通过 Chrome DevTools Protocol，排除 AdsPower 启动页等无效标签）
2. 标签页 URL（解码后）或正文命中关键词时（不等待页面加载完成），
   立即关闭该窗口并重新拉起同一个窗口（原 profile / 原 browser_id）
3. 若关闭前答题引擎正在运行，重新拉起后自动恢复自动化

独立于答题引擎运行：引擎单步耗时较长（截图 + VLM/LLM），放在引擎循环里
无法做到「立即」，而且只开窗口不跑自动化时也需要检测。
"""
import asyncio
import json
import re
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import unquote, urlparse

import aiohttp
import aiosqlite
import websockets
from loguru import logger

from core.database import db_path, _configure_db, db_write_lock
from core.engine.database_migration import keywords_to_regex
from core.engine.window_keeper import get_task_lock, launch_windows_for_task
from core.engine.window_manager import get_window_manager
from core.browser.browser_manager import browser_manager

CHECK_INTERVAL = 1.0            # 巡检周期（秒）
TAB_EVAL_TIMEOUT = 3.0          # 单个标签页执行 JS 的超时
COOLDOWN_AFTER_RESTART = 12.0   # 重启后冷却，等窗口拉起 + 页面加载
MAX_TABS_PER_WINDOW = 8         # 每个窗口最多检测几个标签页
MAX_TEXT_LENGTH = 200_000       # 单页最多取多少字符，避免超大页面拖慢
MAX_CONCURRENT_BROWSERS = 8     # 同时巡检的窗口数

# 需要排除的标签页：AdsPower 启动页，以及非 http(s) 的内部页面
EXCLUDED_HOSTS = {"start.adspower.net"}
EXCLUDED_PREFIXES = (
    "chrome://",
    "chrome-extension://",
    "devtools://",
    "edge://",
    "about:",
    "view-source:",
    "file://",
    "data:",
)

_EVAL_ID = 1
_EVAL_EXPR = (
    "(() => {"
    "  const t = (document.body && document.body.innerText)"
    "    || document.documentElement.innerText || '';"
    f"  return {{ready: document.readyState, text: t.slice(0, {MAX_TEXT_LENGTH})}};"
    "})()"
)


def _is_checkable_url(url: str) -> bool:
    """判断标签页是否参与关键词检测。"""
    if not url:
        return False
    low = url.strip().lower()
    if any(low.startswith(p) for p in EXCLUDED_PREFIXES):
        return False
    if not low.startswith(("http://", "https://")):
        return False
    try:
        host = (urlparse(low).hostname or "").lower()
    except Exception:
        return False
    return host not in EXCLUDED_HOSTS


def _devtools_base(browser: Dict[str, Any]) -> str:
    """从 ws_endpoint 解析 DevTools HTTP 端口，兜底用 debug_port。"""
    ws = (browser.get("ws_endpoint") or "").strip()
    m = re.match(r"ws://([^/]+)/", ws)
    if m:
        return m.group(1)
    port = browser.get("debug_port")
    return f"127.0.0.1:{port}" if port else ""


class RestartKeywordWatcher:
    """重启关键词巡检器（全局单例）。"""

    def __init__(self):
        self._task: Optional[asyncio.Task] = None
        self._regex_cache: Dict[str, Optional[re.Pattern]] = {}
        # 每个窗口已重启次数；窗口从 running 列表消失（被手动关闭等）时清零
        self._restart_counts: Dict[int, int] = {}
        self._blocked: Set[int] = set()
        self._cooldowns: Dict[int, float] = {}
        self._restarting: Set[int] = set()

    # ── 生命周期 ────────────────────────────────────────────────────────────
    async def start(self):
        if self._task and not self._task.done():
            return
        self._task = asyncio.create_task(self._loop(), name="restart-keyword-watcher")
        logger.info("[restart-watcher] 重启关键词巡检已启动")

    async def shutdown(self):
        task = self._task
        self._task = None
        if not task:
            return
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        logger.info("[restart-watcher] 重启关键词巡检已停止")

    async def _loop(self):
        while True:
            try:
                await self._scan_once()
            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.warning(f"[restart-watcher] 巡检异常: {e}")
            await asyncio.sleep(CHECK_INTERVAL)

    # ── 巡检 ────────────────────────────────────────────────────────────────
    def _compile(self, raw: str) -> Optional[re.Pattern]:
        if raw in self._regex_cache:
            return self._regex_cache[raw]
        pattern = keywords_to_regex(raw)
        compiled = re.compile(pattern, re.IGNORECASE) if pattern else None
        self._regex_cache[raw] = compiled
        return compiled

    async def _load_targets(self) -> List[Tuple[Dict[str, Any], Dict[str, Any]]]:
        """返回 [(任务关键词配置, 窗口记录)]。"""
        async with aiosqlite.connect(db_path) as db:
            await _configure_db(db)

            configs: Dict[int, Dict[str, Any]] = {}
            async with db.execute(
                """
                SELECT task_id, auto_restart_keywords, COALESCE(max_restart_count, 5)
                FROM task_automation_configs
                WHERE COALESCE(auto_restart_keywords, '') <> ''
                """
            ) as cursor:
                async for row in cursor:
                    regex = self._compile(row[1] or "")
                    if not regex:
                        continue
                    configs[int(row[0])] = {
                        "regex": regex,
                        "max_restart_count": max(int(row[2] or 1), 1),
                    }

            if not configs:
                return []

            placeholders = ",".join("?" for _ in configs)
            async with db.execute(
                f"""
                SELECT id, task_id, profile_uuid, provider, ws_endpoint, debug_port
                FROM browsers
                WHERE status = 'running' AND task_id IN ({placeholders})
                """,
                tuple(configs.keys()),
            ) as cursor:
                browsers = [
                    {
                        "id": int(row[0]),
                        "task_id": int(row[1]),
                        "profile_uuid": row[2] or "",
                        "provider": row[3] or "adspower",
                        "ws_endpoint": row[4] or "",
                        "debug_port": row[5],
                    }
                    async for row in cursor
                ]

        return [(configs[b["task_id"]], b) for b in browsers if _devtools_base(b)]

    async def _scan_once(self):
        targets = await self._load_targets()

        # 清理已不存在的窗口计数（重启中的窗口除外，避免把计数清掉）
        running_ids = {b["id"] for _, b in targets}
        for bid in list(self._restart_counts):
            if bid not in running_ids and bid not in self._restarting:
                self._restart_counts.pop(bid, None)
                self._blocked.discard(bid)
                self._cooldowns.pop(bid, None)

        if not targets:
            return

        sem = asyncio.Semaphore(MAX_CONCURRENT_BROWSERS)
        timeout = aiohttp.ClientTimeout(total=4)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            await asyncio.gather(
                *(self._check_browser(session, sem, cfg, b) for cfg, b in targets),
                return_exceptions=True,
            )

    async def _check_browser(
        self,
        session: aiohttp.ClientSession,
        sem: asyncio.Semaphore,
        cfg: Dict[str, Any],
        browser: Dict[str, Any],
    ):
        browser_id = browser["id"]
        async with sem:
            if browser_id in self._restarting:
                return
            if self._cooldowns.get(browser_id, 0) > asyncio.get_running_loop().time():
                return

            base = _devtools_base(browser)
            try:
                async with session.get(f"http://{base}/json/list") as resp:
                    if resp.status != 200:
                        return
                    tabs = await resp.json()
            except Exception:
                return

            if not isinstance(tabs, list):
                return

            pages = [t for t in tabs if isinstance(t, dict) and (t.get("type") or "page") == "page"]
            ordered = self._order_tabs(pages)

            for tab in ordered[:MAX_TABS_PER_WINDOW]:
                ws_url = tab.get("webSocketDebuggerUrl") or ""
                if not ws_url:
                    continue
                # 先查 URL：解码后包含关键词直接重启，无需再读页面正文
                tab_url = unquote(tab.get("url") or "", errors="replace")
                if tab_url:
                    m = cfg["regex"].search(tab_url)
                    if m:
                        await self._handle_hit(cfg, browser, tab, m.group(0))
                        return
                data = await self._read_tab(ws_url)
                if not data:
                    continue
                # 不等待页面加载完成，只要正文已有内容就匹配关键词
                text = data.get("text") or ""
                if not text:
                    continue
                m = cfg["regex"].search(text)
                if not m:
                    continue
                await self._handle_hit(cfg, browser, tab, m.group(0))
                return

    @staticmethod
    def _order_tabs(pages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """目标问卷页通常位于第二个标签，优先检测它，其余标签也照样检测。

        不依赖单一的 URL 排除条件：只排除明确的启动页/内部页，剩下的全部检查。
        """
        checkable = [t for t in pages if _is_checkable_url(t.get("url") or "")]
        ordered: List[Dict[str, Any]] = []
        if len(pages) > 1 and _is_checkable_url(pages[1].get("url") or ""):
            ordered.append(pages[1])
        for tab in checkable:
            if tab not in ordered:
                ordered.append(tab)
        return ordered

    async def _read_tab(self, ws_url: str) -> Optional[Dict[str, Any]]:
        """通过 CDP 读取标签页的 readyState 与正文文本。"""
        try:
            async with websockets.connect(
                ws_url, open_timeout=2, close_timeout=1, max_size=16 * 1024 * 1024
            ) as ws:
                await ws.send(json.dumps({
                    "id": _EVAL_ID,
                    "method": "Runtime.evaluate",
                    "params": {"expression": _EVAL_EXPR, "returnByValue": True},
                }))
                while True:
                    raw = await asyncio.wait_for(ws.recv(), timeout=TAB_EVAL_TIMEOUT)
                    msg = json.loads(raw)
                    if msg.get("id") != _EVAL_ID:
                        continue
                    result = (msg.get("result") or {}).get("result") or {}
                    value = result.get("value")
                    return value if isinstance(value, dict) else None
        except Exception:
            return None

    # ── 命中处理 ────────────────────────────────────────────────────────────
    async def _handle_hit(
        self,
        cfg: Dict[str, Any],
        browser: Dict[str, Any],
        tab: Dict[str, Any],
        matched: str,
    ):
        browser_id = browser["id"]
        task_id = browser["task_id"]
        used = self._restart_counts.get(browser_id, 0)
        limit = cfg["max_restart_count"]

        if used >= limit:
            if browser_id not in self._blocked:
                self._blocked.add(browser_id)
                await self._update_browser(
                    browser_id,
                    error=f"命中重启关键词 {used} 次，已达上限 {limit}，已停止自动重启",
                )
                logger.warning(
                    f"[restart-watcher] 窗口 {browser_id} 命中重启关键词 {used} 次，"
                    f"已达上限 {limit}，停止自动重启"
                )
            return

        self._restart_counts[browser_id] = used + 1
        self._restarting.add(browser_id)
        self._cooldowns[browser_id] = asyncio.get_running_loop().time() + COOLDOWN_AFTER_RESTART

        logger.info(
            f"[restart-watcher] 任务 {task_id} 窗口 {browser_id} 命中关键词「{matched}」"
            f" | 标签: {tab.get('title') or ''} {tab.get('url') or ''} | "
            f"第 {used + 1}/{limit} 次重启"
        )

        try:
            wm = get_window_manager()
            engine_info = wm.get_engine_info(browser_id)

            async with get_task_lock(task_id):
                # 标记 restarting：让窗口维持跳过该记录，避免它同时去补窗
                await self._update_browser(browser_id, status="restarting")

                # 1. 先关窗口（视觉上立即消失；AdsPower 接口会等进程退出）
                try:
                    await browser_manager.stop_browser(
                        browser_id,
                        browser["profile_uuid"],
                        browser["provider"],
                    )
                except Exception as e:
                    logger.warning(f"[restart-watcher] 关闭窗口失败 browser={browser_id}: {e}")

                # 2. 停答题引擎（窗口已关，引擎会很快退出）
                if engine_info:
                    try:
                        await wm.stop_browser(browser_id)
                    except Exception as e:
                        logger.warning(f"[restart-watcher] 停止引擎失败 browser={browser_id}: {e}")

                await self._update_browser(browser_id, status="closed", closed=True)

                # 3. 用原 profile / 原 browser_id 重新拉起
                new_ws = ""
                try:
                    async with aiosqlite.connect(db_path) as db:
                        await _configure_db(db)
                        result = await launch_windows_for_task(
                            db, task_id, 1, prefer_browser_id=browser_id
                        )
                    for item in (result.get("reused") or []) + (result.get("created") or []):
                        if item.get("browser_id") == browser_id:
                            new_ws = item.get("ws_endpoint") or ""
                            break
                except Exception as e:
                    logger.error(f"[restart-watcher] 重新拉起窗口失败 browser={browser_id}: {e}")

                # 4. 之前引擎在跑则恢复自动化
                if engine_info and new_ws:
                    try:
                        await wm.start_engine(
                            task_id,
                            browser_id,
                            None,
                            new_ws,
                            engine_info.get("slot_id"),
                        )
                        logger.info(
                            f"[restart-watcher] 窗口 {browser_id} 已重启并恢复自动化"
                        )
                    except Exception as e:
                        logger.error(f"[restart-watcher] 恢复自动化失败 browser={browser_id}: {e}")
        finally:
            self._restarting.discard(browser_id)

    async def _update_browser(
        self,
        browser_id: int,
        status: Optional[str] = None,
        closed: bool = False,
        error: Optional[str] = None,
    ):
        sets = []
        params: List[Any] = []
        if status:
            sets.append("status = ?")
            params.append(status)
            if status == "closed":
                sets.append("automation_status = 'idle'")
                sets.append("current_state = ''")
        if closed:
            sets.append("closed_at = datetime('now')")
        if error is not None:
            sets.append("error_message = ?")
            params.append(error)
        if not sets:
            return
        params.append(browser_id)
        async with db_write_lock:
            async with aiosqlite.connect(db_path) as db:
                await _configure_db(db)
                await db.execute(f"UPDATE browsers SET {', '.join(sets)} WHERE id = ?", tuple(params))
                await db.commit()


restart_watcher = RestartKeywordWatcher()
