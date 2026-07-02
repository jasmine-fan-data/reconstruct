import json
import base64

from Cryptodome.Cipher import AES
from Cryptodome.Util.Padding import unpad
from typing import Dict, Any
from log import logger
from response import DeepResearcherException, ResponseCode, ResponseMessage, DeepResearcherException
from core import agentic_rag_deep_research


def _validate_inputs(inputs: Dict[str, Any]) -> tuple[bool, str]:
    """
    校验输入参数的完整性和有效性

    Args:
        inputs: 输入参数字典

    Returns:
        tuple[bool, str]: (是否校验通过, 错误信息)
            - 校验通过时返回 (True, "")
            - 校验失败时返回 (False, 具体错误信息)
    """
    # 1. 校验 messages 或 rewritten_query（至少需要一个）
    messages = inputs.get("messages", [])
    rewritten_query = inputs.get("rewritten_query", "")

    if not messages and not rewritten_query:
        error_msg = "参数校验失败: messages 和 rewritten_query 不能同时为空，至少需要提供一个"
        logger.error(error_msg)
        return False, error_msg

    # 2. 如果提供了 messages，校验格式是否正确
    if messages:
        if not isinstance(messages, list):
            error_msg = f"参数校验失败: messages 类型错误，期望为 list，实际为 {type(messages).__name__}"
            logger.error(error_msg)
            return False, error_msg

        if not messages:
            error_msg = "参数校验失败: messages 不能为空列表"
            logger.error(error_msg)
            return False, error_msg

    # 3. 校验 vector_store（必需）
    vector_store = inputs.get("vector_store", {})
    if not vector_store or not isinstance(vector_store, dict):
        error_msg = "参数校验失败: vector_store 不能为空，且必须为对象类型"
        logger.error(error_msg)
        return False, error_msg

    # 校验 vector_store 必需字段
    required_vector_fields = ["TRS_DATABASE_HOSTS", "TRS_DATABASE_DB", "TRS_DATABASE_LICENSE"]
    for field in required_vector_fields:
        if not vector_store.get(field):
            error_msg = f"参数校验失败: vector_store 缺少必需字段 '{field}' 或该字段为空"
            logger.error(error_msg)
            return False, error_msg

    # 校验license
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
        error_msg = f"参数校验失败: TRS LICENSE 解析错误, {e}"
        logger.error(error_msg)
        return False, error_msg

    # 4. 校验 embedding_service（必需）
    embedding_service = inputs.get("embedding_service", {})
    if not embedding_service or not isinstance(embedding_service, dict):
        error_msg = "参数校验失败: embedding_service 不能为空，且必须为对象类型"
        logger.error(error_msg)
        return False, error_msg

    # 校验 embedding_service 必需字段
    required_embedding_fields = ["ModelSDKUrl", "SourceSysId", "ConsumerId", "ServiceAdr", "ServiceAction", "ApiName"]
    for field in required_embedding_fields:
        if not embedding_service.get(field):
            error_msg = f"参数校验失败: embedding_service 缺少必需字段 '{field}' 或该字段为空"
            logger.error(error_msg)
            return False, error_msg

    # 5. 校验 llm_service（必需）
    llm_service = inputs.get("llm_service", {})
    if not llm_service or not isinstance(llm_service, dict):
        error_msg = "参数校验失败: llm_service 不能为空，且必须为对象类型"
        logger.error(error_msg)
        return False, error_msg

    # 校验 llm_service 必需字段
    required_llm_fields = ["base_url", "api_key", "model_name"]
    for field in required_llm_fields:
        if not llm_service.get(field):
            error_msg = f"参数校验失败: llm_service 缺少必需字段 '{field}' 或该字段为空"
            logger.error(error_msg)
            return False, error_msg

    # 6. 校验 index_config（必需）
    index_config = inputs.get("index_config", [])
    if not index_config:
        error_msg = "参数校验失败: index_config 不能为空"
        logger.error(error_msg)
        return False, error_msg

    if not isinstance(index_config, list):
        error_msg = f"参数校验失败: index_config 类型错误，期望为 list，实际为 {type(index_config).__name__}"
        logger.error(error_msg)
        return False, error_msg

    # 校验 index_config 列表中的每一项
    for idx, config in enumerate(index_config):
        if not isinstance(config, dict):
            error_msg = f"参数校验失败: index_config[{idx}] 必须是对象类型"
            logger.error(error_msg)
            return False, error_msg

        # 校验必需字段
        index_name = config.get("index_name")
        if not index_name:
            error_msg = f"参数校验失败: index_config[{idx}] 缺少必需字段 'index_name' 或该字段为空"
            logger.error(error_msg)
            return False, error_msg

        id_field = config.get("id_field")
        if not id_field:
            error_msg = f"参数校验失败: index_config[{idx}] 缺少必需字段 'id_field' 或该字段为空"
            logger.error(error_msg)
            return False, error_msg

        text_field = config.get("text_field")
        if not text_field:
            error_msg = f"参数校验失败: index_config[{idx}] 缺少必需字段 'text_field' 或该字段为空"
            logger.error(error_msg)
            return False, error_msg

        vector_field = config.get("vector_field")
        if not vector_field:
            error_msg = f"参数校验失败: index_config[{idx}] 缺少必需字段 'vector_field' 或该字段为空"
            logger.error(error_msg)
            return False, error_msg

    # 7. 校验 rerank_service（可选，如果提供了则校验格式）
    rerank_service = inputs.get("rerank_service", {})
    if rerank_service:
        if not isinstance(rerank_service, dict):
            error_msg = f"参数校验失败: rerank_service 类型错误，期望为 dict，实际为 {type(rerank_service).__name__}"
            logger.error(error_msg)
            return False, error_msg

    # 8. 校验 rerank_num（可选，如果提供了则校验范围）
    rerank_num = inputs.get("rerank_num")
    if rerank_num is not None:
        if not isinstance(rerank_num, int):
            error_msg = f"参数校验失败: rerank_num 类型错误，期望为 int，实际为 {type(rerank_num).__name__}"
            logger.error(error_msg)
            return False, error_msg
        if rerank_num < 0:
            error_msg = f"参数校验失败: rerank_num 必须大于等于 0，当前值为 {rerank_num}"
            logger.error(error_msg)
            return False, error_msg

    # 9. 校验 retrieval_score（可选，如果提供了则校验范围）
    retrieval_score = inputs.get("retrieval_score")
    if retrieval_score is not None:
        if not isinstance(retrieval_score, (int, float)):
            error_msg = f"参数校验失败: retrieval_score 类型错误，期望为 int 或 float，实际为 {type(retrieval_score).__name__}"
            logger.error(error_msg)
            return False, error_msg
        if not (0 <= retrieval_score <= 1):
            error_msg = f"参数校验失败: retrieval_score 必须在 [0, 1] 范围内，当前值为 {retrieval_score}"
            logger.error(error_msg)
            return False, error_msg

    # 10. 校验 deep_research_config（可选，如果提供了则校验格式）
    deep_research_config = inputs.get("deep_research_config", {})
    if deep_research_config:
        if not isinstance(deep_research_config, dict):
            error_msg = f"参数校验失败: deep_research_config 类型错误，期望为 dict，实际为 {type(deep_research_config).__name__}"
            logger.error(error_msg)
            return False, error_msg

        # 校验 max_total_iterations
        max_total_iterations = deep_research_config.get("max_total_iterations")
        if max_total_iterations is not None:
            if not isinstance(max_total_iterations, int) or max_total_iterations < 1:
                error_msg = f"参数校验失败: deep_research_config.max_total_iterations 必须为大于 0 的整数，当前值为 {max_total_iterations}"
                logger.error(error_msg)
                return False, error_msg

        # 校验 max_step_iterations
        max_step_iterations = deep_research_config.get("max_step_iterations")
        if max_step_iterations is not None:
            if not isinstance(max_step_iterations, int) or max_step_iterations < 1:
                error_msg = f"参数校验失败: deep_research_config.max_step_iterations 必须为大于 0 的整数，当前值为 {max_step_iterations}"
                logger.error(error_msg)
                return False, error_msg

        # 校验 planning 配置
        planning = deep_research_config.get("planning", {})
        if planning:
            if not isinstance(planning, dict):
                error_msg = "参数校验失败: deep_research_config.planning 必须为对象类型"
                logger.error(error_msg)
                return False, error_msg

            min_steps = planning.get("min_steps")
            max_steps = planning.get("max_steps")

            if min_steps is not None and max_steps is not None:
                if not isinstance(min_steps, int) or not isinstance(max_steps, int):
                    error_msg = "参数校验失败: deep_research_config.planning.min_steps 和 max_steps 必须为整数"
                    logger.error(error_msg)
                    return False, error_msg
                if min_steps > max_steps:
                    error_msg = f"参数校验失败: deep_research_config.planning.min_steps ({min_steps}) 不能大于 max_steps ({max_steps})"
                    logger.error(error_msg)
                    return False, error_msg
                if min_steps < 1:
                    error_msg = f"参数校验失败: deep_research_config.planning.min_steps 必须大于等于 1，当前值为 {min_steps}"
                    logger.error(error_msg)
                    return False, error_msg

        # 校验 answer 配置
        answer = deep_research_config.get("answer", {})
        if answer:
            if not isinstance(answer, dict):
                error_msg = "参数校验失败: deep_research_config.answer 必须为对象类型"
                logger.error(error_msg)
                return False, error_msg

            target_length = answer.get("target_length")
            max_length = answer.get("max_length")

            if target_length is not None and max_length is not None:
                if not isinstance(target_length, int) or not isinstance(max_length, int):
                    error_msg = "参数校验失败: deep_research_config.answer.target_length 和 max_length 必须为整数"
                    logger.error(error_msg)
                    return False, error_msg
                if target_length > max_length:
                    error_msg = f"参数校验失败: deep_research_config.answer.target_length ({target_length}) 不能大于 max_length ({max_length})"
                    logger.error(error_msg)
                    return False, error_msg
                if target_length < 1:
                    error_msg = f"参数校验失败: deep_research_config.answer.target_length 必须大于等于 1，当前值为 {target_length}"
                    logger.error(error_msg)
                    return False, error_msg

    # 所有校验通过
    return True, ""


