# -*- coding: utf-8 -*-
"""
API 测试脚本
"""
import httpx
import json

BASE_URL = "http://localhost:7898/api/v1"

def test_all_apis():
    print("=" * 60)
    print("Survey Assistant API 测试")
    print("=" * 60)

    # 1. 健康检查
    print("\n1. 健康检查 (/health)")
    resp = httpx.get(f"{BASE_URL}/health")
    print(f"   Status: {resp.status_code}")
    print(f"   Response: {resp.json()}")

    # 2. 授权管理接口
    print("\n2. 授权管理接口")
    print("   2.1 获取机器码 (/license/machine-id)")
    resp = httpx.get(f"{BASE_URL}/license/machine-id")
    print(f"       Status: {resp.status_code}, Response: {resp.json()}")

    print("   2.2 获取授权信息 (/license/info)")
    resp = httpx.get(f"{BASE_URL}/license/info")
    print(f"       Status: {resp.status_code}, Response: {resp.json()}")

    print("   2.3 获取授权状态 (/license/status)")
    resp = httpx.post(f"{BASE_URL}/license/status")
    print(f"       Status: {resp.status_code}, Response: {resp.json()}")

    # 3. 系统配置接口
    print("\n3. 系统配置接口")
    print("   3.1 获取所有配置 (/settings)")
    resp = httpx.get(f"{BASE_URL}/settings")
    print(f"       Status: {resp.status_code}")

    print("   3.2 获取 AdsPower 配置 (/settings/adspower)")
    resp = httpx.get(f"{BASE_URL}/settings/adspower")
    print(f"       Status: {resp.status_code}, Response: {resp.json()}")

    print("   3.3 获取 VLM 配置 (/settings/vlm)")
    resp = httpx.get(f"{BASE_URL}/settings/vlm")
    print(f"       Status: {resp.status_code}, Response: {resp.json()}")

    print("   3.4 获取应用配置 (/settings/app)")
    resp = httpx.get(f"{BASE_URL}/settings/app")
    print(f"       Status: {resp.status_code}, Response: {resp.json()}")

    # 4. 代理管理接口
    print("\n4. 代理管理接口")
    print("   4.1 获取代理列表 (/proxies/list)")
    resp = httpx.get(f"{BASE_URL}/proxies/list?limit=10&page=1")
    print(f"       Status: {resp.status_code}, Response: {resp.json()}")

    # 5. 日志管理接口
    print("\n5. 日志管理接口")
    print("   5.1 获取日志列表 (/logs)")
    resp = httpx.get(f"{BASE_URL}/logs?page=1&page_size=10")
    print(f"       Status: {resp.status_code}, Response: {resp.json()}")

    print("   5.2 创建日志 (/logs)")
    resp = httpx.post(f"{BASE_URL}/logs?level=INFO&message=API测试日志")
    print(f"       Status: {resp.status_code}, Response: {resp.json()}")

    # 6. 任务管理接口
    print("\n6. 任务管理接口")
    print("   6.1 获取任务列表 (/tasks)")
    resp = httpx.get(f"{BASE_URL}/tasks")
    print(f"       Status: {resp.status_code}, Response: {resp.json()}")

    print("   6.2 创建任务 (/tasks)")
    task_data = {"name": "测试任务", "url": "https://example.com/survey"}
    resp = httpx.post(f"{BASE_URL}/tasks", json=task_data)
    print(f"       Status: {resp.status_code}, Response: {resp.json()}")

    print("   6.3 获取任务详情 (/tasks/1)")
    resp = httpx.get(f"{BASE_URL}/tasks/1")
    print(f"       Status: {resp.status_code}, Response: {resp.json()}")

    print("   6.4 更新任务 (/tasks/1)")
    update_data = {"name": "更新后的任务名称"}
    resp = httpx.put(f"{BASE_URL}/tasks/1", json=update_data)
    print(f"       Status: {resp.status_code}, Response: {resp.json()}")

    print("   6.5 启动任务 (/tasks/1/start)")
    resp = httpx.post(f"{BASE_URL}/tasks/1/start?count=5")
    print(f"       Status: {resp.status_code}, Response: {resp.json()}")

    print("   6.6 停止任务 (/tasks/1/stop)")
    resp = httpx.post(f"{BASE_URL}/tasks/1/stop")
    print(f"       Status: {resp.status_code}, Response: {resp.json()}")

    # 7. 浏览器管理接口
    print("\n7. 浏览器管理接口")
    print("   7.1 获取浏览器列表 (/browsers)")
    resp = httpx.get(f"{BASE_URL}/browsers")
    print(f"       Status: {resp.status_code}, Response: {resp.json()}")

    print("   7.2 获取浏览器详情 (/browsers/1)")
    resp = httpx.get(f"{BASE_URL}/browsers/1")
    print(f"       Status: {resp.status_code}, Response: {resp.json()}")

    print("   7.3 关闭浏览器 (/browsers/1/close)")
    resp = httpx.post(f"{BASE_URL}/browsers/1/close")
    print(f"       Status: {resp.status_code}, Response: {resp.json()}")

    # 8. 国家列表
    print("\n8. 获取国家列表 (/countries)")
    resp = httpx.get(f"{BASE_URL}/countries")
    print(f"   Status: {resp.status_code}")
    data = resp.json()
    print(f"   共 {len(data.get('data', []))} 个国家")

    print("\n" + "=" * 60)
    print("所有接口测试完成!")
    print("=" * 60)


if __name__ == "__main__":
    test_all_apis()
