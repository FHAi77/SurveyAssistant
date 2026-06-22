# -*- coding: utf-8 -*-
"""
数据库迁移脚本 - 二期功能扩展

在现有数据库基础上新增自动化相关表和字段。
"""
import aiosqlite

from core.database import db_path
from loguru import logger


async def _configure_db(db):
    """统一配置数据库连接：WAL 模式 + 等待锁超时"""
    await db.execute("PRAGMA journal_mode=WAL")
    await db.execute("PRAGMA busy_timeout=10000")
    db.row_factory = aiosqlite.Row


async def _migrate_legacy_task_fields(db) -> None:
    """一次性迁移：把原 tasks.task_prompt / tasks.auto_stop_keywords 同步到 task_automation_configs。

    仅对尚未设置 task_prompt / auto_stop_keywords 的任务级配置记录生效，
    避免覆盖用户在「自动化配置」弹窗中已经填好的内容。
    """
    try:
        async with db.execute(
            """
            SELECT t.id, t.task_prompt, t.auto_stop_keywords
            FROM tasks t
            WHERE (t.task_prompt IS NOT NULL AND t.task_prompt != '')
               OR (t.auto_stop_keywords IS NOT NULL AND t.auto_stop_keywords != '')
            """
        ) as cursor:
            rows = await cursor.fetchall()
    except Exception:
        # 字段不存在（旧库）则跳过
        return

    if not rows:
        return

    migrated = 0
    for row in rows:
        task_id = row["id"]
        legacy_prompt = row["task_prompt"] or ""
        legacy_stop = row["auto_stop_keywords"] or ""
        if not legacy_prompt and not legacy_stop:
            continue

        async with db.execute(
            "SELECT task_prompt, auto_stop_keywords FROM task_automation_configs WHERE task_id = ?",
            (task_id,),
        ) as cursor:
            cfg = await cursor.fetchone()

        if cfg is None:
            # 还没有配置行：插入一份带迁移值的默认配置
            cols = ", ".join(_DEFAULT_AUTOMATION_CONFIG.keys())
            placeholders = ", ".join(["?"] * len(_DEFAULT_AUTOMATION_CONFIG))
            values = list(_DEFAULT_AUTOMATION_CONFIG.values())
            # 覆盖 task_prompt / auto_stop_keywords
            kw_index_prompt = list(_DEFAULT_AUTOMATION_CONFIG.keys()).index("task_prompt")
            kw_index_stop = list(_DEFAULT_AUTOMATION_CONFIG.keys()).index("auto_stop_keywords")
            values[kw_index_prompt] = legacy_prompt
            values[kw_index_stop] = legacy_stop
            await db.execute(
                f"INSERT INTO task_automation_configs (task_id, {cols}) VALUES (?, {placeholders})",
                (task_id, *values),
            )
        else:
            # 已有配置行：仅在空值时填充（不覆盖用户已配置内容）
            updates = []
            params = []
            if not (cfg["task_prompt"] or "") and legacy_prompt:
                updates.append("task_prompt = ?")
                params.append(legacy_prompt)
            if not (cfg["auto_stop_keywords"] or "") and legacy_stop:
                updates.append("auto_stop_keywords = ?")
                params.append(legacy_stop)
            if updates:
                params.append(task_id)
                await db.execute(
                    f"UPDATE task_automation_configs SET {', '.join(updates)} WHERE task_id = ?",
                    params,
                )
        migrated += 1

    if migrated:
        logger.info(f"[DB Migration] 从 tasks 迁移 task_prompt/auto_stop_keywords 到 task_automation_configs: {migrated} 条")


def keywords_to_regex(keywords: str) -> str:
    """将换行/竖线分隔的关键词转换为正则字符串。

    支持的输入格式（自动归一化）：
    - 换行分隔（推荐）：`感谢\\n完成\\n已提交`
    - 竖线分隔（旧版）：`感谢|完成|已提交`
    空行会被忽略，每个关键词会做 regex 转义。
    """
    if not keywords:
        return ""
    import re as _re
    # 先把 | 替换为换行，统一处理
    normalized = keywords.replace("|", "\n")
    parts = [p.strip() for p in normalized.split("\n")]
    parts = [p for p in parts if p]
    if not parts:
        return ""
    return "|".join(_re.escape(p) for p in parts)


