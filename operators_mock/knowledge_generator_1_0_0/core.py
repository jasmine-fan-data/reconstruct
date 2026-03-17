# -*- coding: utf-8 -*-

from __future__ import annotations

import json
import re
from typing import Any, Dict, List

from llm_request import request_llm_completion
from log import logger
from prompts import build_fact_system_prompt, build_summary_system_prompt
from response import EmptyResultError, KnowledgeGeneratorError, ResultParseError
from text_cutter import split_corpus, text_cutter_dict


SUPPORTED_STRATEGIES = {"简单切分", "摘要总结", "事实提取"}
LLM_REQUIRED_STRATEGIES = {"摘要总结", "事实提取"}


def _clean_text(value: Any) -> str:
    return str(value or "").strip()


def _is_meaningful_text(text: str) -> bool:
    if not text:
        return False
    return bool(re.sub(r"[\s\W_]+", "", text, flags=re.UNICODE))


def _extract_json_block(text: str) -> str:
    stripped = _clean_text(text)
    if not stripped:
        raise ResultParseError("大模型结果解析失败", "模型返回内容为空")

    fenced_match = re.search(r"```json\s*([\s\S]*?)\s*```", stripped, flags=re.IGNORECASE)
    if fenced_match:
        return fenced_match.group(1).strip()

    fenced_match = re.search(r"```\s*([\s\S]*?)\s*```", stripped)
    if fenced_match:
        return fenced_match.group(1).strip()

    start = stripped.find("[")
    end = stripped.rfind("]")
    if start != -1 and end != -1 and end > start:
        return stripped[start : end + 1]
    return stripped


def _parse_fact_output(llm_output: str) -> List[str]:
    json_candidate = _extract_json_block(llm_output)
    try:
        parsed = json.loads(json_candidate)
    except Exception:
        parsed = None

    if isinstance(parsed, list):
        return [_clean_text(item) for item in parsed if _is_meaningful_text(_clean_text(item))]

    if isinstance(parsed, dict):
        for key in ("facts", "items", "knowledge_items"):
            value = parsed.get(key)
            if isinstance(value, list):
                return [_clean_text(item) for item in value if _is_meaningful_text(_clean_text(item))]

    lines = []
    for line in re.split(r"[\n\r]+", llm_output):
        cleaned = re.sub(r"^\s*[-*\d\.\)\(、]+\s*", "", _clean_text(line))
        if _is_meaningful_text(cleaned):
            lines.append(cleaned)
    return lines


def _build_knowledge_item(content: str, corpus: str, strategy: str) -> Dict[str, str]:
    return {"content": content, "corpus": corpus, "gen_policy": strategy}


def _deduplicate_items(items: List[Dict[str, str]], enabled: bool) -> List[Dict[str, str]]:
    if not enabled:
        return items

    seen = set()
    deduplicated = []
    for item in items:
        key = _clean_text(item.get("content"))
        if key in seen:
            continue
        seen.add(key)
        deduplicated.append(item)
    return deduplicated


def _generate_by_simple_split(
    raw_text: str,
    file_name: str,
    max_corpus_size: int,
    max_content_size: int,
) -> List[Dict[str, str]]:
    entries = text_cutter_dict(raw_text, file_name, max_corpus_size, max_content_size)
    logger.info(f"knowledge_generator 简单切分完成: content_count={len(entries)}")
    return [
        _build_knowledge_item(content=entry["content"], corpus=entry["corpus"], strategy="简单切分")
        for entry in entries
        if _is_meaningful_text(entry["content"])
    ]


def _truncate_content(content: str, max_size: int) -> str:
    if max_size > 0 and len(content) > max_size:
        return content[:max_size]
    return content


def _generate_by_summary(
    raw_text: str,
    file_name: str,
    llm_service: Dict[str, Any],
    custom_prompt: str,
    max_corpus_size: int,
    max_content_size: int,
) -> List[Dict[str, str]]:
    corpus_list = split_corpus(raw_text, file_name, max_corpus_size)
    logger.info(f"knowledge_generator 摘要总结切分完成: corpus_count={len(corpus_list)}")

    items: List[Dict[str, str]] = []
    system_prompt = custom_prompt.strip() or build_summary_system_prompt(max_content_size)
    for corpus in corpus_list:
        content = request_llm_completion(llm_service=llm_service, system_prompt=system_prompt, user_content=corpus)
        content = _truncate_content(_clean_text(content), max_content_size)
        if _is_meaningful_text(content):
            items.append(_build_knowledge_item(content=content, corpus=corpus, strategy="摘要总结"))
    return items


def _generate_by_fact(
    raw_text: str,
    file_name: str,
    llm_service: Dict[str, Any],
    custom_prompt: str,
    max_corpus_size: int,
    max_content_size: int,
) -> List[Dict[str, str]]:
    entries = text_cutter_dict(raw_text, file_name, max_corpus_size, max_content_size)
    logger.info(f"knowledge_generator 事实提取切分完成: content_count={len(entries)}")

    items: List[Dict[str, str]] = []
    system_prompt = custom_prompt.strip() or build_fact_system_prompt(max_content_size)
    for entry in entries:
        llm_output = request_llm_completion(
            llm_service=llm_service,
            system_prompt=system_prompt,
            user_content=entry["content"],
        )
        fact_list = _parse_fact_output(llm_output)
        logger.info(f"knowledge_generator 事实提取完成: content_no={entry['content_no']}, fact_count={len(fact_list)}")
        for fact in fact_list:
            fact = _truncate_content(fact, max_content_size)
            if _is_meaningful_text(fact):
                items.append(_build_knowledge_item(content=fact, corpus=entry["corpus"], strategy="事实提取"))
    return items


def generate_knowledge(
    raw_text: str,
    file_name: str,
    extract_strategy: str,
    max_corpus_size: int,
    max_content_size: int,
    llm_service: Dict[str, Any] | None,
    custom_prompt: str,
    deduplicate: bool,
) -> Dict[str, List[Dict[str, str]]]:
    if extract_strategy == "简单切分":
        items = _generate_by_simple_split(raw_text, file_name, max_corpus_size, max_content_size)
    elif extract_strategy == "摘要总结":
        items = _generate_by_summary(
            raw_text=raw_text,
            file_name=file_name,
            llm_service=llm_service or {},
            custom_prompt=custom_prompt,
            max_corpus_size=max_corpus_size,
            max_content_size=max_content_size,
        )
    elif extract_strategy == "事实提取":
        items = _generate_by_fact(
            raw_text=raw_text,
            file_name=file_name,
            llm_service=llm_service or {},
            custom_prompt=custom_prompt,
            max_corpus_size=max_corpus_size,
            max_content_size=max_content_size,
        )
    else:
        raise KnowledgeGeneratorError(f"不支持的抽取策略: {extract_strategy}")

    cleaned_items = [
        item
        for item in items
        if _is_meaningful_text(_clean_text(item.get("content"))) and _is_meaningful_text(_clean_text(item.get("corpus")))
    ]
    cleaned_items = _deduplicate_items(cleaned_items, enabled=deduplicate)

    if not cleaned_items:
        raise EmptyResultError("未生成有效知识点", f"策略={extract_strategy}")

    logger.info(f"knowledge_generator 处理完成: strategy={extract_strategy}, knowledge_item_count={len(cleaned_items)}")
    return {"knowledge_items": cleaned_items}
