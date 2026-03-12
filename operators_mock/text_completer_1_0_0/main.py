# -*- coding: utf-8 -*-

import json
from typing import Dict, Any, List

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage

# 假设 core.py 中提供了处理文本补全的核心 LLM 调用逻辑
from core import call_llm_for_complete


def run(inputs: Dict[str, Any]):
    """
    文本补全算子对外统一入口（仅支持非流式）。

    - 入参：
      - input_text: 待补全的文本
      - complete_prompt: 补全提示词
      - llm_service: LLM 调用配置
      - messages: 历史会话（可选）

    - 返回格式：
      {
        "code": 200,
        "msg": "请求成功",
        "data": {
          "completed_text": "补全后的完整文本内容"
        }
      }
    """
    resp = ResMsg()
    try:
        input_text = inputs.get("input_text", "").strip()
        llm_service = inputs.get("llm_service") or {}
        complete_prompt = inputs.get("complete_prompt", "")
        messages: List[Dict[str, Any]] = inputs.get("messages") or []

        # 基本参数校验
        if not input_text or not llm_service:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=ResponseMessage.PARAM_FAIL,
                data={}
            )
            return resp.data

        # 仅非流式调用大模型
        r = call_llm_for_complete(
            llm_cfg=llm_service,
            input_text=input_text,
            complete_prompt=complete_prompt,
            messages=messages
        )

        # 解析 core 返回的数据
        # 兼容 core 返回纯字符串 或者 返回 {"completed_text": "..."} 字典
        final_data = {}
        if isinstance(r, str):
            final_data = {"completed_text": r.strip()}
        elif isinstance(r, dict) and "completed_text" in r:
            final_data = r
        else:
            logger.error(f"LLM 返回了未知类型或缺失关键字段: {r}，无法解析")
            resp.update(
                code=ResponseCode.BUSINESS_FAIL,
                msg=ResponseMessage.BUSINESS_FAIL,
                data={}
            )
            return resp.data

        resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data=final_data
        )
        return resp.data

    except Exception:
        logger.exception("run() 内发生业务异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL,
            data={}
        )
        return resp.data


if __name__ == "__main__":
    demo_input = {
        "messages": [
            {
                "role": "user",
                "content": "帮我把这段项目总结的开头补全，要正式、专业。"
            },
            {
                "role": "assistant",
                "content": "没问题，请发送您需要补全的文本内容。"
            }
        ],
        "input_text": "本季度项目推进，取得了一定成果，",
        "complete_prompt": "你是一个专业的文本补全助手。请根据输入的文本上下文，补全内容使其完整、正式、专业，适合用于公司项目总结汇报，不改变原意且逻辑连贯，直接输出补全后的完整文本。",
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        }
    }

    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))