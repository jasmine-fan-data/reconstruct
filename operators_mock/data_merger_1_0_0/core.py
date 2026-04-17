# -*- coding: utf-8 -*-

from __future__ import annotations

import json
from collections import Counter
from typing import Any

from log import logger
from response import DataMergerError


def merge_data(
    *,
    retrieval_results: list[dict[str, Any]],
    field_mappings: dict[str, dict[str, str]],
    merge_strategy: str,
    dedup_enabled: bool,
    dedup_rules: list[dict[str, str]],
    dedup_keep: str,
    score_field: str,
    sort_by: str,
    sort_order: str,
    max_results: int,
) -> dict[str, Any]:
    """执行数据提取、合并、去重和排序。"""
    processed_records: list[dict[str, Any]] = []
    source_stats: list[dict[str, Any]] = []
    source_names = [item["index_name"] for item in retrieval_results]

    for retrieval_item in retrieval_results:
        index_name = retrieval_item["index_name"]
        raw_results = retrieval_item["raw_results"]
        error = retrieval_item["error"]

        if _has_source_error(error):
            raise DataMergerError(
                "索引检索失败",
                detail=f"index_name={index_name}, error={json.dumps(error, ensure_ascii=False)}",
            )

        stats: dict[str, Any] = {
            "index_name": index_name,
            "input_count": len(raw_results),
            "output_count": 0,
            "parse_errors": 0,
        }

        mapping_config = field_mappings.get(index_name, {})
        for idx, raw_item in enumerate(raw_results):
            try:
                payload = json.loads(raw_item["raw"])
            except (json.JSONDecodeError, TypeError) as exc:
                stats["parse_errors"] += 1
                raise DataMergerError(
                    "原始记录解析失败",
                    detail=f"index_name={index_name}, record_index={idx}, error={exc}",
                ) from exc

            if not isinstance(payload, dict):
                stats["parse_errors"] += 1
                raise DataMergerError(
                    "原始记录格式错误",
                    detail=f"index_name={index_name}, record_index={idx}, raw 必须解析为对象",
                )

            processed_records.append(
                _build_candidate_doc(
                    index_name=index_name,
                    payload=payload,
                    relevance=raw_item.get("relevance"),
                    mapping_config=mapping_config,
                )
            )

        source_stats.append(stats)

    merged_records = _merge_sources(
        processed_records=processed_records,
        merge_strategy=merge_strategy,
        dedup_rules=dedup_rules,
        source_names=source_names,
    )

    dedup_removed = 0
    if dedup_enabled or merge_strategy in {"union", "intersect"}:
        before_dedup_count = len(merged_records)
        merged_records = _deduplicate_records(
            records=merged_records,
            dedup_fields=[rule["field_name"] for rule in dedup_rules],
            dedup_keep=dedup_keep,
            score_field=score_field,
        )
        dedup_removed = before_dedup_count - len(merged_records)

    if sort_by:
        merged_records = _sort_records(merged_records, sort_by=sort_by, sort_order=sort_order)

    if max_results > 0:
        merged_records = merged_records[:max_results]

    output_counter = Counter(record["retriever_from"] for record in merged_records)
    for stats in source_stats:
        stats["output_count"] = output_counter.get(stats["index_name"], 0)

    return {
        "candidate_docs": merged_records,
        "total_count": len(merged_records),
        "source_stats": source_stats,
        "dedup_removed": dedup_removed,
    }


def _has_source_error(error: dict[str, Any]) -> bool:
    """判断上游索引是否返回错误。"""
    if not error:
        return False
    return any(bool(value) for value in error.values())


def _build_candidate_doc(
    *,
    index_name: str,
    payload: dict[str, Any],
    relevance: Any,
    mapping_config: dict[str, str],
) -> dict[str, Any]:
    """根据字段映射构造 candidate_docs 单条记录。"""
    content_no = _extract_output_string(payload, mapping_config, "content_no")
    content = _extract_output_string(payload, mapping_config, "content")
    doc_id = _extract_output_string(payload, mapping_config, "doc_id")
    name = _extract_output_string(payload, mapping_config, "name")
    corpus = _extract_output_string(payload, mapping_config, "corpus")

    return {
        "retriever_from": index_name,
        "content_no": content_no,
        "content": content,
        "score": _extract_float(relevance, default=0.0),
        "metadata": {
            "doc_id": doc_id,
            "name": name,
            "corpus": corpus,
        },
    }
def _extract_output_string(payload: dict[str, Any], mapping_config: dict[str, str], field_name: str) -> str:
    """提取输出字段，映射优先，缺省回退同名字段，最终补空字符串。"""
    configured_path = mapping_config.get(field_name, "")

    if configured_path:
        value = _resolve_source_value(payload, configured_path)
        if value is not None:
            return _normalize_string(value)

    fallback_value = _resolve_source_value(payload, field_name)
    if fallback_value is not None:
        return _normalize_string(fallback_value)

    return ""


def _normalize_string(value: Any) -> str:
    """将任意值规整为字符串。"""
    if value is None:
        return ""
    return str(value).strip()


def _resolve_source_value(payload: dict[str, Any], field_path: str) -> Any:
    """支持通过点路径读取原始记录字段。"""
    if not field_path:
        return None

    current: Any = payload
    for part in field_path.split("."):
        if not isinstance(current, dict) or part not in current:
            return None
        current = current[part]
    return current


def _extract_float(value: Any, default: float = 0.0) -> float:
    """提取浮点数值。"""
    if value is None:
        return default
    if isinstance(value, bool):
        return default
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value))
    except (TypeError, ValueError):
        return default


