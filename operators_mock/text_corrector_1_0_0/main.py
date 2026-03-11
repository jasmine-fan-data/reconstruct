# -*- coding: utf-8 -*-

import json
from typing import Dict, Any, List
from collections.abc import Generator as GenType

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage

# 假设 core.py 中提供了处理文本纠错的核心 LLM 调用逻辑
from core import call_llm_for_correction


def _bool_from_any(value) -> bool:
    """
    将各种形式的布尔配置统一转换为 bool。
    """
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() == "true"
    return bool(value)


def _extract_text_from_stream(stream_gen: GenType) -> str:
    """
    兜底：如果非流式调用意外返回了生成器（流式结果），
    按 OpenAI 的 SSE 格式解析出纯文本。
    仅用于异常场景，正常不会触发。
    """
    text_parts = []

    try:
        for line in stream_gen:
            if not line:
                continue
            text = line.strip()
            if not text.startswith("data:"):
                continue

            json_text = text[len("data:"):].strip()
            if json_text == "[DONE]":
                break

            try:
                obj = json.loads(json_text)
            except Exception:
                continue

            choices = obj.get("choices") or []
            if not choices:
                continue

            delta = choices[0].get("delta") or {}
            content_piece = delta.get("content")
            if content_piece:
                text_parts.append(content_piece)

    except Exception:
        logger.exception("解析流式结果时发生异常")

    return "".join(text_parts).strip()


def run(inputs: Dict[str, Any]):
    """
    文本纠错算子对外统一入口。

    - 入参：
      - input_text: 待纠错的文本
      - correct_prompt: 纠错提示词
      - llm_service: LLM 调用配置
      - messages: 历史会话（可选）

    - 非流式返回：
      {
        "code": 200,
        "msg": "请求成功",
        "data": {
          "corrected_text": "今天的天气真的很不错，我们去打篮球吧。"
        }
      }

    - 流式返回：
      直接返回一个生成器，yield 形如：
      "data: {...json...}\\n"
      "data: [DONE]\\n"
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

        stream = _bool_from_any(llm_service.get("stream", False))

        # 流式：直接透传生成器，由上层以 text/event-stream 输出
        if stream:
            return call_llm_for_correction(
                llm_cfg=llm_service,
                input_text=input_text,
                correct_prompt=correct_prompt,
                messages=messages,
                stream=True
            )

        # 非流式：期望得到完整结果
        r = call_llm_for_correction(
            llm_cfg=llm_service,
            input_text=input_text,
            correct_prompt=correct_prompt,
            messages=messages,
            stream=False
        )

        # 兜底：如果意外收到了生成器
        if isinstance(r, GenType):
            logger.warning("非流式模式下收到了生成器结果，尝试按流式结果进行解析")
            corrected_text = _extract_text_from_stream(r)
            resp.update(
                code=ResponseCode.SUCCESS,
                msg=ResponseMessage.SUCCESS,
                data={"corrected_text": corrected_text}
            )
            return resp.data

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
        "input_text": "今天的天气真的很不错，我们去打蓝球把。",
        "correct_prompt": "你是一个专业的文本润色与纠错助手。请检查输入文本中的错别字、语法错误和标点问题，并直接输出纠错后的文本，不需要任何解释。",
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        }
    }

    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))