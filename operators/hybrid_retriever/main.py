import json

from log import logger
from operators.hybrid_retriever.core import hybrid_search
from response import ResponseCode, ResponseMessage


def run(inputs):
    try:
        # 参数提取
        messages = inputs.get("messages", [])
        rewritten_query = inputs.get("rewritten_query", "")
        expanded_queries = inputs.get("expanded_queries", [])
        embedding_service = inputs.get("embedding_service")
        index_config = inputs.get("index_config")

        # 参数校验
        if not embedding_service or not index_config:
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": ResponseMessage.PARAM_FAIL,
                "data": {}
            }

        # 使用重写后的 query，否则使用 messages 中最后一条 user 的 content
        if rewritten_query:
            query = rewritten_query
        else:
            user_msgs = [m["content"] for m in messages if m["role"] == "user"]
            query = user_msgs[-1] if user_msgs else ""

        candidate_docs = hybrid_search(query, expanded_queries, embedding_service, index_config)

        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": {
                "candidate_docs": candidate_docs
            }
        }

    except Exception:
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
        "expanded_queries": ["银行卡密码如何重置"],
        "vector_store": {
            "host": "127.0.0.1",
            "port": 19530,
            "username": "root",
            "password": "xxxx",
            "token": "xxxx"
        },
        "embedding_service": {
            "base_url": "https://api.siliconflow.cn/v1",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "bge-m3"
        },
        "index_config": [
            {"index_name": "document_index1", "top_k": 2}
        ]
    }
    print(json.dumps(run(demo_input), ensure_ascii=False, indent=2))