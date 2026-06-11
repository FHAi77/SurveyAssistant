# -*- coding: utf-8 -*-
"""
代理桥接服务模块

架构：
  - 系统级：第一层代理配置（本地代理，用于连接外网）
  - 任务级：第二层代理配置（提供商代理，在代理管理中配置）
  - 桥接服务：为每个任务创建独立的本地代理，实现双层代理链

双层代理链：
  浏览器 -> 桥接代理(本地HTTP) -> 第一层代理(SOCKS5) -> 第二层代理(SOCKS5) -> 目标网站

作者: zhandi1949@gmail.com wx:fhai7890
"""
import asyncio
import socket
import re
import socks
import threading
from typing import Dict, Optional, Any
from loguru import logger


class DoubleProxyClient:
    """双层代理客户端 - 实现真正的链式代理
    
    连接链：本地代理 -> 提供商代理 -> 目标
    """

    def __init__(
        self,
        local_host: str,
        local_port: int,
        provider_host: str,
        provider_port: int,
        provider_username: Optional[str] = None,
        provider_password: Optional[str] = None,
    ):
        self.local_host = local_host
        self.local_port = local_port
        self.provider_host = provider_host
        self.provider_port = provider_port
        self.provider_username = provider_username
        self.provider_password = provider_password

    def connect(self, target_host: str, target_port: int) -> socket.socket:
        """建立双层代理连接，返回已建立隧道的socket"""
        # 步骤1: 创建通过本地代理的socket
        intermediate_sock = socks.socksocket()
        intermediate_sock.set_proxy(socks.SOCKS5, self.local_host, self.local_port)

        # 连接到提供商代理
        intermediate_sock.connect((self.provider_host, self.provider_port))

        # 步骤2: SOCKS5握手（与提供商代理）
        auth_methods = [0]  # 0 = 无需认证
        if self.provider_username:
            auth_methods.insert(0, 2)  # 2 = 用户名/密码认证

        handshake = bytes([5, len(auth_methods)] + auth_methods)
        intermediate_sock.sendall(handshake)

        response = intermediate_sock.recv(2)
        if len(response) < 2 or response[0] != 5:
            raise Exception("SOCKS5协议错误：无效的版本")

        auth_method = response[1]

        if auth_method == 2:
            if not self.provider_username or not self.provider_password:
                raise Exception("SOCKS5认证失败：缺少用户名或密码")

            username_bytes = self.provider_username.encode("utf-8")
            password_bytes = self.provider_password.encode("utf-8")
            auth_request = (
                bytes([1, len(username_bytes)])
                + username_bytes
                + bytes([len(password_bytes)])
                + password_bytes
            )
            intermediate_sock.sendall(auth_request)

            auth_response = intermediate_sock.recv(2)
            if len(auth_response) < 2 or auth_response[0] != 1 or auth_response[1] != 0:
                raise Exception("SOCKS5认证失败：用户名或密码错误")

        # 步骤3: 发送连接请求到目标
        target_host_bytes = target_host.encode("utf-8")
        request = (
            bytes([5, 1, 0, 3, len(target_host_bytes)])
            + target_host_bytes
            + target_port.to_bytes(2, "big")
        )
        intermediate_sock.sendall(request)

        response = intermediate_sock.recv(10)
        if len(response) < 4 or response[0] != 5:
            raise Exception("SOCKS5协议错误：无效的响应")

        status = response[1]
        if status != 0:
            error_messages = {
                1: "常规SOCKS服务器故障",
                2: "规则不允许连接",
                3: "网络不可达",
                4: "主机不可达",
                5: "连接被拒绝",
                6: "TTL过期",
                7: "不支持的命令",
                8: "不支持的地址类型",
            }
            raise Exception(
                f"SOCKS5连接失败: {error_messages.get(status, f'未知错误 {status}')}"
            )

        return intermediate_sock


def _pipe_data(src: socket.socket, dst: socket.socket):
    """在两个socket之间转发数据"""
    try:
        while True:
            data = src.recv(4096)
            if not data:
                break
            dst.sendall(data)
    except Exception:
        pass


