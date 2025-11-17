from log import logger
from operators.intent_classifier.core import classify_intent
from operators.intent_classifier.response import ResponseCode, ResponseMessage


def run(inputs):
    try:
        query = inputs.get("query")
        expanded_queries = inputs.get("expanded_queries")
        llm_service = inputs.get("llm_service")
        schema = inputs.get("schema")

        # 参数校验
        if not query or not llm_service:
            return {
                "code": ResponseCode.PARAM_FAIL,
                "message": ResponseMessage.PARAM_FAIL,
                "data": {}
            }

        # 调用核心逻辑
        result = classify_intent(llm_service, query, expanded_queries, schema)

        return {
            "code": ResponseCode.SUCCESS,
            "message": ResponseMessage.SUCCESS,
            "data": result
        }

    except Exception:
        logger.exception("intent_classifier run() 内发生业务异常")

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
            "想不起来银行卡密码了",
            "银行卡密码怎么重新设置"
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
        },
        "schema": {
            "intents": [
                "open_domain",
                "knowledge_base"
            ]
        }
    }
    print(run(demo_input))
