import json
from .log import logger
from .core import _call_llm
from .response import ResponseCode, ResponseMessage


def run(inputs):
    try:
        messages = inputs.get("messages") or []
        llm_service = inputs.get("llm_service") or {}
        rewrite_rounds = inputs.get("rewrite_rounds", 1)
        expand_size = inputs.get("expand_size", 3)

        # 参数校验
        if not messages or not llm_service:
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": ResponseMessage.PARAM_FAIL,
                "data": {
                    "rewritten_query": "",
                    "expanded_queries": []
                }
            }

        # 取最后 rewrite_rounds 轮对话
        history_msgs = messages[-rewrite_rounds:]
        history_text = json.dumps(history_msgs, ensure_ascii=False)

        # === 1. 改写主查询 ===
        rewritten_prompt = (
            "你是一名负责查询优化的重写模块，任务是结合多轮对话，生成一个明确、无歧义的检索查询。\n"
            "要求：不改变语义，不增加内容，只做指代消解和歧义消除。\n"
            "仅返回改写结果，不附加其他内容。"
        )

        rewritten_query = _call_llm(
            llm_service,
            rewritten_prompt,
            f"多轮对话内容如下，请生成改写后的主查询：\n{history_text}"
        ).strip()

        # === 2. 生成扩展查询 ===
        expand_prompt = (
            f"请根据主查询生成 {expand_size} 条不同表述但语义相关的扩展查询，用于提高检索召回率。\n"
            "要求如下：\n"
            "1. 每条扩展查询必须独立成行。\n"
            "2. 不添加解释，不包含序号或额外格式。\n"
            "3. 必须严格以 JSON 数组形式输出，例如：\n"
            "  [\n"
            "    \"申请信用卡提额需要哪些材料？\",\n"
            "    \"银行提高信用卡额度一般看哪些指标？\",\n"
            "    \"如何在线申请信用卡固定额度提升？\"\n"
            "  ]\n"
            "请确保输出格式正确，JSON 字符串必须可被正常解析。"
        )

        expanded_raw = _call_llm(
            llm_service,
            expand_prompt,
            f"主查询为：{rewritten_query}\n请输出："
        )

        # 尝试解析成 list
        try:
            expanded_strings = json.loads(expanded_raw)
            if not isinstance(expanded_strings, list):
                raise ValueError("扩展查询必须为数组")
        except Exception:
            logger.warning("expanded_queries 解析失败，返回空列表")
            expanded_strings = []

        # 限制数量并将字符串包装成包含query字段的对象
        expanded_strings = expanded_strings[:expand_size]

        # 将每个查询字符串包装成包含query字段的对象
        expanded_queries = []
        for query_str in expanded_strings:
            expanded_queries.append({"query": query_str})

        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": {
                "rewritten_query": rewritten_query,
                "expanded_queries": expanded_queries
            }
        }

    except Exception:
        logger.exception("query_rewriter 执行异常")

        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": ResponseMessage.BUSINESS_FAIL,
            "data": {
                "rewritten_query": "",
                "expanded_queries": []
            }
        }


if __name__ == '__main__':
    demo_input = {
        "messages": [
            {"role": "user", "content": "信用卡额度提升需要满足哪些条件？"},
            {"role": "assistant", "content": "一般需要良好的用卡记录、按时还款、稳定收入等条件"},
            {"role": "user", "content": "那这个要怎么申请？"}
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
        },
        "rewrite_rounds": 2,
        "expand_size": 3
    }
    print(json.dumps(run(demo_input), ensure_ascii=False, indent=2))