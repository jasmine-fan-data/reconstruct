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
    支持: True/False, "true"/"false", 1/0 等。
    """
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() == "true"
    return bool(value)


def _extract_answer_from_stream(stream_gen: GenType, candidate_docs):
    """
    兜底：如果非流式调用意外返回了生成器（流式结果），
    尝试按 OpenAI / SiliconFlow 的 SSE 格式解析出 answer 文本。
    """
    answer_parts = []

    try:
        for line in stream_gen:
            if not line:
                continue
            text = line.strip()
            if not text:
                continue

            # 兼容 SSE: 以 "data:" 开头
            if text.startswith("data:"):
                text = text[len("data:"):].strip()

            # 结束标记
            if text == "[DONE]":
                break

            # 每一行都是一个 JSON chunk
            try:
                obj = json.loads(text)
            except Exception:
                # 如果不是 JSON，就直接忽略这行
                continue

            choices = obj.get("choices") or []
            if not choices:
                continue

            # OpenAI/SiliconFlow 流式：delta.content 中逐块给内容
            delta = choices[0].get("delta") or {}
            content_piece = delta.get("content")
            if content_piece:
                answer_parts.append(content_piece)
    except Exception:
        logger.exception("解析流式结果时发生异常")

    answer = "".join(answer_parts).strip()
    reference = [d.get("source_file", "") for d in candidate_docs]
    return answer, reference


def run(inputs: Dict[str, Any]):
    resp = ResMsg()
    try:
        candidate_docs = inputs.get("candidate_docs") or []
        llm_service = inputs.get("llm_service") or {}
        query = inputs.get("query", "")

        # 统一规范 stream
        raw_stream = llm_service.get("stream", False)
        stream = _bool_from_any(raw_stream)

        if not candidate_docs or not llm_service:
            resp.update(
                code=ResponseCode.PARAM_FAIL,
                msg=ResponseMessage.PARAM_FAIL,
                data={"answer": "", "reference": []}
            )
            return resp.data

        # 流式模式：直接把生成器返回给上一层（比如 FastAPI SSE）
        if stream:
            return call_llm_for_answer(
                llm_cfg=llm_service,
                query=query,
                candidate_docs=candidate_docs,
                stream=True
            )

        # 非流式模式：期望得到一个 JSON dict
        r = call_llm_for_answer(
            llm_cfg=llm_service,
            query=query,
            candidate_docs=candidate_docs,
            stream=False
        )

        # 兜底：如果这里意外得到的是生成器，则尝试按流式解析
        if isinstance(r, GenType):
            logger.warning("非流式模式下收到了生成器结果，尝试按流式结果进行解析")
            answer, reference = _extract_answer_from_stream(r, candidate_docs)

            resp.update(
                code=ResponseCode.SUCCESS,
                msg=ResponseMessage.SUCCESS,
                data={"answer": answer, "reference": reference}
            )
            return resp.data

        # 正常情况：r 是完整 JSON
        if not isinstance(r, dict):
            logger.error(f"LLM 返回了未知类型: {type(r)}，无法解析")
            resp.update(
                code=ResponseCode.BUSINESS_FAIL,
                msg=ResponseMessage.BUSINESS_FAIL,
                data={"answer": "", "reference": []}
            )
            return resp.data

        answer = r["choices"][0]["message"]["content"]
        reference = [d.get("source_file", "") for d in candidate_docs]

        resp.update(
            code=ResponseCode.SUCCESS,
            msg=ResponseMessage.SUCCESS,
            data={"answer": answer, "reference": reference}
        )
        return resp.data

    except Exception:
        logger.exception("run() 内发生业务异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=ResponseMessage.BUSINESS_FAIL,
            data={"answer": "", "reference": []}
        )
        return resp.data


if __name__ == "__main__":
    demo_input = {
        "query": "信用卡被冻结后怎么解除？",
        "candidate_docs": [
            {
                "doc_id": "doc_3421",
                "content": "信用卡被冻结通常是由于风险监控触发，可通过拨打客服电话或前往网点核验身份后解除。",
                "source_file": "信用卡风险管理办法.pdf",
            },
            {
                "doc_id": "doc_1187",
                "content": "若因长时间未激活导致冻结，可登录手机银行进行在线申请解冻。",
                "source_file": "手机银行使用指引.docx",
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
