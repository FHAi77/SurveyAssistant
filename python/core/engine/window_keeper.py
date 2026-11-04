# -*- coding: utf-8 -*-
"""
窗口数量自动维持（Window Keeper）

作者: zhandi1949@gmail.com wx:fhai7890

职责：
1. launch_windows_for_task：为任务补齐 N 个窗口的共享启动逻辑
   （HTTP 接口 start_task 与自动维持循环共用，优先复用空闲窗口，
   本任务记录不够时接管其他任务已关闭的窗口并更新归属，不够再新建）
2. WindowKeeper：每个任务一个后台协程，周期性检查运行中窗口数，
   低于任务的 maintain_count 时自动补窗；连续多轮因 AdsPower 环境
   上限失败时自动停止维持并写入 error_message 提示。
"""
import asyncio
import json
import traceback
from datetime import datetime
from typing import Optional

import aiosqlite
from loguru import logger

from core.database import db_path, _configure_db
from core.browser.browser_manager import browser_manager
from core.adspower.manager import adspower_manager
from core.engine.window_manager import get_window_manager

CHECK_INTERVAL = 1.0       # 维持检查周期（秒）
MAX_LIMIT_ROUNDS = 3       # 连续多少轮因环境上限失败后自动停止维持
STATUS_GAP = 1.05          # AdsPower 状态查询最小间隔（秒），API 约 1 次/秒限频
MAX_CHECKS_PER_CYCLE = 3   # 每轮最多校验几个窗口，避免瞬间打满 API

# 全局状态查询节流（多个任务共用，防止并发触发 AdsPower 限频）
_status_lock = asyncio.Lock()
_last_status_call = 0.0

# 每任务一把锁：窗口维持与关键词重启都会重新拉起窗口，必须串行，
# 否则两边可能同时去启动同一个空闲记录，或超量补窗。
_task_locks: dict[int, asyncio.Lock] = {}


def get_task_lock(task_id: int) -> asyncio.Lock:
    """获取任务的窗口操作锁（同一任务内的关窗/补窗串行执行）。"""
    lock = _task_locks.get(task_id)
    if lock is None:
        lock = asyncio.Lock()
        _task_locks[task_id] = lock
    return lock


def classify_launch_error(raw_msg: str, profile_id: Optional[str], ctx: str) -> str:
    """把 launch 错误分类成用户可读的中文消息。"""
    if raw_msg is None:
        return f"{ctx}启动失败：未知错误"
    m = str(raw_msg).lower()
    if "database is locked" in m or "sqlite_busy" in m:
        return f"数据库短暂锁冲突，请重试（{ctx}）"
    if "require api-key" in m:
        return "AdsPower API Key 未填写，请在设置里重新保存"
    if "api key mismatch" in m or "apikey" in m and "mismatch" in m:
        return "AdsPower API Key 与当前分组不匹配，请重新获取"
    if "failed to start browser" in m:
        prof = f"（环境 {profile_id}）" if profile_id else ""
        return f"AdsPower 无法启动环境{prof}，可能是残留进程或环境损坏，建议删除后重新创建"
    if "profile is not open" in m:
        return f"AdsPower 环境未运行，无需停止（{ctx}）"
    if "connect_error" in m or "无法连接" in m or "connection refused" in m:
        return "无法连接到 AdsPower，请确认客户端已启动"
    if "timeout" in m or "timed out" in m:
        return f"{ctx}启动超时，请增大启动超时时间后重试"
    return f"{ctx}启动失败：{str(raw_msg)[:200]}"


def is_limit_error(msg: str) -> bool:
    """判断错误是否为 AdsPower 环境数达套餐上限。"""
    low = (msg or "").lower()
    return any(k in low for k in ("limit", "exceed")) or any(
        k in (msg or "") for k in ("上限", "超出")
    )


