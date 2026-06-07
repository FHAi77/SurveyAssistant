# -*- coding: utf-8 -*-
"""
测试 AdsPower Browser 连接

作者: zhandi1949@gmail.com wx:fhai7890
"""
import asyncio
from core.adspower.client import AdsPowerClient


async def test_adspower():
    """测试 AdsPower Browser API"""
    api_url = "http://localhost:50325"
    print(f"测试连接到 AdsPower Browser: {api_url}")

    client = AdsPowerClient(api_url=api_url)

    try:
        # 1. 测试接口状态
        print("\n1. 测试 /status 接口...")
        result = await client.status()
        print(f"   响应: {result}")

        # 2. 查询活跃环境
        print("\n2. 测试查询活跃环境...")
        result = await client.profile_active()
        print(f"   活跃环境数量: {len(result)}")
        for p in result:
            print(f"   - profile_id={p.get('id')}, name={p.get('name')}, status={p.get('status')}")

        # 3. 查询环境列表
        print("\n3. 测试查询环境列表...")
        result = await client.query_profiles(limit=5, page=1)
        print(f"   响应 code: {result.get('code')}, msg: {result.get('msg')}")
        data = result.get("data", {})
        print(f"   总数: {data.get('total')}")
        profiles = data.get("list", [])
        for p in profiles[:5]:
            print(f"   - profile_id={p.get('profile_id')}, name={p.get('name')}")

    except Exception as e:
        print(f"\n错误: {e}")

    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(test_adspower())
