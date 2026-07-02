# -*- coding: utf-8 -*-
"""
result_formatter 算子入口
根据指标查询结果调用 LLM 生成自然语言回答，并附带 Markdown 表格内容。
"""
from __future__ import annotations

import json
import uuid
from typing import Any

from log import logger
from response import ResponseCode, ResponseMessage, ResMsg
from core import generate_answer_with_tables, LLMServiceError


# ---------------------------------------------------------------------------
# 默认数据 / 参数校验
# ---------------------------------------------------------------------------
def _default_data(model_name: str = "unknown", error_msg: str = "") -> dict[str, Any]:
    """返回默认的 OpenAI 兼容响应结构。"""
    content = f"抱歉，处理过程中出现异常: {error_msg}" if error_msg else ""
    return {
        "id": f"chatcmpl-{uuid.uuid4()}",
        "object": "chat.completion",
        "model": model_name,
        "choices": [{
            "index": 0,
            "message": {
                "role": "assistant",
                "content": content,
                "reference": [],
            },
            "finish_reason": "stop",
        }],
        "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
    }


def _validate(inputs: dict) -> tuple[dict | None, str | None]:
    """校验入口参数。返回 (规范化参数, None) 或 (None, 错误消息)。"""
    messages = inputs.get("messages", [])
    if not messages:
        return None, "messages 不能为空"
    if not isinstance(messages, list):
        return None, "messages 必须是数组类型"

    query_result = inputs.get("query_result", [])
    if not isinstance(query_result, list):
        return None, "query_result 必须是数组类型"

    llm_service = inputs.get("llm_service") or {}
    if not llm_service:
        return None, "llm_service 不能为空"
    if not llm_service.get("base_url"):
        return None, "llm_service.base_url 不能为空"
    if not llm_service.get("api_key"):
        return None, "llm_service.api_key 不能为空"

    return {
        "messages": messages,
        "query_result": query_result,
        "llm_service": llm_service,
        "rewritten_query": inputs.get("rewritten_query", ""),
    }, None


# ---------------------------------------------------------------------------
# 算子入口
# ---------------------------------------------------------------------------
def run(inputs: dict[str, Any]) -> dict:
    """
    result_formatter 算子入口。算子保证不向外抛异常，所有错误以标准响应返回。

    输入参数：
    - messages: list, 必填, 用户对话历史
    - query_result: list, 必填, index_query_caller 算子的输出结果
    - llm_service: dict, 必填, LLM 服务配置（base_url / api_key / model_name 等）
    - rewritten_query: str, 可选, 重写后的问题
    - expanded_queries: list, 可选, 扩展后的问题列表

    输出：
    - {code, msg, data: {OpenAI 格式响应}}
    """
    logger.info("result_formatter 算子开始执行")
    resp = ResMsg(data=_default_data())

    params, err = _validate(inputs)
    if err is not None:
        logger.error(f"参数校验失败: {err}")
        resp.update(code=ResponseCode.PARAM_FAIL, msg=f"参数校验失败：{err}")
        return resp.data

    messages = params["messages"]
    query_result = params["query_result"]
    llm_service = params["llm_service"]
    model_name = llm_service.get("model_name", "unknown")

    logger.info(f"输入参数 ===> 对话轮数: {len(messages)}, 数据场景数: {len(query_result)}")
    if params["rewritten_query"]:
        logger.info(f"重写后的问题: {params['rewritten_query']}")

    try:
        result = generate_answer_with_tables(messages, query_result, llm_service)
        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=result)
        return resp.data
    except LLMServiceError as e:
        logger.error(f"LLM 服务调用失败: {e}")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=f"业务处理失败: {e}",
            data=_default_data(model_name, str(e)),
        )
        return resp.data
    except Exception as e:
        logger.exception("result_formatter 执行异常")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=f"业务处理失败: {e}",
            data=_default_data(model_name, str(e)),
        )
        return resp.data