async def launch_windows_for_task(
    db: aiosqlite.Connection,
    task_id: int,
    count: int,
    os_type_override: str = "",
    prefer_browser_id: Optional[int] = None,
) -> dict:
    """
    为任务补齐 count 个窗口：优先复用空闲窗口，不够再新建。

    复用逻辑：
    1. 查 DB 中该任务名下的空闲窗口记录
    2. 不够时接管其他任务已关闭的窗口记录，并把 task_id 改到当前任务
    3. 再复用 AdsPower 中存在、但数据库没有记录的 profile
    4. 仍不够 count 时新建并启动

    正在被其他任务使用（status='running'）的环境不会被接管；
    处于自动维持（keep_running=1）的任务的关闭记录也不会被抢走。

    prefer_browser_id：指定优先复用的窗口记录（关键词重启时用它保证
    用原 profile、原 browser_id 重新拉起，而不是随便挑一个空闲记录）。

    返回 {provider, count, reused, failed_reuse, created, failed_new, limit_hit}
    """
    # 查询任务
    async with db.execute(
        "SELECT id, name, url, country, proxy_id, os_type FROM tasks WHERE id = ?",
        (task_id,)
    ) as cursor:
        task_row = await cursor.fetchone()
        if not task_row:
            raise ValueError(f"任务 {task_id} 不存在")

    task_name, task_url, country, proxy_id, os_type = task_row[1], task_row[2], task_row[3], task_row[4], task_row[5]

    # 查代理详情（完整配置，同步到 profile）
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

    # 关键：确保 adspower_manager.client 使用 DB 里最新的 api_url + api_key，
    # 否则下面直接调用 get_all_profiles / create_profile / launch_profile 都会因为
    # client 还停留在模块初始化时的 settings.adspower 默认值而被 AdsPower 拒绝（Require api-key）
    if provider == "adspower":
        adspower_manager.client.configure(
            api_url=(active_conn_cfg.get("api_url") or "http://localhost:50325"),
            api_key=(active_conn_cfg.get("api_key") or ""),
            timeout=int(active_conn_cfg.get("launch_timeout") or 120),
        )

    reused, failed_reuse, created, failed_new = [], [], [], []
    limit_hit = False

    if provider == "adspower":
        # ── AdsPower 路径 ──────────────────────────────────────────────────────
        # 启动任务后，该任务拥有所有空闲窗口的使用权：
        # 1. 优先复用本任务的空闲记录
        # 2. 本任务记录不够时，接管其他任务已关闭的窗口（并把 task_id 改到当前任务）
        # 3. 再复用 AdsPower 中存在、但数据库没有记录的 profile
        # 正在被其他任务占用的环境（status='running'）不接管，避免误关别人窗口。
        idle_records = []
        async with db.execute(
            """
            SELECT b.id, b.profile_uuid,
                   CASE WHEN b.task_id = ? THEN 0 ELSE 1 END AS foreign_flag
            FROM browsers b
            LEFT JOIN tasks t ON b.task_id = t.id
            WHERE b.profile_uuid IS NOT NULL AND b.profile_uuid != ''
              AND b.status != 'running'
              AND (
                    b.task_id = ?
                 OR (b.status = 'closed' AND COALESCE(t.keep_running, 0) = 0)
              )
            ORDER BY foreign_flag ASC, b.id DESC
            """,
            (task_id, task_id)
        ) as cursor:
            async for row in cursor:
                idle_records.append({
                    "id": row[0],
                    "profile_uuid": row[1],
                    "foreign": bool(row[2]),
                })

        own_idle = [r for r in idle_records if not r["foreign"]]
        if prefer_browser_id is not None:
            # 关键词重启：优先复用被关掉的那条记录（保证原 profile / 原 browser_id）
            idle_records.sort(key=lambda r: 0 if r["id"] == prefer_browser_id else 1)

        if len(own_idle) >= count:
            # 本任务空闲记录已足够：跳过全量 profile 列表请求（省一次 API 往返，
            # 避免与启动请求抢限频）。若该环境其实已被删除，启动会失败并清掉这条
            # 记录，下一轮维持自动补建新窗口。
            all_profiles = []
            reuse_list = [r for r in idle_records if not r["foreign"]][:count]
            reuse_from_existing = []
            need_new = 0
            logger.info(
                f"[launch_windows {task_id}] 跳过 profile 列表查询 | "
                f"idle={len(idle_records)}, count={count}"
            )
        else:
            all_profiles = await adspower_manager.get_all_profiles()
            all_profile_ids = {p.get("profile_id") for p in all_profiles if p.get("profile_id")}

            # 任何任务正在使用的环境都不能接管
            busy_profile_ids = set()
            async with db.execute(
                "SELECT profile_uuid FROM browsers WHERE status = 'running' "
                "AND profile_uuid IS NOT NULL AND profile_uuid != ''"
            ) as cursor:
                async for row in cursor:
                    busy_profile_ids.add(row[0])

            logger.info(
                f"[launch_windows {task_id}] DB idle records: {idle_records}, "
                f"AdsPower profiles ({len(all_profile_ids)}): {all_profile_ids}"
            )

            # 先本任务、后其他任务的空闲记录，按 profile 去重，最多复用 count 个
            reuse_list = []
            seen_profiles = set()
            for rec in idle_records:
                pid = rec["profile_uuid"]
                if pid in seen_profiles or pid not in all_profile_ids or pid in busy_profile_ids:
                    continue
                seen_profiles.add(pid)
                reuse_list.append(rec)
                if len(reuse_list) >= count:
                    break

            # AdsPower 中存在、但数据库没有任何记录的 profile：同样归当前任务使用
            tracked_profile_ids = set()
            async with db.execute(
                "SELECT profile_uuid FROM browsers "
                "WHERE profile_uuid IS NOT NULL AND profile_uuid != ''"
            ) as cursor:
                async for row in cursor:
                    tracked_profile_ids.add(row[0])

            reuse_from_existing = [
                p for p in all_profiles
                if p.get("profile_id")
                and p["profile_id"] not in tracked_profile_ids
                and p["profile_id"] not in busy_profile_ids
            ]
            reuse_from_existing = reuse_from_existing[:max(count - len(reuse_list), 0)]
            need_new = max(count - len(reuse_list) - len(reuse_from_existing), 0)
            logger.info(
                f"[launch_windows {task_id}] count={count}, reuse_list={len(reuse_list)}, "
                f"reuse_from_existing={len(reuse_from_existing)}, need_new={need_new}"
            )

    else:
        # ── Octo one-time 路径 ─────────────────────────────────────────────────
        # Octo one-time 模式每次启动都是全新的临时会话，不支持复用
        all_profiles: list = []
        reuse_list: list = []
        reuse_from_existing: list = []
        need_new = count

        logger.info(f"[launch_windows {task_id}] Octo mode | 每次启动全新会话，需要新建 {count} 个窗口")

    # ── 复用已有窗口：启动并更新 DB ──────────────────────────────────────────
    reuse_failed = 0  # 复用失败数（profile 已被删除等），就地新建补齐
    for rec in reuse_list:
        browser_id, profile_id = rec["id"], rec["profile_uuid"]
        try:
            if rec.get("foreign"):
                # 接管其他任务的窗口：清理同 profile 的旧记录，避免一个环境对应多条记录
                await db.execute(
                    "DELETE FROM browsers WHERE profile_uuid = ? AND id != ? AND status != 'running'",
                    (profile_id, browser_id),
                )
            result = await browser_manager.launch_for_task(
                browser_id=browser_id,
                task_id=task_id,
                profile_id=profile_id,
                country=country or "US",
                os_type=os_type_override or os_type or "",
                task_url=task_url,
                proxy_config=proxy_config,
                connection_config=active_conn_cfg,
                default_launch_config=active_launch_cfg,
            )
            ws = result.ws_endpoint
            started = datetime.utcnow().isoformat()
            await db.execute(
                """
                UPDATE browsers SET
                    task_id = ?, status = ?, ws_endpoint = ?, started_at = ?, profile_uuid = ?,
                    provider = ?, proxy_snapshot = ?, fingerprint_snapshot = ?, provider_response = ?
                WHERE id = ?
                """,
                (
                    task_id, 'running', ws, started, result.profile_id or profile_id,
                    result.provider,
                    json.dumps(result.proxy_snapshot, ensure_ascii=False),
                    json.dumps(result.fingerprint_snapshot, ensure_ascii=False),
                    json.dumps(result.provider_response, ensure_ascii=False),
                    browser_id,
                )
            )
            await db.commit()
            reused.append({
                "browser_id": browser_id,
                "profile_id": result.profile_id,
                "status": "running",
                "ws_endpoint": ws,
                "debug_port": result.debug_port,
            })
        except Exception as e:
            # 清理未完成的 DB 记录（如果存在）
            try:
                await db.execute("DELETE FROM browsers WHERE id = ?", (browser_id,))
                await db.commit()
            except Exception:
                pass
            reuse_failed += 1
            logger.error(f"[launch_windows {task_id}] 复用空闲窗口失败 profile={profile_id}: {e}\n{traceback.format_exc()}")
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
                os_type=os_type_override or os_type or "",
                task_url=task_url,
                proxy_config=proxy_config,
                connection_config=active_conn_cfg,
                default_launch_config=active_launch_cfg,
            )
            ws = result.ws_endpoint
            started = datetime.utcnow().isoformat()
            await db.execute(
                """
                UPDATE browsers SET
                    status = ?, ws_endpoint = ?, started_at = ?, profile_uuid = ?,
                    provider = ?, proxy_snapshot = ?, fingerprint_snapshot = ?, provider_response = ?
                WHERE id = ?
                """,
                (
                    'running', ws, started, result.profile_id,
                    result.provider,
                    json.dumps(result.proxy_snapshot, ensure_ascii=False),
                    json.dumps(result.fingerprint_snapshot, ensure_ascii=False),
                    json.dumps(result.provider_response, ensure_ascii=False),
                    db_browser_id,
                )
            )
            await db.commit()
            reused.append({
                "browser_id": db_browser_id,
                "profile_id": result.profile_id,
                "status": "running",
                "ws_endpoint": ws,
                "debug_port": result.debug_port,
            })
        except Exception as e:
            # 清理未完成的 DB 记录
            try:
                await db.execute("DELETE FROM browsers WHERE id = ?", (db_browser_id,))
                await db.commit()
            except Exception:
                pass
            reuse_failed += 1
            # 区分来源：包含 provider_response 且 error 在 AdsPower 已知错误列表中 → AdsPower 问题
            raw_msg = str(e)
            classified = classify_launch_error(raw_msg, profile_id, "AdsPower 环境")
            logger.error(f"[launch_windows {task_id}] 复用已有 Profile 失败 profile={profile_id}: {classified}\n{traceback.format_exc()}")
            failed_reuse.append({"profile_id": profile_id, "reason": classified})

    # 复用失败的（如 profile 已在 AdsPower 被删除）就地新建补齐，不等下一轮维持
    need_new += reuse_failed
    if reuse_failed:
        logger.info(
            f"[launch_windows {task_id}] {reuse_failed} 个窗口复用失败，"
            f"本轮新建补齐，need_new={need_new}"
        )

    # ── 新建窗口 ─────────────────────────────────────────────────────────────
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
                    os_type=os_type_override or os_type or "",
                    no_proxy=(not bool(proxyid or proxy_host)),
                    remark=f"任务 {task_id} 第 {i + 1} 个窗口",
                    webrtc_mode=active_launch_cfg.get("webrtc_mode") or "ip",
                )
                logger.info(f"[launch_windows {task_id}] create_result: {create_result}")
                if create_result.get("code") != 0:
                    errmsg = create_result.get("msg", "")
                    if is_limit_error(errmsg):
                        # AdsPower 环境数达到套餐上限：既不能继续新建，也不能反复启动
                        # 同一个已有环境来凑数量，直接停止并说明原因。
                        reason = (
                            f"AdsPower 环境数已达套餐上限（{errmsg}），无法继续创建新窗口，"
                            f"已停止启动。请关闭或删除已有环境，或将启动窗口数调小后重试。"
                        )
                        logger.warning(f"[launch_windows {task_id}] {reason}")
                        failed_new.append({"index": i + 1, "reason": reason})
                        limit_hit = True
                        break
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
                    os_type=os_type_override or os_type or "",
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
                created.append({
                    "browser_id": db_browser_id,
                    "profile_id": profile_id,
                    "status": "running",
                    "ws_endpoint": ws,
                    "debug_port": result.debug_port,
                })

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
                    os_type=os_type_override or os_type or "",
                    task_url=task_url,
                    proxy_config=proxy_config,
                    connection_config=active_conn_cfg,
                    default_launch_config=active_launch_cfg,
                )
                ws = result.ws_endpoint
                started = datetime.utcnow().isoformat()
                await db.execute(
                    """
                    UPDATE browsers SET
                        status = ?, ws_endpoint = ?, started_at = ?, profile_uuid = ?,
                        provider = ?, proxy_snapshot = ?, fingerprint_snapshot = ?, provider_response = ?
                    WHERE id = ?
                    """,
                    (
                        'running', ws, started, result.profile_id,
                        result.provider,
                        json.dumps(result.proxy_snapshot, ensure_ascii=False),
                        json.dumps(result.fingerprint_snapshot, ensure_ascii=False),
                        json.dumps(result.provider_response, ensure_ascii=False),
                        db_browser_id,
                    )
                )
                await db.commit()
                created.append({
                    "browser_id": db_browser_id,
                    "profile_id": result.profile_id,
                    "status": "running",
                    "ws_endpoint": ws,
                    "debug_port": result.debug_port,
                })

        except Exception as e:
            # 清理未完成的 DB 记录
            try:
                await db.execute("DELETE FROM browsers WHERE id = ?", (db_browser_id,))
                await db.commit()
            except Exception:
                pass
            classified = classify_launch_error(str(e), None, "新建环境")
            logger.error(f"[launch_windows {task_id}] 新建窗口失败 index={i+1}: {classified}\n{traceback.format_exc()}")
            failed_new.append({"index": i + 1, "reason": classified})

    return {
        "provider": provider,
        "count": count,
        "reused": reused,
        "failed_reuse": failed_reuse,
        "created": created,
        "failed_new": failed_new,
        "limit_hit": limit_hit,
    }