def run(inputs: Dict[str, Any]):
    """
    算子入口函数，执行深度研究流程。
    输入输出需与 operator.yml 保持一致。

    Args:
        inputs: 输入参数字典，包含：
            - messages: 用户消息历史（可选，与 rewritten_query 至少提供一个）
            - rewritten_query: 重写后的查询（可选）
            - vector_store: 向量库配置（必需）
            - embedding_service: Embedding 服务配置（必需）
            - rerank_service: Rerank 服务配置（可选）
            - index_config: 索引配置列表（必需）
            - rerank_num: 重排序数量（可选，默认为 3）
            - retrieval_score: 检索阈值（可选，默认为 0.7）
            - llm_service: LLM 服务配置（必需）
            - deep_research_config: 深度研究配置（可选）

    Returns:
        dict: 标准响应格式字典
            - code: int，状态码
            - msg: str，响应消息
            - data: dict，返回的实际数据
    """
    try:
        # ==================== 1. 参数校验 ====================
        is_valid, error_msg = _validate_inputs(inputs)
        if not is_valid:
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": error_msg,
                "data": {}
            }

        # ==================== 2. 参数提取 ====================
        messages = inputs.get("messages", [])
        rewritten_query = inputs.get("rewritten_query", "")

        # 向量化服务和索引配置
        vector_store = inputs.get("vector_store", {})
        embedding_service = inputs.get("embedding_service", {})
        rerank_service = inputs.get("rerank_service", {})
        index_config = inputs.get("index_config", [])
        rerank_num = inputs.get("rerank_num", 3)
        retrieval_score = inputs.get("retrieval_score", 0.7)

        # LLM 服务配置
        llm_service = inputs.get("llm_service", {})

        # 深度研究配置
        deep_research_config = inputs.get("deep_research_config", {})

        # ==================== 3. 构建查询文本 ====================
        # 使用重写后的 query，否则使用 messages 中最后一条 user 的 content
        if rewritten_query:
            query = rewritten_query
        else:
            user_msgs = [m.get("content", "") for m in messages if m.get("role") == "user"]
            query = user_msgs[-1] if user_msgs else ""

        logger.info(f"深度研究算子接收查询: {query}")
        logger.info(f"深度研究配置: max_total_iterations={deep_research_config.get('max_total_iterations', '默认')}, "
                   f"max_step_iterations={deep_research_config.get('max_step_iterations', '默认')}")
        logger.info(f"索引配置数量: {len(index_config)}, rerank_num={rerank_num}, retrieval_score={retrieval_score}")

        # ==================== 4. 调用深度研究核心函数 ====================
        result = agentic_rag_deep_research(
            query=query,
            llm_config=llm_service,
            deep_research_config=deep_research_config,
            vector_store=vector_store,
            embedding_service=embedding_service,
            rerank_service=rerank_service,
            index_config=index_config,
            rerank_num=rerank_num,
            retrieval_score=retrieval_score
        )
        
        # 格式化响应
        response_data = {
            "answer": result.get("answer", ""),
            "retrieved_items": result.get("retrieved_items", []),
            "plan": result.get("plan", []),
            "intermediate_results": result.get("intermediate_results", {})
        }
        
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": response_data
        }
    except DeepResearcherException as e:
        return {
            "code": e.code,
            "msg": e.message,
            "data": {}
        }
    except Exception as e:
        logger.exception(f"深度研究算子执行异常: {str(e)}")
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": f"{ResponseMessage.BUSINESS_FAIL}: {str(e)}",
            "data": {}
        }