async def migrate():
    """执行数据库迁移"""
    db_path.parent.mkdir(parents=True, exist_ok=True)

    async with aiosqlite.connect(db_path) as db:
        await _configure_db(db)

        # 获取现有表列表
        async with db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ) as cursor:
            existing_tables = {row[0] async for row in cursor}

        # 获取现有列缓存
        async def get_columns(table: str) -> set:
            async with db.execute(f"PRAGMA table_info({table})") as cursor:
                return {row[1] async for row in cursor}

        # ── 1. 迁移 tasks 表 ──────────────────────────────────────────────
        if "tasks" in existing_tables:
            cols = await get_columns("tasks")
            migrations = {
                "task_prompt": "ALTER TABLE tasks ADD COLUMN task_prompt TEXT",
                "enable_automation": "ALTER TABLE tasks ADD COLUMN enable_automation INTEGER DEFAULT 1",
                "enable_vision_cache": "ALTER TABLE tasks ADD COLUMN enable_vision_cache INTEGER DEFAULT 1",
                "auto_stop_keywords": "ALTER TABLE tasks ADD COLUMN auto_stop_keywords TEXT",
                "os_type": "ALTER TABLE tasks ADD COLUMN os_type TEXT NOT NULL DEFAULT ''",
            }
            for col, sql in migrations.items():
                if col not in cols:
                    await db.execute(sql)
                    logger.info(f"[DB Migration] tasks 表新增字段: {col}")

        # ── 2. 迁移 browsers 表 ──────────────────────────────────────────
        if "browsers" in existing_tables:
            cols = await get_columns("browsers")
            migrations = {
                "slot_id": "ALTER TABLE browsers ADD COLUMN slot_id TEXT",
                "ws_endpoint": "ALTER TABLE browsers ADD COLUMN ws_endpoint TEXT",
                "session_id": "ALTER TABLE browsers ADD COLUMN session_id TEXT",
                "automation_status": "ALTER TABLE browsers ADD COLUMN automation_status TEXT DEFAULT 'idle'",
                "current_state": "ALTER TABLE browsers ADD COLUMN current_state TEXT DEFAULT ''",
                "human_intervention_count": "ALTER TABLE browsers ADD COLUMN human_intervention_count INTEGER DEFAULT 0",
            }
            # ── 全局单浏览器模式快照字段 ──────────────────────────────────
            # 每次运行记录实际使用的 provider，避免历史记录因切换而丢失
            if "provider" not in cols:
                await db.execute("ALTER TABLE browsers ADD COLUMN provider TEXT")
                logger.info("[DB Migration] browsers 表新增字段: provider")
            if "proxy_snapshot" not in cols:
                await db.execute("ALTER TABLE browsers ADD COLUMN proxy_snapshot TEXT")
                logger.info("[DB Migration] browsers 表新增字段: proxy_snapshot")
            if "fingerprint_snapshot" not in cols:
                await db.execute("ALTER TABLE browsers ADD COLUMN fingerprint_snapshot TEXT")
                logger.info("[DB Migration] browsers 表新增字段: fingerprint_snapshot")
            if "provider_response" not in cols:
                await db.execute("ALTER TABLE browsers ADD COLUMN provider_response TEXT")
                logger.info("[DB Migration] browsers 表新增字段: provider_response")
            if "provider_config_snapshot" not in cols:
                await db.execute("ALTER TABLE browsers ADD COLUMN provider_config_snapshot TEXT")
                logger.info("[DB Migration] browsers 表新增字段: provider_config_snapshot")
            # ── per-window 自动化开关 ──────────────────────────────────────
            if "automation_enabled" not in cols:
                await db.execute("ALTER TABLE browsers ADD COLUMN automation_enabled INTEGER DEFAULT 1")
                logger.info("[DB Migration] browsers 表新增字段: automation_enabled")
            for col, sql in migrations.items():
                if col not in cols:
                    await db.execute(sql)
                    logger.info(f"[DB Migration] browsers 表新增字段: {col}")

        # ── 3. 表：task_prompts ──────────────────────────────────────────
        if "task_prompts" not in existing_tables:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS task_prompts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id INTEGER NOT NULL,
                    prompt_key TEXT NOT NULL,
                    prompt_content TEXT NOT NULL,
                    is_active INTEGER DEFAULT 1,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (task_id) REFERENCES tasks(id)
                )
            """)
            logger.info("[DB Migration] 创建表: task_prompts")

        # ── 4. 表：personas ──────────────────────────────────────────────
        if "personas" not in existing_tables:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS personas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id INTEGER NOT NULL,
                    slot_id TEXT NOT NULL,
                    persona_json TEXT NOT NULL,
                    generated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (task_id) REFERENCES tasks(id)
                )
            """)
            logger.info("[DB Migration] 创建表: personas")

        # ── 5. 表：confirmed_answers ──────────────────────────────────────
        if "confirmed_answers" not in existing_tables:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS confirmed_answers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id INTEGER NOT NULL,
                    slot_id TEXT NOT NULL,
                    page_key TEXT NOT NULL,
                    question_key TEXT NOT NULL,
                    question_text TEXT,
                    answer_text TEXT NOT NULL,
                    evidence_quote TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (task_id) REFERENCES tasks(id)
                )
            """)
            logger.info("[DB Migration] 创建表: confirmed_answers")

        # ── 6. 表/迁移：automation_sessions ────────────────────────────────
        if "automation_sessions" in existing_tables:
            cols = await get_columns("automation_sessions")
            if "error_message" not in cols:
                await db.execute("ALTER TABLE automation_sessions ADD COLUMN error_message TEXT")
                logger.info("[DB Migration] automation_sessions 表新增字段: error_message")
        elif "automation_sessions" not in existing_tables:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS automation_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id INTEGER NOT NULL,
                    slot_id TEXT NOT NULL,
                    session_id TEXT NOT NULL UNIQUE,
                    run_id TEXT,
                    status TEXT NOT NULL DEFAULT 'running',
                    started_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    ended_at DATETIME,
                    error_message TEXT,
                    FOREIGN KEY (task_id) REFERENCES tasks(id)
                )
            """)
            logger.info("[DB Migration] 创建表: automation_sessions")

        # ── 7. 表：automation_steps ──────────────────────────────────────
        if "automation_steps" not in existing_tables:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS automation_steps (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    step_index INTEGER NOT NULL,
                    state TEXT NOT NULL,
                    image_path TEXT,
                    llm_json TEXT,
                    actions_json TEXT,
                    result_json TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (session_id) REFERENCES automation_sessions(session_id)
                )
            """)
            logger.info("[DB Migration] 创建表: automation_steps")

        # ── 8. 表：human_interventions ───────────────────────────────────
        if "human_interventions" not in existing_tables:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS human_interventions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id INTEGER NOT NULL,
                    slot_id TEXT NOT NULL,
                    session_id TEXT,
                    reason TEXT NOT NULL,
                    screenshot_b64 TEXT,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    resolved_at DATETIME,
                    resolution TEXT,
                    FOREIGN KEY (task_id) REFERENCES tasks(id)
                )
            """)
            logger.info("[DB Migration] 创建表: human_interventions")

        # ── 9. 表：task_automation_configs ────────────────────────────────
        if "task_automation_configs" in existing_tables:
            # 给已存在的表补齐字段（task_prompt / auto_stop_keywords 来自原 tasks 表的迁移）
            tac_cols = await get_columns("task_automation_configs")
            tac_add = {
                "task_prompt": "ALTER TABLE task_automation_configs ADD COLUMN task_prompt TEXT NOT NULL DEFAULT ''",
                "auto_stop_keywords": "ALTER TABLE task_automation_configs ADD COLUMN auto_stop_keywords TEXT NOT NULL DEFAULT ''",
                "persona_prompt": "ALTER TABLE task_automation_configs ADD COLUMN persona_prompt TEXT NOT NULL DEFAULT ''",
            }
            for col, sql in tac_add.items():
                if col not in tac_cols:
                    await db.execute(sql)
                    logger.info(f"[DB Migration] task_automation_configs 表新增字段: {col}")
        elif "task_automation_configs" not in existing_tables:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS task_automation_configs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id INTEGER NOT NULL UNIQUE,
                    enable_automation INTEGER NOT NULL DEFAULT 1,
                    enable_vision_cache INTEGER NOT NULL DEFAULT 1,
                    max_retries INTEGER NOT NULL DEFAULT 3,
                    random_delay_min INTEGER NOT NULL DEFAULT 500,
                    random_delay_max INTEGER NOT NULL DEFAULT 2000,
                    click_retry_times INTEGER NOT NULL DEFAULT 3,
                    page_load_timeout INTEGER NOT NULL DEFAULT 30000,
                    next_button_timeout INTEGER NOT NULL DEFAULT 15000,
                    element_stable_duration INTEGER NOT NULL DEFAULT 1000,
                    page_stable_max_wait INTEGER NOT NULL DEFAULT 15,
                    page_stable_duration INTEGER NOT NULL DEFAULT 1,
                    captcha_threshold REAL NOT NULL DEFAULT 3.0,
                    save_original_screenshot INTEGER NOT NULL DEFAULT 0,
                    enable_click_execution INTEGER NOT NULL DEFAULT 1,
                    screenshot_quality INTEGER NOT NULL DEFAULT 70,
                    auto_restart_keywords TEXT NOT NULL DEFAULT '',
                    max_restart_count INTEGER NOT NULL DEFAULT 5,
                    task_prompt TEXT NOT NULL DEFAULT '',
                    persona_prompt TEXT NOT NULL DEFAULT '',
                    auto_stop_keywords TEXT NOT NULL DEFAULT '',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE
                )
            """)
            logger.info("[DB Migration] 创建表: task_automation_configs")

        # 一次性数据迁移：把 task_prompt / auto_stop_keywords 从 tasks 同步到 task_automation_configs
        # 必须在 task_automation_configs 表存在之后才能执行。
        if "tasks" in existing_tables:
            await _migrate_legacy_task_fields(db)

        await db.commit()
        logger.info("[DB Migration] 数据库迁移完成")


async def get_persona(task_id: int, slot_id: str) -> dict | None:
    """获取指定任务+窗口的最新画像"""
    async with aiosqlite.connect(db_path) as db:
        await _configure_db(db)
        async with db.execute(
            "SELECT persona_json FROM personas WHERE task_id=? AND slot_id=? ORDER BY generated_at DESC LIMIT 1",
            (task_id, slot_id),
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                import json
                return json.loads(row["persona_json"])
    return None


async def save_persona(task_id: int, slot_id: str, persona: dict) -> None:
    """保存用户画像"""
    async with aiosqlite.connect(db_path) as db:
        await _configure_db(db)
        import json
        await db.execute(
            "INSERT INTO personas (task_id, slot_id, persona_json) VALUES (?, ?, ?)",
            (task_id, slot_id, json.dumps(persona, ensure_ascii=False)),
        )
        await db.commit()


async def get_history_answers(task_id: int, slot_id: str) -> list:
    """获取历史答案（用于答案生成上下文）"""
    async with aiosqlite.connect(db_path) as db:
        await _configure_db(db)
        async with db.execute(
            "SELECT question_key, question_text, answer_text FROM confirmed_answers WHERE task_id=? AND slot_id=? ORDER BY created_at",
            (task_id, slot_id),
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]


async def save_confirmed_answer(
    task_id: int,
    slot_id: str,
    page_key: str,
    question_key: str,
    question_text: str,
    answer_text: str,
    evidence_quote: str = "",
) -> None:
    """保存已确认答案"""
    async with aiosqlite.connect(db_path) as db:
        await _configure_db(db)
        await db.execute(
            """INSERT INTO confirmed_answers
               (task_id, slot_id, page_key, question_key, question_text, answer_text, evidence_quote)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (task_id, slot_id, page_key, question_key, question_text, answer_text, evidence_quote),
        )
        await db.commit()


