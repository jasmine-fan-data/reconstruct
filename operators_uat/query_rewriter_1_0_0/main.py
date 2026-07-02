import json
from log import logger
from core import call_llm_messages, parse_json_object_from_llm, query_std, slice_messages_by_rounds
from response import ResponseCode, ResponseMessage, ResMsg

_SYSTEM_REWRITE_ONLY = (
    "你是一名专业的银行金融领域的问题改写助手。请结合上方对话，对最后一轮用户问题做查询重写。\n"
    "重写目标包括：优化语句表达、在有明确上下文依据时补全必要实体、消解「这个、那个、该、它、上面说的」等指代。\n"
    "若历史会话不足，或无法从历史中确定具体实体，则不要强行补全，不要猜测，不要编造；应尽量保留用户原意，只做必要的语句优化。\n"
    "只有当上文已经明确给出对象时，才把该对象写入改写结果；若无法确认，就保留原问题的开放性表达，但不要改写出新的事实或新的诉求。\n"
    "改写后的句子应尽量自然、简洁、适合检索；但“适合检索”不能以改变原意或虚构实体为代价。\n"
    "你必须且仅输出一个 JSON 对象，字段为：\n"
    '- "rewritten_query": 字符串；\n'
    '- "expanded_queries": 固定为空数组 []；\n'
    "不要输出 Markdown 代码块；不要输出 JSON 之外的任何解释文字。JSON 必须可被标准库解析。\n"
    "示例输出：\n"
    '{"rewritten_query":"如何申请信用卡额度提升","expanded_queries":[]}'
)

_SYSTEM_REWRITE_EXPAND = (
    "你是一名专业的银行金融领域的问题改写和扩展助手。请根据上方对话，同时完成：\n"
    "（1）rewritten_query：对最后一轮用户问题做重写，目标包括优化语句、在有明确上下文依据时补全必要实体、消解指代；"
    "若历史不足以确定实体，则不要强行补全，不要猜测，不要编造，只保留用户原意并做必要优化。\n"
    "（2）expanded_queries：站在用户角度，预测用户在同一业务场景下可能还会问的，与改写后问题相关的其他问题。"
    "扩展问题应覆盖当前场景的不同维度（比如资质、流程、材料、指标、注意事项等），用于帮助用户想到可能还需要了解的内容；"
    "不要把扩展仅做成同义换句。\n"
    "只有当 rewritten_query 的主题已经足够明确时，才生成扩展问题；条数不得超过用户给出的上限；"
    "若主题本身仍不明确，则可以少生成或不生成。\n"
    "你必须且仅输出一个 JSON 对象，字段为：\n"
    '- "rewritten_query": 字符串；\n'
    '- "expanded_queries": 字符串数组。\n'
    "不要输出 Markdown 代码块以外的解释文字；JSON 必须可被标准库解析。\n"
    "示例输出：\n"
    '{"rewritten_query":"信用卡如何提额","expanded_queries":["申请信用卡提额需要哪些材料","银行提高信用卡提额一般看哪些指标","如何在线申请信用卡固定额度提升"]}'
)

_ALLOWED_MESSAGE_ROLES = {"system", "user", "assistant"}