if __name__ == '__main__':
    # 测试用例
    demo_input = {
        "messages": [
            {"role": "user", "content": "2025年食品饮料行业研究"}
        ],
        "rewritten_query": "2025年食品饮料行业研究",
        "vector_store": { 
            "TRS_DATABASE_HOSTS": "http://21.64.192.161:5555;http://21.64.192.114:5555;http://21.64.192.80:5555;http://21.64.192.60:5555;http://21.64.192.27:5555;http://21.64.192.52:5555",
            "TRS_DATABASE_DB": "kep",
            "TRS_DATABASE_LICENSE": "nysyo+OHfp5HPzEqFnIIyAsYNRjsCGeWKohjalD4BZ+nIjz5yAll0EHDoHlWpp+4cTmpQw+B+cW8rzMuRPQHRMjoCROiJPxaX0gS2OChIPNC3nrRKtQPHk8sZpJptlpoJubBNti7DIcRkRmXHGUo0GNGiT4ba87gGJKX7jkqVCxyFR12PqGQxPZAGH9g+cmN",
        },
        "embedding_service": {
            "ModelType":"embedding_service",
            "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
            "SourceSysId": "05600004",
            "ConsumerId": "10890001",
            "ServiceAdr":"http://esb.spdbbiz.com:7603/services/S120021484",
            "ServiceAction":"urn:/AIIfcCptyGtwStmSvc",
            "BranchId":"9901",
            "ApiName":"bge-m3-fengxian-new"
        },
        "rerank_service":  {
            "ModelType":"rerank_service",
            "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
            "SourceSysId": "05600004",
            "ConsumerId": "10890001",
            "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
            "ServiceAction": "urn:/AIIfcCptyGtwStmSvc",
            "ApiName": "bge-rerank-fengxian-new"
        },
        "index_config": [
            {
                "index_name": "merge_gp_202506185",
                "top_k": 5,
                "threshold": 0.1,
                "retrieval_mode": "hybrid",
                "vector_field": "feature",
                "text_field": "content",
                "id_field": "chunk_id",
                "remove_vector_field": True,
                "filter_emb": "(type : \"D\"  OR type: \"QA\") AND status: 1",
                "filter_text": "(type : \"D\"  OR type: \"QA\") AND status: 1"
            }
        ],
        "rerank_num": 3,
        "retrieval_score": 0.1,
        "deep_research_config": {
            "max_total_iterations": 5,
            "max_step_iterations": 2,
            "planning": {
                "min_steps": 3,
                "max_steps": 5
            },
            "reasoning": {
                "max_answer_length": 1000
            },
            "answer": {
                "target_length": 1500,
                "max_length": 3000
            },
            "replanning": {
                "enable_replan": True,
                "max_replan_count": 2,
                "replan_scope": "remaining"  # 可选: remaining(推荐)/step/reset
            }
        },
        "llm_service": {
            "base_url": "http://msmpllm.spdb.com:8080/09t2ly/v1/chat/completions",
            "api_key": "o4ncynog7j74gl91az6gu5w0jwv5vqca",
            "model_name": "qwen"
        }
    }
    
    result = run(demo_input)
    print("\n=== 深度研究结果 ===")
    print(json.dumps(result, indent=2, ensure_ascii=False))
