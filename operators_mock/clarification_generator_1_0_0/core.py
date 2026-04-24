# -*- coding: utf-8 -*-

import json
import re
from typing import Any, Dict, List, Optional

import requests

from log import logger


# 默认澄清规则
DEFAULT_RULES = {
    "missing_time_range": "请问您想查询哪个时间段的数据？",
    "missing_metric_name": "您指的是哪个具体指标？",
    "missing_business_type": "请问您具体想办理哪项业务？",
    "missing_entity": "您具体指的是哪个对象或产品？",
    "missing_location": "请问您指的是哪个地区或网点？",
    "missing_account_type": "请问您想咨询什么账户类型，例如个人账户、公司账户？",
    "missing_transfer_channel": "请问您想咨询什么转账渠道，例如网上银行、手机APP等？",
    "ambiguous_pronoun": "您提到的内容能否具体说明一下指的是什么？",
    "vague_quantity": "您能否给出一个更具体的数值或范围？",
    "insufficient_context": "为了更好地回答您的问题，能否补充一些相关背景信息？",
    "multiple_intents_unclear": "您提到了多个需求，请问最想先了解哪一项？",
}

# 异常时的默认返回结果
DEFAULT_RESULT = {
    "need_clarify": False,
    "question": "",
    "missing_types": [],
}

# LLM JSON 响应中的必需字段
REQUIRED_KEYS = {"need_clarify", "missing_types", "question"}

SYSTEM_PROMPT = """你是一名专业的对话意图分析专家。你的任务是分析用户当前问题，判断是否需要澄清追问。

核心原则：只有当问题确实存在关键信息缺失、导致无法准确回答时才需要澄清。绝大多数用户问题已经足够清晰，不需要澄清。宁可少追问，也不要过度追问。

以下是一些供你参考的示例：
- "2024年浦发银行的全年利润是多少？" → need_clarify=false（实体、时间、指标都明确）
- "如何申请提高信用卡额度？" → need_clarify=false（意图清晰，不含模糊指代词）
- 上下文：用户先问了"2024年浦发银行的营收是多少？"，助手回复了数据，用户接着问"那利润呢？" → need_clarify=false（"那"指代上下文中已明确的"2024年浦发银行"，无需追问）
- "那个指标是多少？"（无上下文）→ need_clarify=true（"那个"是模糊指代，且缺少时间）
- "我想开个户" → need_clarify=true（缺账户类型）

分析时请遵循以下原则：
1. 如果问题包含具体明确的实体名称（如浦发银行、茅台）、时间（如2024年）、指标（如利润、营收、增长率），则无需澄清
2. 当问题使用了省略或指代（如"那"、"它"、"这个"），必须优先从对话历史（messages）中推断所指内容。如果历史中已经明确了实体、时间等关键信息，则判定为无需澄清
3. 只有当问题使用模糊指代词且上下文中也无法推断出关键信息时，才判定需要澄清
4. 如果 assistant 之前已经就某个缺失类型发出过追问，则不再重复追问该类型
5. 如果用户当前输入是在回答之前的澄清追问，则判定为无需澄清
6. 如果用户表达了不耐烦、拒绝澄清或要求直接回答，则判定为无需澄清
7. 确实存在多个缺失项时，合并为一条追问，不要生成多条
8. 追问应简洁、友好，使用中文"""


def build_clarification_prompt(
    question: str,
    messages: List[Dict[str, Any]],
    rules_description: str,
) -> str:
    """构建包含上下文和规则的澄清 Prompt。

    Args:
        question: 用户当前问题。
        messages: 对话历史。
        rules_description: 可用澄清规则的格式化描述。

    Returns:
        str: 完整的 LLM 用户 Prompt。
    """
    messages_json = json.dumps(messages, ensure_ascii=False) if messages else "[]"

    return f"""请分析以下对话，判断用户当前问题是否需要澄清追问。

注意：大多数用户问题已经足够清晰，不需要澄清。只有当问题确实缺少关键信息时才需要澄清。如果问题已包含明确的实体、时间、指标等信息，直接返回 need_clarify=false。

对话历史：
{messages_json}

用户当前问题：{question}

以下是一些可能缺失的信息类型（仅供参考，仅在确实缺失时从中选取）：
{rules_description}

请严格按照以下 JSON 格式输出，不要添加任何其他内容：
{{"need_clarify": true|false, "missing_types": ["missing_type_1", "missing_type_2"], "question": "合并后的追问问题"}}

字段说明：
- need_clarify: 是否需要澄清
- missing_types: 缺失信息类型列表（从上述规则类型中选取，未命中规则时用 "custom"）
- question: 合并后的单条追问。若无需澄清，此字段为空字符串"""


def call_llm(llm_service: Dict[str, Any], messages: List[Dict[str, str]]) -> str:
    """调用 LLM 服务并返回原始响应文本。

    Args:
        llm_service: LLM 配置。
        messages: OpenAI 格式的消息列表。

    Returns:
        str: LLM 原始响应内容。

    Raises:
        RuntimeError: LLM 返回非 200 状态时抛出。
    """
    base_url = llm_service.get("base_url", "").rstrip("/")
    headers = {
        "Authorization": f"Bearer {llm_service.get('api_key', '')}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": llm_service.get("model_name", ""),
        "messages": messages,
        "temperature": 0.1,
    }

    response = requests.post(
        url=base_url,
        headers=headers,
        json=payload,
        timeout=60,
    )
    if response.status_code != 200:
        raise RuntimeError(f"LLM service returned status {response.status_code}: {response.text}")

    data = response.json()
    return data["choices"][0]["message"]["content"].strip()


