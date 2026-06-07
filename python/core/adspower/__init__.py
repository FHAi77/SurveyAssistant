# -*- coding: utf-8 -*-
"""
AdsPower Browser 集成模块

作者: zhandi1949@gmail.com wx:fhai7890

提供 AdsPower Browser API 客户端和浏览器管理器
"""
from core.adspower.client import AdsPowerClient
from core.adspower.manager import AdsPowerManager, adspower_manager, BrowserInstance, parse_proxy_url

__all__ = [
    "AdsPowerClient",
    "AdsPowerManager",
    "adspower_manager",
    "BrowserInstance",
    "parse_proxy_url",
]
