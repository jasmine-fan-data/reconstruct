# -*- coding: utf-8 -*-

import asyncio
import json
import os
from pathlib import Path
from scheduler.main import run


if __name__ == "__main__":

    TOTAL_REQUESTS = 20  # 总请求数量
    CONCURRENT_LIMIT = 5  # 并发数量

    current_dir = os.path.dirname(os.path.abspath(__file__))
    CONFIG_FILE = os.path.join(current_dir, 'test_knowledge_template_v1.json')

    # 1. 读取配置文件
    config_file = Path(CONFIG_FILE)
    with open(config_file, 'r', encoding='utf-8') as f:
        config_data = json.load(f)

    # 2. 创建信号量控制并发
    semaphore = asyncio.Semaphore(CONCURRENT_LIMIT)

    async def run_single(request_id: int):
        """运行单个请求"""
        async with semaphore:
            print(f"执行请求 {request_id + 1}/{TOTAL_REQUESTS}")
            return await run(config_data, ".")

    # 3. 创建并执行所有任务
    async def main():
        tasks = [run_single(i) for i in range(TOTAL_REQUESTS)]
        results = await asyncio.gather(*tasks)
        return results

    # 4. 运行并输出结果
    results = asyncio.run(main())

    # 5. 输出结果
    print(json.dumps(results, ensure_ascii=False, indent=2))