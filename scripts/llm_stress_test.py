# -*- coding: utf-8 -*-

import asyncio
import aiohttp
import time


class SimpleTester:
    def __init__(self):
        self.config = {
            "url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model": "Qwen/Qwen3-14B",
        }
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.config['api_key']}"
        }
        self.results = []
        self.token_stats = {
            "prompt_tokens": [],
            "completion_tokens": [],
            "total_tokens": []
        }

    async def test_request(self, session, req_id):
        # 使用不同的提示词以获得更真实的测试结果
        prompts = [
            "大模型的原理",
            "解释一下深度学习",
            "什么是神经网络",
            "机器学习的基本概念",
            "人工智能的发展历程",
            "自然语言处理的应用",
            "计算机视觉技术",
            "什么是Transformer架构",
            "GPT模型如何工作",
            "大语言模型的训练方法"
        ]
        prompt = prompts[req_id % len(prompts)]

        payload = {
            "model": self.config["model"],
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 100,
            "temperature": 0.7
        }

        start = time.time()
        try:
            async with session.post(self.config["url"], json=payload, headers=self.headers, timeout=10) as r:
                elapsed = time.time() - start

                if r.status == 200:
                    data = await r.json()

                    # 收集token统计信息
                    if "usage" in data:
                        usage = data["usage"]
                        prompt_tokens = usage.get("prompt_tokens", 0)
                        completion_tokens = usage.get("completion_tokens", 0)
                        total_tokens = usage.get("total_tokens", 0)

                        self.token_stats["prompt_tokens"].append(prompt_tokens)
                        self.token_stats["completion_tokens"].append(completion_tokens)
                        self.token_stats["total_tokens"].append(total_tokens)

                    return {
                        "id": req_id,
                        "time": elapsed,
                        "status": r.status,
                        "success": True,
                        "tokens": data.get("usage", {}).get("total_tokens", 0) if "usage" in data else 0
                    }
                else:
                    return {
                        "id": req_id,
                        "time": elapsed,
                        "status": r.status,
                        "success": False,
                        "error": f"HTTP {r.status}"
                    }

        except asyncio.TimeoutError:
            elapsed = time.time() - start
            return {
                "id": req_id,
                "time": elapsed,
                "status": "timeout",
                "success": False,
                "error": "请求超时"
            }

        except Exception as e:
            elapsed = time.time() - start
            return {
                "id": req_id,
                "time": elapsed,
                "status": "error",
                "success": False,
                "error": str(e)
            }

    async def run(self, total=20, concurrent=5):
        print(f"   开始测试 {self.config['model']}")
        print(f"   总请求数: {total}")
        print(f"   并发数: {concurrent}")
        print("-" * 40)

        connector = aiohttp.TCPConnector(limit=concurrent)
        async with aiohttp.ClientSession(connector=connector) as session:
            tasks = [self.test_request(session, i) for i in range(total)]
            self.results = await asyncio.gather(*tasks)

        # 分析结果
        success_results = [r for r in self.results if r["success"]]
        success_count = len(success_results)

        if success_results:
            times = [r["time"] for r in success_results]
            tokens_used = [r.get("tokens", 0) for r in success_results]

            print(f"\n测试结果:")
            print(f"  成功率: {success_count}/{total} ({success_count / total * 100:.1f}%)")
            print(f"  平均响应时间: {sum(times) / len(times):.3f}s")
            print(f"  最快响应: {min(times):.3f}s")
            print(f"  最慢响应: {max(times):.3f}s")

            if tokens_used:
                print(f"\nToken统计:")
                print(f"  总Token数: {sum(tokens_used)}")
                print(f"  平均Token/请求: {sum(tokens_used) / len(tokens_used):.1f}")
                print(f"  最少Token: {min(tokens_used)}")
                print(f"  最多Token: {max(tokens_used)}")

            # 如果收集到了详细的token统计
            if self.token_stats["total_tokens"]:
                print(f"\n详细Token使用:")
                print(f"  提示Token总数: {sum(self.token_stats['prompt_tokens'])}")
                print(f"  补全Token总数: {sum(self.token_stats['completion_tokens'])}")
                print(f"  Token总计: {sum(self.token_stats['total_tokens'])}")
                print(
                    f"  平均提示Token: {sum(self.token_stats['prompt_tokens']) / len(self.token_stats['prompt_tokens']):.1f}")
                print(
                    f"  平均补全Token: {sum(self.token_stats['completion_tokens']) / len(self.token_stats['completion_tokens']):.1f}")

        else:
            print(f"\n测试结果: 所有请求都失败了")

        # 显示错误
        errors = [r for r in self.results if not r["success"]]
        if errors:
            print(f"\n错误详情 ({len(errors)}个):")
            error_types = {}
            for e in errors:
                error_type = e.get("status", "unknown")
                error_types[error_type] = error_types.get(error_type, 0) + 1

            for error_type, count in error_types.items():
                print(f"  {error_type}: {count}次")

            # 显示前几个错误的详细信息
            if len(errors) <= 5:
                for e in errors:
                    print(f"    请求#{e['id']}: {e.get('status')} - {e.get('error', '')}")
            else:
                print(f"  （显示前5个错误）")
                for e in errors[:5]:
                    print(f"    请求#{e['id']}: {e.get('status')} - {e.get('error', '')}")

        print(f"\n测试完成时间: {time.strftime('%Y-%m-%d %H:%M:%S')}")


if __name__ == "__main__":
    tester = SimpleTester()
    asyncio.run(tester.run(10, 5))