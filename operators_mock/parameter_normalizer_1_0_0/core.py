# -*- coding: utf-8 -*-
from __future__ import annotations

import json
from typing import Any
from log import logger
from normalizers import (
    normalize_date,
    map_kpi_to_id,
    map_industry_to_id,
    map_org_to_id,
    map_customer_group_to_id,
    map_bank_to_id,
)

# ---------------------------------------------------------------------------
# 模块常量
# ---------------------------------------------------------------------------
_ENTITY_TYPES = ("kpi", "industry", "organization", "customer_group", "bank", "department")

_SCENE_SELECT_WD: dict[str, str] = {
    "cwfx_index": "idx_name,idx_cd,idy_name,idy_cd,cust_scale_name,idx_dt",
    "cwfxkq_index": "idx_name,idx_cd,kq_name,kq_cd,idx_dt",
    "tj_ty_index": "idx_name,idx_cd,bank_name,bank_cd,idx_dt",
    "jg_index": "idx_name,idx_cd,report_type,idx_dt",
}

_DEFAULT_SELECT_WD = "idx_name,idx_cd,idx_dt"


# ---------------------------------------------------------------------------
# 内部工具函数
# ---------------------------------------------------------------------------
def _parse_list_or_str(value) -> list[str]:
    """
    将输入值解析为字符串列表，兼容字符串（逗号分隔）和列表格式。

    示例：
        "A,B,C" -> ["A", "B", "C"]
        ["A", "B", "C"] -> ["A", "B", "C"]
        None -> []
    """
    if not value:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    return []


def _parse_arguments(param: dict) -> dict:
    """从函数参数中解析 arguments，兼容 JSON 字符串和字典格式。"""
    raw = param.get("arguments") or param.get("parameters") or {}
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            logger.warning(f"arguments JSON 解析失败: {raw[:100]}")
            return {}
    return raw if isinstance(raw, dict) else {}


def _map_and_collect(
    arguments: dict,
    normalized: dict,
    field_name: str,
    id_field: str,
    map_func,
    entity_type: str,
    entities: dict[str, dict[str, str]],
) -> None:
    """通用的名称->ID 映射 + 实体收集辅助函数。"""
    names = _parse_list_or_str(arguments.get(field_name))
    if not names:
        return
    ids, name_list = map_func(names)
    normalized[id_field] = ",".join(ids)
    normalized[field_name] = ",".join(name_list)
    for eid, ename in zip(ids, name_list):
        if eid and ename:
            entities[entity_type][eid] = ename


def _format_date(date_str: str) -> str:
    """格式化日期：YYYYMMDD -> YYYY-MM-DD（用于 API 查询条件）。"""
    if not date_str:
        return ""
    date_str = date_str.strip()
    if "-" in date_str:
        return date_str
    if len(date_str) == 8 and date_str.isdigit():
        return f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:]}"
    return date_str


# ---------------------------------------------------------------------------
# 参数标准化
# ---------------------------------------------------------------------------
def _normalize_args(
    arguments: dict,
    scene: str,
    kpi_name_to_id_map: dict[str, dict] | None,
    entities: dict[str, dict[str, str]],
) -> dict:
    """
    对单组函数参数进行标准化，同时收集实体映射关系。

    处理内容：
    1. 日期标准化（通过 normalizers.normalize_date）
    2. 指标 ID 映射（优先使用 mapped_indices 中的映射）
    3. 场景特定的名称->ID 映射（行业/客群/银行/机构/部门）
    """
    normalized = arguments.copy()

    # 1. 日期标准化
    if "statis_dt" in arguments:
        normalized["statis_dt"] = normalize_date(arguments.get("statis_dt", ""))

    # 2. 指标 ID 映射
    if "kpi_name" in arguments:
        kpi_names = _parse_list_or_str(arguments.get("kpi_name"))
        if kpi_names:
            kpi_ids, kpi_name_list, meter_types = map_kpi_to_id(
                kpi_names, kpi_name_to_id_map=kpi_name_to_id_map
            )
            normalized["kpi_id"] = ",".join(kpi_ids)
            normalized["kpi_name"] = ",".join(kpi_name_list)
            normalized["meter_type"] = ",".join(meter_types)

            for kid, kname in zip(kpi_ids, kpi_name_list):
                if kid and kname:
                    entities["kpi"][kid] = kname

            if not arguments.get("meter") and meter_types:
                normalized["meter"] = meter_types[0]

    # 3. 场景特定映射
    if scene == "cwfx_index":
        _map_and_collect(arguments, normalized, "hy_name", "hy_id",
                         map_industry_to_id, "industry", entities)

    elif scene == "cwfxkq_index":
        _map_and_collect(arguments, normalized, "cust_scale_name", "cust_scale_id",
                         map_customer_group_to_id, "customer_group", entities)
        _map_and_collect(arguments, normalized, "hy_name", "hy_id",
                         map_industry_to_id, "industry", entities)

    elif scene == "tj_ty_index":
        _map_and_collect(arguments, normalized, "bank_name", "bank_id",
                         map_bank_to_id, "bank", entities)
        _map_and_collect(arguments, normalized, "branch_name", "branch_id",
                         map_org_to_id, "organization", entities)

    elif scene == "ncma_index":
        _map_and_collect(arguments, normalized, "branch_name", "branch_id",
                         map_org_to_id, "organization", entities)
        _map_and_collect(arguments, normalized, "department", "department_id",
                         map_org_to_id, "department", entities)

    return normalized