def _merge_sources(
    *,
    processed_records: list[dict[str, Any]],
    merge_strategy: str,
    dedup_rules: list[dict[str, str]],
    source_names: list[str],
) -> list[dict[str, Any]]:
    """根据合并策略生成记录列表。"""
    if merge_strategy in {"concat", "union"}:
        return list(processed_records)

    if merge_strategy == "intersect":
        dedup_fields = [rule["field_name"] for rule in dedup_rules]
        sources: dict[str, list[dict[str, Any]]] = {source_name: [] for source_name in source_names}
        for record in processed_records:
            sources[record["retriever_from"]].append(record)

        if any(not source_records for source_records in sources.values()):
            return []

        source_key_sets = []
        for source_records in sources.values():
            keys = {key for record in source_records if (key := _build_dedup_key(record, dedup_fields)) is not None}
            source_key_sets.append(keys)

        common_keys = set.intersection(*source_key_sets) if source_key_sets else set()
        return [
            record
            for record in processed_records
            if (key := _build_dedup_key(record, dedup_fields)) is not None and key in common_keys
        ]

    raise DataMergerError("不支持的合并策略", detail=merge_strategy)


def _deduplicate_records(
    *,
    records: list[dict[str, Any]],
    dedup_fields: list[str],
    dedup_keep: str,
    score_field: str,
) -> list[dict[str, Any]]:
    """按 candidate_docs 字段去重。"""
    if dedup_keep == "first":
        return _deduplicate_keep_first(records, dedup_fields)
    if dedup_keep == "last":
        return _deduplicate_keep_last(records, dedup_fields)
    if dedup_keep == "highest_score":
        return _deduplicate_keep_highest_score(records, dedup_fields, score_field)
    raise DataMergerError("不支持的去重保留策略", detail=dedup_keep)


def _deduplicate_keep_first(records: list[dict[str, Any]], dedup_fields: list[str]) -> list[dict[str, Any]]:
    """重复记录保留首条。"""
    seen_keys: set[tuple[Any, ...]] = set()
    result = []
    for record in records:
        key = _build_dedup_key(record, dedup_fields)
        if key is None or key not in seen_keys:
            result.append(record)
            if key is not None:
                seen_keys.add(key)
    return result


def _deduplicate_keep_last(records: list[dict[str, Any]], dedup_fields: list[str]) -> list[dict[str, Any]]:
    """重复记录保留末条。"""
    last_index_for_key: dict[tuple[Any, ...], int] = {}
    for index, record in enumerate(records):
        key = _build_dedup_key(record, dedup_fields)
        if key is not None:
            last_index_for_key[key] = index
    kept_indices = set(last_index_for_key.values())
    return [
        record
        for index, record in enumerate(records)
        if (key := _build_dedup_key(record, dedup_fields)) is None or index in kept_indices
    ]


def _deduplicate_keep_highest_score(
    records: list[dict[str, Any]],
    dedup_fields: list[str],
    score_field: str,
) -> list[dict[str, Any]]:
    """重复记录保留指定分数字段最高的记录。"""
    best_records: dict[tuple[Any, ...], dict[str, Any]] = {}
    best_positions: dict[tuple[Any, ...], int] = {}

    for index, record in enumerate(records):
        key = _build_dedup_key(record, dedup_fields)
        if key is None:
            continue

        current_score = _extract_numeric(_resolve_field_value(record, score_field))
        existing_record = best_records.get(key)
        if existing_record is None:
            best_records[key] = record
            best_positions[key] = index
            continue

        existing_score = _extract_numeric(_resolve_field_value(existing_record, score_field))
        if current_score > existing_score:
            best_records[key] = record
            best_positions[key] = index

    ordered_records = []
    for index, record in enumerate(records):
        key = _build_dedup_key(record, dedup_fields)
        if key is None:
            ordered_records.append(record)
            continue
        if best_positions.get(key) == index:
            ordered_records.append(best_records[key])
    return ordered_records


def _build_dedup_key(record: dict[str, Any], dedup_fields: list[str]) -> tuple[Any, ...] | None:
    """基于 candidate_docs 字段路径构建去重键。"""
    values = []
    for field_name in dedup_fields:
        value = _resolve_field_value(record, field_name)
        if value is None:
            logger.debug("data_merger 去重字段缺失: field_name=%s", field_name)
            return None
        values.append(value)
    return tuple(values)


def _sort_records(records: list[dict[str, Any]], sort_by: str, sort_order: str) -> list[dict[str, Any]]:
    """按 candidate_docs 字段路径排序。"""
    present_records = []
    missing_records = []
    for record in records:
        value = _resolve_field_value(record, sort_by)
        if value is None:
            missing_records.append(record)
        else:
            present_records.append(record)

    reverse = sort_order == "desc"
    present_records.sort(key=lambda item: _build_sort_key(_resolve_field_value(item, sort_by)), reverse=reverse)
    return present_records + missing_records


def _resolve_field_value(record: dict[str, Any], field_name: str) -> Any:
    """支持通过点路径读取 candidate_docs 字段。"""
    current: Any = record
    for part in field_name.split("."):
        if not isinstance(current, dict) or part not in current:
            return None
        current = current[part]
    return current


def _build_sort_key(value: Any) -> tuple[int, float, str]:
    """将排序值规整为可比较的统一结构。"""
    numeric_value = _extract_numeric(value)
    if numeric_value != float("-inf"):
        return 0, numeric_value, ""
    return 1, 0.0, str(value)


def _extract_numeric(value: Any) -> float:
    """提取可比较的数值，失败时返回负无穷。"""
    if isinstance(value, bool):
        return float("-inf")
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(str(value))
    except (TypeError, ValueError):
        return float("-inf")
