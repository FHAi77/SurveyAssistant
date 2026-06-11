#!/usr/bin/env python3
"""双层代理实现 - 使用 SOCKS5"""

import asyncio
import socks
import socket
import ssl


class DoubleProxyClient:
    """双层代理客户端"""
    
    def __init__(self, local_proxy_host, local_proxy_port, 
                 provider_host, provider_port, 
                 provider_username=None, provider_password=None):
        self.local_proxy_host = local_proxy_host
        self.local_proxy_port = local_proxy_port
        self.provider_host = provider_host
        self.provider_port = provider_port
        self.provider_username = provider_username
        self.provider_password = provider_password
    
    async def connect(self, target_host, target_port, use_ssl=False):
        """建立双层代理连接"""
        
        # 步骤1: 通过本地代理连接到提供商代理
        intermediate_sock = socks.socksocket()
        intermediate_sock.set_proxy(socks.SOCKS5, self.local_proxy_host, self.local_proxy_port)
        intermediate_sock.connect((self.provider_host, self.provider_port))
        
        # 步骤2: SOCKS5 握手
        # 发送版本和支持的认证方法
        intermediate_sock.sendall(b"\x05\x02\x00\x02")  # 支持无需认证和用户名密码认证
        
        # 接收服务器选择的认证方法
        response = intermediate_sock.recv(2)
        if response[1] == 0xFF:
            raise Exception("服务器不支持任何认证方法")
        
        # 如果需要认证
        if response[1] == 2 and self.provider_username:
            username = self.provider_username.encode()
            password = self.provider_password.encode() if self.provider_password else b""
            auth_request = b"\x01" + bytes([len(username)]) + username + bytes([len(password)]) + password
            intermediate_sock.sendall(auth_request)
            
            auth_response = intermediate_sock.recv(2)
            if auth_response[1] != 0:
                raise Exception("认证失败")
        
        # 步骤3: 发送连接请求
        connect_request = (
            b"\x05\x01\x00\x03" + 
            bytes([len(target_host)]) + 
            target_host.encode() + 
            target_port.to_bytes(2, "big")
        )
        intermediate_sock.sendall(connect_request)
        
        response = intermediate_sock.recv(10)
        if response[1] != 0:
            raise Exception(f"连接失败，回复码: {response[1]}")
        
        # 步骤4: 如果需要 HTTPS，进行 TLS 握手
        if use_ssl:
            context = ssl.create_default_context()
            return context.wrap_socket(intermediate_sock, server_hostname=target_host)
        
        return intermediate_sock
    
    async def get(self, url):
        """发送 GET 请求"""
        from urllib.parse import urlparse
        
        parsed = urlparse(url)
        host = parsed.hostname
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        use_ssl = (parsed.scheme == "https")
        
        sock = await self.connect(host, port, use_ssl)
        
        try:
            request = f"GET {parsed.path or '/'} HTTP/1.1\r\nHost: {host}\r\nConnection: close\r\n\r\n"
            sock.sendall(request.encode())
            
            response = b""
            sock.settimeout(30.0)
            
            while True:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                response += chunk
            
            return response.decode()
        finally:
            sock.close()


async def main():
    print("=" * 70)
    print("双层代理测试")
    print("=" * 70)
    
    # 配置
    LOCAL_PROXY_HOST = "127.0.0.1"
    LOCAL_PROXY_PORT = 1080
    PROVIDER_HOST = "us.cliproxy.io"
    PROVIDER_PORT = 3010
    PROVIDER_USERNAME = "ms3s1187407-region-Rand-sid-hp4abZgN-t-16"
    PROVIDER_PASSWORD = "saduc9xx"
    
    print(f"本地代理: {LOCAL_PROXY_HOST}:{LOCAL_PROXY_PORT}")
    print(f"提供商代理: {PROVIDER_HOST}:{PROVIDER_PORT}")
    print("=" * 70)
    
    # 创建客户端
    client = DoubleProxyClient(
        LOCAL_PROXY_HOST, LOCAL_PROXY_PORT,
        PROVIDER_HOST, PROVIDER_PORT,
        PROVIDER_USERNAME, PROVIDER_PASSWORD
    )
    
    # 测试访问 api.ipify.org
    print("\n【测试】访问 https://api.ipify.org/")
    try:
        response = await client.get("https://api.ipify.org/")
        print("✓ 请求成功")
        
        # 提取出口IP
        lines = response.split("\n")
        for line in lines:
            stripped = line.strip()
            if stripped and not stripped.startswith("HTTP") and not stripped.startswith("Date") and not stripped.startswith("Content") and not stripped.startswith("Connection") and not stripped.startswith("Server") and not stripped.startswith("CF-") and not stripped.startswith("Vary") and not stripped.startswith("cache"):
                print(f"\n出口IP: {stripped}")
        
    except Exception as e:
        print(f"✗ 请求失败: {e}")


if __name__ == "__main__":
    asyncio.run(main())