class WindowKeeper:
    """窗口数量自动维持器：每个任务一个后台协程。"""

    def __init__(self):
        self._tasks: dict[int, asyncio.Task] = {}
        self._cursors: dict[int, int] = {}

    def is_running(self, task_id: int) -> bool:
        t = self._tasks.get(task_id)
        return t is not None and not t.done()

    async def start(self, task_id: int):
        """启动某任务的自动维持（幂等）。首个检查立即执行，不等首个周期。"""
        if self.is_running(task_id):
            return
        self._tasks[task_id] = asyncio.create_task(self._loop(task_id))
        logger.info(f"[keeper] 任务 {task_id} 自动维持已启动")

    async def stop(self, task_id: int):
        """停止某任务的自动维持（幂等，不关闭已开启的窗口）。"""
        t = self._tasks.pop(task_id, None)
        if t and not t.done():
            t.cancel()
            try:
                await t
            except asyncio.CancelledError:
                pass
            except Exception:
                pass
            logger.info(f"[keeper] 任务 {task_id} 自动维持已停止")

    async def shutdown(self):
        """应用关闭时停止所有维持协程。"""
        for tid in list(self._tasks):
            await self.stop(tid)

    async def restore_all(self):
        """后端重启后恢复 keep_running=1 的任务维持。"""
        try:
            async with aiosqlite.connect(db_path) as db:
                await _configure_db(db)
                async with db.execute("SELECT id FROM tasks WHERE keep_running = 1") as cur:
                    rows = await cur.fetchall()
            for row in rows:
                await self.start(row[0])
            if rows:
                logger.info(f"[keeper] 已恢复 {len(rows)} 个任务的自动维持")
        except Exception as e:
            logger.warning(f"[keeper] 恢复自动维持失败: {e}")

    async def _loop(self, task_id: int):
        limit_rounds = 0
        try:
            while True:
                try:
                    # 先与 AdsPower 实际状态对账：
                    # 用户用 AdsPower 客户端自带按钮关窗时，DB 仍是 running，
                    # 不对账就会误判“窗口还在”而不补窗。
                    await self._reconcile(task_id)
                    state = await self._read_state(task_id)
                    if state is None:
                        logger.info(f"[keeper] 任务 {task_id} 不存在，退出维持")
                        break
                    keep_running, maintain_count, running_cnt = state
                    if not keep_running:
                        break
                    deficit = maintain_count - running_cnt
                    if deficit > 0:
                        logger.info(
                            f"[keeper] 任务 {task_id} 运行中 {running_cnt}/{maintain_count}，补 {deficit} 个窗口"
                        )
                        result = await self._replenish(task_id, deficit)
                        if result.get("limit_hit"):
                            limit_rounds += 1
                            logger.warning(
                                f"[keeper] 任务 {task_id} 第 {limit_rounds}/{MAX_LIMIT_ROUNDS} 轮因环境上限补窗失败"
                            )
                            if limit_rounds >= MAX_LIMIT_ROUNDS:
                                await self._auto_stop(task_id)
                                break
                        else:
                            limit_rounds = 0
                    else:
                        limit_rounds = 0
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    logger.warning(f"[keeper] 任务 {task_id} 维持循环异常: {e}")
                await asyncio.sleep(CHECK_INTERVAL)
        except asyncio.CancelledError:
            pass
        finally:
            self._tasks.pop(task_id, None)

    async def _profile_status(self, profile_id: str) -> Optional[str]:
        """
        查询单个环境的运行状态（Active / Inactive）。

        返回 None 表示无法确认（接口异常 / code != 0），调用方不得据此判定窗口已关闭。
        AdsPower 的 active 接口必须传 profile_id，没有全局列表可用。
        """
        global _last_status_call
        try:
            active_config = await browser_manager.get_active_config()
            if (active_config.get("provider") or "adspower") != "adspower":
                return None
            conn = active_config.get("connection_config") or {}
            # 不在这里改 timeout：httpx.AsyncClient 的 timeout 一旦变化就会被重建，
            # 而重建要加载系统证书链（Windows 下可达 5s+），会阻塞整个事件循环，
            # 反而让补窗慢下来。只更新 api_url / api_key 即可。
            adspower_manager.client.configure(
                api_url=(conn.get("api_url") or "http://localhost:50325"),
                api_key=(conn.get("api_key") or ""),
            )
            async with _status_lock:
                gap = STATUS_GAP - (asyncio.get_running_loop().time() - _last_status_call)
                if gap > 0:
                    await asyncio.sleep(gap)
                try:
                    result = await adspower_manager.client._request(
                        "GET",
                        "/api/v2/browser-profile/active",
                        params={"profile_id": profile_id},
                    )
                finally:
                    _last_status_call = asyncio.get_running_loop().time()
            if not isinstance(result, dict) or result.get("code") != 0:
                logger.warning(f"[keeper] 查询环境状态失败 profile={profile_id}: {result}")
                return None
            data = result.get("data")
            if isinstance(data, dict):
                return str(data.get("status") or "")
            return None
        except Exception as e:
            logger.warning(f"[keeper] 查询环境状态异常 profile={profile_id}: {e}")
            return None

    async def _reconcile(self, task_id: int):
        """
        校验 DB 中 status='running' 的窗口是否仍在 AdsPower 中运行，
        把已不活跃（用户在 AdsPower 客户端手动关闭）的记录纠正为 closed。

        AdsPower 状态接口约 1 次/秒限频，因此每轮只校验最多 MAX_CHECKS_PER_CYCLE 个，
        用游标轮转，保证所有窗口在若干轮内都会被检查到。
        """
        rows = []
        async with aiosqlite.connect(db_path) as db:
            await _configure_db(db)
            async with db.execute(
                "SELECT id, profile_uuid, provider FROM browsers "
                "WHERE task_id = ? AND status = 'running'",
                (task_id,)
            ) as cur:
                rows = await cur.fetchall()
        # 只校验 adspower 的窗口（其它 provider 无法通过该接口确认）
        rows = [r for r in rows if (r[2] or "adspower") == "adspower" and r[1]]
        if not rows:
            self._cursors.pop(task_id, None)
            return

        start = self._cursors.get(task_id, 0) % len(rows)
        chunk = (rows[start:] + rows[:start])[:MAX_CHECKS_PER_CYCLE]
        self._cursors[task_id] = (start + len(chunk)) % len(rows)

        stale = []
        for row in chunk:
            status = await self._profile_status(str(row[1]))
            if status is not None and status.lower() == "inactive":
                stale.append(row)
        if not stale:
            return

        logger.info(
            f"[keeper] 任务 {task_id} 检测到 {len(stale)} 个窗口已在 AdsPower 侧关闭，"
            f"同步本地状态: {[r[1] for r in stale]}"
        )
        wm = get_window_manager()
        for browser_id, profile_uuid, _ in stale:
            # 先停止自动化引擎（引擎已随窗口退出，这里主要是清理 DB 状态）
            try:
                await wm.stop_browser(browser_id)
            except Exception as e:
                logger.warning(f"[keeper] 停止引擎异常 browser={browser_id}: {e}")

        async with aiosqlite.connect(db_path) as db:
            await _configure_db(db)
            for browser_id, _, _ in stale:
                await db.execute(
                    "UPDATE browsers SET status = 'closed', closed_at = CURRENT_TIMESTAMP, "
                    "automation_status = 'idle', current_state = '' "
                    "WHERE id = ? AND status = 'running'",
                    (browser_id,)
                )
            await db.commit()

    async def _read_state(self, task_id: int) -> Optional[tuple]:
        """读取 (keep_running, maintain_count, running_cnt)；任务不存在返回 None。"""
        async with aiosqlite.connect(db_path) as db:
            await _configure_db(db)
            async with db.execute(
                "SELECT keep_running, maintain_count FROM tasks WHERE id = ?", (task_id,)
            ) as cur:
                row = await cur.fetchone()
            if not row:
                return None
            async with db.execute(
                "SELECT COUNT(*) FROM browsers WHERE task_id = ? AND status = 'running'",
                (task_id,)
            ) as cur:
                cnt_row = await cur.fetchone()
            return (row[0], row[1] or 1, cnt_row[0] if cnt_row else 0)

    async def _replenish(self, task_id: int, deficit: int) -> dict:
        """补 deficit 个窗口（独立连接，随用随 commit，不长持写锁）。

        拿到任务锁后重新读一次状态：关键词重启可能刚在锁内关窗并重新拉起，
        此时缺口已经消失，不能再按旧缺口补窗（否则会多开一个窗口）。
        """
        async with get_task_lock(task_id):
            state = await self._read_state(task_id)
            if state is None:
                return {"count": 0, "skipped": True}
            keep_running, maintain_count, running_cnt = state
            if not keep_running:
                return {"count": 0, "skipped": True}
            need = min(deficit, max(maintain_count - running_cnt, 0))
            if need <= 0:
                logger.info(f"[keeper] 任务 {task_id} 缺口已消失，跳过本次补窗")
                return {"count": 0, "skipped": True}
            async with aiosqlite.connect(db_path) as db:
                await _configure_db(db)
                return await launch_windows_for_task(db, task_id, need)

    async def _auto_stop(self, task_id: int):
        """连续多轮因环境上限失败：自动停止维持并写入提示。"""
        msg = (
            f"自动维持已停止：连续 {MAX_LIMIT_ROUNDS} 轮因 AdsPower 环境数达套餐上限无法补窗，"
            f"请关闭或删除已有环境、或调小保持窗口数量后重新启动。"
        )
        try:
            async with aiosqlite.connect(db_path) as db:
                await _configure_db(db)
                await db.execute(
                    "UPDATE tasks SET keep_running = 0, error_message = ?, "
                    "updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                    (msg, task_id)
                )
                await db.commit()
        except Exception as e:
            logger.warning(f"[keeper] 任务 {task_id} 自动停止写库失败: {e}")
        logger.warning(f"[keeper] 任务 {task_id} {msg}")


# 全局单例
window_keeper = WindowKeeper()
