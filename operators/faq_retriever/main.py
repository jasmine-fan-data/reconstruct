from log import logger
from operators.faq_retriever.core import match_faq
from operators.query_rewriter.response import ResponseCode, ResponseMessage


def run(inputs):
    try:
        query = inputs.get("query")
        expanded_queries = inputs.get("expanded_queries") or []
        llm_service = inputs.get("llm_service")
        top_k = inputs.get("top_k", 5)
        threshold = inputs.get("confidence_threshold", 0.9)

        # 参数校验
        if not llm_service or not query:
            return {
                "code": ResponseCode.PARAM_FAIL,
                "message": ResponseMessage.PARAM_FAIL,
                "data": {}
            }

        # 使用嵌入模型模拟检索
        candidates = match_faq(query, expanded_queries, llm_service, top_k)

        # 判断是否命中
        if candidates and candidates[0]["score"] >= threshold:
            hit = True
            best = candidates[0]
        else:
            hit = False
            best = {"faq_id": "", "answer": ""}

        return {
            "code": ResponseCode.SUCCESS,
            "message": ResponseMessage.SUCCESS,
            "data": {
                "hit": hit,
                "faq_id": best["faq_id"],
                "faq_answer": best["answer"],
                "candidates": candidates
            }
        }

    except Exception:
        logger.exception("faq_retriever run() 内发生业务异常")

        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "message": ResponseMessage.BUSINESS_FAIL,
            "data": {}
        }


if __name__ == '__main__':
    demo_input = {
        "query": "银行卡密码忘了怎么办？",
        "expanded_queries": [
            "如何重置银行卡密码？",
            "银行卡密码忘了怎么找回？"
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "embed_model": "BAAI/bge-m3"
        },
        "confidence_threshold": 0.8,
        "top_k": 3
    }
    print(run(demo_input))
