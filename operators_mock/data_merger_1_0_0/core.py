# -*- coding: utf-8 -*-

from __future__ import annotations

import json
from collections import Counter
from typing import Any

from log import logger
from response import DataMergerError


def merge_data(
    *,
    data_sources: list[dict[str, Any]],
    merge_strategy: str,
    dedup_enabled: bool,
    dedup_rules: list[dict[str, str]],
    dedup_keep: str,
    score_field: str,
    sort_by: str,
    sort_order: str,
    max_results: int,
) -> tuple[dict[str, Any], list[str]]:
    """执行数据解析、映射、合并、去重和排序。"""
    processed_sources = []
    source_stats = []
    partial_source_ids: list[str] = []

    for source in data_sources:
        processed_records, stats, fully_failed = _process_source(source)
        processed_sources.append({"source_id": source["source_id"], "records": processed_records})
        source_stats.append(stats)
        if fully_failed:
            partial_source_ids.append(source["source_id"])

    merged_records = _merge_sources(
        processed_sources=processed_sources,
        merge_strategy=merge_strategy,
        dedup_rules=dedup_rules,
        dedup_keep=dedup_keep,
        score_field=score_field,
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

    output_counter = Counter(record["source_id"] for record in merged_records)
    for stats in source_stats:
        stats["output_count"] = output_counter.get(stats["source_id"], 0)

    result = {
        "merged_data": [
            {
                "source_id": record["source_id"],
                "id": record["id"],
                "relevance": record["relevance"],
                "raw": json.dumps(record["payload"], ensure_ascii=False),
            }
            for record in merged_records
        ],
        "total_count": len(merged_records),
        "source_stats": source_stats,
        "dedup_removed": dedup_removed,
    }
    return result, partial_source_ids


def _process_source(source: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any], bool]:
    """处理单个数据源，返回有效记录、统计信息和是否完全失败。"""
    source_id = source["source_id"]
    stats = {
        "source_id": source_id,
        "input_count": len(source["records"]),
        "output_count": 0,
        "parse_errors": 0,
    }

    mapping_rules = {item["source_field"]: item["target_field"] for item in source["field_mappings"]}
    extra_fields = {item["field_name"]: item["field_value"] for item in source["extra_fields"]}
    processed_records: list[dict[str, Any]] = []

    for index, record in enumerate(source["records"]):
        try:
            payload = json.loads(record["raw"])
        except json.JSONDecodeError as exc:
            stats["parse_errors"] += 1
            logger.warning("data_merger 解析 raw 失败: source_id=%s, index=%s, error=%s", source_id, index, exc)
            continue

        if not isinstance(payload, dict):
            stats["parse_errors"] += 1
            logger.warning("data_merger raw 不是 JSON 对象: source_id=%s, index=%s", source_id, index)
            continue

        mapped_payload = _apply_field_mappings(payload, mapping_rules)
        mapped_payload.update(extra_fields)
        processed_records.append(
            {
                "source_id": source_id,
                "id": record["id"],
                "relevance": record["relevance"],
                "payload": mapped_payload,
            }
        )

    fully_failed = stats["input_count"] > 0 and not processed_records and stats["parse_errors"] == stats["input_count"]
    return processed_records, stats, fully_failed


def _apply_field_mappings(payload: dict[str, Any], mapping_rules: dict[str, str]) -> dict[str, Any]:
    """按映射规则改写字段名，未配置的字段保留原名。"""
    mapped_payload = {}
    for key, value in payload.items():
        mapped_payload[mapping_rules.get(key, key)] = value
    return mapped_payload


def _merge_sources(
    *,
    processed_sources: list[dict[str, Any]],
    merge_strategy: str,
    dedup_rules: list[dict[str, str]],
    dedup_keep: str,
    score_field: str,
) -> list[dict[str, Any]]:
    """根据合并策略生成待输出记录列表。"""
    if merge_strategy == "concat":
        merged_records: list[dict[str, Any]] = []
        for source in processed_sources:
            merged_records.extend(source["records"])
        return merged_records

    dedup_fields = [rule["field_name"] for rule in dedup_rules]
    if merge_strategy == "union":
        merged_records = []
        for source in processed_sources:
            merged_records.extend(source["records"])
        return merged_records

    if merge_strategy == "intersect":
        common_keys = _find_intersection_keys(processed_sources, dedup_fields)
        intersected_records = []
        for source in processed_sources:
            for record in source["records"]:
                key = _build_dedup_key(record["payload"], dedup_fields)
                if key is not None and key in common_keys:
                    intersected_records.append(record)
        return intersected_records

    raise DataMergerError("不支持的合并策略", detail=merge_strategy)