def parse_llm_response(raw_text: str) -> Optional[Dict[str, Any]]:
    """将 LLM 响应解析为结构化字典。

    支持：纯 JSON、markdown code block 包裹的 JSON、嵌入在文本中的 JSON。

    Args:
        raw_text: LLM 原始输出。

    Returns:
        包含所有必需字段的字典，解析失败时返回 None。
    """
    cleaned = raw_text.strip()

    # 尝试从 markdown code block 中提取
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    # 尝试直接解析
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return _validate_parsed_response(parsed)
    except (json.JSONDecodeError, ValueError):
        pass

    # 尝试从周围文本中提取 JSON 对象
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start >= 0 and end > start:
        try:
            parsed = json.loads(cleaned[start : end + 1])
            if isinstance(parsed, dict):
                return _validate_parsed_response(parsed)
        except (json.JSONDecodeError, ValueError):
            pass

    return None


def _validate_parsed_response(parsed: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """校验解析后的响应是否包含所有必需字段。

    Args:
        parsed: 解析后的 JSON 字典。

    Returns:
        校验通过的字典，缺少必需字段时返回 None。
    """
    missing = REQUIRED_KEYS - set(parsed.keys())
    if missing:
        logger.warning("LLM 响应缺少必需字段: %s", missing)
        return None

    # 校验 need_clarify 是否为布尔值
    if not isinstance(parsed["need_clarify"], bool):
        logger.warning("need_clarify 类型无效: %s", type(parsed["need_clarify"]))
        return None

    # 校验 missing_types 是否为列表
    if not isinstance(parsed["missing_types"], list):
        logger.warning("missing_types 类型无效: %s", type(parsed["missing_types"]))
        return None

    # 校验 question 是否为字符串
    if not isinstance(parsed["question"], str):
        logger.warning("question 类型无效: %s", type(parsed["question"]))
        return None

    # 边界情况：missing_types 为空但 need_clarify=True，视为不一致
    if parsed["need_clarify"] and not parsed["missing_types"]:
        logger.warning("不一致的响应: need_clarify=True 但 missing_types 为空")
        return None

    return parsed


def apply_clarification_rules(
    missing_types: List[str],
    custom_rules: List[Dict[str, Any]],
    enable_fallback: bool,
    llm_question: str,
) -> str:
    """根据缺失类型匹配规则并返回最终追问问题。

    匹配优先级：自定义规则 > 内置默认规则 > LLM 首次输出兜底。

    Args:
        missing_types: LLM 识别的缺失类型列表。
        custom_rules: 用户自定义规则列表。
        enable_fallback: 未匹配到规则时是否使用 LLM 输出兜底。
        llm_question: LLM 首次调用生成的追问问题。

    Returns:
        str: 最终的澄清追问问题。
    """
    # 构建查找字典：type -> template
    rule_lookup = dict(DEFAULT_RULES)
    for rule in custom_rules:
        if rule.get("type") and rule.get("template"):
            rule_lookup[rule["type"]] = rule["template"]

    # 所有类型都有规则时
    all_have_rules = all(mt in rule_lookup for mt in missing_types)
    if all_have_rules:
        if len(missing_types) >= 2:
            # 多类型时优先使用 LLM 自然合并的追问
            return llm_question
        # 单类型直接使用模板
        return rule_lookup[missing_types[0]]

    # 部分类型缺少规则且启用兜底时，使用 LLM 的合并追问
    if enable_fallback:
        return llm_question

    # 兜底关闭时：仅使用有规则的类型，跳过未知类型
    matched = [rule_lookup[mt] for mt in missing_types if mt in rule_lookup]
    return " ".join(matched) if matched else ""



def _build_rules_description(custom_rules: List[Dict[str, Any]]) -> str:
    """构建 Prompt 用的规则描述文本。

    合并自定义规则与内置默认规则（自定义覆盖默认）。
    仅包含存在模板的规则类型。

    Args:
        custom_rules: 用户自定义规则。

    Returns:
        str: 格式化的规则描述文本。
    """
    merged = dict(DEFAULT_RULES)
    for rule in custom_rules:
        if rule.get("type") and rule.get("template"):
            merged[rule["type"]] = rule["template"]

    lines = [f"- {k}: {v}" for k, v in merged.items()]
    lines.append("- custom: （其他未列出的缺失类型，请根据上下文自行判断并生成追问）")
    return "\n".join(lines)


def generate_clarification(
    question: str,
    messages: List[Dict[str, Any]],
    llm_service: Dict[str, Any],
    custom_rules: List[Dict[str, Any]],
    enable_fallback: bool,
) -> Dict[str, Any]:
    """执行完整的澄清生成流程。

    Args:
        question: 用户当前问题。
        messages: 对话历史。
        llm_service: LLM 配置。
        custom_rules: 用户自定义澄清规则。
        enable_fallback: 未匹配到规则时是否使用 LLM 输出兜底。

    Returns:
        包含 need_clarify、question、missing_types 的字典。

    Raises:
        RuntimeError: LLM 调用失败或响应无法解析时抛出。
    """
    rules_description = _build_rules_description(custom_rules)
    user_prompt = build_clarification_prompt(question, messages, rules_description)
    llm_messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]
    raw_text = call_llm(llm_service, llm_messages)
    parsed = parse_llm_response(raw_text)

    if parsed is None:
        raise RuntimeError(f"Failed to parse LLM response: {raw_text[:200]}")

    if not parsed["need_clarify"]:
        return {
            "need_clarify": False,
            "question": "",
            "missing_types": [],
        }

    # Apply rule matching
    final_question = apply_clarification_rules(
        missing_types=parsed["missing_types"],
        custom_rules=custom_rules,
        enable_fallback=enable_fallback,
        llm_question=parsed["question"],
    )

    return {
        "need_clarify": True,
        "question": final_question,
        "missing_types": [{"type": t} for t in parsed["missing_types"]],
    }