def _validate(inputs: dict) -> tuple[dict | None, str | None]:
    """统一校验入口参数，并返回归一化后的结果。"""

    messages_raw = inputs.get("messages")
    if not isinstance(messages_raw, list) or not messages_raw:
        return None, "messages 必须为非空数组"
    messages: list[dict[str, str]] = []
    for index, msg in enumerate(messages_raw):
        if not isinstance(msg, dict):
            return None, f"messages[{index}] 必须为对象"
        role = msg.get("role")
        content = msg.get("content")
        if role is None or content is None:
            return None, f"messages[{index}] 需包含 role 与 content 字段"
        if not isinstance(role, str) or role not in _ALLOWED_MESSAGE_ROLES:
            return None, f"messages[{index}].role 必须为 system/user/assistant 之一"
        if not isinstance(content, str) or not content.strip():
            return None, f"messages[{index}].content 必须为非空字符串"
        messages.append({"role": role, "content": content})

    llm_service_raw = inputs.get("llm_service")
    if not isinstance(llm_service_raw, dict):
        return None, "llm_service 必须为对象"
    base_url = llm_service_raw.get("base_url")
    api_key = llm_service_raw.get("api_key")
    model_name = llm_service_raw.get("model_name") or llm_service_raw.get("model")
    if not isinstance(base_url, str) or not base_url.strip():
        return None, "llm_service.base_url 必须为非空字符串"
    if not isinstance(api_key, str) or not api_key.strip():
        return None, "llm_service.api_key 必须为非空字符串"
    if not isinstance(model_name, str) or not model_name.strip():
        return None, "llm_service.model_name 必须为非空字符串"
    llm_service = dict(llm_service_raw)
    llm_service["base_url"] = base_url.strip()
    llm_service["api_key"] = api_key.strip()
    llm_service["model_name"] = model_name.strip()

    rewrite_rounds = inputs.get("rewrite_rounds", 3)
    try:
        rewrite_rounds = int(rewrite_rounds)
    except (TypeError, ValueError):
        return None, "rewrite_rounds 必须为整数"
    if rewrite_rounds < 1 or rewrite_rounds > 10:
        return None, "rewrite_rounds 必须在 1 到 10 之间"

    expand_size = inputs.get("expand_size", 3)
    try:
        expand_size = int(expand_size)
    except (TypeError, ValueError):
        return None, "expand_size 必须为整数"
    if expand_size < 0 or expand_size > 10:
        return None, "expand_size 必须在 0 到 10 之间"

    enable_synonym = inputs.get("enable_synonym", False)
    if not isinstance(enable_synonym, bool):
        enable_synonym = False

    custom_synonyms: list[dict[str, str]] = []
    custom_synonyms_raw = inputs.get("custom_synonyms", [])
    if custom_synonyms_raw is not None and isinstance(custom_synonyms_raw, list):
        for item in custom_synonyms_raw:
            if not isinstance(item, dict):
                continue
            default_term = item.get("default_term")
            synonym_term = item.get("synonym_term")
            if not isinstance(default_term, str) or not isinstance(synonym_term, str):
                continue
            default_term = default_term.strip()
            synonym_term = synonym_term.strip()
            if not default_term or not synonym_term:
                continue
            custom_synonyms.append(
                {
                    "default_term": default_term,
                    "synonym_term": synonym_term,
                }
            )

    return {
        "messages": messages,
        "llm_service": llm_service,
        "rewrite_rounds": rewrite_rounds,
        "expand_size": expand_size,
        "enable_synonym": enable_synonym,
        "custom_synonyms": custom_synonyms,
    }, None

def _get_latest_user_message(messages: list[dict[str, str]]) -> str:
    """提取最后一轮用户原文，供改写结果为空时兜底使用。"""

    for message in reversed(messages):
        if message["role"] == "user":
            return message["content"].strip()
    return ""

def _parse_expand_output(raw: str, expand_size: int) -> tuple[str, list[dict[str, str]]]:
    """改写+扩展分支：解析 LLM 的 JSON 输出，提取主查询和扩展查询列表。

    Args:
        raw: LLM 原始输出文本。
        expand_size: 扩展查询数量上限。

    Returns:
        tuple: (改写后的主查询, 扩展查询列表)；JSON 解析失败时退回纯文本主查询和空列表。
    """
    try:
        obj = parse_json_object_from_llm(raw)
    except Exception:
        logger.debug("扩展分支 JSON 解析失败，退回纯文本主查询")
        return raw.strip(), []

    rewritten = obj.get("rewritten_query")
    if not isinstance(rewritten, str):
        rewritten = ""
    rewritten = rewritten.strip()
    expanded_raw = obj.get("expanded_queries")
    if not isinstance(expanded_raw, list):
        expanded_raw = []
    out: list[dict[str, str]] = []
    for item in expanded_raw[:expand_size]:
        if isinstance(item, str) and item.strip():
            out.append({"query": item.strip()})
    return rewritten, out


