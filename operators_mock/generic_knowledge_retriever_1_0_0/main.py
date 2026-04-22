# -*- coding: utf-8 -*-

import json
from typing import Dict, Any
from log import logger
from response import ResponseCode, ResponseMessage, ResMsg
from core import generic_search


VALID_RETRIEVAL_MODES = {"vector", "fulltext", "hybrid"}
REQUIRED_VECTOR_STORE_FIELDS = ["TRS_DATABASE_HOSTS", "TRS_DATABASE_DB", "TRS_DATABASE_LICENSE"]
REQUIRED_EMBEDDING_FIELDS = [
    "ModelSDKUrl",
    "SourceSysId",
    "ConsumerId",
    "ServiceAdr",
    "ServiceAction",
    "ApiName",
]


def _map_exception_to_code(exception: Exception) -> int:
    """
    将异常类型映射到错误代码

    Args:
        exception: 异常对象

    Returns:
        int: 错误代码（510-515）
    """
    exception_type = type(exception).__name__
    error_msg = str(exception).lower()

    # 根据异常类型和错误消息映射到不同的错误代码
    if "connection" in exception_type or "network" in error_msg:
        return ResponseCode.INDEX_CONNECTION_ERROR
    elif "timeout" in exception_type or "timeout" in error_msg:
        return ResponseCode.INDEX_TIMEOUT
    elif "notfound" in exception_type or "not exist" in error_msg or "not found" in error_msg:
        return ResponseCode.INDEX_NOT_FOUND
    elif "embedding" in error_msg or "embed" in error_msg:
        return ResponseCode.EMBEDDING_SERVICE_ERROR
    elif "vector" in error_msg or "database" in error_msg:
        return ResponseCode.VECTOR_STORE_ERROR
    elif "filter" in error_msg or "syntax" in error_msg:
        return ResponseCode.FILTER_EXPRESSION_ERROR
    else:
        return ResponseCode.UNKNOWN_ERROR


def _build_error_object(exception: Exception) -> Dict[str, Any]:
    """
    构建标准错误对象

    Args:
        exception: 异常对象

    Returns:
        dict: {"code": int, "message": str}
    """
    return {
        "code": _map_exception_to_code(exception),
        "message": f"{type(exception).__name__}: {str(exception)}"
    }


def _validate_object(value: Any, param_name: str) -> Dict[str, Any]:
    """校验对象类型参数。"""
    if not isinstance(value, dict):
        raise ValueError(f"参数校验失败: {param_name} 必须为对象类型")
    return value


def _validate_required_fields(config: Dict[str, Any], param_name: str, required_fields: list[str]) -> None:
    """校验对象中的必填字段。"""
    for field in required_fields:
        if not config.get(field):
            raise ValueError(f"参数校验失败: {param_name} 缺少必需字段 '{field}' 或该字段为空")


def _validate_number_range(value: Any, param_name: str, min_value: float, max_value: float) -> float:
    """校验数值范围，并返回浮点数值。"""
    if isinstance(value, bool):
        raise ValueError(f"参数校验失败: {param_name} 必须为数值类型")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"参数校验失败: {param_name} 必须为数值类型") from exc
    if not (min_value <= number <= max_value):
        raise ValueError(f"参数校验失败: {param_name} 必须在 [{min_value}, {max_value}] 范围内")
    return number


