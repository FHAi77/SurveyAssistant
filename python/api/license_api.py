# -*- coding: utf-8 -*-
"""
授权管理 API 模块

作者: zhandi1949@gmail.com wx:fhai7890

提供授权激活、验证和查询接口
"""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from typing import Optional, Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from core.license import license_client

_executor = ThreadPoolExecutor(max_workers=4)

router = APIRouter(prefix="/license", tags=["授权管理"])


class ActivateRequest(BaseModel):
    """激活请求"""
    license_key: str = Field(..., description="授权码 (如: trial_XXXXXXXXXXXX)")
    client_version: str = Field(default="1.0.0", description="客户端版本号")


class ActivateResponse(BaseModel):
    """激活响应"""
    success: bool
    token: Optional[str] = None
    expire_at: Optional[str] = None
    license_type: Optional[str] = None
    days_remaining: Optional[int] = None
    error: Optional[str] = None
    error_detail: Optional[str] = None
    http_status: Optional[int] = None
    server_response: Optional[Any] = None


class VerifyResponse(BaseModel):
    """验证响应"""
    valid: bool
    expire_at: Optional[str] = None
    license_type: Optional[str] = None
    offline: Optional[bool] = None
    error: Optional[str] = None


class StatusResponse(BaseModel):
    """状态响应"""
    valid: bool
    type: Optional[str] = None
    expire_at: Optional[str] = None
    token: Optional[str] = None
    offline: Optional[bool] = None
    reason: Optional[str] = None


class LicenseInfoResponse(BaseModel):
    """授权信息响应"""
    is_activated: bool
    machine_id: str
    token: Optional[str] = None
    license_type: Optional[str] = None
    expire_at: Optional[str] = None
    days_remaining: Optional[int] = None
    is_expired: bool


@router.post("/activate", response_model=ActivateResponse)
async def activate_license(request: ActivateRequest):
    """
    激活授权

    使用授权码激活软件，获取访问令牌

    - **license_key**: 授权码 (格式: 类型_随机字符串，如 trial_XXXXXXXXXXXX)
    - **client_version**: 客户端版本号 (可选)

    返回:
    - **success**: 是否激活成功
    - **token**: 访问令牌 (激活成功时返回)
    - **expire_at**: 过期时间
    - **license_type**: 授权类型 (trial/monthly/quarterly/yearly/lifetime)
    - **days_remaining**: 剩余天数
    - **error**: 错误码 (激活失败时返回)
    """
    import logging
    logger = logging.getLogger("license_api.activate")
    logger.info(f"[激活请求] license_key={request.license_key[:10]}... client_version={request.client_version}")

    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(
        _executor, lambda: license_client.activate(
            license_key=request.license_key,
            client_version=request.client_version
        )
    )
    logger.info(f"[激活结果] {result}")

    if result.get("success"):
        return ActivateResponse(
            success=True,
            token=result.get("token"),
            expire_at=result.get("expire_at"),
            license_type=result.get("license_type"),
            days_remaining=result.get("days_remaining")
        )
    else:
        # 激活失败时返回完整错误信息，便于调试
        return ActivateResponse(
            success=False,
            error=result.get("error"),
            error_detail=result.get("error_detail"),
            http_status=result.get("http_status"),
            server_response=result.get("server_response")
        )


@router.post("/verify", response_model=VerifyResponse)
async def verify_license():
    """
    验证授权

    验证当前授权的令牌是否有效

    返回:
    - **valid**: 是否有效
    - **expire_at**: 过期时间
    - **license_type**: 授权类型
    - **offline**: 是否离线模式验证
    - **error**: 错误码
    """
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(_executor, license_client.verify)

    if result.get("valid"):
        return VerifyResponse(
            valid=True,
            expire_at=result.get("expire_at"),
            license_type=result.get("license_type"),
            offline=result.get("offline", False)
        )
    else:
        return VerifyResponse(
            valid=False,
            error=result.get("error")
        )


@router.post("/status", response_model=StatusResponse)
async def get_license_status():
    """
    获取授权状态

    查询当前机器的授权状态

    返回:
    - **valid**: 是否有效
    - **type**: 授权类型
    - **expire_at**: 过期时间
    - **token**: 访问令牌
    - **offline**: 是否离线模式
    - **reason**: 无效原因 (无效时返回)
    """
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(_executor, license_client.get_status)

    if result.get("valid"):
        return StatusResponse(
            valid=True,
            type=result.get("type"),
            expire_at=result.get("expire_at"),
            token=result.get("token"),
            offline=result.get("offline", False)
        )
    else:
        return StatusResponse(
            valid=False,
            reason=result.get("reason", result.get("error"))
        )


@router.get("/info", response_model=LicenseInfoResponse)
async def get_license_info():
    """
    获取授权信息

    获取本地存储的授权信息摘要

    返回:
    - **is_activated**: 是否已激活
    - **machine_id**: 机器码
    - **token**: 令牌摘要
    - **license_type**: 授权类型
    - **expire_at**: 过期时间
    - **days_remaining**: 剩余天数
    - **is_expired**: 是否已过期
    """
    info = license_client.get_license_info()
    return LicenseInfoResponse(**info)


@router.get("/machine-id")
async def get_machine_id():
    """
    获取机器码

    获取当前设备的唯一机器码，用于激活授权

    返回:
    - **machine_id**: 机器码
    """
    return {
        "success": True,
        "data": {
            "machine_id": license_client.machine_id
        }
    }


@router.delete("/clear")
async def clear_license():
    """
    清除授权信息 (仅用于测试)

    清除本地存储的授权信息

    返回:
    - **success**: 是否成功
    """
    license_client.clear_license()
    return {
        "success": True,
        "message": "授权信息已清除"
    }


@router.post("/deactivate")
async def deactivate_license():
    """
    解绑当前设备授权

    清除本地存储的授权信息，解绑此设备

    返回:
    - **success**: 是否成功
    """
    license_client.clear_license()
    return {
        "success": True,
        "message": "已解除设备授权绑定"
    }
