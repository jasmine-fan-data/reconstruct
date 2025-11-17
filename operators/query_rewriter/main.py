import json
from log import logger
from operators.query_rewriter.core import (
    _call_llm
)
from operators.query_rewriter.response import ResponseCode, ResponseMessage


def run(inputs):
    try:
        messages = inputs.get("messages") or []
        llm = inputs.get("llm_service") or {}
        rewrite_rounds = inputs.get("rewrite_rounds", 1)
        expand_size = inputs.get("expand_size", 3)

        # 参数校验
        if not messages or not llm:
            return {
                "code": ResponseCode.PARAM_FAIL,
                "message": ResponseMessage.PARAM_FAIL,
                "data": {
                    "rewritten_query": "",
                    "expanded_queries": []
                }
            }

        # 1. 取最后 rewrite_rounds 条消息用于改写
        used_msgs = messages[-rewrite_rounds:]
        user_text = json.dumps(used_msgs, ensure_ascii=False)

        # === 第一步：生成 rewritten_query ===
        rewritten_prompt = (
            "你是一个用于检索增强的重写模块，任务是结合多轮对话，生成一个明确、无歧义的主查询。\n"
            "要求：不要扩写，不要增加事实，只做澄清和指代消除。\n"
            "仅返回一个句子的主查询。"
        )

        rewritten_query = _call_llm(
            llm,
            rewritten_prompt,
            f"多轮对话消息：\n{user_text}\n\n请给出一个改写后的主查询："
        ).strip()

        # === 第二步：生成 expanded_queries ===
        expand_prompt = (
            f"根据以下主查询，生成 {expand_size} 条相关但表达不同的扩展查询，提高召回率。\n"
            "要求：不要重复，不要太相似，每条一句话。\n"
            "只输出 JSON 数组。"
        )

        expanded_raw = _call_llm(
            llm,
            expand_prompt,
            f"主查询：{rewritten_query}\n\n请返回扩展查询："
        )

        try:
            expanded_queries = json.loads(expanded_raw)
            if not isinstance(expanded_queries, list):
                expanded_queries = []
        except Exception:
            logger.warning("expanded_queries 解析失败，返回空列表")
            expanded_queries = []

        expanded_queries = expanded_queries[:expand_size]

        return {
            "code": ResponseCode.SUCCESS,
            "message": ResponseMessage.SUCCESS,
            "data": {
                "rewritten_query": rewritten_query,
                "expanded_queries": expanded_queries
            }
        }

    except Exception:
        logger.exception("run() 内发生业务异常")

        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "message": ResponseMessage.BUSINESS_FAIL,
            "data": {
                "rewritten_query": "",
                "expanded_queries": []
            }
        }


if __name__ == '__main__':
    demo_input = {
        "messages": [
            {"role": "user", "content": "信用卡额度提升需要满足哪些条件？"},
            {"role": "assistant", "content": "一般需要良好的记录等…"},
            {"role": "user", "content": "那这个要怎么申请？"}
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
        },
        "rewrite_rounds": 3,
        "expand_size": 3
    }
    print(run(demo_input))