def _handle_client(
    client_sock: socket.socket,
    first_layer: Dict[str, Any],
    second_layer: Dict[str, Any],
):
    """处理单个客户端连接（在线程中运行）"""
    try:
        client_sock.settimeout(60.0)
        # 读取第一个请求
        data = client_sock.recv(8192)
        if not data:
            return

        text = data.decode("utf-8", errors="ignore")
        if text.startswith("CONNECT"):
            # 处理 HTTPS CONNECT
            lines = text.split("\r\n")
            parts = lines[0].split()
            if len(parts) < 2:
                client_sock.sendall(b"HTTP/1.1 400 Bad Request\r\n\r\n")
                return

            target = parts[1]
            if ":" in target:
                target_host, target_port = target.rsplit(":", 1)
                target_port = int(target_port)
            else:
                target_host = target
                target_port = 443

            try:
                # Randomize proxy username on each connection to ensure unique session IDs
                from core.browser.browser_manager import randomize_proxy_username
                raw_username = second_layer.get("username") or None
                provider_username = randomize_proxy_username(raw_username) if raw_username else None
                
                client = DoubleProxyClient(
                    local_host=first_layer.get("host", "127.0.0.1"),
                    local_port=first_layer.get("port", 1080),
                    provider_host=second_layer.get("host", ""),
                    provider_port=second_layer.get("port", 0),
                    provider_username=provider_username,
                    provider_password=second_layer.get("password") or None,
                )
                tunnel_sock = client.connect(target_host, target_port)
            except Exception as e:
                logger.error(f"[TaskProxyBridge] 双层代理连接失败: {e}")
                client_sock.sendall(f"HTTP/1.1 502 Proxy Error: {e}\r\n\r\n".encode())
                return

            # 发送连接成功响应
            client_sock.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")

            # 双向转发
            t1 = threading.Thread(target=_pipe_data, args=(client_sock, tunnel_sock))
            t2 = threading.Thread(target=_pipe_data, args=(tunnel_sock, client_sock))
            t1.start()
            t2.start()
            t1.join()
            t2.join()

            try:
                tunnel_sock.close()
            except Exception:
                pass
        else:
            # 处理普通 HTTP 请求
            lines = text.split("\r\n")
            parts = lines[0].split()
            if len(parts) < 2:
                client_sock.sendall(b"HTTP/1.1 400 Bad Request\r\n\r\n")
                return

            from urllib.parse import urlparse

            url = parts[1]
            if not url.startswith("http://") and not url.startswith("https://"):
                host = None
                for line in lines:
                    if line.lower().startswith("host:"):
                        host = line[5:].strip()
                        break
                if not host:
                    client_sock.sendall(b"HTTP/1.1 400 Bad Request\r\n\r\n")
                    return
                url = f"http://{host}{url}"

            parsed = urlparse(url)
            target_host = parsed.hostname
            target_port = parsed.port or 80
            path = parsed.path or "/"
            if parsed.query:
                path += "?" + parsed.query

            try:
                # Randomize proxy username on each connection to ensure unique session IDs
                from core.browser.browser_manager import randomize_proxy_username
                raw_username = second_layer.get("username") or None
                provider_username = randomize_proxy_username(raw_username) if raw_username else None
                
                client = DoubleProxyClient(
                    local_host=first_layer.get("host", "127.0.0.1"),
                    local_port=first_layer.get("port", 1080),
                    provider_host=second_layer.get("host", ""),
                    provider_port=second_layer.get("port", 0),
                    provider_username=provider_username,
                    provider_password=second_layer.get("password") or None,
                )
                tunnel_sock = client.connect(target_host, target_port)
            except Exception as e:
                logger.error(f"[TaskProxyBridge] 双层代理连接失败: {e}")
                client_sock.sendall(f"HTTP/1.1 502 Proxy Error: {e}\r\n\r\n".encode())
                return

            # 发送修改后的请求
            new_request = text.replace(parts[1], path, 1).encode("utf-8")
            tunnel_sock.sendall(new_request)

            # 双向转发
            t1 = threading.Thread(target=_pipe_data, args=(client_sock, tunnel_sock))
            t2 = threading.Thread(target=_pipe_data, args=(tunnel_sock, client_sock))
            t1.start()
            t2.start()
            t1.join()
            t2.join()

            try:
                tunnel_sock.close()
            except Exception:
                pass

    except Exception as e:
        logger.error(f"[TaskProxyBridge] 客户端处理失败: {e}")
    finally:
        try:
            client_sock.close()
        except Exception:
            pass


class TaskProxyBridge:
    """任务级代理桥接服务

    为单个任务创建独立的本地HTTP代理，实现双层代理转发。
    每个任务实例绑定特定的第一层代理和第二层代理配置。
    """

    def __init__(
        self,
        first_layer: Dict[str, Any],
        second_layer: Dict[str, Any],
    ):
        """
        Args:
            first_layer: 第一层代理配置（系统级）
                {host, port, username, password}
            second_layer: 第二层代理配置（任务级，从proxies表获取）
                {protocol, host, port, username, password}
        """
        self._first_layer = first_layer
        self._second_layer = second_layer
        self._server_sock: Optional[socket.socket] = None
        self._thread: Optional[threading.Thread] = None
        self._port = 0
        self._running = False
        self._stop_event = threading.Event()

    @property
    def port(self) -> int:
        return self._port

    @property
    def running(self) -> bool:
        return self._running

    async def start(self, port: int = 0) -> int:
        """启动桥接服务，返回本地监听端口

        Args:
            port: 本地监听端口，0表示自动分配

        Returns:
            实际监听端口
        """
        if self._running:
            await self.stop()

        self._server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._server_sock.bind(("127.0.0.1", port))
        self._server_sock.listen(5)

        addr = self._server_sock.getsockname()
        self._port = addr[1]
        self._running = True
        self._stop_event.clear()

        # 在线程中运行服务器
        self._thread = threading.Thread(
            target=self._server_loop,
            daemon=True,
        )
        self._thread.start()

        logger.info(
            f"[TaskProxyBridge] 桥接服务已启动，"
            f"端口={self._port}, "
            f"第一层={self._first_layer.get('host')}:{self._first_layer.get('port')}, "
            f"第二层={self._second_layer.get('host')}:{self._second_layer.get('port')}"
        )
        return self._port

    def _server_loop(self):
        """服务器主循环（在线程中运行）"""
        self._server_sock.settimeout(1.0)
        while not self._stop_event.is_set():
            try:
                client_sock, addr = self._server_sock.accept()
                # 为每个客户端创建新线程
                t = threading.Thread(
                    target=_handle_client,
                    args=(client_sock, self._first_layer, self._second_layer),
                    daemon=True,
                )
                t.start()
            except socket.timeout:
                continue
            except Exception as e:
                if not self._stop_event.is_set():
                    logger.error(f"[TaskProxyBridge] accept 错误: {e}")
                break

    async def stop(self):
        """停止桥接服务"""
        self._stop_event.set()
        self._running = False

        if self._server_sock:
            try:
                self._server_sock.close()
            except Exception:
                pass
            self._server_sock = None

        if self._thread:
            self._thread.join(timeout=2.0)
            self._thread = None

        self._port = 0
        logger.info("[TaskProxyBridge] 桥接服务已停止")


