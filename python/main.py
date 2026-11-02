# -*- coding: utf-8 -*-
"""
Survey Assistant - AI 问卷调查自动化平台

作者: zhandi1949@gmail.com wx:fhai7890
版本: 0.1.0

FastAPI 主程序入口
"""
import asyncio
import json
import os
import signal
import subprocess
import sys
from pathlib import Path
from contextlib import asynccontextmanager

import aiosqlite

# PyInstaller 冻结环境：将 _internal/python 加入 sys.path，使 bundled 模块可被导入
if getattr(sys, 'frozen', False):
    _internal = getattr(sys, '_MEIPASS', None) or os.path.dirname(sys.executable)
    _bundled_python = os.path.join(_internal, 'python')
    if _bundled_python not in sys.path:
        sys.path.insert(0, _bundled_python)
    # 内部 data/ 目录（bundle 时打包的只读资源）
    _bundled_data = os.path.join(_internal, 'data')
    if os.path.isdir(_bundled_data):
        os.makedirs(_bundled_data, exist_ok=True)
else:
    _bundled_data = None

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

# Windows 控制台编码支持（sys.stdout 可能为 None，如 PyInstaller 打包模式）
if sys.platform == 'win32' and sys.stdout is not None and sys.stderr is not None:
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass
else:
    # PyInstaller 打包模式或 stdout 已为 None，跳过重新配置
    pass

from core.config import settings
from core.database import create_tables, db_path
from core.engine.database_migration import migrate as sa_migrate
from core.adspower.manager import adspower_manager
from core.license import license_client
from api import tasks, browsers, settings as settings_api, license_api, proxies, logs, personas
from api import automation, vision, human, automation_config
from core.log_handler import logger, setup_logging

setup_logging()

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
    await sa_migrate()
    logger.info("数据库初始化完成")

    # 后端重启后，内存中的引擎线程已丢失，重置浏览器自动化状态避免僵尸状态
    try:
        async with aiosqlite.connect(db_path) as db:
            await db.execute("PRAGMA journal_mode=WAL")
            await db.execute("PRAGMA busy_timeout=10000")
            await db.execute(
                "UPDATE browsers SET automation_status = 'idle', current_state = '' "
                "WHERE automation_status IN ('running', 'paused', 'waiting_human', 'stopping')"
            )
            await db.commit()
        logger.info("已重置浏览器自动化状态")
    except Exception as e:
        logger.warning(f"重置浏览器自动化状态失败: {e}")

    # 从数据库加载配置到全局 settings 对象
    await _load_settings_to_global()

    # 后端重启后恢复 keep_running=1 的窗口自动维持
    try:
        from core.engine.window_keeper import window_keeper
        await window_keeper.restore_all()
    except Exception as e:
        logger.warning(f"恢复窗口自动维持失败: {e}")

    # 启动重启关键词巡检
    try:
        from core.engine.restart_watcher import restart_watcher
        await restart_watcher.start()
    except Exception as e:
        logger.warning(f"启动重启关键词巡检失败: {e}")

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

    yield

    # 关闭时清理资源
    logger.info("正在关闭 Survey Assistant...")
    from core.engine.restart_watcher import restart_watcher
    await restart_watcher.shutdown()
    from core.engine.window_keeper import window_keeper
    await window_keeper.shutdown()
    from core.adspower.client import shutdown_default_client
    await shutdown_default_client()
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
    error_type = type(exc).__name__
    error_msg = str(exc)
    # 使用 logger.exception 自动附加完整 traceback
    logger.exception(f"API 异常 [{error_type}] {request.method} {request.url.path} | {error_msg}")

    import traceback
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": error_type,
            "detail": error_msg,
            "traceback": traceback.format_exc()
        }
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """请求验证异常处理器"""
    errors = exc.errors()
    error_msg = "; ".join([f"{e['loc']}: {e['msg']}" for e in errors])
    logger.warning(f"验证异常 {request.method} {request.url.path} | {error_msg}")

    import traceback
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
app.include_router(automation.router, prefix="/api/v1")
app.include_router(vision.router, prefix="/api/v1")
app.include_router(human.router, prefix="/api/v1")
app.include_router(personas.router, prefix="/api/v1")
app.include_router(automation_config.router, prefix="/api/v1")


@app.get("/api/v1/health")
async def health_check():
    """健康检查端点 - 检查服务状态"""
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
            "database": "ok",
            "license": license_status
        }
    }