def _validate_inputs(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """统一校验并整理入口参数。"""
    if not isinstance(inputs, dict):
        raise ValueError("参数校验失败: inputs 必须为对象类型")

    messages = inputs.get("messages", [])
    if not messages:
        raise ValueError("参数校验失败: messages 不能为空")
    if not isinstance(messages, list):
        raise ValueError("参数校验失败: messages 必须为数组类型")

    expanded_queries = inputs.get("expanded_queries", [])
    if expanded_queries and not isinstance(expanded_queries, list):
        raise ValueError("参数校验失败: expanded_queries 必须为数组类型")

    embedding_service = inputs.get("embedding_service", {})
    if not embedding_service:
        raise ValueError("参数校验失败: embedding_service 不能为空")
    embedding_service = _validate_object(embedding_service, "embedding_service")
    _validate_required_fields(embedding_service, "embedding_service", REQUIRED_EMBEDDING_FIELDS)

    index_config_list = inputs.get("index_config", [])
    if not index_config_list:
        raise ValueError("参数校验失败: index_config 不能为空")
    if not isinstance(index_config_list, list):
        raise ValueError("参数校验失败: index_config 必须为数组类型")

    normalized_index_config = []
    for idx, index_config in enumerate(index_config_list):
        if not isinstance(index_config, dict):
            raise ValueError(f"参数校验失败: index_config[{idx}] 必须是对象类型")

        config = dict(index_config)
        index_name = str(config.get("index_name") or "").strip()
        if not index_name:
            raise ValueError(f"参数校验失败: index_config[{idx}].index_name 不能为空")
        config["index_name"] = index_name

        vector_store = config.get("vector_store")
        if not vector_store:
            raise ValueError(f"参数校验失败: index_config[{idx}].vector_store 不能为空")
        vector_store = _validate_object(vector_store, f"index_config[{idx}].vector_store")
        _validate_required_fields(vector_store, f"index_config[{idx}].vector_store", REQUIRED_VECTOR_STORE_FIELDS)
        config["vector_store"] = vector_store

        retrieval_mode = config.get("retrieval_mode", "vector")
        if retrieval_mode not in VALID_RETRIEVAL_MODES:
            raise ValueError(
                f"参数校验失败: index_config[{idx}].retrieval_mode 仅支持 vector/fulltext/hybrid"
            )

        vector_field = config.get("vector_field", "")
        text_field = config.get("text_field", "")
        filter_text = config.get("filter_text", "")

        # 向量或混合检索必须指定向量字段。
        if retrieval_mode in ["vector", "hybrid"] and not vector_field:
            raise ValueError(
                f"参数校验失败: index_config[{idx}] 的 retrieval_mode 为 {retrieval_mode}, vector_field 不能为空"
            )

        # 全文检索必须有文本字段或全文过滤条件。
        if retrieval_mode == "fulltext" and not text_field and not filter_text:
            raise ValueError(
                f"参数校验失败: index_config[{idx}] 的 retrieval_mode 为 fulltext, "
                "text_field 或 filter_text 至少有一项不能为空"
            )

        top_k = config.get("top_k", 5)
        try:
            top_k = int(top_k)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"参数校验失败: index_config[{idx}].top_k 必须为整数") from exc
        if top_k < 1:
            raise ValueError(f"参数校验失败: index_config[{idx}].top_k 必须 >= 1")
        config["top_k"] = top_k

        threshold = config.get("threshold", 0.0)
        config["threshold"] = _validate_number_range(
            threshold,
            f"index_config[{idx}].threshold",
            0.0,
            1.0,
        )

        normalized_index_config.append(config)

    return {
        "messages": messages,
        "rewritten_query": inputs.get("rewritten_query", ""),
        "expanded_queries": expanded_queries,
        "embedding_service": embedding_service,
        "index_config": normalized_index_config,
    }


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """
    通用知识检索算子入口函数

    支持多表配置、灵活过滤条件、多种检索策略、阈值控制，
    结果以JSON字符串透传，适配不同表结构。

    错误处理特性：
    - 部分索引失败时，成功的检索结果不会丢失
    - 每个索引结果都包含 error 字段（成功时为 {}，失败时包含错误信息）
    - 所有异常都在算子内部捕获，不向外部抛出

    Args:
        inputs: 输入参数字典，包含：
            - messages: 用户消息历史
            - rewritten_query: 重写后的问题（可选）
            - expanded_queries: 扩展后的问题（可选）
            - embedding_service: Embedding服务配置
            - index_config: 索引配置列表，每项包含对应的 vector_store

    Returns:
        标准响应结构：
        - code: 200（全部成功）/ 206（部分成功）/ 500（全部失败或参数错误）
        - msg: 响应消息
        - data: {"retrieval_results": [...], "total_count": int}
    """
    resp = ResMsg(data={})

    try:
        # ==================== 1. 参数校验与解析 ====================
        validated_inputs = _validate_inputs(inputs)
        messages = validated_inputs["messages"]
        rewritten_query = validated_inputs["rewritten_query"]
        expanded_queries = validated_inputs["expanded_queries"]
        embedding_service = validated_inputs["embedding_service"]
        index_config_list = validated_inputs["index_config"]

        # ==================== 4. 构建查询文本 ====================
        # 优先使用 rewritten_query，否则使用 messages 中最后一条 user 的 content
        if rewritten_query:
            query = rewritten_query
        else:
            user_msgs = [m.get("content", "") for m in messages if m.get("role") == "user"]
            query = user_msgs[-1] if user_msgs else ""

        if not query:
            raise ValueError("参数校验失败: 无法获取有效的查询文本")

        logger.info(f"开始通用知识检索，查询: {query}")
        logger.info(f"索引配置数量: {len(index_config_list)}")

        # ==================== 4. 遍历索引配置，执行检索 ====================
        retrieval_results = []
        total_count = 0
        success_count = 0
        fail_count = 0

        for idx, index_config in enumerate(index_config_list):
            config = index_config
            index_name = config.get("index_name", f"index_{idx}")
            vector_store = config["vector_store"]

            # ⚠️ 关键：为每个索引单独捕获异常
            try:
                # 执行检索
                result = generic_search(
                    query=query,
                    expanded_queries=expanded_queries,
                    vector_store=vector_store,
                    embedding_service=embedding_service,
                    index_config=config
                )

                # 成功：添加空 error 字段
                result["error"] = {}
                retrieval_results.append(result)
                total_count += result.get("count", 0)
                success_count += 1

                logger.info(f"索引 [{index_name}] 检索成功，返回 {result.get('count')} 条结果")

            except Exception as e:
                # 失败：捕获异常并保留占位记录
                error_obj = _build_error_object(e)
                fail_count += 1

                logger.error(
                    f"索引 [{index_name}] 检索失败: {error_obj['message']}",
                    exc_info=True
                )

                # 构建失败索引的占位记录
                placeholder = {
                    "index_name": index_name,
                    "retrieval_mode": config.get("retrieval_mode", "unknown"),
                    "count": 0,
                    "raw_results": [],
                    "error": error_obj
                }
                retrieval_results.append(placeholder)

        logger.info(
            f"通用知识检索完成: 共 {len(index_config_list)} 个索引, "
            f"成功 {success_count} 个, 失败 {fail_count} 个, 总计 {total_count} 条结果"
        )

        # ==================== 5. 根据成功/失败情况返回响应 ====================
        if fail_count == 0:
            # 全部成功
            resp.update(
                code=ResponseCode.SUCCESS,
                msg=ResponseMessage.SUCCESS,
                data={
                    "retrieval_results": retrieval_results,
                    "total_count": total_count
                },
            )
            return resp.data

        elif success_count == 0:
            # 全部失败
            resp.update(
                code=ResponseCode.BUSINESS_FAIL,
                msg="所有索引检索失败",
                data={
                    "retrieval_results": retrieval_results,
                    "total_count": 0
                },
            )
            return resp.data

        else:
            # 部分成功
            resp.update(
                code=ResponseCode.PARTIAL_SUCCESS,
                msg=f"部分成功: {success_count}/{len(index_config_list)} 个索引检索完成",
                data={
                    "retrieval_results": retrieval_results,
                    "total_count": total_count
                },
            )
            return resp.data

    except ValueError as e:
        logger.error(str(e))
        resp.update(code=ResponseCode.PARAM_FAIL, msg=str(e), data={})
        return resp.data

    except Exception as e:
        # 兜底：捕获所有未预期的异常（如参数解析异常）
        logger.exception("generic_knowledge_retriever run() 内发生未预期异常")
        resp.update(code=ResponseCode.BUSINESS_FAIL, msg=f"业务处理失败: {str(e)}", data={})
        return resp.data


