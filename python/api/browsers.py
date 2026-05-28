# -*- coding: utf-8 -*-
"""
浏览器管理 API 路由

作者: zhandi1949@gmail.com wx:fhai7890

提供浏览器的启动、关闭等 RESTful 接口
"""
from typing import Optional, Dict, Any
from fastapi import APIRouter, HTTPException

from core.octo.manager import octo_manager

router = APIRouter(prefix="/browsers", tags=["browsers"])


@router.post("/launch/one-time")
async def launch_one_time_browser(
    country: str,
    url: Optional[str] = None,
    headless: bool = False
):
    """
    启动一次性浏览器窗口

    参数:
        country: 国家代码（用于日志记录）
        url: 初始 URL（可选）
        headless: 是否无头模式

    返回:
        浏览器启动信息
    """
    try:
        # 检查 Octo 连接状态
        if not await octo_manager.health_check():
            raise HTTPException(status_code=503, detail="Octo Browser 未连接")

        # TODO: 从配置或数据库获取代理
        proxy = None

        instance = await octo_manager.launch_one_time_browser(
            browser_id=0,  # 临时 ID
            task_id=0,
            country=country,
            proxy=proxy,
            headless=headless
        )

        return {
            "success": instance.status == "running",
            "data": {
                "profile_uuid": instance.profile_uuid,
                "debug_port": instance.debug_port,
                "ws_endpoint": instance.ws_endpoint,
                "status": instance.status
            }
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/active")
async def get_active_profiles():
    """
    获取当前活跃的浏览器列表

    返回:
        活跃 Profile 列表
    """
    try:
        profiles = await octo_manager.get_active_profiles()
        return {
            "success": True,
            "data": profiles
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{browser_id}")
async def get_browser(browser_id: int):
    """获取浏览器状态"""
    instance = await octo_manager.get_browser(browser_id)

    if not instance:
        raise HTTPException(status_code=404, detail="浏览器不存在")

    return {
        "success": True,
        "data": {
            "id": instance.id,
            "task_id": instance.task_id,
            "profile_uuid": instance.profile_uuid,
            "debug_port": instance.debug_port,
            "ws_endpoint": instance.ws_endpoint,
            "status": instance.status,
            "country": instance.country,
            "error_message": instance.error_message,
            "started_at": instance.started_at
        }
    }


@router.post("/{browser_id}/stop")
async def stop_browser(browser_id: int):
    """停止浏览器"""
    success = await octo_manager.stop_browser(browser_id)

    if not success:
        raise HTTPException(status_code=500, detail="停止浏览器失败")

    return {
        "success": True,
        "message": "浏览器已停止"
    }


@router.post("/{browser_id}/force-stop")
async def force_stop_browser(browser_id: int):
    """强制停止浏览器"""
    success = await octo_manager.force_stop_browser(browser_id)

    if not success:
        raise HTTPException(status_code=500, detail="强制停止浏览器失败")

    return {
        "success": True,
        "message": "浏览器已强制停止"
    }
