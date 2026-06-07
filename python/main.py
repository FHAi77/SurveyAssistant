# -*- coding: utf-8 -*-
"""
Survey Assistant - AI 问卷调查自动化平台

作者: zhandi1949@gmail.com wx:fhai7890
版本: 0.1.0

FastAPI 主程序入口
"""
import asyncio
import logging
import sys
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

# Windows 控制台编码支持
if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        # 旧版 Python 兼容
        import io
        if sys.stdout.encoding != 'utf-8':
            sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
        if sys.stderr.encoding != 'utf-8':
            sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

from core.config import settings
from core.database import create_tables
from core.adspower.manager import adspower_manager
from core.license import license_client
from api import tasks, browsers, settings as settings_api, license_api, proxies, logs
from core.log_handler import setup_logging

# 配置日志系统（文件存储，每天一个文件）
setup_logging()

logger = logging.getLogger(__name__)

# 支持的国家列表
SUPPORTED_COUNTRIES = [
    {"code": "US", "name": "美国", "flag": "🇺🇸"},
    {"code": "DE", "name": "德国", "flag": "🇩🇪"},
    {"code": "CN", "name": "中国", "flag": "🇨🇳"},
    {"code": "GB", "name": "英国", "flag": "🇬🇧"},
    {"code": "JP", "name": "日本", "flag": "🇯🇵"},
    {"code": "KR", "name": "韩国", "flag": "🇰🇷"},
    {"code": "FR", "name": "法国", "flag": "🇫🇷"},
    {"code": "CA", "name": "加拿大", "flag": "🇨🇦"},
    {"code": "AU", "name": "澳大利亚", "flag": "🇦🇺"},
    {"code": "BR", "name": "巴西", "flag": "🇧🇷"},
    {"code": "IN", "name": "印度", "flag": "🇮🇳"},
    {"code": "IT", "name": "意大利", "flag": "🇮🇹"},
    {"code": "ES", "name": "西班牙", "flag": "🇪🇸"},
    {"code": "MX", "name": "墨西哥", "flag": "🇲🇽"},
    {"code": "NL", "name": "荷兰", "flag": "🇳🇱"},
    {"code": "PL", "name": "波兰", "flag": "🇵🇱"},
    {"code": "SE", "name": "瑞典", "flag": "🇸🇪"},
    {"code": "CH", "name": "瑞士", "flag": "🇨🇭"},
    {"code": "TR", "name": "土耳其", "flag": "🇹🇷"},
    {"code": "RU", "name": "俄罗斯", "flag": "🇷🇺"},
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理器 - 处理启动和关闭事件"""
    # 启动时初始化
    logger.info("正在启动 Survey Assistant...")

    # 初始化数据库
    await create_tables()
    logger.info("数据库初始化完成")

    # 检查授权状态
    if settings.license.auto_verify_on_startup:
        logger.info("正在检查授权状态...")
        try:
            status = license_client.get_status()
            if status.get("valid"):
                logger.info(f"授权有效 - 类型: {status.get('type', 'unknown')}, 过期时间: {status.get('expire_at', 'unknown')}")
            else:
                reason = status.get("reason", "unknown")
                logger.warning(f"授权无效 - 原因: {reason}")
                if reason == "NOT_ACTIVATED":
                    logger.warning("系统尚未激活，请先使用授权码激活")
                elif reason == "EXPIRED":
                    logger.warning("授权已过期，请续期")
        except Exception as e:
            logger.warning(f"授权检查失败: {e}")

    # 检查 AdsPower Browser 连接状态
    try:
        if await adspower_manager.health_check():
            logger.info("AdsPower Browser 已连接")
        else:
            logger.warning("AdsPower Browser 未连接，请启动 AdsPower Browser")
    except Exception as e:
        logger.warning(f"连接 AdsPower Browser 失败: {e}")

    yield

    # 关闭时清理资源
    logger.info("正在关闭 Survey Assistant...")
    await adspower_manager.close()


# 创建 FastAPI 应用实例
app = FastAPI(
    title="Survey Assistant API",
    description="AI 问卷调查自动化平台 API",
    version="0.1.0",
    lifespan=lifespan
)


# 全局异常处理器
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """全局异常处理器 - 记录完整错误信息"""
    import traceback
    error_type = type(exc).__name__
    error_msg = str(exc)
    error_tb = traceback.format_exc()

    logger.error(f"API 异常 [{error_type}]: {error_msg}\n{error_tb}")

    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": error_type,
            "detail": error_msg,
            "traceback": error_tb
        }
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """请求验证异常处理器"""
    import traceback
    errors = exc.errors()
    error_msg = "; ".join([f"{e['loc']}: {e['msg']}" for e in errors])

    logger.error(f"验证异常: {error_msg}\n{traceback.format_exc()}")

    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "error": "ValidationError",
            "detail": error_msg,
            "errors": errors
        }
    )


@app.post("/api/v1/test-error")
async def test_error():
    """测试错误处理"""
    raise ValueError("这是一条测试错误，用于验证错误处理是否正常工作")


# 添加 CORS 中间件，允许跨域请求
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 注册路由
app.include_router(tasks.router, prefix="/api/v1")
app.include_router(browsers.router, prefix="/api/v1")
app.include_router(settings_api.router, prefix="/api/v1")
app.include_router(license_api.router, prefix="/api/v1")
app.include_router(proxies.router, prefix="/api/v1")
app.include_router(logs.router, prefix="/api/v1")


@app.get("/api/v1/health")
async def health_check():
    """健康检查端点 - 检查服务状态"""
    adspower_status = False
    try:
        adspower_status = await adspower_manager.health_check()
    except Exception:
        pass

    # 检查授权状态
    license_status = {"activated": False, "valid": False}
    try:
        license_info = license_client.get_license_info()
        license_status = {
            "activated": license_info["is_activated"],
            "valid": not license_info["is_expired"] if license_info["expire_at"] else False,
            "type": license_info["license_type"],
            "expire_at": license_info["expire_at"],
            "days_remaining": license_info["days_remaining"]
        }
    except Exception:
        pass

    return {
        "success": True,
        "data": {
            "status": "healthy",
            "adspower_connected": adspower_status,
            "database": "ok",
            "license": license_status
        }
    }


@app.get("/api/v1/countries")
async def get_countries():
    """获取支持的国家列表"""
    return {
        "success": True,
        "data": SUPPORTED_COUNTRIES
    }


@app.get("/")
async def root():
    """根路径 - 服务信息"""
    return {
        "message": "Survey Assistant API",
        "version": "0.1.0",
        "docs": "/docs"
    }


if __name__ == "__main__":
    import uvicorn
    # 生产模式：禁用 reload 以加快启动速度
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=settings.app.http_port,
        reload=False,
        access_log=False,
        log_level="warning"
    )