# ---------------------------------------------------------------------------
# API 请求构建
# ---------------------------------------------------------------------------
def _build_mdi_params(arguments: dict, scene: str) -> str:
    """构建 MDI 接口参数，返回 JSON 字符串。"""
    kpi_id = arguments.get("kpi_id", "")
    mdi_id = "_".join(kpi_id.split("_")[:-1]) if "_" in kpi_id else kpi_id

    where_conditions: dict[str, list[str]] = {}

    if arguments.get("kpi_id"):
        where_conditions["idx_cd"] = [arguments["kpi_id"]]

    if arguments.get("statis_dt"):
        where_conditions["idx_dt"] = [_format_date(arguments["statis_dt"])]

    # 场景特定查询条件
    if scene == "cwfx_index":
        if arguments.get("hy_id"):
            where_conditions["idy_cd"] = [arguments["hy_id"]]
        if arguments.get("cust_scale_id"):
            where_conditions["cust_scale_name"] = [arguments.get("cust_scale_name", "")]
    elif scene == "cwfxkq_index":
        if arguments.get("cust_scale_id"):
            where_conditions["kq_cd"] = [arguments["cust_scale_id"]]
        if arguments.get("hy_id"):
            where_conditions["idy_cd"] = [arguments["hy_id"]]
    elif scene == "tj_ty_index":
        if arguments.get("bank_id"):
            where_conditions["bank_cd"] = [b.strip() for b in arguments["bank_id"].split(",")]
    elif scene == "jg_index":
        if arguments.get("report_type"):
            where_conditions["report_type"] = [arguments["report_type"]]

    select_wd = _SCENE_SELECT_WD.get(scene, _DEFAULT_SELECT_WD)

    return json.dumps({
        "mdiId": mdi_id,
        "selectWD": select_wd,
        "selectDL": "000",
        "whereParam": json.dumps(where_conditions, ensure_ascii=False),
        "orderBy": arguments.get("orderBy", ""),
        "limit": arguments.get("limit", ""),
    }, ensure_ascii=False)


def _build_ggxx_params(arguments: dict) -> str:
    """构建安鲸（公共信息）接口参数，返回 JSON 字符串。"""
    query_conditions: dict[str, str] = {}
    if arguments.get("kpi_id"):
        query_conditions["idx_cd"] = arguments["kpi_id"]
    if arguments.get("statis_dt"):
        query_conditions["idx_dt"] = _format_date(arguments["statis_dt"])
    if arguments.get("branch_id"):
        query_conditions["branch_cd"] = arguments["branch_id"]

    return json.dumps({
        "indexId": arguments.get("kpi_id", ""),
        "selectFields": "idx_name,idx_cd,branch_name,branch_cd,idx_dt",
        "queryConditions": query_conditions,
        "orderBy": arguments.get("orderBy", ""),
        "limit": int(arguments["limit"]) if arguments.get("limit") else 100,
    }, ensure_ascii=False)


def _build_api_request(function_name: str, normalized_args: dict, scene: str) -> dict[str, str]:
    """构建单个 API 请求对象。"""
    if scene == "ncma_index":
        api_params = _build_ggxx_params(normalized_args)
        request_type = "ggxx"
    else:
        api_params = _build_mdi_params(normalized_args, scene)
        request_type = "mdi"

    return {
        "function": function_name,
        "request_type": request_type,
        "api_params": api_params,
        "scene": scene.replace("_index", ""),
    }


# ---------------------------------------------------------------------------
# 公开接口
# ---------------------------------------------------------------------------
def normalize_and_build_requests(
    function_params: list[dict[str, Any]],
    kpi_name_to_id_map: dict[str, dict] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, str]]]:
    """
    标准化参数并构建 API 请求列表，同时收集实体映射关系。

    参数：
        function_params: 函数参数列表（每项含 function, arguments, scene）
        kpi_name_to_id_map: 指标名称到映射数据的字典（来自 mapped_indices）

    返回：
        (api_requests, entities) 元组
    """
    entities: dict[str, dict[str, str]] = {t: {} for t in _ENTITY_TYPES}
    api_requests: list[dict[str, Any]] = []

    for param in function_params:
        function_name = param.get("function", "")
        scene = param.get("scene", "")
        arguments = _parse_arguments(param)

        logger.info(f"开始标准化参数: function={function_name}, scene={scene}")

        normalized_args = _normalize_args(arguments, scene, kpi_name_to_id_map, entities)
        api_request = _build_api_request(function_name, normalized_args, scene)
        api_requests.append(api_request)

        logger.info(f"构建API请求完成: scene={scene}, function={function_name}")

    return api_requests, entities
