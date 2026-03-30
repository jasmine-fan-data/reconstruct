# -*- coding: utf-8 -*-

from __future__ import annotations

import base64
import gzip
import json
import unicodedata
from pathlib import Path
from typing import Any

from schemas import SensitiveWordsConfig, Span, Violation


BASE_DIR = Path(__file__).resolve().parent
BUILTIN_DICT_PATH = BASE_DIR / "builtin_dict.txt"
BUILTIN_DICT_ENCODED_PATH = BASE_DIR / "builtin_dict.preprocessed.dat"
BUILTIN_DICT_PREPROCESSED_PATH = BASE_DIR / "builtin_dict.preprocessed.json"
WHITELIST_PATH = BASE_DIR / "whitelist.txt"
PREPROCESSED_BUNDLE_VERSION = 1
MIN_SENSITIVE_WORD_LENGTH = 2


def _load_json_file(path: Path) -> Any:
    """读取 JSON 文件并返回解析结果。"""
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def _load_encoded_json_file(path: Path) -> Any:
    """读取 Base85 + gzip 编码的 JSON 文件并返回解析结果。"""
    if not path.exists():
        return None
    try:
        encoded_payload = path.read_text(encoding="ascii").strip()
        if not encoded_payload:
            return None
        compressed_payload = base64.b85decode(encoded_payload.encode("ascii"))
        json_payload = gzip.decompress(compressed_payload).decode("utf-8")
        return json.loads(json_payload)
    except Exception:
        return None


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


def _build_word_bundle(words: list[str], min_word_length: int) -> dict[str, Any]:
    """将词条预处理为按首字符分桶的结构，降低运行时扫描成本。"""
    deduplicated_words = {
        normalized_word
        for raw_word in words
        if (normalized_word := _normalize_word(raw_word)) and len(normalized_word) >= min_word_length
    }

    buckets: dict[str, list[str]] = {}
    for normalized_word in sorted(deduplicated_words, key=lambda item: (item[0], -len(item), item)):
        buckets.setdefault(normalized_word[0], []).append(normalized_word)

    return {
        "version": PREPROCESSED_BUNDLE_VERSION,
        "min_word_length": min_word_length,
        "buckets": buckets,
    }


def _normalize_bundle_payload(bundle: Any) -> dict[str, Any] | None:
    """校验并规范化预处理词表结构。"""
    if isinstance(bundle, dict):
        version = bundle.get("version")
        min_word_length = bundle.get("min_word_length")
        buckets = bundle.get("buckets")
        if (
            version == PREPROCESSED_BUNDLE_VERSION
            and isinstance(min_word_length, int)
            and isinstance(buckets, dict)
        ):
            normalized_buckets: dict[str, list[str]] = {}
            for first_char, words in buckets.items():
                if not isinstance(first_char, str) or len(first_char) != 1 or not isinstance(words, list):
                    continue
                valid_words = [
                    str(word)
                    for word in words
                    if isinstance(word, str) and len(word) >= min_word_length and word.startswith(first_char)
                ]
                if valid_words:
                    normalized_buckets[first_char] = valid_words
            if normalized_buckets:
                return {
                    "version": PREPROCESSED_BUNDLE_VERSION,
                    "min_word_length": min_word_length,
                    "buckets": normalized_buckets,
                }
    return None


def _load_builtin_word_bundle() -> dict[str, Any]:
    """优先加载编码词表，其次读取预处理 JSON，最后回退到源码词表动态构建。"""
    encoded_bundle = _normalize_bundle_payload(_load_encoded_json_file(BUILTIN_DICT_ENCODED_PATH))
    if encoded_bundle:
        return encoded_bundle

    json_bundle = _normalize_bundle_payload(_load_json_file(BUILTIN_DICT_PREPROCESSED_PATH))
    if json_bundle:
        return json_bundle

    return _build_word_bundle(_load_word_file(BUILTIN_DICT_PATH), min_word_length=MIN_SENSITIVE_WORD_LENGTH)


def _build_runtime_custom_buckets(words: list[str], min_word_length: int) -> dict[str, list[str]]:
    """为本轮自定义词表构建轻量分桶结构。"""
    return _build_word_bundle(words, min_word_length=min_word_length)["buckets"]


def _merge_buckets(*bucket_groups: tuple[dict[str, list[str]], str]) -> dict[str, list[tuple[str, str]]]:
    """合并多个来源的分桶词表，并按来源顺序保留优先级。"""
    merged: dict[str, list[tuple[str, str]]] = {}
    seen_by_bucket: dict[str, set[str]] = {}
    for buckets, source_type in bucket_groups:
        for first_char, words in buckets.items():
            if not words:
                continue
            bucket_seen = seen_by_bucket.setdefault(first_char, set())
            merged_bucket = merged.setdefault(first_char, [])
            for normalized_word in words:
                if normalized_word in bucket_seen:
                    continue
                bucket_seen.add(normalized_word)
                merged_bucket.append((normalized_word, source_type))
    return merged


def _iter_bucket_matches(
    normalized_text: str,
    index_map: list[int],
    buckets: dict[str, list[tuple[str, str]]],
):
    """按位置扫描归一化文本，只检查当前位置所属桶中的候选词。"""
    for normalized_start, first_char in enumerate(normalized_text):
        candidates = buckets.get(first_char)
        if not candidates:
            continue
        for normalized_word, source_type in candidates:
            if not normalized_text.startswith(normalized_word, normalized_start):
                continue
            normalized_end = normalized_start + len(normalized_word)
            original_start = index_map[normalized_start]
            original_end = index_map[normalized_end - 1] + 1
            yield normalized_word, source_type, original_start, original_end


def detect_sensitive_word_violations(text: str, config: SensitiveWordsConfig) -> list[Violation]:
    """在归一化与白名单过滤后，检测内置与自定义敏感词命中项。"""
    normalized_text, index_map = normalize_for_match(text)
    if not normalized_text:
        return []

    whitelist = {_normalize_word(word) for word in _load_word_file(WHITELIST_PATH)}
    builtin_buckets: dict[str, list[str]] = {}
    min_word_length = MIN_SENSITIVE_WORD_LENGTH
    if config.builtin_dict_enabled:
        builtin_bundle = _load_builtin_word_bundle()
        min_word_length = int(builtin_bundle.get("min_word_length", MIN_SENSITIVE_WORD_LENGTH))
        builtin_buckets = builtin_bundle.get("buckets", {})

    custom_buckets = _build_runtime_custom_buckets(config.custom_words, min_word_length=min_word_length)
    merged_buckets = _merge_buckets(
        (builtin_buckets, "builtin"),
        (custom_buckets, "custom"),
    )

    violations: list[Violation] = []
    seen: set[tuple[str, int, int]] = set()
    for normalized_word, source_type, original_start, original_end in _iter_bucket_matches(
        normalized_text=normalized_text,
        index_map=index_map,
        buckets=merged_buckets,
    ):
        if normalized_word in whitelist:
            continue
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
