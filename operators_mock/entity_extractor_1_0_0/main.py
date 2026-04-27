# -*- coding: utf-8 -*-

import json
from log import logger
from core import extract_entities
from response import ResponseCode, ResponseMessage, ResMsg


# 实体字段列表，与 operator.yml output_params 保持一致
_ENTITY_FIELDS = [
    "kpi_name",
    "statis_dt",
    "hy_name",
    "cust_scale_name",
    "org_name",
    "meter",
    "province_name",
    "area_name",
    "branch_name",
]

_ALLOWED_ROLES = {"system", "user", "assistant"}


def _default_data() -> dict:
    """返回空实体结构，meter 默认为 '元'。"""
    data = {field: [] for field in _ENTITY_FIELDS}
    data["meter"] = [{"item": "元"}]
    return data


def _validate(inputs: dict) -> tuple[dict | None, str | None]:
    """校验入口参数，返回 (归一化结果, None) 或 (None, 错误信息)。"""

    # messages 校验
    messages_raw = inputs.get("messages")
    if not isinstance(messages_raw, list) or not messages_raw:
        return None, "messages 必须为非空数组"

    messages: list[dict[str, str]] = []
    for i, msg in enumerate(messages_raw):
        if not isinstance(msg, dict):
            return None, f"messages[{i}] 必须为对象"
        role = msg.get("role")
        content = msg.get("content")
        if role is None or content is None:
            return None, f"messages[{i}] 需包含 role 与 content 字段"
        if not isinstance(role, str) or role not in _ALLOWED_ROLES:
            return None, f"messages[{i}].role 必须为 system/user/assistant 之一"
        if not isinstance(content, str) or not content.strip():
            return None, f"messages[{i}].content 必须为非空字符串"
        messages.append({"role": role, "content": content})

    # llm_service 校验
    llm_service_raw = inputs.get("llm_service")
    if not isinstance(llm_service_raw, dict):
        return None, "llm_service 必须为对象"

    base_url = llm_service_raw.get("base_url")
    api_key = llm_service_raw.get("api_key")
    model_name = llm_service_raw.get("model_name") or llm_service_raw.get("model")
    if not isinstance(base_url, str) or not base_url.strip():
        return None, "llm_service.base_url 必须为非空字符串"
    if not isinstance(api_key, str) or not api_key.strip():
        return None, "llm_service.api_key 必须为非空字符串"
    if not isinstance(model_name, str) or not model_name.strip():
        return None, "llm_service.model_name 必须为非空字符串"

    llm_service = dict(llm_service_raw)
    llm_service["base_url"] = base_url.strip()
    llm_service["api_key"] = api_key.strip()
    llm_service["model_name"] = model_name.strip()

    # 可选参数透传
    rewritten_query = str(inputs.get("rewritten_query") or "").strip()
    expanded_queries = inputs.get("expanded_queries") or []

    return {
        "messages": messages,
        "llm_service": llm_service,
        "rewritten_query": rewritten_query,
        "expanded_queries": expanded_queries,
    }, None


def _resolve_query(validated: dict) -> str:
    """按优先级提取查询文本：rewritten_query > expanded_queries > messages 末条用户消息。"""
    if validated["rewritten_query"]:
        return validated["rewritten_query"]

    expanded = validated["expanded_queries"]
    if expanded:
        first = expanded[0]
        q = first.get("query", "") if isinstance(first, dict) else str(first)
        if q.strip():
            return q.strip()

    user_messages = [m for m in validated["messages"] if m["role"] == "user"]
    if user_messages:
        return user_messages[-1]["content"]

    return ""


def run(inputs: dict) -> dict:
    """
    实体抽取算子入口函数

    输入参数：
    - messages: array, 必填, 多轮对话消息历史
    - rewritten_query: string, 可选, 重写后的问题
    - expanded_queries: array, 可选, 问题扩展后的输入
    - llm_service: json, 必填, LLM服务连接信息
    """
    resp = ResMsg(data=_default_data())

    try:
        validated, err = _validate(inputs)
        if err:
            resp.update(code=ResponseCode.PARAM_FAIL, msg=f"{ResponseMessage.PARAM_FAIL}: {err}")
            return resp.data

        query = _resolve_query(validated)
        if not query:
            resp.update(code=ResponseCode.PARAM_FAIL, msg=f"{ResponseMessage.PARAM_FAIL}: 无法获取有效的查询内容")
            return resp.data

        logger.info(f"entity_extractor 输入参数 ===> query: {query}, messages: {len(validated['messages'])} 条")

        entities = extract_entities(
            llm_service=validated["llm_service"],
            query=query,
            messages=validated["messages"],
        )

        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=entities)

    except Exception as e:
        logger.exception("entity_extractor 执行异常")
        resp.update(code=ResponseCode.BUSINESS_FAIL, msg=f"{ResponseMessage.BUSINESS_FAIL}: {e}")

    return resp.data


if __name__ == "__main__":
    demo_input = {
        "messages": [
            {
                "role": "user",
                "content": "2023年通用设备制造业小型和中型企业在长三角地区的流动资产周转率客群均值怎么样？单位为万元",
            },
            {"role": "assistant", "content": "我可以帮您查询这个数据，请稍等"},
            {"role": "user", "content": "帮我看一下去年的数据"},
        ],
        "rewritten_query": "2023年通用设备制造业小型和中型企业在长三角以及华南地区的流动资产周转率客群均值怎么样？单位为万元",
        "expanded_queries": [],
        "llm_service": {
            "base_url": "https://api.example.com/v1",
            "api_key": "sk-xxxx",
            "model_name": "Qwen/Qwen3-14B",
        },
    }

    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))
