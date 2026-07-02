# -*- coding: utf-8 -*-

import json
import base64
from typing import Dict, Any
from log import logger
from response import ResponseCode, ResponseMessage, GenericKnowledgeRetrieverException, EmbeddingServiceException
from core import generic_search
from trs_select import query_embedding
from Cryptodome.Cipher import AES
from Cryptodome.Util.Padding import unpad

def _valid_input_params(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """输入参数校验"""
    messages = inputs.get("messages", [])
    rewritten_query = inputs.get("rewritten_query", "")
    expanded_queries = inputs.get("expanded_queries", [])
    embedding_service = inputs.get("embedding_service", {})
    index_config_list = inputs.get("index_config", [])

    error_response_template = {
        "code": ResponseCode.PARAM_FAIL,
        "msg": "",
        "data": {}
    }

    if not messages:
        logger.error("参数校验失败: messages 不能为空")
        error_response_template["msg"] = "参数校验失败: messages 不能为空"
        return error_response_template

    if not embedding_service:
        logger.error("参数校验失败: embedding_service 不能为空")
        error_response_template["msg"] = "参数校验失败: embedding_service 不能为空"
        return error_response_template

    if not index_config_list:
        logger.error("参数校验失败: index_config 不能为空")
        error_response_template["msg"] = "参数校验失败: index_config 不能为空"
        return error_response_template

    if not isinstance(index_config_list, list):
        logger.error("参数校验失败: index_config 必须是列表类型")
        error_response_template["msg"] = "参数校验失败: index_config 必须是列表类型"
        return error_response_template

    # ==================== 校验索引配置项 ====================
    for idx, index_config in enumerate(index_config_list):
        if not isinstance(index_config, dict):
            logger.error(f"参数校验失败: index_config[{idx}] 必须是对象类型")
            error_response_template["msg"] = f"参数校验失败: index_config[{idx}] 必须是对象类型"
            return error_response_template

        vector_store = index_config.get("vector_store", {})
        retrieval_mode = index_config.get("retrieval_mode", "vector")
        vector_field = index_config.get("vector_field", "")
        text_field = index_config.get("text_field", "")
        filter_text = index_config.get("filter_text", "")

        if not vector_store:
            logger.error(
                f"参数校验失败: index_config[{idx}] 的 vector_store 设置不能为空"
            )
            error_response_template["msg"] = f"参数校验失败: index_config[{idx}] 的 vector_store 设置不能为空"
            return error_response_template           

        # 校验向量库必填字段
        required_vector_fields = ["TRS_DATABASE_HOSTS", "TRS_DATABASE_DB", "TRS_DATABASE_LICENSE"]
        missing_fields = [f for f in required_vector_fields if not vector_store.get(f)]
        if missing_fields:
            logger.error(f"参数校验失败: index_config[{idx}] 的 vector_store缺少必填字段 {missing_fields}")
            error_response_template["msg"] = f"index_config[{idx}] 的 向量库配置缺少必填字段: {', '.join(missing_fields)}"
            return error_response_template

        # 检验license
        try:
            b1 = base64.b64decode(vector_store["TRS_DATABASE_LICENSE"])
            aes_key = base64.b64decode("YOGzIwUprLGuknUriwkVyw==")
            cipher = AES.new(aes_key, AES.MODE_ECB)
            decrypted = unpad(cipher.decrypt(b1), AES.block_size, style="pkcs7")
            decoded_json = base64.b64decode(decrypted).decode("utf-8")
            decoded_dict = json.loads(decoded_json)
            
            vector_store["TRS_DATABASE_DB_USERNAME"] = decoded_dict.get("hybaseUsername")
            vector_store["TRS_DATABASE_DB_PASSWORD"] = decoded_dict.get("hybasePasswd")
        except Exception as e:
            logger.warning(f"index_config[{idx}] 的 TRS License 解析失败，{e}")
            error_response_template["msg"] = f"index_config[{idx}] 的 TRS license 解析失败, {e}"
            return error_response_template

        if retrieval_mode not in ['vector', 'fulltext', 'hybrid']:
            logger.error(
                f"参数校验失败: index_config[{idx}] 的 retrieval_mode 仅能设置为 ['vector', 'fulltext', 'hybrid'] 其中之一"
            )
            error_response_template["msg"] = f"参数校验失败: index_config[{idx}] 的 retrieval_mode 仅能设置为 ['vector', 'fulltext', 'hybrid'] 其中之一"
            return error_response_template           

        # 校验规则1: 当 retrieval_mode 为 vector 或 hybrid 时，vector_field 必须不为空
        if retrieval_mode in ["vector", "hybrid"] and not vector_field:
            logger.error(
                f"参数校验失败: index_config[{idx}] 的 retrieval_mode 为 {retrieval_mode}, "
                f"vector_field 不能为空"
            )
            error_response_template["msg"] = f"参数校验失败: index_config[{idx}] 的 retrieval_mode 为 {retrieval_mode}, vector_field 不能为空"
            return error_response_template

        # 校验规则2: 当 retrieval_mode 为 fulltext 时，text_field 或 filter_text 至少有一项不能为空
        if retrieval_mode == "fulltext" and not text_field and not filter_text:
            logger.error(
                f"参数校验失败: index_config[{idx}] 的 retrieval_mode 为 fulltext, "
                f"text_field 或 filter_text 至少有一项不能为空"
            )
            error_response_template["msg"] = f"参数校验失败: index_config[{idx}] 的 retrieval_mode 为 fulltext, text_field 或 filter_text 至少有一项不能为空"
            return error_response_template

    return None

def _map_exception_to_error_object(exception: Exception) -> Dict[str, Any]:
    """
    将异常对象映射到标准错误对象

    Args:
        exception: 异常对象

    Returns:
        dict: {"code": int, "message": str}
    """
    # 如果是自定义异常，直接使用其 code 和 message
    if isinstance(exception, GenericKnowledgeRetrieverException):
        return {
            "code": exception.code,
            "message": exception.message
        }

    # 对于系统异常，根据类型和消息内容映射
    exception_type = type(exception).__name__
    error_msg = str(exception).lower()

    # 根据异常类型和错误消息映射到不同的错误代码
    if "connection" in exception_type or "network" in error_msg:
        return {"code": ResponseCode.INDEX_CONNECTION_ERROR, "message": f"{exception_type}: {str(exception)}"}
    elif "timeout" in exception_type or "timeout" in error_msg:
        return {"code": ResponseCode.INDEX_TIMEOUT, "message": f"{exception_type}: {str(exception)}"}
    elif "notfound" in exception_type or "not exist" in error_msg or "not found" in error_msg:
        return {"code": ResponseCode.INDEX_NOT_FOUND, "message": f"{exception_type}: {str(exception)}"}
    elif "embedding" in error_msg or "embed" in error_msg:
        return {"code": ResponseCode.EMBEDDING_SERVICE_ERROR, "message": f"{exception_type}: {str(exception)}"}
    elif "vector" in error_msg or "database" in error_msg:
        return {"code": ResponseCode.VECTOR_STORE_ERROR, "message": f"{exception_type}: {str(exception)}"}
    elif "filter" in error_msg or "syntax" in error_msg:
        return {"code": ResponseCode.FILTER_EXPRESSION_ERROR, "message": f"{exception_type}: {str(exception)}"}
    elif "fulltext" in error_msg or "text" in error_msg:
        return {"code": ResponseCode.FULLTEXT_SEARCH_ERROR, "message": f"{exception_type}: {str(exception)}"}
    elif "config" in error_msg or "license" in error_msg or "parse" in error_msg:
        return {"code": ResponseCode.CONFIG_PARSE_ERROR, "message": f"{exception_type}: {str(exception)}"}
    else:
        return {"code": ResponseCode.UNKNOWN_ERROR, "message": f"{exception_type}: {str(exception)}"}


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """
    通用知识检索算子入口函数

    支持多表配置、灵活过滤条件、多种检索策略（向量/全文/混合）、阈值控制，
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
            - index_config: 向量表配置列表

    Returns:
        标准响应结构：
        - code: 200（全部成功）/ 206（部分成功）/ 400（参数错误）/ 500（全部失败或业务错误）
        - msg: 响应消息
        - data: {"retrieval_results": [...], "total_count": int}
    """
    try:
        # ==================== 1. 参数解析 ====================
        messages = inputs.get("messages", [])
        rewritten_query = inputs.get("rewritten_query", "")
        expanded_queries = inputs.get("expanded_queries", [])
        embedding_service = inputs.get("embedding_service", {})
        index_config_list = inputs.get("index_config", [])

        # ==================== 2. 参数校验 ====================
        params_invalid_ret = _valid_input_params(inputs)

        if params_invalid_ret:
            return params_invalid_ret

        # ==================== 3. 构建查询文本 ====================
        # 优先使用 rewritten_query，否则使用 messages 中最后一条 user 的 content
        if rewritten_query:
            query = rewritten_query
        else:
            user_msgs = [m.get("content", "") for m in messages if m.get("role") == "user"]
            query = user_msgs[-1] if user_msgs else ""

        if not query:
            logger.error("无法获取有效的查询文本")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败: 无法获取有效的查询文本",
                "data": {}
            }

        logger.info(f"开始通用知识检索，查询: {query}")
        logger.info(f"索引配置数量: {len(index_config_list)}")

        # ============= 4. 对于向量或混合检索，构建embedding字符串============
        embedding_str = ""
        try:
            query_types = [index_config.get("query_type", "embedding") for index_config in index_config_list]
            if "embedding" in query_types or "hybrid" in query_types:
                embedding_service["ModelType"] = "embedding_service"
                embedding_str = query_embedding(query, embedding_service, "generic_knowledge_retriver")
        except EmbeddingServiceException as e:
            return {
                "code": ResponseCode.EMBEDDING_SERVICE_ERROR,
                "msg": ResponseMessage.EMBEDDING_SERVICE_ERROR + f", {str(e)}",
                "data": {}
            }
        except Exception as e:
            return {
                "code": ResponseCode.BUSINESS_FAIL, 
                "msg": ResponseMessage.BUSINESS_FAIL + f", {str(e)}",
                "data": {}
            }

        # ==================== 5. 遍历索引配置，执行检索 ====================
        retrieval_results = []
        total_count = 0
        success_count = 0
        fail_count = 0

        for idx, index_config in enumerate(index_config_list):

            index_name = index_config.get("index_name", f"index_{idx}")
            vector_store = index_config["vector_store"]

            # 为每个索引单独捕获异常
            try:
                # 执行检索
                result = generic_search(
                    query=query,
                    embedding_str=embedding_str,
                    vector_store=vector_store,
                    index_config=index_config,
                    log_prefix=""
                )

                # 成功：添加空 error 字段
                result["error"] = {}
                retrieval_results.append(result)
                total_count += result.get("count", 0)
                success_count += 1

                logger.info(f"索引 [{index_name}] 检索成功，返回 {result.get('count')} 条结果")

            except GenericKnowledgeRetrieverException as e:
                # 失败：捕获自定义异常并保留占位记录
                error_obj = _map_exception_to_error_object(e)
                fail_count += 1

                logger.error(
                    f"索引 [{index_name}] 检索失败: {error_obj['message']}"
                )

                # 构建失败索引的占位记录
                placeholder = {
                    "index_name": index_name,
                    "retrieval_mode": index_config.get("retrieval_mode", "unknown"),
                    "count": 0,
                    "raw_results": [],
                    "error": error_obj
                }
                retrieval_results.append(placeholder)

            except Exception as e:
                # 失败：捕获系统异常并保留占位记录
                error_obj = _map_exception_to_error_object(e)
                fail_count += 1

                logger.error(
                    f"索引 [{index_name}] 检索异常: {error_obj['message']}"
                )

                # 构建失败索引的占位记录
                placeholder = {
                    "index_name": index_name,
                    "retrieval_mode": index_config.get("retrieval_mode", "unknown"),
                    "count": 0,
                    "raw_results": [],
                    "error": error_obj
                }
                retrieval_results.append(placeholder)

        logger.info(
            f"通用知识检索完成: 共 {len(index_config_list)} 个索引, "
            f"成功 {success_count} 个, 失败 {fail_count} 个, 总计 {total_count} 条结果"
        )

        # ==================== 6. 根据成功/失败情况返回响应 ====================
        if fail_count == 0:
            # 全部成功
            return {
                "code": ResponseCode.SUCCESS,
                "msg": ResponseMessage.SUCCESS,
                "data": {
                    "retrieval_results": retrieval_results,
                    "total_count": total_count
                }
            }

        elif success_count == 0:
            # 全部失败
            return {
                "code": ResponseCode.BUSINESS_FAIL,
                "msg": "所有索引检索失败",
                "data": {
                    "retrieval_results": retrieval_results,
                    "total_count": 0
                }
            }

        else:
            # 部分成功
            return {
                "code": ResponseCode.PARTIAL_SUCCESS,
                "msg": f"部分成功: {success_count}/{len(index_config_list)} 个索引检索完成",
                "data": {
                    "retrieval_results": retrieval_results,
                    "total_count": total_count
                }
            }

    except Exception as e:
        # 兜底：捕获所有未预期的异常（如参数解析异常）
        logger.exception("generic_knowledge_retriever run() 内发生未预期异常")
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": f"业务处理失败: {str(e)}",
            "data": {}
        }


