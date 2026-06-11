# -*- coding: utf-8 -*-
"""
授权客户端模块

作者: zhandi1949@gmail.com wx:fhai7890

与授权服务器通信，处理激活、验证和状态查询
"""
import hashlib
import os
import platform
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional, Dict, Any
import json

import httpx

from core.config import settings


def _get_data_dir() -> Path:
    """获取数据目录路径（支持开发和打包模式）"""
    # 检测是否在PyInstaller打包环境中
    if getattr(sys, 'frozen', False):
        # 打包模式：优先使用用户数据目录（Program Files 等只读）
        # 确保目录存在
        appdata = os.environ.get('LOCALAPPDATA') or os.environ.get('APPDATA')
        if appdata:
            base_dir = Path(appdata) / 'SurveyAssistant'
        else:
            base_dir = Path(sys.executable).parent.parent
    else:
        # 开发模式：使用当前工作目录
        base_dir = Path.cwd()

    data_dir = base_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


class LicenseClient:
    """授权客户端"""

    def __init__(self):
        self._server_url: str = settings.license.server_url
        self._software_name: str = settings.license.software_name
        self._offline_grace_hours: int = settings.license.offline_grace_hours
        self._token: Optional[str] = None
        self._expire_at: Optional[datetime] = None
        self._license_type: Optional[str] = None
        self._machine_id: str = self._get_machine_id()
        self._data_dir: Path = _get_data_dir()
        self._local_db_path: Path = self._data_dir / "license.json"
        self._local_license: Dict[str, Any] = {}
        self._load_local_license()

    @property
    def machine_id(self) -> str:
        """获取机器码"""
        return self._machine_id

    @property
    def token(self) -> Optional[str]:
        """获取当前 token"""
        return self._token

    @property
    def is_activated(self) -> bool:
        """检查是否已激活"""
        return self._token is not None

    def _get_machine_id(self) -> str:
        """生成机器唯一标识码"""
        system = platform.system()

        serial_candidates = []

        if system == "Windows":
            try:
                result = subprocess.run(
                    ['powershell', '-Command',
                     "(Get-WmiObject Win32_BaseBoard | Select-Object -First 1).SerialNumber"],
                    capture_output=True, text=True, timeout=5
                )
                serial = result.stdout.strip()
                if serial and len(serial) > 5 and serial != "To be filled by O.E.M.":
                    serial_candidates.append(serial)
            except Exception:
                pass

            try:
                result = subprocess.run(
                    ['powershell', '-Command',
                     "(Get-WmiObject Win32_DiskDrive | Select-Object -First 1).SerialNumber"],
                    capture_output=True, text=True, timeout=5
                )
                serial = result.stdout.strip()
                if serial and len(serial) > 5:
                    serial_candidates.append(serial)
            except Exception:
                pass

            try:
                result = subprocess.run(
                    ['powershell', '-Command',
                     "(Get-WmiObject Win32_Processor | Select-Object -First 1).ProcessorId"],
                    capture_output=True, text=True, timeout=5
                )
                serial = result.stdout.strip()
                if serial:
                    serial_candidates.append(serial)
            except Exception:
                pass

        elif system == "Linux":
            try:
                with open('/etc/machine-id', 'r') as f:
                    serial = f.read().strip()
                    if serial:
                        serial_candidates.append(serial)
            except Exception:
                pass

            try:
                result = subprocess.run(
                    ['cat', '/sys/class/dmi/id/product_uuid'],
                    capture_output=True, text=True, timeout=5
                )
                serial = result.stdout.strip()
                if serial:
                    serial_candidates.append(serial)
            except Exception:
                pass

        elif system == "Darwin":
            try:
                result = subprocess.run(
                    ['system_profiler', 'SPHardwareDataType'],
                    capture_output=True, text=True, timeout=5
                )
                output = result.stdout
                for line in output.split('\n'):
                    if 'Serial Number' in line:
                        serial = line.split(':')[-1].strip()
                        if serial:
                            serial_candidates.append(serial)
                        break
            except Exception:
                pass

        try:
            import uuid
            mac = uuid.getnode()
            if mac:
                serial_candidates.append(f"{mac:012x}")
        except Exception:
            pass

        if serial_candidates:
            combined = "|".join(serial_candidates)
            return hashlib.sha256(combined.encode()).hexdigest()[:16].upper()

        return "UNKNOWN"

    def _load_local_license(self):
        """从本地加载授权信息"""
        try:
            if self._local_db_path.exists():
                with open(self._local_db_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._token = data.get('token')
                    expire_str = data.get('expire_at')
                    if expire_str:
                        try:
                            # 解析过期时间，统一转换为北京时间
                            self._expire_at = self._parse_expire_time(expire_str)
                        except Exception:
                            self._expire_at = None
                    self._license_type = data.get('license_type')
                    self._local_license = data
        except Exception:
            self._token = None
            self._expire_at = None
            self._license_type = None
            self._local_license = {}

    def _parse_expire_time(self, expire_str: str) -> Optional[datetime]:
        """解析过期时间字符串，确保使用正确的时区"""
        if not expire_str:
            return None
        
        beijing_tz = timezone(timedelta(hours=8))
        
        # 如果已经是 ISO 格式带时区
        if 'T' in expire_str or '+' in expire_str or expire_str.endswith('Z'):
            try:
                dt = datetime.fromisoformat(expire_str.replace('Z', '+00:00'))
                return dt.astimezone(beijing_tz)
            except ValueError:
                pass
        
        # 如果是 "YYYY-MM-DD HH:mm:ss" 格式（无时区），直接作为北京时间
        if ' ' in expire_str and '-' in expire_str:
            try:
                parts = expire_str.split(' ')
                date_part = parts[0]
                time_part = parts[1] if len(parts) > 1 else '00:00:00'
                y, m, d = date_part.split('-')
                hh, mm, ss = time_part.split(':')
                return datetime(int(y), int(m), int(d), int(hh), int(mm), int(ss), tzinfo=beijing_tz)
            except ValueError:
                pass
        
        # 如果是 Unix 时间戳
        try:
            return datetime.fromtimestamp(float(expire_str), tz=beijing_tz)
        except ValueError:
            pass
        
        return None

    def _save_local_license(self):
        """保存授权信息到本地"""
        try:
            self._local_db_path.parent.mkdir(parents=True, exist_ok=True)
            data = {
                'token': self._token,
                'expire_at': self._expire_at.isoformat() if self._expire_at else None,
                'license_type': self._license_type,
                'machine_id': self._machine_id,
                'saved_at': datetime.now().isoformat()
            }
            with open(self._local_db_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"保存授权信息失败: {e}")

    async def _post_async(self, endpoint: str, data: Dict[str, Any], timeout: float = 30.0) -> Dict[str, Any]:
        """异步 POST 请求"""
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                f"{self._server_url}{endpoint}",
                json=data
            )
            response.raise_for_status()
            return response.json()

    def activate(self, license_key: str, client_version: str = "1.0.0") -> Dict[str, Any]:
        """同步方式激活授权（保持向后兼容）"""
        from loguru import logger
        _logger = logger
        import asyncio
        try:
            loop = asyncio.get_running_loop()
            # 在已有事件循环中创建任务
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(
                    self._activate_sync,
                    license_key, client_version
                )
                result = future.result()
                _logger.info(f"[activate wrapper] result={result}")
                return result
        except RuntimeError as e:
            # 没有运行中的事件循环，直接同步执行
            _logger.info(f"[activate wrapper] 无事件循环，直接同步执行: {e}")
            result = self._activate_sync(license_key, client_version)
            _logger.info(f"[activate wrapper] result={result}")
            return result
        except Exception as e:
            _logger.error(f"[activate wrapper] 异常: {type(e).__name__}: {e}")
            return {"success": False, "error": f"WRAPPER_ERROR: {str(e)}"}

    def _activate_sync(self, license_key: str, client_version: str) -> Dict[str, Any]:
        """同步激活实现"""
        from loguru import logger
        _logger = logger
        try:
            _logger.info(f"[激活调试] 数据目录: {self._data_dir}")
            _logger.info(f"[激活调试] 授权文件路径: {self._local_db_path}")
            _logger.info(f"[激活调试] 是否打包模式: {getattr(sys, 'frozen', False)}")
            _logger.info(f"[激活调试] sys.executable: {sys.executable}")
            _logger.info(f"[激活调试] 当前工作目录: {Path.cwd()}")

            request_data = {
                "license_key": license_key.strip(),
                "machine_id": self._machine_id,
                "software_name": self._software_name,
                "client_version": client_version
            }
            _logger.info(f"[激活请求] server={self._server_url} machine_id={self._machine_id}")

            resp = httpx.post(
                f"{self._server_url}/api/license/activate",
                json=request_data,
                timeout=30.0
            )

            _logger.info(f"[激活响应] status={resp.status_code} body={resp.text}")

            data = resp.json()

            if data.get("success"):
                self._token = data["token"]
                expire_str = data["expire_at"]
                self._expire_at = self._parse_expire_time(expire_str)
                self._license_type = data.get("license_type")
                self._save_local_license()

            return data
        except httpx.TimeoutException:
            _logger.error("[激活异常] TIMEOUT")
            return {"success": False, "error": "TIMEOUT", "http_status": None, "server_response": None}
        except httpx.ConnectError as e:
            _logger.error(f"[激活异常] CONNECTION_ERROR: {e}")
            return {"success": False, "error": "CONNECTION_ERROR", "http_status": None, "server_response": None}
        except httpx.HTTPStatusError as e:
            raw_body = e.response.text
            _logger.error(f"[激活异常] HTTP_ERROR status={e.response.status_code} body={raw_body}")
            try:
                body_json = e.response.json()
                return {
                    "success": False,
                    "error": body_json.get("error", f"HTTP_{e.response.status_code}"),
                    "error_detail": body_json.get("detail") or body_json.get("message") or raw_body,
                    "http_status": e.response.status_code,
                    "server_response": body_json
                }
            except Exception:
                return {
                    "success": False,
                    "error": f"HTTP_{e.response.status_code}",
                    "error_detail": raw_body,
                    "http_status": e.response.status_code,
                    "server_response": raw_body
                }
        except Exception as e:
            _logger.error(f"[激活异常] {type(e).__name__}: {e}")
            return {"success": False, "error": f"CLIENT_ERROR: {str(e)}", "http_status": None, "server_response": None}

    def verify(self) -> Dict[str, Any]:
        """验证授权有效性"""
        if not self._token:
            return {"valid": False, "error": "NOT_ACTIVATED"}

        try:
            resp = httpx.post(
                f"{self._server_url}/api/license/verify",
                json={"token": self._token},
                timeout=15.0
            )
            data = resp.json()

            if data.get("valid") and data.get("expire_at"):
                self._expire_at = self._parse_expire_time(data["expire_at"])
                self._save_local_license()

            return data
        except httpx.TimeoutException:
            if self._expire_at:
                grace_period = timedelta(hours=self._offline_grace_hours)
                if datetime.now().astimezone() < self._expire_at + grace_period:
                    return {
                        "valid": True,
                        "offline": True,
                        "expire_at": self._expire_at.isoformat(),
                        "license_type": self._license_type
                    }
            return {"valid": False, "error": "NETWORK_ERROR"}
        except Exception as e:
            return {"valid": False, "error": f"CLIENT_ERROR: {str(e)}"}

    def get_status(self) -> Dict[str, Any]:
        """获取授权状态"""
        try:
            resp = httpx.post(
                f"{self._server_url}/api/license/status",
                json={
                    "machine_id": self._machine_id,
                    "software_name": self._software_name
                },
                timeout=15.0
            )
            data = resp.json()

            if data.get("valid") and data.get("token"):
                self._token = data["token"]
                if data.get("expire_at"):
                    self._expire_at = self._parse_expire_time(data["expire_at"])
                self._license_type = data.get("type")
                self._save_local_license()

            return data
        except httpx.TimeoutException:
            if self._token and self._expire_at:
                if datetime.now().astimezone() < self._expire_at:
                    return {
                        "valid": True,
                        "offline": True,
                        "type": self._license_type,
                        "expire_at": self._expire_at.isoformat(),
                        "token": self._token
                    }
            return {"valid": False, "reason": "NETWORK_ERROR"}
        except Exception as e:
            return {"valid": False, "reason": f"CLIENT_ERROR: {str(e)}"}

    def get_license_info(self) -> Dict[str, Any]:
        """获取本地授权信息摘要"""
        total_days = None
        activated_at = None
        if self._expire_at and self._license_type:
            # 根据授权类型计算总天数
            type_days = {
                "trial": 7,
                "monthly": 30,
                "quarterly": 90,
                "yearly": 365,
                "lifetime": 9999,
            }
            total_days = type_days.get(self._license_type)
            # 用保存时间近似激活时间
            activated_at = self._local_license.get("saved_at")

        # 统一使用北京时间 (Asia/Shanghai) 进行比较和格式化，避免时区问题
        beijing_tz = timezone(timedelta(hours=8))
        
        # 获取当前北京时间
        now_beijing = datetime.now(beijing_tz)
        
        # 获取过期时间的北京时间
        if self._expire_at:
            # 如果 expire_at 是带时区的，转换为北京时间
            if self._expire_at.tzinfo is not None:
                expire_at_beijing = self._expire_at.astimezone(beijing_tz)
            else:
                # 如果 expire_at 没有时区信息，假设它是北京时间
                expire_at_beijing = self._expire_at.replace(tzinfo=beijing_tz)
        else:
            expire_at_beijing = None

        return {
            "is_activated": self.is_activated,
            "machine_id": self._machine_id,
            "token": self._token[:20] + "..." if self._token else None,
            "license_type": self._license_type,
            "expire_at": expire_at_beijing.strftime("%Y-%m-%d %H:%M:%S") if expire_at_beijing else None,
            "days_remaining": (expire_at_beijing - now_beijing).days if expire_at_beijing else None,
            "is_expired": now_beijing > expire_at_beijing if expire_at_beijing else True,
            "total_days": total_days,
            "activated_at": activated_at,
        }

    def clear_license(self):
        """清除本地授权信息（用于测试或重置）"""
        self._token = None
        self._expire_at = None
        self._license_type = None
        try:
            if self._local_db_path.exists():
                self._local_db_path.unlink()
        except Exception:
            pass


license_client = LicenseClient()