async def create_automation_session(task_id: int, slot_id: str, session_id: str, run_id: str = "") -> None:
    """创建自动化会话记录"""
    async with aiosqlite.connect(db_path) as db:
        await _configure_db(db)
        await db.execute(
            "INSERT INTO automation_sessions (task_id, slot_id, session_id, run_id) VALUES (?, ?, ?, ?)",
            (task_id, slot_id, session_id, run_id),
        )
        await db.commit()


async def update_session_status(session_id: str, status: str) -> None:
    """更新会话状态"""
    async with aiosqlite.connect(db_path) as db:
        await _configure_db(db)
        if status in ("completed", "failed", "paused"):
            await db.execute(
                "UPDATE automation_sessions SET status=?, ended_at=CURRENT_TIMESTAMP WHERE session_id=?",
                (status, session_id),
            )
        else:
            await db.execute(
                "UPDATE automation_sessions SET status=? WHERE session_id=?",
                (status, session_id),
            )
        await db.commit()


# ── task_automation_configs 辅助函数 ──────────────────────────────────────────

_DEFAULT_AUTOMATION_CONFIG = {
    "enable_automation": 1,
    "enable_vision_cache": 1,
    "max_retries": 3,
    "random_delay_min": 500,
    "random_delay_max": 2000,
    "click_retry_times": 3,
    "page_load_timeout": 30000,
    "next_button_timeout": 15000,
    "element_stable_duration": 1000,
    "page_stable_max_wait": 15,
    "page_stable_duration": 1,
    "captcha_threshold": 3.0,
    "save_original_screenshot": 0,
    "enable_click_execution": 1,
    "screenshot_quality": 70,
    "auto_restart_keywords": "",
    "max_restart_count": 5,
    "task_prompt": "",
    "persona_prompt": "",
    "auto_stop_keywords": "",
}


