# -*- coding: utf-8 -*-
"""
数据库连接和会话管理模块

作者: zhandi1949@gmail.com wx:fhai7890

提供 SQLite 数据库的异步操作支持
"""
import aiosqlite
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import declarative_base

from core.config import settings

Base = declarative_base()

# SQLite 异步连接配置
DATABASE_URL = f"sqlite+aiosqlite:///{settings.database.path}"

engine = create_async_engine(
    DATABASE_URL,
    echo=False,
    future=True,
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """获取数据库会话的依赖注入函数"""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


@asynccontextmanager
async def get_db_context() -> AsyncGenerator[AsyncSession, None]:
    """数据库会话上下文管理器"""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db():
    """初始化数据库表结构"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


# 数据库表创建 SQL 语句
CREATE_TABLES_SQL = """
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    url TEXT NOT NULL,
    proxy_url TEXT,  -- 代理连接字符串
    status TEXT NOT NULL DEFAULT 'pending',
    error_message TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS browsers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER NOT NULL,
    octo_window_id TEXT,  -- Octo Browser 窗口ID
    profile_uuid TEXT,    -- Octo Profile UUID
    debug_port INTEGER,
    ws_endpoint TEXT,
    status TEXT NOT NULL DEFAULT 'created',  -- created, running, stopped, error
    proxy_url TEXT,       -- 使用的代理配置
    profile_data TEXT,    -- 用户画像数据(JSON)
    error_message TEXT,
    started_at DATETIME,
    closed_at DATETIME,
    FOREIGN KEY (task_id) REFERENCES tasks(id)
);

CREATE TABLE IF NOT EXISTS logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER,
    browser_id INTEGER,
    level TEXT NOT NULL,
    message TEXT NOT NULL,
    metadata TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
"""


async def create_tables():
    """使用原始 SQL 创建数据库表"""
    import aiosqlite
    import logging
    logger = logging.getLogger(__name__)

    # 确保路径是 Path 对象
    db_path = Path(settings.database.path) if isinstance(settings.database.path, str) else settings.database.path
    logger.info(f"数据库路径: {db_path}")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    logger.info(f"数据库目录已创建: {db_path.parent}")

    async with aiosqlite.connect(db_path) as db:
        logger.info("已连接数据库")

        # 创建表
        await db.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                url TEXT NOT NULL,
                proxy_url TEXT,
                status TEXT NOT NULL DEFAULT 'pending',
                error_message TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        logger.info("tasks 表已创建")

        await db.execute("""
            CREATE TABLE IF NOT EXISTS browsers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER NOT NULL,
                octo_window_id TEXT,
                profile_uuid TEXT,
                debug_port INTEGER,
                ws_endpoint TEXT,
                status TEXT NOT NULL DEFAULT 'created',
                proxy_url TEXT,
                profile_data TEXT,
                error_message TEXT,
                started_at DATETIME,
                closed_at DATETIME,
                FOREIGN KEY (task_id) REFERENCES tasks(id)
            )
        """)
        logger.info("browsers 表已创建")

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
        logger.info("logs 表已创建")

        await db.commit()

        # 创建索引
        await db.execute("CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_browsers_task_id ON browsers(task_id)")
        await db.execute("CREATE INDEX IF NOT EXISTS idx_logs_task_id ON logs(task_id)")
        await db.commit()

        logger.info("数据库初始化完成")