if __name__ == '__main__':
    # 测试用例
    demo_input = {
        "messages": [
            {"role": "user", "content": "浦发三超"}
        ],
        "rewritten_query": "浦发三超",
        "expanded_queries": [
        ],
        "embedding_service": {
            "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
            "SourceSysId": "05600004",
            "ConsumerId": "10890001",
            "ServiceAdr":"http://esb.spdbbiz.com:7603/services/S120021484",
            "ServiceAction":"urn:/AIIfcCptyGtwStmSvc",
            "ApiName":"bge-m3-fengxian-new"
        },
        "index_config": [
            {
                "index_name": "merge_gp_202506185_bak",
                "top_k": 5,
                "threshold": 0.2,
                "retrieval_mode": "hybrid",
                "vector_field": "feature",
                "text_field": "content",
                "id_field": "chunk_id",
                "remove_vector_field": True,
                "filter_emb": "type :\"QA\"",
                "filter_text": "type :\"QA\"",
                "vector_store": { 
                    "TRS_DATABASE_HOSTS": "http://21.64.192.161:5555;http://21.64.192.114:5555;http://21.64.192.80:5555;http://21.64.192.60:5555;http://21.64.192.27:5555;http://21.64.192.52:5555",
                    "TRS_DATABASE_DB": "kep",
                    "TRS_DATABASE_LICENSE": "nysyo+OHfp5HPzEqFnIIyAsYNRjsCGeWKohjalD4BZ+nIjz5yAll0EHDoHlWpp+4cTmpQw+B+cW8rzMuRPQHRMjoCROiJPxaX0gS2OChIPNC3nrRKtQPHk8sZpJptlpoJubBNti7DIcRkRmXHGUo0GNGiT4ba87gGJKX7jkqVCxyFR12PqGQxPZAGH9g+cmN",
                }
            },
            {
                "index_name": "llm_c05e2b35bc0f4623ab8d39a47d33e303",
                "top_k": 5,
                "threshold": 0.2,
                "retrieval_mode": "vector",
                "vector_field": "feature",
                "text_field": "text",
                "id_field": "chunk_id",
                "remove_vector_field": True,
                "filter_emb": "",
                "filter_text": "",
                "vector_store": { 
                    "TRS_DATABASE_HOSTS": "http://21.64.192.161:5555;http://21.64.192.114:5555;http://21.64.192.80:5555;http://21.64.192.60:5555;http://21.64.192.27:5555;http://21.64.192.52:5555",
                    "TRS_DATABASE_DB": "exjj",
                    "TRS_DATABASE_LICENSE": "AeW+AiBauqkt48vqSiPNFrUkX3vt+DgSBq4Fi555mhcFQDarFgENgG9gdOAdopMCvoVe5NZBHlrfd8ijJPJT2V7BZANNzdSmDE/H0n/CGW0GW15wlNsieq57q2g1/h3tcUIvK5E5t4l+o6rAr1ep/Ni6Wl0kpYs+dB/FdoAMN0tYAXBFxXsrqw3Mp8H86bTl",
                }
            }
        ]
    }

    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))
