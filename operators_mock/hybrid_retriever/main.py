import json
from typing import Dict, Any
from log import logger
from response import ResponseCode, ResponseMessage
from core import hybrid_search


def run(inputs: Dict[str, Any]):
    """
    算子入口函数，输入输出需与 operator.yml 保持一致。
    """
    try:
        # 从输入中提取参数（与 operator.yml 中 param_id 对应）
        messages = inputs.get("messages", [])
        rewritten_query = inputs.get("rewritten_query", "")

        # 处理 expanded_queries 格式转换
        expanded_queries = inputs.get("expanded_queries", [])

        vector_store = inputs.get("vector_store", {})
        embedding_service = inputs.get("embedding_service", {})

        # 处理 index_config 格式转换
        index_config_input = inputs.get("index_config", [])
        index_config = []
        for item in index_config_input:
            if isinstance(item, dict):
                index_config.append(item)
            else:
                # 如果是其他格式，尝试转换
                index_config.append({
                    "index_name": str(item) if item else "",
                    "top_k": 5
                })

        # 参数校验
        if not messages or not vector_store or not embedding_service or not index_config:
            logger.error(f"参数校验失败: messages={bool(messages)}, vector_store={bool(vector_store)}, "
                         f"embedding_service={bool(embedding_service)}, index_config={bool(index_config)}")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": ResponseMessage.PARAM_FAIL,
                "data": {}
            }

        # 使用重写后的 query，否则使用 messages 中最后一条 user 的 content
        if rewritten_query:
            query = rewritten_query
        else:
            user_msgs = [m.get("content", "") for m in messages if m.get("role") == "user"]
            query = user_msgs[-1] if user_msgs else ""

        # 调用混合检索函数
        candidate_docs = hybrid_search(query, expanded_queries, embedding_service, index_config)

        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": {
                "candidate_docs": candidate_docs
            }
        }

    except Exception as e:
        logger.exception("hybrid_retriever run() 内发生业务异常")
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": ResponseMessage.BUSINESS_FAIL,
            "data": {}
        }


if __name__ == '__main__':
    demo_input = {
        "messages": [
            {"role": "user", "content": "我银行卡密码忘了怎么办？"}
        ],
        "rewritten_query": "银行卡密码重置",
        "expanded_queries": [
            {"query": "信用卡为什么会被冻结？如何解冻？"},
            {"query": "信用卡被暂停使用怎么办？"}
        ],
        "vector_store": {
            "TRS_DATABASE_IP": "127.0.0.1",
            "TRS_DATABASE_PORT": 19530,
            "TRS_DATABASE_USER": "root",
            "TRS_DATABASE_PD": "xxxx",
            "TRS_DATABASE_DB": "document_db",
            "TRS_DATABASE_LICENSE": "xxxx"
        },
        "embedding_service": {
            "SourceSysId": "05600004",
            "ConsumerId": "10890001",
            "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
            "ServiceAction": "embedding_service",
            "ApiName": "bge-m3-fengxian-new"
        },
        "index_config": [
            {"index_name": "document_index1", "top_k": 2}
        ]
    }

    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))