def _kill_port_processes(port: int):
    """强制终止占用指定端口的所有进程（Windows）。"""
    try:
        if sys.platform == "win32":
            # 先获取端口占用情况
            result = subprocess.run(
                ["powershell", "-Command",
                 f"(Get-NetTCPConnection -LocalPort {port} -ErrorAction SilentlyContinue).OwningProcess | ForEach-Object {{ $_.ToString() }}"],
                capture_output=True, text=True, timeout=10
            )
            pids = [line.strip() for line in result.stdout.strip().split("\n") if line.strip().isdigit()]
            for pid in pids:
                try:
                    subprocess.run(["taskkill", "/F", "/PID", pid],
                                   capture_output=True, timeout=10)
                    logger.info(f"[Restart] 已终止 PID={pid}")
                except Exception:
                    pass
            # 额外尝试用 netstat + findstr 方案兜底
            if not pids:
                result2 = subprocess.run(
                    ["netstat", "-ano"],
                    capture_output=True, text=True, timeout=10
                )
                for line in result2.stdout.split("\n"):
                    if f":{port}" in line and "LISTENING" in line:
                        parts = line.split()
                        if parts and parts[-1].strip().isdigit():
                            pid = parts[-1].strip()
                            try:
                                subprocess.run(["taskkill", "/F", "/PID", pid],
                                               capture_output=True, timeout=10)
                                logger.info(f"[Restart] 已终止 PID={pid} (netstat 方式)")
                            except Exception:
                                pass
        else:
            # Unix: fuser
            subprocess.run(["fuser", "-k", f"{port}/tcp"],
                           capture_output=True, timeout=10)
    except Exception as e:
        logger.warning(f"[Restart] 清理端口 {port} 时出错: {e}")


@app.post("/api/v1/restart")
async def restart_backend():
    """
    重启后端服务。

    流程：优雅关闭 AdsPower 连接 → 返回 HTTP 200 → 延迟 0.5s 发 SIGTERM 退出。
    Electron 感知到进程退出后，自动重新启动后端。
    """
    logger.warning("[Restart] 收到重启请求，正在重启后端服务...")

    # 优雅关闭 AdsPower 连接
    try:
        from core.adspower.client import shutdown_default_client
        await shutdown_default_client()
        await adspower_manager.close()
    except Exception as e:
        logger.warning(f"[Restart] 资源清理时出错: {e}")

    # 先返回 HTTP 200，确保前端收到响应
    import json
    from starlette.responses import Response
    response_data = json.dumps({"success": True, "message": "后端即将重启"})
    logger.info("[Restart] HTTP 响应已发送，后端进程即将退出")

    # 延迟发 SIGTERM，确保 HTTP 响应已发送给客户端
    def delayed_exit():
        import time
        time.sleep(0.5)
        os.kill(os.getpid(), signal.SIGTERM)

    import threading
    threading.Thread(target=delayed_exit, daemon=True).start()

    return Response(
        content=response_data,
        status_code=200,
        media_type="application/json"
    )


@app.get("/api/v1/countries")
async def get_countries():
    """获取支持的国家列表"""
    return {
        "success": True,
        "data": SUPPORTED_COUNTRIES
    }


async def _load_settings_to_global():
    """从数据库加载配置到全局 settings 对象"""
    try:
        from core.database import _get_db_path
        db_path = _get_db_path()

        async with aiosqlite.connect(db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT key, value FROM app_settings")
            rows = await cursor.fetchall()

            for row in rows:
                try:
                    value = json.loads(row["value"])
                    key = row["key"]

                    # 特殊处理 VLM 和 LLM 配置（使用 Pydantic 模型）
                    if key == "vlm":
                        from core.config import VLMConfig
                        settings.vlm = VLMConfig(**value)
                    elif key == "llm":
                        from core.config import LLMConfig
                        settings.llm = LLMConfig(**value)
                    else:
                        setattr(settings, key, value)

                except (json.JSONDecodeError, AttributeError, Exception) as e:
                    logger.debug(f"跳过配置 {row['key']}: {e}")

        logger.info("全局配置已从数据库加载")
        logger.info(f"VLM API Key: {'已配置' if settings.vlm.api_key else '未配置'}")
        logger.info(f"LLM API Key: {'已配置' if settings.llm.api_key else '未配置'}")
    except Exception as e:
        logger.warning(f"加载全局配置失败: {e}")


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
    # 使用直接app对象而非字符串，以支持PyInstaller打包
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=settings.app.http_port,
        reload=False,
        access_log=False,
        log_level="warning"
    )
