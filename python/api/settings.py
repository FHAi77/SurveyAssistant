# -*- coding: utf-8 -*-
"""
系统配置 API 路由

作者: zhandi1949@gmail.com wx:fhai7890

提供基于数据库的配置管理，支持全局浏览器、AdsPower、VLM、应用设置的增删改查。
"""
import json
from copy import deepcopy
from pathlib import Path
from typing import Any, Dict

import aiosqlite
from fastapi import APIRouter

from core.browser.browser_manager import (
    DEFAULT_ACTIVE_BROWSER_CONFIG,
    SUPPORTED_BROWSER_PROVIDERS,
    browser_manager,
    get_active_browser_config,
    save_active_browser_settings,
    _normalize_connection_config,
    _normalize_launch_defaults,
)
from core.config import settings

router = APIRouter(prefix="/settings", tags=["settings"])

DEFAULT_CONFIG = {
    "active_browser": deepcopy(DEFAULT_ACTIVE_BROWSER_CONFIG),
    "adspower": {
        "api_url": "http://localhost:50325",
        "api_key": "",
        "max_profiles": 20,
        "launch_timeout": 120,
    },
    "vlm": {
        "provider": "aliyun",
        "api_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "api_key": "",
        "model": "qwen3.5-plus",
        "timeout": 60,
    },
    "llm": {
        "provider": "aliyun",
        "api_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "api_key": "",
        "model": "deepseek-v3.2",
        "timeout": 30,
    },
    "app": {
        "http_port": 7898,
        "log_level": "INFO",
        "max_concurrent_browsers": 5,
        "browser_launch_delay": 2,
    },
    "upstream_proxy": {
        "enabled": False,
        "protocol": "socks5",
        "host": "127.0.0.1",
        "port": 1080,
        "username": "",
        "password": "",
    },
}


def _mask_api_key(value: str) -> str:
    if not value:
        return ""
    return "********" + value[-4:] if len(value) > 4 else "********"


