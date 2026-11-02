# -*- coding: utf-8 -*-
"""
数据库连接和初始化模块

作者: zhandi1949@gmail.com wx:fhai7890

负责数据库连接、表创建和会话管理
"""
import aiosqlite
import asyncio
import shutil
import sys
from pathlib import Path

from core.config import settings

# 全局写锁 — 所有对 DB 的写操作（INSERT / UPDATE / DELETE / CREATE / ALTER）都必须获取此锁，
# 彻底避免 SQLite WAL 模式下并发写入导致的 database is locked。
# 读操作不受影响（WAL 允许并发读），无需获取此锁。
db_write_lock = asyncio.Lock()


def _get_db_path() -> Path:
    """获取数据库路径（支持开发和打包模式）"""
    import os
    db_relative_path = Path(settings.database.path)
    if db_relative_path.is_absolute():
        db_relative_path.parent.mkdir(parents=True, exist_ok=True)
        return db_relative_path

    if getattr(sys, 'frozen', False):
        appdata = os.environ.get('LOCALAPPDATA') or os.environ.get('APPDATA')
        if appdata:
            base_dir = Path(appdata) / 'SurveyAssistant'
        else:
            base_dir = Path(sys.executable).resolve().parent

        db_path = base_dir / db_relative_path
        db_path.parent.mkdir(parents=True, exist_ok=True)

        bundled_data_dir = Path(getattr(sys, '_MEIPASS', Path(sys.executable).resolve().parent)) / 'data'
        bundled_db_path = bundled_data_dir / db_relative_path.name
        if not db_path.exists() and bundled_db_path.exists():
            shutil.copy2(bundled_db_path, db_path)

        return db_path

    # 开发模式：优先使用父目录中的数据库（如果有数据）
    cwd = Path.cwd()
    db_path = cwd / db_relative_path
    parent_db_path = cwd.parent / db_relative_path

    # 如果当前目录的数据库为空或不完整，尝试使用父目录的数据库
    if not _db_has_data(db_path) and _db_has_data(parent_db_path):
        return parent_db_path

    db_path.parent.mkdir(parents=True, exist_ok=True)
    return db_path


def _db_has_data(db_path: Path) -> bool:
    """检查数据库文件是否有数据（至少有一个表）"""
    if not db_path.exists():
        return False
    try:
        import sqlite3
        conn = sqlite3.connect(str(db_path))
        cursor = conn.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )
        count = cursor.fetchone()[0]
        conn.close()
        return count > 0
    except Exception:
        return False


# 数据库路径
db_path = _get_db_path()


def get_db_directory() -> Path:
    """获取数据库文件所在目录（用于保存截图等本地资源）"""
    return db_path.parent


async def _configure_db(db, init_wal: bool = False):
    """统一配置数据库连接：等待锁超时 + 行工厂。

    journal_mode 是数据库文件的持久属性，只需在初始化时设置一次。
    每次新建连接都执行 PRAGMA journal_mode=WAL 会在其它连接打开时
    阻塞数秒（sqlite 需要短暂独占），显著拖慢窗口启动/补窗。
    """
    if init_wal:
        await db.execute("PRAGMA journal_mode=WAL")
    await db.execute("PRAGMA busy_timeout=30000")
    db.row_factory = aiosqlite.Row


