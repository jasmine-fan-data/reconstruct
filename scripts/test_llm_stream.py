# -*- coding: utf-8 -*-

import sys
import asyncio
from pathlib import Path
from typing import List

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scheduler.app.core.template.llm_stream_executor import LlmStreamExecutor


async def main():
    chunks: List[str] = []

    async def chunk_callback(delta_text: str):
        """
        流式回调函数：
        每收到一个模型输出片段，就会进入这里。
        """
        chunks.append(delta_text)
        print(delta_text, end="", flush=True)

    inputs = {
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        },
        "system_prompt": "你是一个严谨的中文技术助手。",
        "messages": [
            {
                "role": "user",
                "content": "请用三句话解释什么是流式输出 SSE。",
            }
        ],
        "temperature": 0.7,
        "top_p": 0.8,
        "max_tokens": 512,
    }

    print("开始请求模型流式输出：\n")

    result = await LlmStreamExecutor.execute(
        inputs=inputs,
        chunk_callback=chunk_callback,
        timeout_seconds=120.0,
    )

    print("\n\n流式输出结束")
    print("\n完整返回结果：")
    print(result)

    print("\n拼接后的完整文本：")
    print("".join(chunks))


if __name__ == "__main__":
    asyncio.run(main())