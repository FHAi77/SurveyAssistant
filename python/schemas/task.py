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
    proxy_url: Optional[str] = Field(default=None, description="代理连接字符串，格式: host:port:username:password")

    @field_validator('url')
    @classmethod
    def validate_url(cls, v):
        if not v.startswith(('http://', 'https://')):
            raise ValueError('URL must start with http:// or https://')
        return v

    @field_validator('proxy_url')
    @classmethod
    def validate_proxy_url(cls, v):
        if v and v.strip():
            parts = v.split(':')
            if len(parts) != 4:
                raise ValueError('代理格式错误，应为: host:port:username:password')
            try:
                int(parts[1])  # 验证端口是数字
            except ValueError:
                raise ValueError('代理端口必须是数字')
        return v


class TaskUpdate(BaseModel):
    """更新任务的请求模型"""
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    url: Optional[str] = None
    proxy_url: Optional[str] = None  # 空字符串表示清空代理
    status: Optional[str] = None


class TaskStartRequest(BaseModel):
    """启动任务的请求模型"""
    count: int = Field(..., ge=1, le=20, description="启动窗口数量")


class BrowserInfo(BaseModel):
    """任务中的浏览器信息"""
    id: int
    octo_window_id: Optional[str] = None
    profile_uuid: Optional[str] = None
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