if __name__ == "__main__":
    # 测试用例 1：单场景（cwfx_index）
    demo_input_1 = {
        "messages": [
            {
                "role": "user",
                "content": "2023年上海分行和北京分行的营业收入和营业利润是多少？"
            }
        ],
        "rewritten_query": "2023年上海分行和北京分行的营业收入和营业利润是多少？",
        "expanded_queries": [],
        "query_result": [
            {
                "request_type": "mdi",
                "scene": "ncma_index",
                "data": "[{\"kpi_id\":\"营业收入\",\"org_name\":\"上海分行\",\"org_id\":\"310001\",\"area_name\":\"华东\",\"kpi_value\":1000000.0,\"statis_dt\":\"2023-12-31\",\"rank\":1},{\"kpi_id\":\"营业利润\",\"org_name\":\"上海分行\",\"org_id\":\"310001\",\"area_name\":\"华东\",\"kpi_value\":250000.0,\"statis_dt\":\"2023-12-31\",\"rank\":1},{\"kpi_id\":\"营业收入\",\"org_name\":\"北京分行\",\"org_id\":\"100001\",\"area_name\":\"华北\",\"kpi_value\":850000.0,\"statis_dt\":\"2023-12-31\",\"rank\":2}]"
            }
        ],
        "llm_service": {
            "base_url": "http://msmpllm.spdb.com:8080/09t2ly/v1/chat/completions",
            "api_key": "o4ncynog7j74gl91az6gu5w0jwv5vqca",
            "model_name": "qwen"
        }
    }

    print("=" * 80)
    print("测试用例 1：单场景")
    print("=" * 80)
    print(json.dumps(run(demo_input_1), ensure_ascii=False, indent=2))

    # 测试用例 2：多场景
    demo_input_2 = {
        "messages": [
            {
                "role": "user",
                "content": "帮我看一下2023年零售业和制造业的资产收益率，以及浦发银行的监管指标"
            }
        ],
        "query_result": [
            {
                "request_type": "mdi",
                "scene": "cwfx_index",
                "data": "[{\"idx_name\":\"资产收益率\",\"idx_cd\":\"CWFX001\",\"idy_name\":\"零售业\",\"idy_cd\":\"HY001\",\"COCAZ00010013BA1001M\":12.5,\"idx_dt\":\"2023-12-31\",\"RANK\":1},{\"idx_name\":\"净资产收益率\",\"idx_cd\":\"CWFX002\",\"idy_name\":\"制造业\",\"idy_cd\":\"HY002\",\"COCAZ00010013BA1001M\":15.8,\"idx_dt\":\"2023-12-31\",\"RANK\":2}]"
            },
            {
                "request_type": "mdi",
                "scene": "jg_index",
                "data": "[{\"BRANCH\":\"浦发银行\",\"DATE_DT\":\"2023-12-31\",\"kpi_id\":\"资本充足率\",\"kpi_value\":0.00158},{\"BRANCH\":\"浦发银行\",\"DATE_DT\":\"2023-12-31\",\"kpi_id\":\"流动性覆盖率\",\"kpi_value\":0.01205}]"
            }
        ],
        "llm_service": {
            "base_url": "http://msmpllm.spdb.com:8080/09t2ly/v1/chat/completions",
            "api_key": "o4ncynog7j74gl91az6gu5w0jwv5vqca",
            "model_name": "qwen"
        }
    }
    

    print("\n" + "=" * 80)
    print("测试用例 2：多场景")
    print("=" * 80)
    print(json.dumps(run(demo_input_2), ensure_ascii=False, indent=2))

    # 测试用例 3：参数校验失败
    print("\n" + "=" * 80)
    print("测试用例 3：参数校验失败（messages 为空）")
    print("=" * 80)
    print(json.dumps(run({"messages": [], "query_result": []}), ensure_ascii=False, indent=2))
