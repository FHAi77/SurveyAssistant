# -*- coding: utf-8 -*-
"""
日志处理模块

作者: zhandi1949@gmail.com wx:fhai7890

提供按天轮转的日志文件存储功能
"""
import logging
import sys
import os
from pathlib import Path
from datetime import datetime
from logging.handlers import TimedRotatingFileHandler

from core.config import settings


def setup_logging():
    """配置日志系统：每天一个文件，存储在 log 目录中"""
    # 创建 log 目录
    log_dir = Path("log")
    log_dir.mkdir(exist_ok=True)
    
    # 获取日志级别
    log_level = getattr(logging, settings.app.log_level, logging.INFO)
    
    # 日志格式
    log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    formatter = logging.Formatter(log_format)
    
    # 清除现有 handlers
    root_logger = logging.getLogger()
    root_logger.handlers = []
    root_logger.setLevel(log_level)
    
    # 创建按天轮转的文件 handler
    # when='midnight' 表示每天午夜轮转
    # interval=1 表示每天
    # backupCount=30 表示保留30天的日志
    log_file = log_dir / "survey_assistant.log"
    file_handler = TimedRotatingFileHandler(
        filename=str(log_file),
        when='midnight',
        interval=1,
        backupCount=30,
        encoding='utf-8'
    )
    file_handler.setLevel(log_level)
    file_handler.setFormatter(formatter)
    
    # 设置文件命名格式：survey_assistant_YYYY-MM-DD.log
    file_handler.suffix = "%Y-%m-%d.log"
    file_handler.namer = lambda name: name.replace(".log.", "_") 
    
    # 添加控制台 handler（用于开发调试）
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(log_level)
    console_handler.setFormatter(formatter)
    
    # 添加到 root logger
    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)
    
    # 记录日志系统启动信息
    logger = logging.getLogger(__name__)
    logger.info(f"日志系统已启动，日志文件存储在: {log_dir.absolute()}")
