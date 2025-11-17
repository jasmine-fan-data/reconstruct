from log import logger
from operators.hybrid_retriever.core import hybrid_search
from operators.query_rewriter.response import ResponseCode, ResponseMessage


def run(inputs):
    try:
        query = inputs.get("query")
        expanded_queries = inputs.get("expanded_queries") or []
        llm_service = inputs.get("llm_service")
        top_k = inputs.get("top_k", 10)

        # 参数校验
        if not llm_service or not query:
            return {
                "code": ResponseCode.PARAM_FAIL,
                "message": ResponseMessage.PARAM_FAIL,
                "data": {}
            }

        # 调用混合检索
        candidate_docs = hybrid_search(query, expanded_queries, llm_service, top_k)

        return {
            "code": ResponseCode.SUCCESS,
            "message": ResponseMessage.SUCCESS,
            "data": {
                "candidate_docs": candidate_docs
            }
        }

    except Exception:
        logger.exception("hybrid_retriever run() 内发生业务异常")

        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "message": ResponseMessage.BUSINESS_FAIL,
            "data": {}
        }


if __name__ == '__main__':
    demo_input = {
        "query": "信用卡被冻结了怎么办？",
        "expanded_queries": [
            "信用卡限制使用怎么办？",
            "如何解除信用卡冻结？"
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "embed_model": "BAAI/bge-m3"
        },
        "top_k": 3
    }
    print(run(demo_input))
