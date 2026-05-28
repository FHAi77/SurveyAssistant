# -*- coding: utf-8 -*-
"""
系统配置 API 路由

作者: zhandi1949@gmail.com wx:fhai7890

提供基于数据库的配置管理，支持 Octo、VLM、应用设置的增删改查
"""
import json
import aiosqlite
from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException

from core.config import settings
from core.database import CREATE_TABLES_SQL

router = APIRouter(prefix="/settings", tags=["settings"])

# 默认配置模板
DEFAULT_CONFIG = {
    "octo": {
        "api_url": "http://localhost:58888",
        "max_profiles": 20,
        "launch_timeout": 60
    },
    "vlm": {
        "provider": "aliyun",
        "api_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "api_key": "",
        "model": "qwen3.5-plus",
        "timeout": 60
    },
    "llm": {
        "provider": "aliyun",
        "api_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "api_key": "",
        "model": "deepseek-v3.2",
        "timeout": 30
    },
    "app": {
        "http_port": 7898,
        "log_level": "INFO",
        "max_concurrent_browsers": 5,
        "browser_launch_delay": 2
    }
}


async def get_settings_db():
    """从数据库获取配置"""
    db_path = Path(settings.database.path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row

        # 确保数据库表存在
        for statement in CREATE_TABLES_SQL.strip().split(";"):
            statement = statement.strip()
            if statement:
                await db.execute(statement)

        # 创建配置表
        await db.execute("""
            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.commit()

        # 获取所有配置
        cursor = await db.execute("SELECT key, value FROM app_settings")
        rows = await cursor.fetchall()

        # 与默认配置合并
        result = dict(DEFAULT_CONFIG)
        for row in rows:
            try:
                value = json.loads(row["value"])
                # 处理嵌套键
                keys = row["key"].split(".")
                current = result
                for k in keys[:-1]:
                    if k not in current:
                        current[k] = {}
                    current = current[k]
                current[keys[-1]] = value
            except json.JSONDecodeError:
                pass

        # 掩码 API Key
        if result.get("vlm", {}).get("api_key"):
            api_key = result["vlm"]["api_key"]
            result["vlm"]["api_key_masked"] = "********" + api_key[-4:] if len(api_key) > 4 else "********"
        if result.get("llm", {}).get("api_key"):
            api_key = result["llm"]["api_key"]
            result["llm"]["api_key_masked"] = "********" + api_key[-4:] if len(api_key) > 4 else "********"

        return result


async def set_setting(key: str, value: Any):
    """设置配置值"""
    from pathlib import Path
    db_path = Path(settings.database.path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    async with aiosqlite.connect(db_path) as db:
        await db.execute("""
            INSERT OR REPLACE INTO app_settings (key, value, updated_at)
            VALUES (?, ?, datetime('now'))
        """, (key, json.dumps(value)))
        await db.commit()


async def set_nested_settings(data: Dict[str, Any], prefix: str = ""):
    """递归设置嵌套配置"""
    for key, value in data.items():
        full_key = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            await set_nested_settings(value, full_key)
        else:
            await set_setting(full_key, value)


@router.get("")
async def get_settings():
    """获取所有配置"""
    config = await get_settings_db()

    return {
        "success": True,
        "data": config
    }


@router.post("")
async def save_all_settings(config: Dict[str, Any]):
    """保存所有配置"""
    await set_nested_settings(config)

    return {
        "success": True,
        "message": "配置保存成功"
    }


@router.get("/octo")
async def get_octo_settings():
    """获取 Octo Browser 配置"""
    config = await get_settings_db()
    return {
        "success": True,
        "data": config.get("octo", DEFAULT_CONFIG["octo"])
    }


@router.put("/octo")
async def save_octo_settings(octo: Dict[str, Any]):
    """保存 Octo Browser 配置"""
    await set_setting("octo", octo)

    return {
        "success": True,
        "message": "Octo Browser 配置已保存"
    }


@router.post("/octo/test")
async def test_octo_connection():
    """测试 Octo Browser 连接"""
    from core.octo.manager import octo_manager

    config = await get_settings_db()
    octo_url = config.get("octo", {}).get("api_url", "http://localhost:58888")

    # 更新客户端 URL
    octo_manager.client.api_url = octo_url.rstrip("/")

    try:
        connected = await octo_manager.health_check()
        return {
            "success": True,
            "data": {
                "connected": connected,
                "message": "连接成功" if connected else "连接失败"
            }
        }
    except Exception as e:
        return {
            "success": True,
            "data": {
                "connected": False,
                "message": f"连接失败: {str(e)}"
            }
        }


@router.get("/vlm")
async def get_vlm_settings():
    """获取 VLM 配置"""
    config = await get_settings_db()
    vlm = config.get("vlm", DEFAULT_CONFIG["vlm"])

    # 掩码 API Key
    if vlm.get("api_key"):
        api_key = vlm["api_key"]
        vlm["api_key"] = "********" + api_key[-4:] if len(api_key) > 4 else "********"

    return {
        "success": True,
        "data": vlm
    }


@router.put("/vlm")
async def save_vlm_settings(vlm: Dict[str, Any]):
    """保存 VLM 配置"""
    await set_setting("vlm", vlm)

    return {
        "success": True,
        "message": "VLM 配置已保存"
    }


@router.get("/llm")
async def get_llm_settings():
    """获取 LLM 配置"""
    config = await get_settings_db()
    llm = config.get("llm", DEFAULT_CONFIG["llm"])

    # 掩码 API Key
    if llm.get("api_key"):
        api_key = llm["api_key"]
        llm["api_key"] = "********" + api_key[-4:] if len(api_key) > 4 else "********"

    return {
        "success": True,
        "data": llm
    }


@router.put("/llm")
async def save_llm_settings(llm: Dict[str, Any]):
    """保存 LLM 配置"""
    await set_setting("llm", llm)

    return {
        "success": True,
        "message": "LLM 配置已保存"
    }


@router.get("/app")
async def get_app_settings():
    """获取应用设置"""
    config = await get_settings_db()
    return {
        "success": True,
        "data": config.get("app", DEFAULT_CONFIG["app"])
    }


@router.put("/app")
async def save_app_settings(app: Dict[str, Any]):
    """保存应用设置"""
    await set_setting("app", app)

    return {
        "success": True,
        "message": "应用设置已保存"
    }
