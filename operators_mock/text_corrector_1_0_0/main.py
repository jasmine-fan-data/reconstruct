# -*- coding: utf-8 -*-

import json
from typing import Dict, Any, List

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage

# 假设 core.py 中提供了处理文本纠错的核心 LLM 调用逻辑
from core import call_llm_for_correction


def run(inputs: Dict[str, Any]):
    """
    文本纠错算子对外统一入口（仅支持非流式输出）。

    - 入参：
      - input_text: 待纠错的文本
      - correct_prompt: 纠错提示词
      - llm_service: LLM 调用配置
      - messages: 历史会话（可选）

    - 返回格式：
      {
        "code": 200,
        "msg": "请求成功",
        "data": {
          "corrected_text": "今天的天气真的很不错，我们去打篮球吧。"
        }
      }
    """
    resp = ResMsg()
    try:
        input_text = inputs.get("input_text", "").strip()
        llm_service = inputs.get("llm_service") or {}
        correct_prompt = inputs.get("correct_prompt", "")
        messages: List[Dict[str, Any]] = inputs.get("messages") or []

        # 基本参数校验
        if not input_text or not llm_service:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=ResponseMessage.PARAM_FAIL,
                data={}
            )
            return resp.data

        # 强制使用非流式调用获取完整结果
        r = call_llm_for_correction(
            llm_cfg=llm_service,
            input_text=input_text,
            correct_prompt=correct_prompt,
            messages=messages
        )

        # 正常非流式情况：解析 core 返回的数据
        # 兼容 core 返回纯字符串 或者 返回 {"corrected_text": "..."} 字典
        final_data = {}
        if isinstance(r, str):
            final_data = {"corrected_text": r.strip()}
        elif isinstance(r, dict) and "corrected_text" in r:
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
                "content": "帮我修改一下这句话里面的错别字。"
            },
            {
                "role": "assistant",
                "content": "好的，请发送您需要纠错的文本。"
            }
        ],
        "input_text": "今天地天气真不挫，我们去打烂球把",
        "correct_prompt": "你是一个专业的文本润色与纠错助手。请检查输入文本中的错别字、语法错误和标点问题，并直接输出纠错后的文本，不需要任何解释。",
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        }
    }

    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))