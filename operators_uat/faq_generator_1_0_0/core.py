# -*- coding: utf-8 -*-

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, Iterable, List, Tuple

from llm_request import request_llm_completion
from log import logger
from response import EmptyResultError, ResultParseError


DEFAULT_MAX_WORKERS = 3


def _clean_text(value: Any) -> str:
    return str(value or "").strip()


def _is_meaningful_text(text: str) -> bool:
    if not text:
        return False
    return bool(re.sub(r"[\s\W_]+", "", text, flags=re.UNICODE))


def calculate_num_qa(corpus_len: int, words_per_qa: int) -> int:
    """根据密度参数计算要生成的 QA 数量。"""
    if words_per_qa <= 0:
        return 1
    if corpus_len <= 0:
        return 1
    return max(1, corpus_len // words_per_qa)


def inject_prompt(usr_prompt: str, corpus_text: str, num_qa: int) -> str:
    """将文本与数量注入到用户提示词中。"""
    rendered = str(usr_prompt or "")
    rendered = rendered.replace("{{content}}", corpus_text)
    rendered = rendered.replace("{{num_qa}}", str(num_qa))
    return rendered


_Q_LINE_RE = re.compile(r"^\s*(?:Q|问)\s*[:：]\s*(.+?)\s*$", flags=re.IGNORECASE)
_A_LINE_RE = re.compile(r"^\s*(?:A|答)\s*[:：]\s*(.+?)\s*$", flags=re.IGNORECASE)


def _normalize_lines(text: str) -> List[str]:
    stripped = _clean_text(text)
    if not stripped:
        return []
    stripped = stripped.replace("\r\n", "\n").replace("\r", "\n")
    return [line.rstrip() for line in stripped.split("\n")]


def parse_qa_pairs(llm_output: str) -> List[Tuple[str, str]]:
    """解析 LLM 输出为 (question, answer) 列表。

    支持以下输出形式（可多组）：\n
    - Q: ...\nA: ...\n
    - Q：...\nA：...\n
    - 问: ...\n答: ...\n
    """
    lines = _normalize_lines(llm_output)
    if not lines:
        raise ResultParseError("大模型结果解析失败", "模型返回内容为空")

    pairs: List[Tuple[str, str]] = []
    pending_q: str | None = None
    pending_a_lines: List[str] = []

    def flush_pair() -> None:
        nonlocal pending_q, pending_a_lines
        if pending_q is None:
            pending_a_lines = []
            return
        answer = "\n".join([line for line in pending_a_lines if _is_meaningful_text(_clean_text(line))]).strip()
        if _is_meaningful_text(_clean_text(pending_q)) and _is_meaningful_text(answer):
            pairs.append((_clean_text(pending_q), answer))
        pending_q = None
        pending_a_lines = []

    for line in lines:
        q_match = _Q_LINE_RE.match(line)
        if q_match:
            flush_pair()
            pending_q = _clean_text(q_match.group(1))
            continue

        a_match = _A_LINE_RE.match(line)
        if a_match:
            if pending_q is None:
                continue
            pending_a_lines = [_clean_text(a_match.group(1))]
            continue

        # 连续多行答案补充
        if pending_q is not None and pending_a_lines:
            if _is_meaningful_text(_clean_text(line)):
                pending_a_lines.append(_clean_text(line))

    flush_pair()

    if pairs:
        return pairs

    # 兜底：尝试从同一行提取 Q/A（参考生产 parse_qa 的正则思路）
    compact = _clean_text(llm_output).replace(" ", "")
    pattern_to_find = r"(?:Q[:：].+?)(?:[,，\n]+)(?:A[:：].+?)(?=(?:\nQ[:：]|\n问[:：]|\n|$))"
    pattern_to_extract = r"((?:Q[:：].+?))(?:[,，\n]+)((?:A[:：].+))"
    matches = re.findall(pattern_to_find, compact, flags=re.IGNORECASE | re.DOTALL)
    for block in matches:
        extracted = re.findall(pattern_to_extract, block, flags=re.IGNORECASE | re.DOTALL)
        if not extracted:
            continue
        q_raw, a_raw = extracted[0]
        q = re.sub(r"^\s*(?:Q|问)\s*[:：]\s*", "", q_raw, flags=re.IGNORECASE).strip()
        a = re.sub(r"^\s*(?:A|答)\s*[:：]\s*", "", a_raw, flags=re.IGNORECASE).strip()
        if _is_meaningful_text(q) and _is_meaningful_text(a):
            pairs.append((q, a))

    if not pairs:
        raise ResultParseError("大模型结果解析失败", "未识别到有效的 Q/A 对")
    return pairs


def _build_knowledge_item(content: str, corpus: str) -> Dict[str, str]:
    return {"content": content, "corpus": corpus, "gen_policy": "gen_qa"}


def _process_single_corpus(
    corpus_item: Dict[str, Any],
    sys_prompt: str,
    usr_prompt: str,
    words_per_qa: int,
    llm_service: Dict[str, Any],
) -> List[Dict[str, str]]:
    corpus_text = _clean_text(corpus_item.get("corpus"))
    if not _is_meaningful_text(corpus_text):
        return []

    num_qa = calculate_num_qa(len(corpus_text), words_per_qa=words_per_qa)
    user_content = inject_prompt(usr_prompt, corpus_text=corpus_text, num_qa=num_qa)

    llm_output = request_llm_completion(llm_service=llm_service, system_prompt=sys_prompt, user_content=user_content)
    qa_pairs = parse_qa_pairs(llm_output)

    items: List[Dict[str, str]] = []
    for q, a in qa_pairs:
        content = f"Q: {q}\nA: {a}"
        items.append(_build_knowledge_item(content=content, corpus=corpus_text))
    return items


def _iter_corpus_items(corpus_list: Iterable[Any]) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    for entry in corpus_list:
        if isinstance(entry, dict):
            items.append(entry)
        else:
            items.append({"corpus": str(entry or "")})
    return items


def generate_faq(
    corpus_list: List[Dict[str, Any]],
    sys_prompt: str,
    usr_prompt: str,
    words_per_qa: int,
    llm_service: Dict[str, Any],
) -> Dict[str, List[Dict[str, str]]]:
    """生成 FAQ 问答对列表。"""
    corpus_items = _iter_corpus_items(corpus_list)
    max_workers = min(max(len(corpus_items), 1), DEFAULT_MAX_WORKERS)
    logger.info(
        f"faq_generator 开始生成: corpus_count={len(corpus_items)}, words_per_qa={words_per_qa}, workers={max_workers}"
    )

    results: List[Dict[str, str]] = []
    failures: List[str] = []

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_map = {
            executor.submit(
                _process_single_corpus,
                item,
                sys_prompt,
                usr_prompt,
                words_per_qa,
                llm_service,
            ): idx
            for idx, item in enumerate(corpus_items)
        }

        for future in as_completed(future_map):
            idx = future_map[future]
            try:
                items = future.result()
            except ResultParseError as exc:
                msg = f"idx={idx} 解析失败: {exc}"
                failures.append(msg)
                logger.warning(f"faq_generator {msg}")
                continue
            except Exception as exc:
                msg = f"idx={idx} 生成失败: {exc}"
                failures.append(msg)
                logger.warning(f"faq_generator {msg}")
                continue
            results.extend(items)

    cleaned = [item for item in results if _is_meaningful_text(_clean_text(item.get("content")))]
    if not cleaned:
        detail = "；".join(failures[:3]) if failures else "未生成任何有效问答对"
        raise EmptyResultError("未生成有效FAQ问答对", detail)

    logger.info(f"faq_generator 生成完成: knowledge_item_count={len(cleaned)}, failure_count={len(failures)}")
    return {"knowledge_items": cleaned}