def _find_intersection_keys(processed_sources: list[dict[str, Any]], dedup_fields: list[str]) -> set[tuple[Any, ...]]:
    """查找所有数据源公共的去重键。"""
    source_key_sets = []
    for source in processed_sources:
        keys = {
            key
            for record in source["records"]
            if (key := _build_dedup_key(record["payload"], dedup_fields)) is not None
        }
        source_key_sets.append(keys)

    if not source_key_sets:
        return set()
    common_keys = source_key_sets[0].copy()
    for key_set in source_key_sets[1:]:
        common_keys &= key_set
    return common_keys


def _deduplicate_records(
    *,
    records: list[dict[str, Any]],
    dedup_fields: list[str],
    dedup_keep: str,
    score_field: str,
) -> list[dict[str, Any]]:
    """按配置去重，缺少去重字段的记录直接保留。"""
    if dedup_keep == "first":
        return _deduplicate_keep_first(records, dedup_fields)
    if dedup_keep == "last":
        return _deduplicate_keep_last(records, dedup_fields)
    if dedup_keep == "highest_score":
        return _deduplicate_keep_highest_score(records, dedup_fields, score_field)
    raise DataMergerError("不支持的去重保留策略", detail=dedup_keep)


def _deduplicate_keep_first(records: list[dict[str, Any]], dedup_fields: list[str]) -> list[dict[str, Any]]:
    seen_keys = set()
    merged_records = []
    for record in records:
        key = _build_dedup_key(record["payload"], dedup_fields)
        if key is None or key not in seen_keys:
            merged_records.append(record)
            if key is not None:
                seen_keys.add(key)
    return merged_records


def _deduplicate_keep_last(records: list[dict[str, Any]], dedup_fields: list[str]) -> list[dict[str, Any]]:
    seen_keys = set()
    retained_records = []
    passthrough_records = []
    for record in reversed(records):
        key = _build_dedup_key(record["payload"], dedup_fields)
        if key is None:
            passthrough_records.append(record)
            continue
        if key not in seen_keys:
            retained_records.append(record)
            seen_keys.add(key)
    retained_records.reverse()
    passthrough_records.reverse()
    return _restore_original_order(records, retained_records + passthrough_records)


def _deduplicate_keep_highest_score(
    records: list[dict[str, Any]],
    dedup_fields: list[str],
    score_field: str,
) -> list[dict[str, Any]]:
    best_records: dict[tuple[Any, ...], dict[str, Any]] = {}
    best_positions: dict[tuple[Any, ...], int] = {}

    for index, record in enumerate(records):
        key = _build_dedup_key(record["payload"], dedup_fields)
        if key is None:
            continue

        current_score = _extract_numeric(record["payload"].get(score_field))
        existing_record = best_records.get(key)
        if existing_record is None:
            best_records[key] = record
            best_positions[key] = index
            continue

        existing_score = _extract_numeric(existing_record["payload"].get(score_field))
        if current_score > existing_score:
            best_records[key] = record

    ordered_records = []
    for index, record in enumerate(records):
        key = _build_dedup_key(record["payload"], dedup_fields)
        if key is None:
            ordered_records.append(record)
            continue
        if best_positions.get(key) == index:
            ordered_records.append(best_records[key])
    return ordered_records


def _restore_original_order(
    original_records: list[dict[str, Any]],
    selected_records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """按原始顺序恢复已选记录。"""
    selected_ids = {id(record) for record in selected_records}
    return [record for record in original_records if id(record) in selected_ids]


def _build_dedup_key(payload: dict[str, Any], dedup_fields: list[str]) -> tuple[Any, ...] | None:
    """基于映射后的对象构建去重键。"""
    values = []
    for field_name in dedup_fields:
        if field_name not in payload:
            logger.warning("data_merger 去重字段缺失: field_name=%s, payload=%s", field_name, payload)
            return None
        values.append(payload[field_name])
    return tuple(values)


def _sort_records(records: list[dict[str, Any]], sort_by: str, sort_order: str) -> list[dict[str, Any]]:
    """按 payload 中指定字段排序，缺失排序字段的记录排在最后。"""
    present_records = []
    missing_records = []
    for record in records:
        if sort_by in record["payload"] and record["payload"][sort_by] is not None:
            present_records.append(record)
        else:
            missing_records.append(record)

    reverse = sort_order == "desc"
    present_records.sort(key=lambda item: _build_sort_key(item["payload"][sort_by]), reverse=reverse)
    return present_records + missing_records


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
