# -*- coding: utf-8 -*-

import json
import re
from typing import Any, Dict, List, Optional

import requests

from log import logger

DEFAULT_SINGLE_RESULT = {
    "need_decompose": False,
    "sub_questions": [
        {
            "id": "q1",
            "question": "",
            "question_type": "open_domain",
        }
    ],
}
_REFERENCE_PATTERN = re.compile(r"(这个|那个|它|上述|该)(?![\u4e00-\u9fffA-Za-z0-9])")
_CODE_BLOCK_PATTERN = re.compile(r"```(?:json)?\s*(\{.*\})\s*```", re.DOTALL)


def build_decompose_messages(question: str, max_sub_questions: int, allowed_types: List[str]) -> List[Dict[str, str]]:
    """构造问题拆分所需的 messages。"""

    system_prompt = (
        "你是一名专业的问题拆解助手。你的任务是判断用户当前问题是否应拆解为多个可独立处理的子问题。\n"
        "请严格遵循以下原则：\n"
        "1. 只有在问题中存在两个及以上可独立处理的任务时才拆分。\n"
        "2. 每个子问题都必须是完整句子，脱离原问题也能独立理解。\n"
        "3. 不要补充原问题中没有表达的新对象、新条件或新诉求。\n"
        "4. 不要丢失时间范围、比较关系、对象约束和限定条件。\n"
        "5. 如果无法稳定判断是否该拆分，则不要拆分。\n"
        "6. 只输出 JSON，不要输出任何解释文字。"
    )
    user_prompt = (
        "请分析以下问题是否需要拆分。\n\n"
        f"用户问题：\n{question}\n\n"
        f"最多输出子问题数量：\n{max_sub_questions}\n\n"
        f"允许输出的类型：\n{', '.join(allowed_types)}\n\n"
        "请严格按照以下 JSON 格式输出，不要添加任何其他内容：\n"
        "{"
        '"need_decompose": true|false, '
        '"sub_questions": ['
        '{"id": "q1", "question": "完整子问题", "question_type": "knowledge_base|index_base|open_domain"}'
        "]"
        "}"
    )
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]


def call_llm(llm_service: Dict[str, Any], messages: List[Dict[str, str]]) -> str:
    """调用 LLM 并返回原始响应文本。"""

    payload = {
        "model": llm_service.get("model_name") or llm_service.get("model"),
        "messages": messages,
        "temperature": 0.1,
    }
    response = requests.post(
        url=str(llm_service["base_url"]).rstrip("/"),
        headers={
            "Authorization": f"Bearer {llm_service['api_key']}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=60,
    )
    if response.status_code != 200:
        raise RuntimeError(f"LLM service returned status {response.status_code}: {response.text}")

    try:
        data = response.json()
        return str(data["choices"][0]["message"]["content"]).strip()
    except Exception as exc:
        raise RuntimeError("LLM响应结构异常") from exc


def parse_llm_response(raw_text: str) -> Optional[Dict[str, Any]]:
    """解析模型输出，支持纯 JSON 和 markdown code block。"""

    cleaned = raw_text.strip()
    fence_match = _CODE_BLOCK_PATTERN.search(cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start < 0 or end <= start:
            return None
        try:
            parsed = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError:
            return None

    if not isinstance(parsed, dict):
        return None
    if "need_decompose" not in parsed or "sub_questions" not in parsed:
        return None
    return parsed


def build_single_question_result(question: str) -> Dict[str, Any]:
    """构建单问题成功回退结果。"""

    result = DEFAULT_SINGLE_RESULT.copy()
    result["sub_questions"] = [dict(DEFAULT_SINGLE_RESULT["sub_questions"][0], question=question)]
    return result


def _contains_unresolved_reference(text: str) -> bool:
    """检测子问题中是否存在明显悬空指代。"""

    return bool(_REFERENCE_PATTERN.search(text.strip()))


def _normalize_sub_question(item: Dict[str, Any]) -> Dict[str, str]:
    """统一清洗子问题字段。"""

    return {
        "id": str(item.get("id", "")).strip(),
        "question": str(item.get("question", "")).strip(),
        "question_type": str(item.get("question_type", "")).strip(),
    }


def _validate_sub_question(item: Dict[str, str], allowed_types: List[str]) -> bool:
    """校验单个子问题是否满足输出约束。"""

    if not item["id"] or not item["question"] or not item["question_type"]:
        return False
    if item["question_type"] not in allowed_types:
        return False
    if _contains_unresolved_reference(item["question"]):
        return False
    return True


def decompose_question(
    question: str,
    llm_service: Dict[str, Any],
    max_sub_questions: int,
    allowed_types: List[str],
) -> Dict[str, Any]:
    """执行问题拆分主流程。"""

    raw_text = call_llm(llm_service, build_decompose_messages(question, max_sub_questions, allowed_types))
    parsed = parse_llm_response(raw_text)
    if parsed is None:
        logger.error("question_decomposer 响应解析失败: %s", raw_text[:200])
        raise RuntimeError("LLM响应解析失败")

    if parsed.get("need_decompose") is not True:
        return build_single_question_result(question)

    raw_sub_questions = parsed.get("sub_questions")
    if not isinstance(raw_sub_questions, list) or not raw_sub_questions:
        return build_single_question_result(question)

    valid_sub_questions: List[Dict[str, str]] = []
    seen_questions: set[str] = set()
    for item in raw_sub_questions[:max_sub_questions]:
        if not isinstance(item, dict):
            continue
        normalized = _normalize_sub_question(item)
        if not _validate_sub_question(normalized, allowed_types):
            continue
        if normalized["question"] in seen_questions:
            continue
        seen_questions.add(normalized["question"])
        valid_sub_questions.append(normalized)

    if len(valid_sub_questions) < 2:
        return build_single_question_result(question)

    return {
        "need_decompose": True,
        "sub_questions": valid_sub_questions,
    }
