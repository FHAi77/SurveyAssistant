# -*- coding: utf-8 -*-
"""
日志 Pydantic 数据模型

作者: zhandi1949@gmail.com wx:fhai7890

定义日志的请求/响应数据结构
"""
from datetime import datetime
from typing import Any, Dict, Optional
from pydantic import BaseModel


class LogEntry(BaseModel):
    """日志条目模型"""
    id: int
    task_id: Optional[int] = None
    browser_id: Optional[int] = None
    level: str
    message: str
    metadata: Optional[Dict[str, Any]] = None
    created_at: datetime


class LogQuery(BaseModel):
    """日志查询参数模型"""
    task_id: Optional[int] = None
    browser_id: Optional[int] = None
    level: Optional[str] = None
    since: Optional[datetime] = None
