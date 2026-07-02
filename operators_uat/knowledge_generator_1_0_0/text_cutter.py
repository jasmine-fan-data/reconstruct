# -*- coding: utf-8 -*-

from __future__ import annotations

import re
from typing import List, Optional

from log import logger
from response import TextSplitError


DEFAULT_FILE_NAME = "未命名文件"

SEP_CORPUS = [
    r"\n[ ]*附件：.*\n",
    r"\n[ ]*附件[一二三四五六七八九十]+[\s：:].*\n",
    r"\n[ ]*附件\s*[0-9]+\s*[：:].*\n",
    r"\n[ ]*附件\s*[0-9]+\..*\n",
    r"\n[ ]*第[一二三四五六七八九十]+章",
    r"\n[ ]*第[一二三四五六七八九十]+节",
    r"\n[ ]*第[一二三四五六七八九十]+条",
    r"\n[ ]*[一二三四五六七八九十]+、",
    r"\n[ ]*\([一二三四五六七八九十]+\)",
    r"\n[ ]*[0-9]+\.(?!\d)",
    r"\n[ ]*[0-9]+\.[0-9]+(?!\.)",
    r"\n[ ]*[0-9]+\.[0-9]+\.[0-9]+(?!\.)",
    r"\n[ ]*[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+(?!\.)",
    r"\n[ ]*[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+(?!\.)",
]

SEP_CONTENT = SEP_CORPUS + [
    r"\n\(\d+\)",
    r"\n\d+\)",
    r"\n@@[0-9]+\.(?!\d)",
    r"\n@@\(\d+\)",
    r"\n@@\d+\)",
    r"\n",
    r"。",
]

MAX_TITLE_LEN = 50
MIN_HEADING_PREFIX_LEN = 3


def _normalize_file_name(name: str | None) -> str:
    return str(name or "").strip() or DEFAULT_FILE_NAME


def _normalize_text(text: str) -> str:
    normalized = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    return normalized.replace("）", ")").replace("（", "(").strip()


def rm_end_split(text: str) -> str:
    return text[:-1] if text.endswith("|") else text


def _clean_cut_output(value: str) -> str:
    return str(value or "").replace("@@", "").strip()


def _split_text_with_regex(text: str, sep: str, prefix: str) -> List[tuple[str, str]]:
    """按正则表达式切分文本，并尝试把段落第一行识别为标题。"""
    split_pattern = f"({sep})"
    raw_splits = re.split(split_pattern, text)
    splits: List[tuple[str, str]] = []

    for index in range(1, len(raw_splits), 2):
        if index + 1 >= len(raw_splits):
            break

        cur_prefix = raw_splits[index].strip().replace("。", "")
        cur_text = raw_splits[index + 1]

        title_candidate = ""
        lines = [line.strip() for line in cur_text.split("\n") if line.strip()]
        used_lines = 0
        if lines:
            title_candidate = lines[used_lines]
            used_lines += 1

        if len(title_candidate) < MAX_TITLE_LEN and len(lines) > used_lines:
            cur_text = "\n".join(lines[used_lines:])
            cur_prefix += title_candidate

        cur_text = cur_text.strip()
        if not cur_text:
            continue

        if len(cur_prefix) >= MIN_HEADING_PREFIX_LEN:
            full_prefix = prefix + cur_prefix + ("|" if cur_prefix else "")
            splits.append((full_prefix, cur_text))
        else:
            merged_text = f"{cur_prefix} {cur_text}".strip()
            splits.append((prefix, merged_text))

    if raw_splits and raw_splits[0].strip():
        splits = [(prefix, raw_splits[0].strip())] + splits

    return splits


def split_string_evenly(prefix: str, text: str, chunk_count: int) -> List[str]:
    if chunk_count <= 0:
        raise TextSplitError("文本切分失败", f"chunk_count 必须为正整数, 当前值: {chunk_count}")

    source = text[:-1] if text.endswith("|") else text
    length = len(source)
    base_length, remainder = divmod(length, chunk_count)

    start = 0
    result = []
    for index in range(chunk_count):
        end = start + base_length + (1 if index < remainder else 0)
        result.append(prefix + source[start:end])
        start = end
    return result


