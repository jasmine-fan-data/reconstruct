# -*- coding: utf-8 -*-

import json
from typing import Dict, Any
from collections.abc import Generator as GenType

from log import logger
from response import ResMsg, ResponseCode, ResponseMessage
from operators.answer_aggregator.core import call_llm_for_answer


def _bool_from_any(value) -> bool:
    """
    将各种形式的布尔配置统一转换为 bool。
    """
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() == "true"
    return bool(value)


def _extract_answer_from_stream(stream_gen: GenType):
    """
    兜底：如果非流式调用意外返回了生成器（流式结果），
    按 OpenAI / QwQ 的 SSE 格式解析出文本和 reference。
    仅用于异常场景，正常不会触发。
    """
    answer_parts = []
    reference = []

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
                answer_parts.append(content_piece)

            # 尝试从 delta.reference 里取一次完整 reference
            if not reference:
                ref = delta.get("reference")
                if isinstance(ref, list):
                    reference = ref

    except Exception:
        logger.exception("解析流式结果时发生异常")

    return "".join(answer_parts).strip(), reference


def run(inputs: Dict[str, Any]):
    """
    答案聚合算子对外统一入口。

    - 入参：
      - query: 用户问题
      - candidate_docs: 筛选后的候选文档
      - llm_service: LLM 调用配置

    - 非流式返回：
      {
        "code": 200,
        "msg": "请求成功",
        "data": {  # 这里是完整的 chat.completion JSON，已在 message.reference 注入参考文档
          "id": "...",
          "object": "chat.completion",
          "model": "...",
          "choices": [...],
          "usage": {...}
        }
      }

    - 流式返回：
      直接返回一个生成器，yield 形如：
      "data: {...json...}\\n"
      "data: [DONE]\\n"
    """
    resp = ResMsg()
    try:
        candidate_docs = inputs.get("candidate_docs") or []
        llm_service = inputs.get("llm_service") or {}
        query = inputs.get("query", "")

        # 基本参数校验
        if not llm_service:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=ResponseMessage.PARAM_FAIL,
                data={}
            )
            return resp.data

        stream = _bool_from_any(llm_service.get("stream", False))

        # 流式：直接透传生成器，由上层以 text/event-stream 输出
        if stream:
            return call_llm_for_answer(
                llm_cfg=llm_service,
                query=query,
                candidate_docs=candidate_docs,
                stream=True
            )

        # 非流式：期望得到完整 JSON
        r = call_llm_for_answer(
            llm_cfg=llm_service,
            query=query,
            candidate_docs=candidate_docs,
            stream=False
        )

        # 理论上 r 一定是 dict，这里只是兜底
        if isinstance(r, GenType):
            logger.warning("非流式模式下收到了生成器结果，尝试按流式结果进行解析")
            answer, reference = _extract_answer_from_stream(r)
            # 兜底构造一个最小的 chat.completion 结构，避免调用方崩溃
            minimal = {
                "id": "",
                "object": "chat.completion",
                "model": llm_service.get("model_name", ""),
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": answer,
                            "reference": reference
                        },
                        "finish_reason": "stop"
                    }
                ]
            }
            resp.update(
                code=ResponseCode.SUCCESS,
                msg=ResponseMessage.SUCCESS,
                data=minimal
            )
            return resp.data

        if not isinstance(r, dict):
            logger.error(f"LLM 返回了未知类型: {type(r)}，无法解析")
            resp.update(
                code=ResponseCode.BUSINESS_FAIL,
                msg=ResponseMessage.BUSINESS_FAIL,
                data={}
            )
            return resp.data

        # 正常情况：r 就是完整的 OpenAI 风格 JSON，已在 core.py 里注入 reference
        resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data=r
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
                "content": "我信用卡被冻结了咋办啊？"
            }
        ],
        "rewritten_query": "我信用卡被冻结了怎么办？",
        "expanded_queries": [
            "我信用卡被冻结了如何去办？",
            "信用卡被冻结了如何解冻",
            "信用卡被冻结了如何处理"
        ],
        "candidate_docs": [
            {
                "doc_id": "doc_3421",
                "chunk_id": "chunk_3421",
                "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服热线或前往营业网点核验身份后解除。",
                "corpus": "信用卡被冻结通常是由于风险监控机制触发。可拨打官方客服热线或携带身份证前往银行营业网点进行身份核验，以解除冻结状态。",
                "source_file": "信用卡风险管理办法.pdf"
            },
            {
                "doc_id": "doc_1187",
                "chunk_id": "chunk_1187",
                "content": "当信用卡出现异常交易或长时间未激活时，会被冻结。可通过手机银行进行在线申请解冻。",
                "corpus": "当信用卡出现异常交易或未激活时，系统可能出于风控原因将其冻结，客户可通过手机银行尝试解冻。",
                "source_file": "手机银行使用指引.docx"
            }
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen2.5-7B-Instruct",
            "stream": True,
            "temperature": 0.3,
            "is_think": True,
            "system_prompt": "你是一名银行客服，请基于候选内容整合后给用户一个清晰、准确的回答。"
        }
    }

    result = run(demo_input)

    # 流式 => generator
    if hasattr(result, "__iter__") and not isinstance(result, dict):
        print(">>> 流式输出开始")
        for part in result:
            print(part, end="")
        print("\n>>> 流式输出结束")
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))