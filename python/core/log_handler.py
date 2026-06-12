# -*- coding: utf-8 -*-
"""
日志处理模块

作者: zhandi1949@gmail.com wx:fhai7890

- 基于 loguru 实现，支持彩色控制台输出 + 按天轮转文件
- 错误/警告自动附加完整 traceback
- 按模块分级控制，可关闭噪音模块（健康检查轮询等）
"""
import sys
import traceback as tb_mod
from pathlib import Path
from datetime import datetime, time
from logging import Filter

# 必须在导入 logger 前完成配置
from loguru import logger

from core.config import settings


def _get_log_dir() -> Path:
    """获取日志目录路径（支持开发和打包模式）
    
    打包模式：日志放在 exe 所在目录（安装目录）下的 log 文件夹
    开发模式：日志放在项目根目录下的 log 文件夹
    """
    if getattr(sys, "frozen", False):
        # 打包模式：exe 所在目录（安装目录）
        base_dir = Path(sys.executable).parent
    else:
        # 开发模式：项目根目录
        base_dir = Path.cwd()

    log_dir = base_dir / "log"
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir


def _health_check_filter(record: dict) -> bool:
    """过滤健康检查轮询日志。
    AdsPower 的 /status 轮询每 30s 一次，INFO 级别，对调试无意义。
    """
    HEALTH_PATTERNS = (
        "GET /status",
        "status",
    )
    name = record.get("name", "")
    msg = record.get("message", "")
    if name and "adspower" in name:
        if any(p in msg for p in HEALTH_PATTERNS):
            if "响应" not in msg and "response" not in msg.lower():
                return False
    return True


def setup_logging():
    """
    配置日志系统：

    - 控制台：彩色输出，WARNING 及以上显示
    - 文件：WARNING 及以上，每天一个，记录错误详情
    - 错误文件：ERROR 及以上，写入 log/error.log（始终保留，便于查错）
    """
    # 清除 loguru 默认 handler（避免重复）
    logger.remove()

    log_dir = _get_log_dir()
    log_level = settings.app.log_level.upper() if hasattr(settings.app, "log_level") else "WARNING"

    # ── 时间格式 ────────────────────────────────────────────────────────────
    time_fmt = "%Y-%m-%d %H:%M:%S"

    # ── 控制台 handler：WARNING 及以上，彩色输出 ──────────────────────────────
    console_fmt = (
        "<green>{time:YYYY-MM-DD HH:mm:ss}</green> "
        "<level>{level: <8}</level> "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> "
        "<level>{message}</level>"
    )
    logger.add(
        sys.stderr,
        level="WARNING",          # 仅显示 WARNING 及以上
        format=console_fmt,
        colorize=True,
        backtrace=True,
        diagnose=False,
    )

    # ── 常规日志文件：WARNING 及以上，简洁格式 ───────────────────────────────
    log_file = log_dir / "survey_assistant.log"
    file_fmt = (
        "{time:" + time_fmt + "} "
        "{level: <8} "
        "{name}:{function}:{line} "
        "{message}"
    )
    logger.add(
        str(log_file),
        level="WARNING",          # 仅记录 WARNING 及以上
        format=file_fmt,
        colorize=False,
        rotation=time(0, 0, 0),
        retention=30,
        compression="zip",
        encoding="utf-8",
        enqueue=True,            # 多进程安全
        filter=_health_check_filter,
    )

    # ── 错误专用日志文件：ERROR 及以上，附加完整 traceback ──────────────────
    error_file = log_dir / "error.log"
    error_fmt = (
        "{time:" + time_fmt + "} "
        "<red>{level: <8}</red> "
        "{name}:{function}:{line}\n"
        "{message}\n"
        "{exception}"
    )
    logger.add(
        str(error_file),
        level="ERROR",
        format=error_fmt,
        colorize=False,
        rotation=time(0, 0, 0),
        retention=90,
        encoding="utf-8",
        enqueue=True,
        backtrace=True,
        diagnose=True,           # 显示变量值
    )

    logger.info(f"日志系统已启动 | 级别:{log_level} | 文件:{log_dir.absolute()}")


# ── 对外统一的日志装饰器 ─────────────────────────────────────────────────────

def log_api_request(endpoint: str, method: str = "GET"):
    """装饰器：自动记录 API 请求的输入输出（用于 view 层）"""
    import functools

    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            logger.info(f"[API] {method} {endpoint}")
            try:
                result = func(*args, **kwargs)
                logger.info(f"[API OK] {method} {endpoint}")
                return result
            except Exception as e:
                logger.error(
                    f"[API ERR] {method} {endpoint} | {type(e).__name__}: {e}\n"
                    + tb_mod.format_exc()
                )
                raise
        return wrapper
    return decorator


# ── 全局 traceback 工具函数 ──────────────────────────────────────────────────

def format_exception(exc: Exception) -> str:
    """格式化异常为可读字符串（包含 traceback）"""
    return f"{type(exc).__name__}: {exc}\n{tb_mod.format_exc()}"


def log_error(module: str, msg: str, exc: Exception | None = None):
    """
    统一错误记录：
    - 有 exc 时附加完整 traceback
    - 无 exc 时仅记录消息
    """
    if exc:
        logger.opt(depth=2).error(
            f"[{module}] {msg} | {type(exc).__name__}: {exc}\n{tb_mod.format_exc()}"
        )
    else:
        logger.error(f"[{module}] {msg}")


def log_warn(module: str, msg: str):
    logger.warning(f"[{module}] {msg}")


def log_info(module: str, msg: str):
    logger.info(f"[{module}] {msg}")


def log_debug(module: str, msg: str):
    logger.debug(f"[{module}] {msg}")