if __name__ == '__main__':
    # 测试用例
    demo_input = {
        "messages": [
            {"role": "user", "content": "信用卡被冻结了怎么办？"}
        ],
        "rewritten_query": "信用卡冻结解除方法",
        "expanded_queries": [
            {"query": "如何解冻信用卡"},
            {"query": "信用卡被冻结的原因"}
        ],
        "embedding_service": {
            "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
            "SourceSysId": "05600004",
            "ConsumerId": "10890001",
            "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
            "ServiceAction": "embedding_service",
            "ApiName": "bge-m3-fengxian-new"
        },
        "index_config": [
            {
                "index_name": "knowledge_base_1",
                "top_k": 3,
                "threshold": 0.7,
                "retrieval_mode": "hybrid",
                "vector_field": "feature",
                "text_field": "content",
                "id_field": "content_no",
                "remove_vector_field": True,
                "filter_emb": "is_valid='有效'",
                "filter_text": "",
                "vector_store": {
                    "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
                    "TRS_DATABASE_DB": "knowledge_qa_db",
                    "TRS_DATABASE_LICENSE": "xxxx"
                }
            },
            {
                "index_name": "faq_index",
                "top_k": 2,
                "threshold": 0.8,
                "retrieval_mode": "vector",
                "vector_field": "feature",
                "text_field": "content",
                "id_field": "content_no",
                "remove_vector_field": True,
                "filter_emb": "",
                "filter_text": "",
                "vector_store": {
                    "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
                    "TRS_DATABASE_DB": "knowledge_base_db",
                    "TRS_DATABASE_LICENSE": "xxxx"
                }
            }
        ]
    }

    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))
