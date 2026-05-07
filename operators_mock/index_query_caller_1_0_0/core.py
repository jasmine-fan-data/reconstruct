# -*- coding: utf-8 -*-
"""
index_query_caller 核心逻辑
调用指标查询接口（MDI / 安鲸），支持降级重试，并对结果按场景标准化。
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Any

from log import logger
from esf_client import ESFClient
from scene_processor import process_query_result
from mock_data import get_mock_response

# ---------------------------------------------------------------------------
# 模块常量
# ---------------------------------------------------------------------------
USE_MOCK = os.getenv("USE_MOCK", "true").lower() == "true"

# 安鲸场景标识（其余场景默认走 MDI）
_GGXX_SCENES = {"ncma"}

# 安鲸函数 -> (token_key, rule_key, default_token, default_rule_name)
_GGXX_FUNCTION_TOKENS: dict[str, tuple[str, str, str, str]] = {
    "get_index":              ("token_get_index",              "rule_name_get_index",              "1AD6F4C5-3768-11EF-9AC5-00505690E45A", "MService2406190001"),
    "get_branch":             ("token_get_branch",             "rule_name_get_branch",             "85F44727-976D-11EF-9AC5-00505690E45A", "MService2406270001"),
    "get_sum_index":          ("token_get_sum_index",          "rule_name_get_sum_index",          "03D850CD-54A6-11EF-9AC5-00505690E45A", "MService2406270002"),
    "get_top_branch":         ("token_get_top_branch",         "rule_name_get_top_branch",         "1EA6BC1C-54A6-11EF-9AC5-00505690E45A", "MService2410310003"),
    "get_orgsub_index":       ("token_get_index",              "rule_name_get_index",              "1AD6F4C5-3768-11EF-9AC5-00505690E45A", "MService2406190001"),
    "get_branch_rank":        ("token_get_branch_rank",        "rule_name_get_branch_rank",        "0935AB8E-976E-11EF-9AC5-00505690E45A", "MService2410310002"),
    "get_rate_increase_rank": ("token_get_rate_increase_rank", "rule_name_get_rate_increase_rank", "4B216CC6-CBD2-11EF-9AC5-00505690E45A", "MService2412270001"),
}

_DEFAULT_GGXX_FUNCTION = "get_index"


class IndexQueryError(Exception):
    """指标查询业务异常"""
    pass


# ---------------------------------------------------------------------------
# 服务配置归一化
# ---------------------------------------------------------------------------
def _ensure_service_dict(service: Any, label: str) -> dict:
    """将服务配置统一为字典；如是 JSON 字符串则解析失败抛出 IndexQueryError。"""
    if isinstance(service, dict):
        return service
    if isinstance(service, str) and service.strip():
        try:
            parsed = json.loads(service)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError as e:
            raise IndexQueryError(f"{label} JSON 解析失败: {e}")
    return {}


def _maybe_parse_json_dict(value: Any) -> dict | None:
    """如果是字典直接返回；如果是形如 '{...}' 的 JSON 字符串则解析；其他情况返回 None。"""
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        s = value.strip()
        if s.startswith("{") and s.endswith("}"):
            try:
                parsed = json.loads(s)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                return None
    return None


def _resolve_ggxx_service(function_name: str, ggxx_service: dict) -> dict:
    """
    根据 function_name 解析出最终调用安鲸接口所需的 token / rule_name。

    ggxx_service.token / ggxx_service.rule_name 可以是：
    - 直接使用的字符串（所有函数共用）
    - JSON 字符串字典 / 字典（按函数名查表）
    """
    token_key, rule_key, default_token, default_rule = _GGXX_FUNCTION_TOKENS.get(
        function_name, _GGXX_FUNCTION_TOKENS[_DEFAULT_GGXX_FUNCTION],
    )

    token_raw = ggxx_service.get("token", "")
    rule_raw = ggxx_service.get("rule_name", "")

    token_map = _maybe_parse_json_dict(token_raw)
    rule_map = _maybe_parse_json_dict(rule_raw)

    token = token_map.get(token_key, default_token) if token_map is not None else (token_raw or default_token)
    rule_name = rule_map.get(rule_key, default_rule) if rule_map is not None else (rule_raw or default_rule)

    return {**ggxx_service, "token": token, "rule_name": rule_name}


# ---------------------------------------------------------------------------
# 日期处理工具
# ---------------------------------------------------------------------------
def _extract_idx_dt(where_param: Any) -> str:
    """从 whereParam 中提取 idx_dt（兼容字典 / JSON 字符串）。"""
    conditions: dict | None = None
    if isinstance(where_param, dict):
        conditions = where_param
    elif isinstance(where_param, str) and where_param:
        try:
            parsed = json.loads(where_param)
            if isinstance(parsed, dict):
                conditions = parsed
        except json.JSONDecodeError:
            return ""
    if not conditions:
        return ""
    idx_dt_list = conditions.get("idx_dt") or []
    return str(idx_dt_list[0]) if idx_dt_list else ""


def _with_updated_idx_dt(api_params: dict, new_date: str) -> dict:
    """返回 idx_dt 已替换为 new_date 的新 api_params 字典。"""
    updated = api_params.copy()
    where_param = api_params.get("whereParam", "")

    if isinstance(where_param, dict):
        conditions = where_param.copy()
        conditions["idx_dt"] = [new_date]
        updated["whereParam"] = conditions
    elif isinstance(where_param, str) and where_param:
        try:
            conditions = json.loads(where_param)
        except json.JSONDecodeError:
            conditions = {}
        conditions["idx_dt"] = [new_date]
        updated["whereParam"] = json.dumps(conditions, ensure_ascii=False)
    else:
        updated["whereParam"] = {"idx_dt": [new_date]}

    return updated


def _date_rollback(date_str: str, years: int = 1) -> str:
    """日期回退指定年数，保持原格式（YYYY-MM-DD 或 YYYYMMDD）。失败返回原值。"""
    if not date_str:
        return date_str
    try:
        if "-" in date_str:
            fmt = "%Y-%m-%d"
        else:
            fmt = "%Y%m%d"
        date_obj = datetime.strptime(date_str, fmt)
        return date_obj.replace(year=date_obj.year - years).strftime(fmt)
    except ValueError as e:
        logger.warning(f"日期回退失败 ({date_str}): {e}")
        return date_str


# ---------------------------------------------------------------------------
# MDI / 安鲸 调用（含降级）
# ---------------------------------------------------------------------------
def _call_mdi_with_fallback(
    esf_client: ESFClient,
    api_params: dict,
    emp_id: str,
    mdi_service: dict,
    max_retry: int = 3,
    enable_fallback: bool = True,
) -> tuple[dict, int]:
    """
    带日期降级的 MDI 调用：
      - 第 1 次使用原始日期
      - 后续每次将 idx_dt 回退一年
    任何一次返回 200 且 data 非空则立即返回；否则返回最后一次结果。
    """
    original_date = _extract_idx_dt(api_params.get("whereParam", ""))
    last_msg: dict = {"error": "未发起任何调用"}
    last_code = 500

    for retry in range(max(1, max_retry)):
        if retry == 0:
            query_date = original_date
        else:
            if not enable_fallback:
                logger.info("降级策略未启用，停止重试")
                break
            query_date = _date_rollback(original_date, years=retry)

        params = _with_updated_idx_dt(api_params, query_date) if query_date else api_params
        logger.info(f"[MDI] 第 {retry + 1} 次查询，idx_dt={query_date or '<empty>'}")

        try:
            receive_msg, receive_code = esf_client.call_mdi_api(
                api_params=params,
                emp_id=emp_id,
                mdi_service=mdi_service,
            )
        except Exception as e:
            logger.error(f"[MDI] 调用异常: {e}", exc_info=True)
            last_msg, last_code = {"error": f"MDI API调用异常: {e}"}, 500
            continue

        last_msg, last_code = receive_msg, receive_code

        if receive_code == 200 and receive_msg and receive_msg.get("data"):
            return receive_msg, receive_code
        logger.info(f"[MDI] 查询无数据或失败 (code={receive_code})，尝试降级")

    return last_msg, last_code


def _call_ggxx(
    esf_client: ESFClient,
    api_params: dict,
    emp_id: str,
    ggxx_service: dict,
    function_name: str,
) -> tuple[dict, int]:
    """安鲸接口调用（当前阶段不做重试 / 降级）。"""
    resolved_service = _resolve_ggxx_service(function_name, ggxx_service)
    try:
        return esf_client.call_ggxx_api(
            api_params=api_params,
            emp_id=emp_id,
            ggxx_service=resolved_service,
        )
    except Exception as e:
        logger.error(f"[GGXX] 调用异常: {e}", exc_info=True)
        return {"error": f"GGXX API调用异常: {e}"}, 500


# ---------------------------------------------------------------------------
# 单请求处理
# ---------------------------------------------------------------------------
def _parse_api_params(api_params: Any) -> tuple[dict | None, str | None]:
    """解析 api_params 字段。返回 (字典, None) 或 (None, 错误信息)。"""
    if isinstance(api_params, dict):
        return api_params, None
    if isinstance(api_params, str) and api_params:
        try:
            return json.loads(api_params), None
        except json.JSONDecodeError as e:
            return None, f"api_params JSON解析失败: {e}"
    return {}, None


def _process_request(
    api_request: dict,
    *,
    esf_client: ESFClient | None,
    entities: dict,
    emp_id: str,
    mdi_service: dict,
    ggxx_service: dict,
    max_retry: int,
    enable_fallback: bool,
) -> tuple[dict, str | None]:
    """
    处理单个 api_request，返回 (processed_result, error_message)。
    processed_result 至少包含 request_type / scene / data 字段。
    """
    scene = api_request.get("scene", "")
    request_type = api_request.get("request_type", "")
    function_name = api_request.get("function", "get_index")

    if not scene:
        return {"request_type": request_type, "scene": "unknown", "data": []}, "请求缺少 scene 参数"

    api_params, parse_err = _parse_api_params(api_request.get("api_params"))
    if parse_err:
        return (
            {"request_type": request_type, "scene": scene, "data": [{"error": parse_err}]},
            f"场景 {scene} {parse_err}",
        )

    logger.info(f"处理请求 - 场景: {scene}, 类型: {request_type}, 函数: {function_name}")

    if USE_MOCK:
        receive_msg, receive_code = get_mock_response(scene, request_type)
    elif scene in _GGXX_SCENES:
        receive_msg, receive_code = _call_ggxx(
            esf_client=esf_client,
            api_params=api_params,
            emp_id=emp_id,
            ggxx_service=ggxx_service,
            function_name=function_name,
        )
    else:
        receive_msg, receive_code = _call_mdi_with_fallback(
            esf_client=esf_client,
            api_params=api_params,
            emp_id=emp_id,
            mdi_service=mdi_service,
            max_retry=max_retry,
            enable_fallback=enable_fallback,
        )

    processed = process_query_result(
        receive_msg=receive_msg,
        receive_code=receive_code,
        request_type=request_type,
        scene=scene,
        entities=entities,
    )
    err_msg = processed.get("msg") if processed else None
    return processed, (f"场景 {scene}: {err_msg}" if err_msg else None)


# ---------------------------------------------------------------------------
# 结果分组与序列化
# ---------------------------------------------------------------------------
def _group_and_serialize(per_request: list[dict]) -> list[dict]:
    """
    按 scene 聚合各次请求的处理结果，序列化 data 为 JSON 字符串。
    保留每个 scene 首次出现时携带的 request_type。
    """
    grouped: dict[str, dict[str, Any]] = {}
    for item in per_request:
        scene = item.get("scene", "unknown")
        bucket = grouped.setdefault(scene, {
            "request_type": item.get("request_type", ""),
            "scene": scene,
            "_data": [],
        })
        data = item.get("data") or []
        if isinstance(data, list):
            bucket["_data"].extend(data)
        elif isinstance(data, dict):
            bucket["_data"].append(data)

    return [
        {
            "request_type": v["request_type"],
            "scene": v["scene"],
            "data": json.dumps(v["_data"], ensure_ascii=False, separators=(",", ":")),
        }
        for v in grouped.values()
    ]


# ---------------------------------------------------------------------------
# 公开接口
# ---------------------------------------------------------------------------
def call_index_queries(
    api_requests: list[dict],
    entities: dict,
    emp_id: str,
    mdi_service: Any,
    ggxx_service: Any,
    call_esf_url: str,
    max_retry: int = 3,
    enable_fallback: bool = True,
) -> dict:
    """
    批量调用指标查询接口并标准化结果。

    返回:
        {
            "query_result": [{request_type, scene, data}, ...],
            "error_messages": [str, ...]
        }
    """
    logger.info(f"开始批量调用接口，共 {len(api_requests)} 个请求")
    if USE_MOCK:
        logger.warning("⚠️  当前运行在 MOCK 模式，使用模拟数据")

    mdi_service_dict = _ensure_service_dict(mdi_service, "mdi_service")
    ggxx_service_dict = _ensure_service_dict(ggxx_service, "ggxx_service")

    try:
        esf_client = None if USE_MOCK else ESFClient(call_esf_url)
    except Exception as e:
        raise IndexQueryError(f"ESF客户端初始化失败: {e}")

    per_request_results: list[dict] = []
    error_messages: list[str] = []

    # 按场景分组并汇聚结果

    for api_request in api_requests:
        try:
            processed, err = _process_request(
                api_request=api_request,
                esf_client=esf_client,
                entities=entities,
                emp_id=emp_id,
                mdi_service=mdi_service_dict,
                ggxx_service=ggxx_service_dict,
                max_retry=max_retry,
                enable_fallback=enable_fallback,
            )
        except Exception as e:
            scene = api_request.get("scene", "unknown")
            logger.error(f"处理请求异常 (scene={scene}): {e}", exc_info=True)
            processed = {
                "request_type": api_request.get("request_type", ""),
                "scene": scene,
                "data": [{"error": f"处理请求异常: {e}"}],
            }
            err = f"场景 {scene} 处理异常: {e}"

        per_request_results.append(processed)
        if err:
            error_messages.append(err)

    query_result = _group_and_serialize(per_request_results)
    logger.info(f"批量调用完成，返回 {len(query_result)} 个场景结果")

    return {
        "query_result": query_result,
        "error_messages": error_messages,
    }
