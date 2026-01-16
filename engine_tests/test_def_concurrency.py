# -*- coding: utf-8 -*-

import asyncio
import json
import os
import time
from datetime import datetime
from pathlib import Path
from scheduler.main import run

if __name__ == "__main__":

    TOTAL_REQUESTS = 40  # 总请求数量
    CONCURRENT_LIMIT = 20  # 并发数量

    current_dir = os.path.dirname(os.path.abspath(__file__))
    CONFIG_FILE = os.path.join(current_dir, 'test_knowledge_template_v1.json')

    # 1. 读取配置文件
    config_file = Path(CONFIG_FILE)
    with open(config_file, 'r', encoding='utf-8') as f:
        config_data = json.load(f)

    # 2. 创建信号量控制并发
    semaphore = asyncio.Semaphore(CONCURRENT_LIMIT)
    request_timestamps = []

    async def run_single(request_id: int):
        """运行单个请求"""
        async with semaphore:
            start_time = time.time()
            request_start = datetime.now().isoformat()
            print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] 开始执行请求 {request_id + 1}/{TOTAL_REQUESTS}")

            result = await run(config_data, ".")

            end_time = time.time()
            elapsed_time = end_time - start_time
            request_end = datetime.now().isoformat()

            print(
                f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] 完成请求 {request_id + 1}/{TOTAL_REQUESTS}, 耗时: {elapsed_time:.2f}秒")

            # 记录时间戳用于分析
            request_timestamps.append({
                "request_id": request_id + 1,
                "start_time": start_time,
                "end_time": end_time,
                "elapsed_time": elapsed_time,
                "request_start": request_start,
                "request_end": request_end
            })

            return {
                "request_id": request_id + 1,
                "result": result,
                "elapsed_time": elapsed_time,
                "start_time": request_start,
                "end_time": request_end
            }

    # 3. 创建并执行所有任务
    async def main():
        print(f"[{datetime.now().strftime('%H:%M:%S')}] 开始执行 {TOTAL_REQUESTS} 个请求，并发限制: {CONCURRENT_LIMIT}")
        print("=" * 60)

        program_start = datetime.now()
        total_start_time = time.time()

        tasks = [run_single(i) for i in range(TOTAL_REQUESTS)]
        results = await asyncio.gather(*tasks)

        program_end = datetime.now()
        total_end_time = time.time()

        # 计算总体统计信息
        total_elapsed_time = total_end_time - total_start_time
        individual_times = [r["elapsed_time"] for r in results]

        # 计算并发性能指标
        request_timestamps.sort(key=lambda x: x["start_time"])

        # 计算平均并发度
        if request_timestamps:
            total_duration = request_timestamps[-1]["end_time"] - request_timestamps[0]["start_time"]
            avg_concurrent = sum(ts["elapsed_time"] for ts in request_timestamps) / total_duration

        print("\n" + "=" * 60)
        print("执行完成！性能统计")
        print("=" * 60)
        print(f"开始时间: {program_start.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"结束时间: {program_end.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"程序运行时长: {(program_end - program_start).total_seconds():.2f}秒")
        print(f"总请求处理时间: {total_elapsed_time:.2f}秒")
        print(f"总请求数: {TOTAL_REQUESTS}")
        print(f"并发限制: {CONCURRENT_LIMIT}")
        print(f"平均每个请求耗时: {sum(individual_times) / len(individual_times):.2f}秒")
        print(f"最短请求耗时: {min(individual_times):.2f}秒")
        print(f"最长请求耗时: {max(individual_times):.2f}秒")
        print(f"总吞吐量: {TOTAL_REQUESTS / total_elapsed_time:.2f} 请求/秒")
        if request_timestamps:
            print(f"估算平均并发度: {avg_concurrent:.2f}")

        # 性能分布统计
        print("\n耗时分布:")
        time_ranges = [(0, 1), (1, 2), (2, 5), (5, 10), (10, 20), (20, 40), (40, 60), (60, float('inf'))]
        for min_t, max_t in time_ranges:
            if max_t == float('inf'):
                count = sum(1 for t in individual_times if t >= min_t)
                label = f"{min_t}+秒"
            else:
                count = sum(1 for t in individual_times if min_t <= t < max_t)
                label = f"{min_t}-{max_t}秒"
            percentage = (count / TOTAL_REQUESTS) * 100
            print(f"  {label}: {count}个请求 ({percentage:.1f}%)")

        # 添加统计信息到结果中
        stats = {
            "program_start": program_start.isoformat(),
            "program_end": program_end.isoformat(),
            "program_duration_seconds": (program_end - program_start).total_seconds(),
            "total_elapsed_time": total_elapsed_time,
            "total_requests": TOTAL_REQUESTS,
            "concurrent_limit": CONCURRENT_LIMIT,
            "avg_request_time": sum(individual_times) / len(individual_times),
            "min_request_time": min(individual_times),
            "max_request_time": max(individual_times),
            "throughput": TOTAL_REQUESTS / total_elapsed_time,
        }

        if request_timestamps:
            stats["estimated_avg_concurrency"] = avg_concurrent

        return {
            "statistics": stats,
            "results": results
        }


    # 4. 运行并输出结果
    print("=" * 60)
    print("性能测试开始")
    print("=" * 60)

    start_time = time.time()
    final_results = asyncio.run(main())
    end_time = time.time()

    print(f"\n程序总运行时间（包含启动和清理）: {end_time - start_time:.2f}秒")
    print("=" * 60)

    # 5. 输出结果
    print("\n统计摘要:")
    print(json.dumps(final_results["statistics"], ensure_ascii=False, indent=2))
