# -*- coding: utf-8 -*-

import json
from typing import Dict, Any, List

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage

# 假设 core.py 中提供了处理文本风格转换的核心 LLM 调用逻辑
from core import call_llm_for_style_transfer


def run(inputs: Dict[str, Any]):
    """
    文本风格转换算子对外统一入口（仅支持非流式）。

    - 入参：
      - messages: 待补全的对话消息列表（支持多轮对话上下文）
      - input_text: 待风格转换的文本
      - llm_service: LLM 调用配置
      - style_config: 目标风格选项
      - extra_prompt: 自定义提示词（style_config为other时必填）

    - 返回格式：
      {
        "code": 200,
        "msg": "请求成功",
        "data": {
          "transfered_text": "风格转换后的文本内容"
        }
      }
    """
    resp = ResMsg()
    try:
        # 解析入参
        messages: List[Dict[str, Any]] = inputs.get("messages", [])
        input_text = inputs.get("input_text", "").strip()
        llm_service = inputs.get("llm_service") or {}
        style_config = inputs.get("style_config", "").strip()
        extra_prompt = inputs.get("extra_prompt", "").strip()

        # 基础参数校验
        if not messages or not input_text or not llm_service or not style_config:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=ResponseMessage.PARAM_FAIL,
                data={}
            )
            return resp.data

        # 特殊校验：style_config为other时，extra_prompt必填
        if style_config == "other" and not extra_prompt:
            logger.error("style_config为other时，extra_prompt参数不能为空")
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg="自定义风格时，提示词参数extra_prompt不能为空",
                data={}
            )
            return resp.data

        # 调用核心风格转换逻辑
        r = call_llm_for_style_transfer(
            llm_cfg=llm_service,
            input_text=input_text,
            style_config=style_config,
            extra_prompt=extra_prompt,
            messages=messages
        )

        # 解析 core 返回的数据
        final_data = {}
        if isinstance(r, str):
            final_data = {"transfered_text": r.strip()}
        elif isinstance(r, dict) and "transfered_text" in r:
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
        "messages":[
            {
              "role": "user",
              "content": "帮我把这段话转换成温柔、亲切的客服语气。"
            },
            {
              "role": "assistant",
              "content": "没问题，请发送您需要转换风格的文本。"
            },
            {
              "role": "user",
              "content": "您的信用卡已逾期90天，已被系统冻结。请立即结清欠款，否则将影响个人征信记录。"
            }
        ],
        "input_text": "您的信用卡已逾期90天，已被系统冻结。请立即结清欠款，否则将影响个人征信记录。",
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        },
        "style_config": "other",
        "extra_prompt": "温柔、亲切、带有安抚情绪的客服语气，多用敬语和语气词"
    }

    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))