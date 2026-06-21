# -*- coding: utf-8 -*-
"""
SQLAlchemy ORM 数据模型定义

作者: zhandi1949@gmail.com wx:fhai7890

定义数据库表结构和关系
"""
from datetime import datetime
from typing import Optional
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship

from core.database import Base


class Task(Base):
    """任务数据模型"""
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    url = Column(Text, nullable=False)
    count = Column(Integer, nullable=False, default=1)
    country = Column(String(10), nullable=False)
    profile_id = Column(Integer, nullable=True)
    proxy_id = Column(Integer, nullable=True)
    os_type = Column(String(50), nullable=False, default="")
    task_prompt = Column(Text, nullable=False, default="")
    auto_stop_keywords = Column(Text, nullable=False, default="")
    enable_automation = Column(Integer, nullable=False, default=1)
    enable_vision_cache = Column(Integer, nullable=False, default=1)
    status = Column(String(20), nullable=False, default="pending")
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    browsers = relationship("Browser", back_populates="task")


class Profile(Base):
    """用户画像数据模型"""
    __tablename__ = "profiles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), nullable=False, unique=True)
    country = Column(String(10), nullable=False)
    language = Column(String(20), nullable=False, default="en-US")
    timezone = Column(String(50), nullable=True)
    traits = Column(Text, nullable=False, default="{}")
    is_active = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Browser(Base):
    """浏览器实例数据模型"""
    __tablename__ = "browsers"

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=False)
    profile_uuid = Column(String(100), nullable=True)
    debug_port = Column(Integer, nullable=True)
    ws_endpoint = Column(String(500), nullable=True)
    status = Column(String(20), nullable=False, default="created")
    country = Column(String(10), nullable=True)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime, nullable=True)
    closed_at = Column(DateTime, nullable=True)
    # 二期新增字段
    slot_id = Column(String(100), nullable=True)
    session_id = Column(String(100), nullable=True)
    automation_status = Column(String(20), nullable=False, default="idle")
    current_state = Column(String(50), nullable=True)
    human_intervention_count = Column(Integer, nullable=False, default=0)
    automation_enabled = Column(Integer, nullable=False, default=1)
    # 全局单浏览器模式快照字段
    provider = Column(String(50), nullable=True)
    proxy_snapshot = Column(Text, nullable=True)
    fingerprint_snapshot = Column(Text, nullable=True)
    provider_response = Column(Text, nullable=True)
    provider_config_snapshot = Column(Text, nullable=True)

    task = relationship("Task", back_populates="browsers")


class Proxy(Base):
    """代理配置数据模型"""
    __tablename__ = "proxies"

    id = Column(Integer, primary_key=True, autoincrement=True)
    country = Column(String(10), nullable=False)
    protocol = Column(String(10), nullable=False, default="socks5")
    host = Column(String(200), nullable=False)
    port = Column(Integer, nullable=False)
    username = Column(String(200), nullable=True)
    password = Column(String(200), nullable=True)
    is_active = Column(Integer, default=1)
    fail_count = Column(Integer, default=0)
    last_used_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Log(Base):
    """日志条目数据模型"""
    __tablename__ = "logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(Integer, nullable=True)
    browser_id = Column(Integer, nullable=True)
    level = Column(String(10), nullable=False)
    message = Column(Text, nullable=False)
    metadata = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class TaskAutomationConfig(Base):
    """任务自动化配置数据模型"""
    __tablename__ = "task_automation_configs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(Integer, ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, unique=True)
    enable_automation = Column(Integer, nullable=False, default=1)
    enable_vision_cache = Column(Integer, nullable=False, default=1)
    max_retries = Column(Integer, nullable=False, default=3)
    random_delay_min = Column(Integer, nullable=False, default=500)
    random_delay_max = Column(Integer, nullable=False, default=2000)
    click_retry_times = Column(Integer, nullable=False, default=3)
    page_load_timeout = Column(Integer, nullable=False, default=30000)
    next_button_timeout = Column(Integer, nullable=False, default=15000)
    element_stable_duration = Column(Integer, nullable=False, default=1000)
    page_stable_max_wait = Column(Integer, nullable=False, default=15)
    page_stable_duration = Column(Integer, nullable=False, default=1)
    captcha_threshold = Column(Float, nullable=False, default=3.0)
    intervention_timeout = Column(Integer, nullable=False, default=600)
    auto_resume_on_timeout = Column(Integer, nullable=False, default=0)
    save_original_screenshot = Column(Integer, nullable=False, default=0)
    enable_click_execution = Column(Integer, nullable=False, default=1)
    screenshot_quality = Column(Integer, nullable=False, default=70)
    auto_restart_keywords = Column(Text, nullable=False, default="")
    max_restart_count = Column(Integer, nullable=False, default=5)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class License(Base):
    """授权信息数据模型"""
    __tablename__ = "licenses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    machine_id = Column(String(32), nullable=False, unique=True)
    license_key = Column(String(128), nullable=True)
    token = Column(String(256), nullable=True)
    license_type = Column(String(20), nullable=True)
    expire_at = Column(DateTime, nullable=True)
    is_activated = Column(Integer, default=0)
    last_verify_at = Column(DateTime, nullable=True)
    last_verify_status = Column(String(20), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
