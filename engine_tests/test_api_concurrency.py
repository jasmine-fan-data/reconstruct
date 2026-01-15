# -*- coding: utf-8 -*-

import asyncio
import json
import os

import aiohttp


async def main():
    # 设置参数
    TOTAL_REQUESTS = 20  # 总请求数量
    CONCURRENT_LIMIT = 5  # 并发数量

    current_dir = os.path.dirname(os.path.abspath(__file__))
    CONFIG_FILE = os.path.join(current_dir, 'test_knowledge_template_v1.json')

    # 读取配置文件
    with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
        config_data = json.load(f)

    url = "http://127.0.0.1:8000/runtime/graph/execute"
    headers = {"Content-Type": "application/json"}

    # 创建信号量控制并发
    semaphore = asyncio.Semaphore(CONCURRENT_LIMIT)

    async def send_request(request_id: int):
        """发送单个请求"""
        async with semaphore:
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.post(url, json=config_data, headers=headers) as response:
                        return {
                            "id": request_id,
                            "status": response.status,
                            "success": response.status == 200
                        }
            except Exception:
                return {
                    "id": request_id,
                    "status": 0,
                    "success": False
                }

    # 创建并执行所有任务
    print(f"开始执行 {TOTAL_REQUESTS} 个请求，并发数: {CONCURRENT_LIMIT}")

    tasks = [send_request(i) for i in range(TOTAL_REQUESTS)]
    results = await asyncio.gather(*tasks)

    # 统计结果
    success = sum(1 for r in results if r["success"])
    failed = TOTAL_REQUESTS - success

    print(f"\n完成！成功: {success}, 失败: {failed}")

    # 按状态码分组
    status_groups = {}
    for r in results:
        status = r["status"]
        status_groups[status] = status_groups.get(status, 0) + 1

    print("状态码统计:")
    for status, count in sorted(status_groups.items()):
        print(f"  {status}: {count}")


if __name__ == "__main__":
    asyncio.run(main())