def run(inputs: dict) -> dict:
    """算子入口：单次 LLM 调用，按 expand_size 选用两套提示词；对话以多轮 messages 传入。

    Args:
        inputs: 含 messages、llm_service，可选 rewrite_rounds、expand_size。

    Returns:
        dict: 标准 code/msg/data 结构。
    """
    resp = ResMsg()
    default_data: dict = {"rewritten_query": "", "expanded_queries": []}
    try:
        validated, err = _validate(inputs)
        if err:
            resp.update(code=ResponseCode.PARAM_FAIL, msg=f"{ResponseMessage.PARAM_FAIL}: {err}", data=default_data)
            return resp.data

        messages_in = validated["messages"]
        llm_service = validated["llm_service"]
        rewrite_rounds = validated["rewrite_rounds"]
        expand_size = validated["expand_size"]
        enable_synonym = validated["enable_synonym"]
        custom_synonyms = validated["custom_synonyms"]

        history_msgs = slice_messages_by_rounds(messages_in, rewrite_rounds)
        api_messages: list[dict[str, str]] = []

        if expand_size == 0:
            system_prompt = _SYSTEM_REWRITE_ONLY
            final_user = (
                "请根据以上对话输出改写后的主查询，并输出 JSON："
                ' {"rewritten_query":"...","expanded_queries":[]}；'
                "若能从历史明确识别用户指代的对象，请补全并消解指代；"
                "若历史不足以确定具体对象，则不要强行补全，只保留原意并优化表达。"
                " /no_think"
            )
        else:
            system_prompt = _SYSTEM_REWRITE_EXPAND
            final_user = (
                f"请先结合对话重写最后一轮用户问题：有依据时补全实体并消解指代；无依据时不要强行补全。"
                f"然后输出 JSON：expanded_queries 至多 {expand_size} 条，且仅在主题明确时生成。"
                "扩展问题应预测用户可能还会问的相关问题，而不是简单换句。"
                " /no_think"
            )

        api_messages.append({"role": "system", "content": system_prompt})
        for m in history_msgs:
            api_messages.append({"role": str(m["role"]), "content": str(m["content"])})
        api_messages.append({"role": "user", "content": final_user})

        raw = call_llm_messages(llm_service, api_messages)

        rewritten_query, expanded_queries = _parse_expand_output(raw, expand_size)
        if not rewritten_query:
            rewritten_query = _get_latest_user_message(history_msgs)

        if enable_synonym:
            rewritten_query = query_std(rewritten_query, custom_synonyms)

        result = {
            "rewritten_query": rewritten_query,
            "expanded_queries": expanded_queries,
        }

        resp.update(code=ResponseCode.SUCCESS, msg=ResponseMessage.SUCCESS, data=result)

    except Exception as e:
        logger.exception("query_rewriter 执行异常")
        resp.update(code=ResponseCode.BUSINESS_FAIL, msg=f"{ResponseMessage.BUSINESS_FAIL}: {e}", data=default_data)

    return resp.data


if __name__ == "__main__":
    demo_input = {
        "messages": [
            {"role": "user", "content": "信用卡额度提升需要满足哪些条件？"},
            {"role": "assistant", "content": "一般需要良好的用卡记录、按时还款、稳定收入等条件"},
            {"role": "user", "content": "那这个要怎么申请？"},
        ],
        "llm_service": {
            "base_url": "http://msmpllm.spdb.com:8080/09t2ly/v1/chat/completions",
            "api_key": "o4ncynog7j74gl91az6gu5w0jwv5vqca",
            "model_name": "qwen"
        },
        # 须覆盖含主题的轮次：仅取末尾 2 条会丢掉首条用户问题，指代无法消解
        "rewrite_rounds": 3,
        "expand_size": 3,
    }
    print(json.dumps(run(demo_input), ensure_ascii=False, indent=2))

    demo_input_freechat = {
        "messages": [
            {"role": "user", "content": "你好"},
        ],
        "llm_service": {
            "base_url": "http://msmpllm.spdb.com:8080/09t2ly/v1/chat/completions",
            "api_key": "o4ncynog7j74gl91az6gu5w0jwv5vqca",
            "model_name": "qwen"
        },
        # 须覆盖含主题的轮次：仅取末尾 2 条会丢掉首条用户问题，指代无法消解
        "rewrite_rounds": 3,
        "expand_size": 3,
    }
    print(json.dumps(run(demo_input_freechat), ensure_ascii=False, indent=2))

    demo_synonym_input = {
        "messages": [
            {"role": "user", "content": "我想看一下我行最近关注的指标"},
            {"role": "assistant", "content": "可以，常见会关注个人金融资产规模、经营效益这些指标。"},
            {"role": "user", "content": "那我行上月的个人金融资产规模怎么样？"},
        ],
        "llm_service": {
            "base_url": "http://msmpllm.spdb.com:8080/09t2ly/v1/chat/completions",
            "api_key": "o4ncynog7j74gl91az6gu5w0jwv5vqca",
            "model_name": "qwen"
        },
        "rewrite_rounds": 3,
        "expand_size": 0,
        "enable_synonym": True,
        "custom_synonyms": [
            {"default_term": "上月", "synonym_term": "2026年2月"},
        ],
    }
    print(json.dumps(run(demo_synonym_input), ensure_ascii=False, indent=2))