async def ensure_automation_config(task_id: int) -> dict:
    """确保任务存在自动化配置记录，不存在则创建默认配置"""
    async with aiosqlite.connect(db_path) as db:
        await _configure_db(db)
        async with db.execute(
            "SELECT * FROM task_automation_configs WHERE task_id = ?", (task_id,)
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                return dict(row)

        # 不存在则插入默认配置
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
            return dict(row) if row else {}


async def get_automation_config(task_id: int) -> dict | None:
    """获取任务的自动化配置"""
    async with aiosqlite.connect(db_path) as db:
        await _configure_db(db)
        async with db.execute(
            "SELECT * FROM task_automation_configs WHERE task_id = ?", (task_id,)
        ) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None


async def update_automation_config(task_id: int, updates: dict) -> dict:
    """更新任务的自动化配置"""
    allowed = set(_DEFAULT_AUTOMATION_CONFIG.keys())
    valid_updates = {k: v for k, v in updates.items() if k in allowed}
    if not valid_updates:
        raise ValueError("无有效更新字段")

    async with aiosqlite.connect(db_path) as db:
        await _configure_db(db)
        # 确保记录存在
        async with db.execute(
            "SELECT id FROM task_automation_configs WHERE task_id = ?", (task_id,)
        ) as cursor:
            if not await cursor.fetchone():
                await ensure_automation_config(task_id)

        set_clause = ", ".join([f"{k} = ?" for k in valid_updates.keys()])
        set_clause += ", updated_at = CURRENT_TIMESTAMP"
        await db.execute(
            f"UPDATE task_automation_configs SET {set_clause} WHERE task_id = ?",
            (*valid_updates.values(), task_id),
        )
        await db.commit()

        async with db.execute(
            "SELECT * FROM task_automation_configs WHERE task_id = ?", (task_id,)
        ) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else {}
