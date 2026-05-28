# -*- coding: utf-8 -*-
"""
用户画像 Pydantic 数据模型

作者: zhandi1949@gmail.com wx:fhai7890

定义用户画像的请求/响应数据结构
"""
from datetime import datetime
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field


class ProfileCreate(BaseModel):
    """创建用户画像的请求模型"""
    name: str = Field(min_length=1, max_length=100)
    country: str = Field(min_length=2, max_length=10)
    language: str = Field(default="en-US")
    timezone: Optional[str] = None
    traits: Dict[str, Any] = Field(default_factory=dict)


class ProfileUpdate(BaseModel):
    """更新用户画像的请求模型"""
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    country: Optional[str] = Field(default=None, min_length=2, max_length=10)
    language: Optional[str] = None
    timezone: Optional[str] = None
    traits: Optional[Dict[str, Any]] = None
    is_active: Optional[bool] = None


class ProfileResponse(BaseModel):
    """用户画像响应模型"""
    id: int
    name: str
    country: str
    language: str
    timezone: Optional[str] = None
    traits: Dict[str, Any]
    is_active: bool
    created_at: datetime
    updated_at: datetime
