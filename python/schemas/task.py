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
    automation_enabled: int = Field(default=1, description="该窗口是否启用自动化（1=启用，0=禁用）")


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


class AutomationConfigBase(BaseModel):
    """自动化配置基础模型"""
    enable_automation: int = Field(default=1, ge=0, le=1)
    enable_vision_cache: int = Field(default=1, ge=0, le=1)
    max_retries: int = Field(default=3, ge=1, le=10)
    random_delay_min: int = Field(default=500, ge=100, le=5000)
    random_delay_max: int = Field(default=2000, ge=500, le=10000)
    click_retry_times: int = Field(default=3, ge=1, le=10)
    page_load_timeout: int = Field(default=30000, ge=5000, le=120000)
    next_button_timeout: int = Field(default=15000, ge=5000, le=60000)
    element_stable_duration: int = Field(default=1000, ge=200, le=5000)
    page_stable_max_wait: int = Field(default=15, ge=5, le=60)
    page_stable_duration: int = Field(default=1, ge=1, le=5)
    captcha_threshold: float = Field(default=3.0, ge=1.0, le=10.0)
    intervention_timeout: int = Field(default=600, ge=60, le=3600)
    auto_resume_on_timeout: int = Field(default=0, ge=0, le=1)
    save_original_screenshot: int = Field(default=0, ge=0, le=1)
    enable_click_execution: int = Field(default=1, ge=0, le=1)
    screenshot_quality: int = Field(default=70, ge=10, le=100)
    auto_restart_keywords: str = Field(default="", description="自动重启关键词（用|分隔）")
    max_restart_count: int = Field(default=5, ge=1, le=20)


class AutomationConfigUpdate(BaseModel):
    """更新自动化配置（部分更新）"""
    enable_automation: Optional[int] = Field(default=None, ge=0, le=1)
    enable_vision_cache: Optional[int] = Field(default=None, ge=0, le=1)
    max_retries: Optional[int] = Field(default=None, ge=1, le=10)
    random_delay_min: Optional[int] = Field(default=None, ge=100, le=5000)
    random_delay_max: Optional[int] = Field(default=None, ge=500, le=10000)
    click_retry_times: Optional[int] = Field(default=None, ge=1, le=10)
    page_load_timeout: Optional[int] = Field(default=None, ge=5000, le=120000)
    next_button_timeout: Optional[int] = Field(default=None, ge=5000, le=60000)
    element_stable_duration: Optional[int] = Field(default=None, ge=200, le=5000)
    page_stable_max_wait: Optional[int] = Field(default=None, ge=5, le=60)
    page_stable_duration: Optional[int] = Field(default=None, ge=1, le=5)
    captcha_threshold: Optional[float] = Field(default=None, ge=1.0, le=10.0)
    intervention_timeout: Optional[int] = Field(default=None, ge=60, le=3600)
    auto_resume_on_timeout: Optional[int] = Field(default=None, ge=0, le=1)
    save_original_screenshot: Optional[int] = Field(default=None, ge=0, le=1)
    enable_click_execution: Optional[int] = Field(default=None, ge=0, le=1)
    screenshot_quality: Optional[int] = Field(default=None, ge=10, le=100)
    auto_restart_keywords: Optional[str] = Field(default=None)
    max_restart_count: Optional[int] = Field(default=None, ge=1, le=20)


class AutomationConfigResponse(AutomationConfigBase):
    """自动化配置响应模型"""
    id: int
    task_id: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