async def get_settings_db():
    """从数据库获取配置"""
    db_path = Path(settings.database.path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    async with aiosqlite.connect(db_path) as db:
        db.row_factory = aiosqlite.Row

        try:
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            await db.commit()
        except (aiosqlite.OperationalError, RuntimeError):
            pass

        cursor = await db.execute("SELECT key, value FROM app_settings")
        rows = await cursor.fetchall()

        result = deepcopy(DEFAULT_CONFIG)
        for row in rows:
            try:
                value = json.loads(row["value"])
                keys = row["key"].split(".")
                current = result
                for key in keys[:-1]:
                    if key not in current:
                        current[key] = {}
                    current = current[key]
                current[keys[-1]] = value
            except json.JSONDecodeError:
                pass

        result["active_browser"] = await get_active_browser_config()

        # 合并 vlm + llm 为 dashscope 视图（前端统一展示）
        vlm = result.get("vlm", {})
        llm = result.get("llm", {})
        combined_key = vlm.get("api_key") or llm.get("api_key") or ""
        result["dashscope"] = {
            "api_url": vlm.get("api_url") or llm.get("api_url") or "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "api_key": combined_key,
            "api_key_masked": _mask_api_key(combined_key) if combined_key else "",
            "vlm_model": vlm.get("model", "qwen3.5-plus"),
            "llm_model": llm.get("model", "deepseek-v3.2"),
        }

        if result.get("vlm", {}).get("api_key"):
            result["vlm"]["api_key_masked"] = _mask_api_key(result["vlm"]["api_key"])
        if result.get("llm", {}).get("api_key"):
            result["llm"]["api_key_masked"] = _mask_api_key(result["llm"]["api_key"])
        if result.get("adspower", {}).get("api_key"):
            result["adspower"]["api_key_masked"] = _mask_api_key(result["adspower"]["api_key"])
        if result.get("active_browser", {}).get("connection_config", {}).get("api_key"):
            result["active_browser"]["connection_config"]["api_key_masked"] = _mask_api_key(
                result["active_browser"]["connection_config"]["api_key"]
            )

        return result


async def set_setting(key: str, value: Any):
    """设置配置值"""
    db_path = Path(settings.database.path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    async with aiosqlite.connect(db_path) as db:
        await db.execute(
            """
            INSERT OR REPLACE INTO app_settings (key, value, updated_at)
            VALUES (?, ?, datetime('now'))
            """,
            (key, json.dumps(value, ensure_ascii=False)),
        )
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
    return {"success": True, "data": config}


@router.post("")
async def save_all_settings(config: Dict[str, Any]):
    """保存所有配置"""
    await set_nested_settings(config)
    return {"success": True, "message": "配置保存成功"}


@router.get("/active-browser")
async def get_active_browser_settings():
    """获取当前启用的全局浏览器配置"""
    config = await get_active_browser_config()
    return {"success": True, "data": config}


@router.post("/active-browser/test")
async def test_browser_provider_connection(payload: Dict[str, Any]):
    """测试浏览器 provider 连接"""
    provider = payload.get("provider") or "adspower"
    connection_config = payload.get("connection_config") or {}
    result = await browser_manager.test_connection(provider, connection_config)
    return {"success": True, "data": result}


@router.put("/active-browser")
async def switch_active_browser_settings(payload: Dict[str, Any]):
    """切换当前启用的全局浏览器配置"""
    provider = payload.get("provider") or "adspower"
    connection_config = payload.get("connection_config") or {}
    default_launch_config = payload.get("default_launch_config") or {}
    result = await browser_manager.switch_active_provider(provider, connection_config, default_launch_config)
    return result


@router.put("/active-browser/config-only")
async def save_active_browser_config_only(payload: Dict[str, Any]):
    """仅保存浏览器配置，不执行切换操作"""
    provider = payload.get("provider") or "adspower"
    connection_config = payload.get("connection_config") or {}
    default_launch_config = payload.get("default_launch_config") or {}
    
    from datetime import datetime
    now = datetime.utcnow().isoformat()
    
    # 直接保存配置，不进行连接测试和切换
    config = await get_active_browser_config()
    current_provider = config.get("provider")
    
    # 更新配置
    updated = {
        "provider": current_provider,  # 保持当前 provider 不变
        "connection_config": _normalize_connection_config(current_provider, connection_config),
        "default_launch_config": _normalize_launch_defaults(default_launch_config),
        "last_healthcheck_status": config.get("last_healthcheck_status", "unknown"),
        "last_healthcheck_message": config.get("last_healthcheck_message", "未检查"),
        "last_healthcheck_at": config.get("last_healthcheck_at"),
        "updated_at": now,
    }
    
    await save_active_browser_settings(updated)
    
    return {
        "success": True,
        "message": "配置已保存",
        "data": updated,
    }


@router.get("/browser/providers")
async def get_supported_browser_providers():
    """获取支持的浏览器 provider 列表"""
    items = [
        {"value": "adspower", "label": "AdsPower", "enabled": True},
        {"value": "octo_one_time", "label": "Octo Browser", "enabled": True},
    ]
    return {"success": True, "data": {"items": items, "values": sorted(SUPPORTED_BROWSER_PROVIDERS)}}


@router.get("/adspower")
async def get_adspower_settings():
    """获取 AdsPower Browser 配置"""
    config = await get_settings_db()
    return {"success": True, "data": config.get("adspower", DEFAULT_CONFIG["adspower"])}


@router.put("/adspower")
async def save_adspower_settings(adspower: Dict[str, Any]):
    """保存 AdsPower Browser 配置，并同步到 active browser connection_config"""
    current = await get_active_browser_config()
    merged = {**current.get("connection_config", {}), **adspower}
    await set_setting("adspower", adspower)
    if current.get("provider") == "adspower":
        from datetime import datetime

        now = datetime.utcnow().isoformat()
        current["connection_config"] = merged
        current["updated_at"] = now
        await browser_manager.switch_active_provider("adspower", merged, current.get("default_launch_config") or {})
    return {"success": True, "message": "AdsPower Browser 配置已保存"}


@router.post("/adspower/test")
async def test_adspower_connection():
    """测试 AdsPower Browser 连接"""
    config = await get_settings_db()
    adspower = config.get("adspower", DEFAULT_CONFIG["adspower"])
    result = await browser_manager.test_connection("adspower", adspower)
    return {
        "success": True,
        "data": {
            "connected": result.get("ok", False),
            "message": result.get("message") or "连接失败",
        },
    }


@router.get("/vlm")
async def get_vlm_settings():
    """获取 VLM 配置"""
    config = await get_settings_db()
    vlm = config.get("vlm", DEFAULT_CONFIG["vlm"])
    if vlm.get("api_key"):
        vlm["api_key"] = _mask_api_key(vlm["api_key"])
    return {"success": True, "data": vlm}


@router.put("/vlm")
async def save_vlm_settings(vlm: Dict[str, Any]):
    """保存 VLM 配置"""
    await set_setting("vlm", vlm)
    settings.vlm = vlm
    return {"success": True, "message": "VLM 配置已保存"}


@router.get("/llm")
async def get_llm_settings():
    """获取 LLM 配置"""
    config = await get_settings_db()
    llm = config.get("llm", DEFAULT_CONFIG["llm"])
    if llm.get("api_key"):
        llm["api_key"] = _mask_api_key(llm["api_key"])
    return {"success": True, "data": llm}


@router.put("/llm")
async def save_llm_settings(llm: Dict[str, Any]):
    """保存 LLM 配置"""
    await set_setting("llm", llm)
    settings.llm = llm
    return {"success": True, "message": "LLM 配置已保存"}


@router.get("/dashscope")
async def get_dashscope_settings():
    """获取阿里百炼统一配置（合并 VLM + LLM）"""
    config = await get_settings_db()
    vlm = config.get("vlm", DEFAULT_CONFIG["vlm"])
    llm = config.get("llm", DEFAULT_CONFIG["llm"])
    api_key_masked = _mask_api_key(vlm.get("api_key") or llm.get("api_key") or "")
    return {
        "success": True,
        "data": {
            "api_url": vlm.get("api_url") or llm.get("api_url") or "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "api_key": api_key_masked,
            "api_key_masked": api_key_masked,
            "vlm_model": vlm.get("model", "qwen3.5-plus"),
            "llm_model": llm.get("model", "deepseek-v3.2"),
        },
    }


@router.put("/dashscope")
async def save_dashscope_settings(body: Dict[str, Any]):
    """
    保存阿里百炼统一配置：vlm_model 和 llm_model 分别写入 vlm / llm DB 键，
    api_url 和 api_key 同步写入两者，并更新全局 settings 对象。
    """
    api_url = body.get("api_url") or "https://dashscope.aliyuncs.com/compatible-mode/v1"
    api_key = body.get("api_key") or ""
    vlm_model = body.get("vlm_model") or "qwen3.5-plus"
    llm_model = body.get("llm_model") or "deepseek-v3.2"

    vlm_payload = {
        "provider": "aliyun",
        "api_url": api_url,
        "api_key": api_key,
        "model": vlm_model,
        "timeout": 60,
    }
    llm_payload = {
        "provider": "aliyun",
        "api_url": api_url,
        "api_key": api_key,
        "model": llm_model,
        "timeout": 30,
    }
    await set_setting("vlm", vlm_payload)
    await set_setting("llm", llm_payload)

    settings.vlm = vlm_payload
    settings.llm = llm_payload

    return {"success": True, "message": "阿里百炼配置已保存"}


@router.get("/app")
async def get_app_settings():
    """获取应用设置"""
    config = await get_settings_db()
    return {"success": True, "data": config.get("app", DEFAULT_CONFIG["app"])}


@router.put("/app")
async def save_app_settings(app: Dict[str, Any]):
    """保存应用设置"""
    await set_setting("app", app)
    return {"success": True, "message": "应用设置已保存"}


@router.get("/upstream-proxy")
async def get_upstream_proxy_settings():
    """获取上游代理配置（第一层代理）"""
    config = await get_settings_db()
    upstream_proxy = config.get("upstream_proxy", DEFAULT_CONFIG["upstream_proxy"])
    
    # 隐藏密码
    if upstream_proxy.get("password"):
        upstream_proxy["password"] = "********"
    
    return {"success": True, "data": upstream_proxy}


@router.put("/upstream-proxy")
async def save_upstream_proxy_settings(upstream_proxy: Dict[str, Any]):
    """保存上游代理配置（第一层代理）"""
    # 验证必填字段
    if upstream_proxy.get("enabled"):
        if not upstream_proxy.get("host"):
            return {"success": False, "message": "启用上游代理时，主机地址不能为空"}
        if not upstream_proxy.get("port"):
            return {"success": False, "message": "启用上游代理时，端口不能为空"}
    
    await set_setting("upstream_proxy", upstream_proxy)
    return {"success": True, "message": "上游代理配置已保存"}


@router.post("/upstream-proxy/test")
async def test_upstream_proxy_connection():
    """测试上游代理连接（第一层代理）"""
    config = await get_settings_db()
    upstream_proxy = config.get("upstream_proxy", DEFAULT_CONFIG["upstream_proxy"])
    
    from core.proxy import test_first_layer_connection
    
    result = await test_first_layer_connection(upstream_proxy)
    return {"success": True, "data": result}
