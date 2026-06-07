# -*- coding: utf-8 -*-
"""
任务 Pydantic 数据模型

作者: zhandi1949@gmail.com wx:fhai7890

定义任务的请求/响应数据结构
"""
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator


class TaskCreate(BaseModel):
    """创建任务的请求模型"""
    name: str = Field(..., min_length=1, max_length=100)
    url: str = Field(..., min_length=1)
    count: int = Field(default=1, ge=1, le=20, description="窗口数量")
    country: str = Field(default="US", description="国家代码")
    proxy_id: Optional[int] = Field(default=None, description="关联的代理ID")
    os_type: str = Field(default="", description="OS type: Windows/Mac OS X/Android/iOS/Linux")
    task_prompt: str = Field(default="", description="任务 Prompt（画像要求和答题策略）")
    enable_automation: int = Field(default=1, description="是否启用自动化（1=启用，0=禁用）")
    enable_vision_cache: int = Field(default=1, description="是否启用 VLM 缓存（1=启用，0=禁用）")
    auto_stop_keywords: str = Field(default="", description="自动停止关键词（用|分隔）")

    @field_validator('url')
    @classmethod
    def validate_url(cls, v):
        if not v.startswith(('http://', 'https://')):
            raise ValueError('URL must start with http:// or https://')
        return v


class TaskUpdate(BaseModel):
    """更新任务的请求模型"""
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    url: Optional[str] = None
    proxy_id: Optional[int] = Field(default=None)  # None=不修改
    status: Optional[str] = None
    os_type: Optional[str] = Field(default=None)
    task_prompt: Optional[str] = Field(default=None)
    auto_stop_keywords: Optional[str] = Field(default=None)
    enable_automation: Optional[int] = Field(default=None)


class TaskStartRequest(BaseModel):
    """启动任务的请求模型"""
    count: int = Field(..., ge=1, le=20, description="启动窗口数量")


class BrowserInfo(BaseModel):
    """任务中的浏览器信息"""
    id: int
    adspower_profile_id: Optional[str] = None
    status: str
    proxy_url: Optional[str] = None
    profile_data: Optional[dict] = None
    started_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    ws_endpoint: Optional[str] = None


class TaskResponse(BaseModel):
    """任务响应模型"""
    id: int
    name: str
    url: Optional[str] = None
    proxy_url: Optional[str] = None
    status: str
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    browsers: Optional[List[BrowserInfo]] = None
    total_windows: int = 0  # 总窗口数
    running_windows: int = 0  # 运行中窗口数


class TaskListResponse(BaseModel):
    """任务列表响应模型"""
    items: List[TaskResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
