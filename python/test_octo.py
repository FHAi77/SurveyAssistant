# -*- coding: utf-8 -*-
"""
测试 Octo Browser 连接
"""
import asyncio
import httpx

async def test_octo():
    """测试 Octo Browser API"""
    api_url = "http://localhost:58888"
    
    print(f"测试连接到 Octo Browser: {api_url}")
    
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            # 测试健康检查接口
            print("\n1. 测试 /api/update 接口...")
            response = await client.get(f"{api_url}/api/update")
            print(f"   状态码: {response.status_code}")
            print(f"   响应: {response.json()}")
            
            # 测试创建一次性窗口
            print("\n2. 测试创建一次性窗口...")
            payload = {
                "profile_data": {
                    "fingerprint": {
                        "os": "win",
                        "os_version": "11"
                    },
                    "start_pages": ["https://www.baidu.com"]
                },
                "headless": False,
                "debug_port": True,
                "flags": [],
                "timeout": 60
            }
            response = await client.post(
                f"{api_url}/api/profiles/one_time/start",
                json=payload,
                timeout=30.0
            )
            print(f"   状态码: {response.status_code}")
            print(f"   响应: {response.json()}")
            
    except httpx.ConnectError as e:
        print(f"\n❌ 连接失败: {e}")
        print("   请检查 Octo Browser 是否已启动")
    except httpx.TimeoutException as e:
        print(f"\n❌ 请求超时: {e}")
    except Exception as e:
        print(f"\n❌ 错误: {e}")

if __name__ == "__main__":
    asyncio.run(test_octo())
