# -*- coding: utf-8 -*-

import json
from typing import Dict, Any, List

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage

# 假设 core.py 中提供了处理文本润色的核心 LLM 调用逻辑
from core import call_llm_for_polish


def run(inputs: Dict[str, Any]):
    """
    文本润色算子对外统一入口（仅支持非流式）。

    - 入参：
      - input_text: 待润色的文本
      - polish_prompt: 润色提示词
      - llm_service: LLM 调用配置
      - messages: 历史会话（可选）

    - 返回格式：
      {
        "code": 200,
        "msg": "请求成功",
        "data": {
          "polished_text": "该方案总体具备可行性，但部分细节仍有待进一步明确与完善。"
        }
      }
    """
    resp = ResMsg()
    try:
        input_text = inputs.get("input_text", "").strip()
        llm_service = inputs.get("llm_service") or {}
        polish_prompt = inputs.get("polish_prompt", "")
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
        r = call_llm_for_polish(
            llm_cfg=llm_service,
            input_text=input_text,
            polish_prompt=polish_prompt,
            messages=messages
        )

        # 解析 core 返回的数据
        # 兼容 core 返回纯字符串 或者 返回 {"polished_text": "..."} 字典
        final_data = {}
        if isinstance(r, str):
            final_data = {"polished_text": r.strip()}
        elif isinstance(r, dict) and "polished_text" in r:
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
                "content": "帮我把这段工作反馈写得更正式、商务一点。"
            },
            {
                "role": "assistant",
                "content": "没问题，请发送您需要润色的文本内容。"
            }
        ],
        "input_text": "这个方案还行，就是有些细节没讲清楚，还需要再改改。",
        "polish_prompt": "你是一个专业的文本润色助手。请将输入的文本润色得更加正式、商务，适合用于公司内部的工作汇报，不改变原意直接输出结果。",
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        }
    }

    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))