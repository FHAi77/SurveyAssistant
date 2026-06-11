# -*- coding: utf-8 -*-
"""
代理桥接模块

提供双层代理功能支持：
  - 系统级第一层代理配置
  - 任务级第二层代理配置
  - TaskProxyBridge: 为每个任务创建独立的桥接代理
"""

from .bridge_proxy import (
    DoubleProxyClient,
    TaskProxyBridge,
    get_first_layer_config,
    test_first_layer_connection,
    test_double_proxy_connection,
)

__all__ = [
    "DoubleProxyClient",
    "TaskProxyBridge",
    "get_first_layer_config",
    "test_first_layer_connection",
    "test_double_proxy_connection",
]