async def create_tables():
    """创建数据库表结构，并迁移旧 schema"""
    db_path.parent.mkdir(parents=True, exist_ok=True)

    async with aiosqlite.connect(db_path) as db:
        await _configure_db(db, init_wal=True)
        # 获取现有表及其列（用于迁移旧 schema）
        async with db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ) as cursor:
            existing_tables = {row[0] async for row in cursor}

        # 迁移 tasks 表：添加 count 列（v1 schema 没有此列）
        if "tasks" in existing_tables:
            async with db.execute("PRAGMA table_info(tasks)") as cursor:
                existing_cols = {row[1] async for row in cursor}
            if "count" not in existing_cols:
                await db.execute("ALTER TABLE tasks ADD COLUMN count INTEGER NOT NULL DEFAULT 1")
            if "country" not in existing_cols:
                await db.execute("ALTER TABLE tasks ADD COLUMN country TEXT NOT NULL DEFAULT 'US'")
            if "profile_id" not in existing_cols:
                await db.execute("ALTER TABLE tasks ADD COLUMN profile_id INTEGER")
            if "error_message" not in existing_cols:
                await db.execute("ALTER TABLE tasks ADD COLUMN error_message TEXT")
            if "proxy_id" not in existing_cols:
                await db.execute("ALTER TABLE tasks ADD COLUMN proxy_id INTEGER")
            if "os_type" not in existing_cols:
                await db.execute("ALTER TABLE tasks ADD COLUMN os_type TEXT NOT NULL DEFAULT ''")
            if "task_prompt" not in existing_cols:
                await db.execute("ALTER TABLE tasks ADD COLUMN task_prompt TEXT")
            if "enable_vision_cache" not in existing_cols:
                await db.execute("ALTER TABLE tasks ADD COLUMN enable_vision_cache INTEGER DEFAULT 0")
            if "auto_stop_keywords" not in existing_cols:
                await db.execute("ALTER TABLE tasks ADD COLUMN auto_stop_keywords TEXT")
            if "maintain_count" not in existing_cols:
                await db.execute("ALTER TABLE tasks ADD COLUMN maintain_count INTEGER NOT NULL DEFAULT 1")
            if "keep_running" not in existing_cols:
                await db.execute("ALTER TABLE tasks ADD COLUMN keep_running INTEGER NOT NULL DEFAULT 0")

        # 迁移 browsers 表
        if "browsers" in existing_tables:
            async with db.execute("PRAGMA table_info(browsers)") as cursor:
                existing_cols = {row[1] async for row in cursor}
            if "profile_uuid" not in existing_cols:
                await db.execute("ALTER TABLE browsers ADD COLUMN profile_uuid TEXT")
            if "debug_port" not in existing_cols:
                await db.execute("ALTER TABLE browsers ADD COLUMN debug_port INTEGER")
            if "ws_endpoint" not in existing_cols:
                await db.execute("ALTER TABLE browsers ADD COLUMN ws_endpoint TEXT")
            if "country" not in existing_cols:
                await db.execute("ALTER TABLE browsers ADD COLUMN country TEXT")
            if "error_message" not in existing_cols:
                await db.execute("ALTER TABLE browsers ADD COLUMN error_message TEXT")
            if "automation_status" not in existing_cols:
                await db.execute("ALTER TABLE browsers ADD COLUMN automation_status TEXT DEFAULT 'idle'")
            if "session_id" not in existing_cols:
                await db.execute("ALTER TABLE browsers ADD COLUMN session_id TEXT")
            if "provider" not in existing_cols:
                await db.execute("ALTER TABLE browsers ADD COLUMN provider TEXT DEFAULT 'adspower'")
            if "current_state" not in existing_cols:
                await db.execute("ALTER TABLE browsers ADD COLUMN current_state TEXT")
            if "human_intervention_count" not in existing_cols:
                await db.execute("ALTER TABLE browsers ADD COLUMN human_intervention_count INTEGER DEFAULT 0")

        # 迁移 proxies 表
        if "proxies" in existing_tables:
            async with db.execute("PRAGMA table_info(proxies)") as cursor:
                existing_cols = {row[1] async for row in cursor}
            if "protocol" not in existing_cols:
                await db.execute("ALTER TABLE proxies ADD COLUMN protocol TEXT NOT NULL DEFAULT 'socks5'")
            if "is_active" not in existing_cols:
                await db.execute("ALTER TABLE proxies ADD COLUMN is_active INTEGER DEFAULT 1")
            if "fail_count" not in existing_cols:
                await db.execute("ALTER TABLE proxies ADD COLUMN fail_count INTEGER DEFAULT 0")
            if "last_used_at" not in existing_cols:
                await db.execute("ALTER TABLE proxies ADD COLUMN last_used_at DATETIME")
            if "name" not in existing_cols:
                await db.execute("ALTER TABLE proxies ADD COLUMN name TEXT")
            if "adspower_proxy_id" not in existing_cols:
                await db.execute("ALTER TABLE proxies ADD COLUMN adspower_proxy_id TEXT")
            if "remark" not in existing_cols:
                await db.execute("ALTER TABLE proxies ADD COLUMN remark TEXT")

        await db.commit()

        # 任务表
        await db.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                url TEXT NOT NULL,
                count INTEGER NOT NULL DEFAULT 1,
                country TEXT NOT NULL,
                profile_id INTEGER,
                proxy_id INTEGER,
                error_message TEXT,
                os_type TEXT NOT NULL DEFAULT '',
                task_prompt TEXT,
                enable_vision_cache INTEGER DEFAULT 0,
                auto_stop_keywords TEXT,
                maintain_count INTEGER NOT NULL DEFAULT 1,
                keep_running INTEGER NOT NULL DEFAULT 0,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 用户画像表
        await db.execute("""
            CREATE TABLE IF NOT EXISTS profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                country TEXT NOT NULL,
                language TEXT NOT NULL DEFAULT 'en-US',
                timezone TEXT,
                traits TEXT NOT NULL DEFAULT '{}',
                is_active INTEGER DEFAULT 1,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 浏览器实例表
        await db.execute("""
            CREATE TABLE IF NOT EXISTS browsers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER NOT NULL,
                profile_uuid TEXT,
                debug_port INTEGER,
                ws_endpoint TEXT,
                status TEXT NOT NULL DEFAULT 'created',
                country TEXT,
                error_message TEXT,
                started_at DATETIME,
                closed_at DATETIME,
                automation_status TEXT DEFAULT 'idle',
                session_id TEXT,
                provider TEXT DEFAULT 'adspower',
                current_state TEXT,
                human_intervention_count INTEGER DEFAULT 0,
                FOREIGN KEY (task_id) REFERENCES tasks(id)
            )
        """)

        # 代理配置表
        await db.execute("""
            CREATE TABLE IF NOT EXISTS proxies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                country TEXT NOT NULL,
                protocol TEXT NOT NULL DEFAULT 'socks5',
                host TEXT NOT NULL,
                port INTEGER NOT NULL,
                username TEXT,
                password TEXT,
                adspower_proxy_id TEXT,
                is_active INTEGER DEFAULT 1,
                fail_count INTEGER DEFAULT 0,
                last_used_at DATETIME,
                remark TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 日志表
        await db.execute("""
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER,
                browser_id INTEGER,
                level TEXT NOT NULL,
                message TEXT NOT NULL,
                metadata TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 授权信息表
        await db.execute("""
            CREATE TABLE IF NOT EXISTS licenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                machine_id TEXT NOT NULL UNIQUE,
                license_key TEXT,
                token TEXT,
                license_type TEXT,
                expire_at DATETIME,
                is_activated INTEGER DEFAULT 0,
                last_verify_at DATETIME,
                last_verify_status TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 应用设置表
        await db.execute("""
            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        await db.commit()


async def get_db():
    """获取数据库连接"""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(db_path) as db:
        await _configure_db(db)
        yield db
