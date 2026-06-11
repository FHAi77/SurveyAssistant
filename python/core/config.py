# -*- coding: utf-8 -*-
"""
应用配置管理模块

作者: zhandi1949@gmail.com wx:fhai7890

负责加载和管理应用程序的所有配置项
"""
from pathlib import Path
from typing import List, Optional
from pydantic import BaseModel, Field


class ProxyCountry(BaseModel):
    """单个国家的代理配置"""
    code: str
    protocol: str = "socks5"
    host: str = ""
    port: int = 0
    username: Optional[str] = None
    password: Optional[str] = None


class ProxyConfig(BaseModel):
    """代理配置"""
    enabled: bool = True
    timeout: int = 30
    retry_times: int = 3
    countries: List[ProxyCountry] = Field(default_factory=list)


class AdsPowerConfig(BaseModel):
    """AdsPower Browser 浏览器配置"""
    api_url: str = "http://localhost:50325"
    api_key: str = ""          # 分组密钥，不填则不使用认证
    max_profiles: int = 20
    launch_timeout: int = 120


class VLMConfig(BaseModel):
    """VLM (视觉语言模型) 配置"""
    provider: str = "aliyun"
    api_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    api_key: str = ""
    model: str = "qwen3.5-plus"
    timeout: int = 60


class LLMConfig(BaseModel):
    """LLM (大语言模型) 配置 - 用于画像生成"""
    provider: str = "aliyun"
    api_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    api_key: str = ""
    model: str = "deepseek-v3.2"
    timeout: int = 30


class AppConfig(BaseModel):
    """应用程序基础配置"""
    http_port: int = 7898
    log_level: str = "INFO"
    max_concurrent_browsers: int = 5
    browser_launch_delay: int = 2


class DatabaseConfig(BaseModel):
    """数据库配置"""
    path: str = "data/survey_assistant.db"


class LicenseConfig(BaseModel):
    """授权验证配置"""
    server_url: str = "https://license.fhai777.top"
    software_name: str = "SQIA"  # 必须与授权服务器支持的软件名称一致
    offline_grace_hours: int = 24
    auto_verify_on_startup: bool = True


class UpstreamProxyConfig(BaseModel):
    """上游代理配置 - 系统级第一层代理（用于连接外网/提供商代理）"""
    enabled: bool = False
    protocol: str = "socks5"
    host: str = "127.0.0.1"
    port: int = 1080
    username: Optional[str] = None
    password: Optional[str] = None


class Settings(BaseModel):
    """主配置容器"""
    adspower: AdsPowerConfig = Field(default_factory=AdsPowerConfig)
    vlm: VLMConfig = Field(default_factory=VLMConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    app: AppConfig = Field(default_factory=AppConfig)
    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    proxy: ProxyConfig = Field(default_factory=ProxyConfig)
    license: LicenseConfig = Field(default_factory=LicenseConfig)
    upstream_proxy: UpstreamProxyConfig = Field(default_factory=UpstreamProxyConfig)


# 全局配置实例
settings = Settings()
