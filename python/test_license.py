#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
授权激活测试脚本
"""
import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.license import license_client

def test_activate():
    """测试授权激活"""
    license_key = "monthly_1780021372_5737b3_f80213c6dc1b6fa69ffea7c7155848b7"
    
    print("=" * 70)
    print("授权激活测试")
    print("=" * 70)
    print(f"授权码: {license_key}")
    print(f"机器码: {license_client.machine_id}")
    print(f"服务器: {license_client._server_url}")
    print(f"软件名: {license_client._software_name}")
    print("=" * 70)
    print()
    
    # 执行激活
    result = license_client.activate(license_key, client_version="1.0.0")
    
    print()
    print("=" * 70)
    print("激活结果:")
    print("=" * 70)
    print(f"成功: {result.get('success')}")
    print(f"错误: {result.get('error')}")
    if result.get('success'):
        print(f"Token: {result.get('token')}")
        print(f"过期时间: {result.get('expire_at')}")
        print(f"授权类型: {result.get('license_type')}")
        print(f"剩余天数: {result.get('days_remaining')}")
    print("=" * 70)

if __name__ == "__main__":
    test_activate()
