# -*- coding: utf-8 -*-

from __future__ import annotations

import unicodedata
from pathlib import Path

from schemas import SensitiveWordsConfig, Span, Violation


BASE_DIR = Path(__file__).resolve().parent
BUILTIN_DICT_PATH = BASE_DIR / "builtin_dict.txt"
WHITELIST_PATH = BASE_DIR / "whitelist.txt"


def _load_word_file(path: Path) -> list[str]:
    """从词典文件加载词条（每行一个）。"""
    if not path.exists():
        return []
    words: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        word = line.strip()
        if word and not word.startswith("#"):
            words.append(word)
    return words


def _is_word_char(char: str) -> bool:
    """用于匹配的归一化过程中，仅保留字母数字与中日韩统一表意文字。"""
    return char.isalnum() or "\u4e00" <= char <= "\u9fff"


def normalize_for_match(text: str):
    """对文本做归一化，并维护到原文的索引映射。"""
    normalized_chars: list[str] = []
    index_map: list[int] = []
    for idx, char in enumerate(text):
        normalized = unicodedata.normalize("NFKC", char).casefold()
        for normalized_char in normalized:
            if _is_word_char(normalized_char):
                normalized_chars.append(normalized_char)
                index_map.append(idx)
    return "".join(normalized_chars), index_map


def _normalize_word(word: str) -> str:
    """按与输入文本相同的流水线对词条做归一化。"""
    normalized, _ = normalize_for_match(word)
    return normalized


def _find_all(text: str, needle: str) -> list[int]:
    """在归一化后的文本中查找词条的全部出现位置。"""
    if not needle:
        return []
    positions = []
    start = 0
    while True:
        idx = text.find(needle, start)
        if idx < 0:
            return positions
        positions.append(idx)
        start = idx + 1


def detect_sensitive_word_violations(text: str, config: SensitiveWordsConfig) -> list[Violation]:
    """在归一化与白名单过滤后，检测内置与自定义敏感词命中项。"""
    normalized_text, index_map = normalize_for_match(text)
    if not normalized_text:
        return []

    whitelist = {_normalize_word(word) for word in _load_word_file(WHITELIST_PATH)}
    words: list[tuple[str, str]] = []
    if config.builtin_dict_enabled:
        for word in _load_word_file(BUILTIN_DICT_PATH):
            words.append((word, "builtin"))
    for word in config.custom_words:
        words.append((word, "custom"))

    violations: list[Violation] = []
    seen: set[tuple[str, int, int]] = set()
    for raw_word, source_type in words:
        normalized_word = _normalize_word(raw_word)
        if not normalized_word or normalized_word in whitelist:
            continue
        for normalized_start in _find_all(normalized_text, normalized_word):
            normalized_end = normalized_start + len(normalized_word)
            original_start = index_map[normalized_start]
            original_end = index_map[normalized_end - 1] + 1
            key = (normalized_word, original_start, original_end)
            if key in seen:
                continue
            seen.add(key)
            violations.append(
                Violation(
                    rule="sensitive_words",
                    sub_type="builtin_dict" if source_type == "builtin" else "custom_dict",
                    severity="medium",
                    reason="检测到敏感词",
                    matched_text="*" * max(original_end - original_start, 1),
                    span=Span(start=original_start, end=original_end),
                    source="dict",
                )
            )
    return violations
