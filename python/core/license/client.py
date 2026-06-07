# -*- coding: utf-8 -*-
"""
授权客户端模块

作者: zhandi1949@gmail.com wx:fhai7890

与授权服务器通信，处理激活、验证和状态查询
"""
import hashlib
import platform
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Dict, Any
import json

import httpx

from core.config import settings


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
        self._local_db_path: Path = Path("data/license.json")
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
                            self._expire_at = datetime.fromisoformat(expire_str.replace('Z', '+00:00'))
                        except ValueError:
                            self._expire_at = None
                    self._license_type = data.get('license_type')
                    self._local_license = data
        except Exception:
            self._token = None
            self._expire_at = None
            self._license_type = None
            self._local_license = {}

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
                return future.result()
        except RuntimeError:
            # 没有运行中的事件循环，直接同步执行
            return self._activate_sync(license_key, client_version)

    def _activate_sync(self, license_key: str, client_version: str) -> Dict[str, Any]:
        """同步激活实现"""
        try:
            request_data = {
                "license_key": license_key.strip(),
                "machine_id": self._machine_id,
                "software_name": self._software_name,
                "client_version": client_version
            }

            resp = httpx.post(
                f"{self._server_url}/api/license/activate",
                json=request_data,
                timeout=30.0
            )

            print(f"[LICENSE] 响应状态码: {resp.status_code}")
            print(f"[LICENSE] 响应内容: {resp.text}")
            print("=" * 60)

            data = resp.json()

            if data.get("success"):
                self._token = data["token"]
                expire_str = data["expire_at"]
                try:
                    self._expire_at = datetime.fromisoformat(expire_str.replace('Z', '+00:00'))
                except ValueError:
                    self._expire_at = None
                self._license_type = data.get("license_type")
                self._save_local_license()

            return data
        except httpx.TimeoutException:
            return {"success": False, "error": "TIMEOUT"}
        except httpx.ConnectError:
            return {"success": False, "error": "CONNECTION_ERROR"}
        except Exception as e:
            return {"success": False, "error": f"CLIENT_ERROR: {str(e)}"}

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
                try:
                    self._expire_at = datetime.fromisoformat(data["expire_at"].replace('Z', '+00:00'))
                    self._save_local_license()
                except ValueError:
                    pass

            return data
        except httpx.TimeoutException:
            if self._expire_at:
                grace_period = timedelta(hours=self._offline_grace_hours)
                if datetime.now() < self._expire_at + grace_period:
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
                    try:
                        self._expire_at = datetime.fromisoformat(data["expire_at"].replace('Z', '+00:00'))
                    except ValueError:
                        pass
                self._license_type = data.get("type")
                self._save_local_license()

            return data
        except httpx.TimeoutException:
            if self._token and self._expire_at:
                if datetime.now() < self._expire_at:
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

        return {
            "is_activated": self.is_activated,
            "machine_id": self._machine_id,
            "token": self._token[:20] + "..." if self._token else None,
            "license_type": self._license_type,
            "expire_at": self._expire_at.isoformat() if self._expire_at else None,
            "days_remaining": (self._expire_at - datetime.now()).days if self._expire_at else None,
            "is_expired": datetime.now() > self._expire_at if self._expire_at else True,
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