def recursive_cut(
    text: str,
    separators: List[str],
    prefix: str,
    corpus_size: Optional[int] = None,
    chunk_size: int = 0,
    if_extend: bool = False,
    if_early_stop: bool = False,
) -> List[str]:
    """复用生产环境切分思路，按标题层级递归切分，必要时再退化为均分。"""
    effective_corpus_size = corpus_size if corpus_size is not None else len(text) + 1

    base_split_pattern = [
        r"\n第[一二三四五六七八九十]+章",
        r"\n第[一二三四五六七八九十]+节",
        r"\n第[一二三四五六七八九十]+条",
    ]

    if not separators:
        if chunk_size > 0:
            if len(text) > chunk_size and if_extend:
                separators = [r"\n\([一二三四五六七八九十]+\)", r"\n\(\d+\)", r"。\n", r"。"]
                if_extend = False
            elif len(text) > chunk_size and not if_extend:
                logger.info("开始均等切分 content")
                return split_string_evenly(prefix, text, len(text) // chunk_size + 1)
            else:
                return [prefix + rm_end_split(text)]
        if len(text) > effective_corpus_size and if_extend:
            separators = [r"\n\([一二三四五六七八九十]+\)", r"\n\(\d+\)", r"。\n", r"。"]
            if_extend = False
        elif len(text) > effective_corpus_size and not if_extend:
            logger.info("开始均等切分 corpus")
            return split_string_evenly(prefix, text, len(text) // effective_corpus_size + 1)
        else:
            return [prefix + rm_end_split(text)]

    elif len(text) < effective_corpus_size and if_early_stop and separators[0] not in base_split_pattern:
        return [rm_end_split(prefix + text)]

    if chunk_size and len(text) < chunk_size:
        return [rm_end_split(prefix + text)]

    result_list: List[str] = []
    current_separators = separators[:]
    sep = current_separators.pop(0)
    text_for_match = text if text.startswith("\n") else "\n" + text

    for prefix_, current_text in _split_text_with_regex(text_for_match, sep, prefix):
        result_list.extend(
            recursive_cut(current_text, current_separators[:], prefix_, corpus_size, chunk_size, if_extend, if_early_stop)
        )
    return result_list


def split_corpus(raw_text: str, file_name: str, max_corpus_size: int) -> List[str]:
    if not isinstance(max_corpus_size, int) or max_corpus_size <= 0:
        raise TextSplitError("文本切分失败", f"max_corpus_size 非法: {max_corpus_size}")

    name = _normalize_file_name(file_name)
    text = _normalize_text(raw_text)
    if not text:
        return []

    corpus_list = recursive_cut(
        text,
        SEP_CORPUS[:],
        name + "|",
        corpus_size=max_corpus_size,
        if_early_stop=True,
        if_extend=True,
    )
    return [_clean_cut_output(item) for item in corpus_list if _clean_cut_output(item)]


def split_content(corpus: str, max_content_size: int) -> List[str]:
    if not isinstance(max_content_size, int) or max_content_size <= 0:
        raise TextSplitError("文本切分失败", f"max_content_size 非法: {max_content_size}")

    text = _normalize_text(corpus)
    if not text:
        return []

    if len(text) <= max_content_size:
        return [_clean_cut_output(text)]

    prefix_end = text.rfind("|") + 1
    prefix = text[:prefix_end]
    body = text[prefix_end:]
    content_list = recursive_cut(body, SEP_CONTENT[:], prefix, chunk_size=max_content_size, if_extend=True)
    return [_clean_cut_output(item) for item in content_list if _clean_cut_output(item)]


def text_cutter_dict(
    text: str,
    name: str,
    max_corpus_size: int,
    max_content_size: int,
) -> List[dict]:
    name = _normalize_file_name(name)
    corpus_list = split_corpus(text, name, max_corpus_size)

    record_data = []
    for corpus_index, corpus in enumerate(corpus_list):
        current_contents = split_content(corpus, max_content_size)
        for content_index, content in enumerate(current_contents):
            record_data.append(
                {
                    "content_no": f"{name}_{corpus_index}_{content_index}",
                    "content": content,
                    "corpus": corpus,
                }
            )
    return record_data


def recursive_split(text: str, max_size: int, name: str = DEFAULT_FILE_NAME) -> List[str]:
    """切分入口"""
    return [item["content"] for item in text_cutter_dict(text, name, max_size, max_size)]