# ──────────────────────────────────────────────────────────────────────────────
# 系统级第一层代理配置获取
# ──────────────────────────────────────────────────────────────────────────────

async def get_first_layer_config() -> Dict[str, Any]:
    """获取系统级第一层代理配置"""
    from api.settings import get_settings_db

    config = await get_settings_db()
    return config.get("upstream_proxy", {})


# ──────────────────────────────────────────────────────────────────────────────
# 测试接口
# ──────────────────────────────────────────────────────────────────────────────

async def test_first_layer_connection(config: Dict[str, Any]) -> Dict[str, Any]:
    """测试第一层代理连接（系统级本地代理）

    测试是否能通过本地代理访问外网。
    """
    if not config.get("enabled"):
        return {
            "connected": False,
            "message": "上游代理未启用",
            "exit_ip": None,
        }

    host = config.get("host", "127.0.0.1")
    port = config.get("port", 1080)
    username = config.get("username", "") or None
    password = config.get("password", "") or None

    if not port:
        return {
            "connected": False,
            "message": "代理端口不能为空",
            "exit_ip": None,
        }

    try:
        sock = socks.socksocket()
        if username:
            sock.set_proxy(socks.SOCKS5, host, port, username=username, password=password)
        else:
            sock.set_proxy(socks.SOCKS5, host, port)

        sock.connect(("api.ipify.org", 80))
        sock.sendall(
            b"GET / HTTP/1.1\r\nHost: api.ipify.org\r\nConnection: close\r\n\r\n"
        )
        response = sock.recv(4096)
        sock.close()

        response_str = response.decode()
        body_start = response_str.find("\r\n\r\n")
        if body_start != -1:
            body = response_str[body_start + 4 :].strip()
            ip_match = re.match(r"^\d+\.\d+\.\d+\.\d+$", body)
            ip = body if ip_match else body[:50]
        else:
            ip = response_str[:100]

        return {
            "connected": True,
            "message": "第一层代理连接成功",
            "exit_ip": ip,
        }

    except Exception as e:
        return {
            "connected": False,
            "message": f"第一层代理连接失败: {str(e)}",
            "exit_ip": None,
        }


async def test_double_proxy_connection(
    first_layer: Dict[str, Any],
    second_layer: Dict[str, Any],
) -> Dict[str, Any]:
    """测试双层代理连接（用于前端测试按钮）

    测试完整的双层代理链：本地代理 -> 提供商代理 -> 目标
    """
    if not first_layer.get("enabled"):
        return {
            "connected": False,
            "message": "上游代理未启用",
            "exit_ip": None,
        }

    if not second_layer.get("host") or not second_layer.get("port"):
        return {
            "connected": False,
            "message": "第二层代理地址或端口不能为空",
            "exit_ip": None,
        }

    try:
        client = DoubleProxyClient(
            local_host=first_layer.get("host", "127.0.0.1"),
            local_port=first_layer.get("port", 1080),
            provider_host=second_layer.get("host", ""),
            provider_port=second_layer.get("port", 0),
            provider_username=second_layer.get("username") or None,
            provider_password=second_layer.get("password") or None,
        )

        sock = client.connect("api.ipify.org", 80)
        sock.sendall(
            b"GET / HTTP/1.1\r\nHost: api.ipify.org\r\nConnection: close\r\n\r\n"
        )
        response = sock.recv(4096)
        sock.close()

        response_str = response.decode()
        body_start = response_str.find("\r\n\r\n")
        if body_start != -1:
            body = response_str[body_start + 4 :].strip()
            ip_match = re.match(r"^\d+\.\d+\.\d+\.\d+$", body)
            ip = body if ip_match else body[:50]
        else:
            ip = response_str[:100]

        return {
            "connected": True,
            "message": "双层代理连接成功",
            "exit_ip": ip,
        }

    except Exception as e:
        return {
            "connected": False,
            "message": f"双层代理连接失败: {str(e)}",
            "exit_ip": None,
        }
