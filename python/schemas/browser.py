# -*- coding: utf-8 -*-
"""
浏览器 Pydantic 数据模型

作者: zhandi1949@gmail.com wx:fhai7890

定义浏览器的请求/响应数据结构
"""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class BrowserLaunch(BaseModel):
    """启动浏览器的请求模型"""
    country: str
    url: Optional[str] = None


class BrowserResponse(BaseModel):
    """浏览器响应模型"""
    id: int
    task_id: Optional[int] = None
    adspower_profile_id: Optional[str] = None
    profile_uuid: Optional[str] = None
    debug_port: Optional[int] = None
    ws_endpoint: Optional[str] = None
    status: str
    country: Optional[str] = None
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None


class BrowserScreenshot(BaseModel):
    """浏览器截图响应模型"""
    screenshot_url: str
