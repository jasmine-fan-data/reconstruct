import json
import requests
from log import logger


def classify_intent(llm_service, query, expanded_queries=None, intent_schema=None):
    """
    调用LLM进行意图识别
    :param llm_service: LLM连接信息
    :param query: 用户原始或重写后的输入
    :param expanded_queries: 扩展查询列表（可选）
    :param intent_schema: 支持的意图集合，格式 {"intents": ["open_domain", "knowledge_base"]}
    :return: {"intent_label": str, "confidence": float}
    """

    try:
        schema = intent_schema or {"intents": ["open_domain", "knowledge_base"]}

        system_prompt = (
            "你是一个用于意图识别的分类模块，任务是根据输入判断用户问题的意图。\n"
            "如果用户的问题与银行业务相关（如银行卡、信用卡、贷款、App操作、网点业务等），意图为 knowledge_base。\n"
            "如果问题与银行业务无关，例如闲聊、开放百科问答，则意图为 open_domain。\n"
            "支持的意图类型如下：\n"
            f"{json.dumps(schema['intents'], ensure_ascii=False)}\n"
            "请根据以下格式返回 JSON：\n"
            '{"intent_label": "xxx", "confidence": 0-1的浮点数}\n'
            "注意：只返回 JSON，不要附加多余解释。"
        )

        user_content = {
            "query": query,
            "expanded_queries": expanded_queries or [],
        }

        logger.info(f"意图识别输入：{user_content}")

        # 调用LLM
        raw_output = _call_llm(
            llm_service,
            system_prompt,
            f"请判断以下输入的意图：{json.dumps(user_content, ensure_ascii=False)}"
        )

        # 尝试解析模型输出
        result = json.loads(raw_output)

        if not isinstance(result, dict) or "intent_label" not in result:
            raise Exception("LLM返回结果不符合规范")

        logger.info(f"意图识别结果：{result}")
        return result

    except Exception as e:
        logger.exception("意图识别失败")
        raise e


def request_llm(llm, messages, stream=False, temperature=None, extra=None):
    try:
        base = llm.get("base_url")
        if not base:
            logger.error("llm_service.base_url missing")
            raise Exception("llm_service.base_url missing")

        url = base.rstrip("/") + "/chat/completions"

        payload = {
            "model": llm.get("model_name") or llm.get("model"),
            "messages": messages,
            "stream": stream
        }

        if temperature is not None:
            payload["temperature"] = temperature

        if extra:
            payload.update(extra)

        logger.info(f"LLM request url={url}, payload={payload}")

        r = requests.post(
            url,
            headers={
                "Authorization": "Bearer " + llm["api_key"],
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=60
        )

        if r.status_code != 200:
            logger.error(f"LLM request failed: status={r.status_code}, body={r.text}")
            raise Exception(r.text)

        logger.info("LLM request success")
        return r.json()

    except Exception as e:
        logger.exception("Error occurred in answer_aggregator")
        raise e


def _call_llm(llm_service, system_prompt, user_content):
    msgs = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content}
    ]
    try:
        r = request_llm(llm_service, msgs)
        return r["choices"][0]["message"]["content"]
    except Exception as e:
        logger.exception("_call_llm failed")
        raise e
