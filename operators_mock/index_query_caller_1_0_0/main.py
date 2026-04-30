# -*- coding: utf-8 -*-
"""
index_query_caller 算子入口
"""
from __future__ import annotations

import json
from typing import Any

from log import logger
from response import ResponseCode, ResponseMessage, ResMsg
from core import call_index_queries, IndexQueryError


# ---------------------------------------------------------------------------
# 默认数据 / 参数校验
# ---------------------------------------------------------------------------
def _default_data() -> dict[str, Any]:
    """返回默认的空输出数据结构。"""
    return {"query_result": []}


def _validate(inputs: dict) -> tuple[dict | None, tuple[int, str] | None]:
    """
    校验入口参数。返回 (规范化参数字典, None) 或 (None, (code, msg))。
    """
    api_requests = inputs.get("api_requests") or []
    if not api_requests:
        return None, (ResponseCode.PARAM_EMPTY,
                      f"{ResponseMessage.PARAM_EMPTY}: api_requests 参数不能为空")
    if not isinstance(api_requests, list):
        return None, (ResponseCode.PARAM_TYPE_ERROR,
                      f"{ResponseMessage.PARAM_TYPE_ERROR}: api_requests 必须是列表类型")

    emp_id = inputs.get("emp_id", "")
    if not emp_id:
        return None, (ResponseCode.PARAM_EMPTY,
                      f"{ResponseMessage.PARAM_EMPTY}: emp_id 参数不能为空")

    mdi_service = inputs.get("mdi_service")
    if not mdi_service:
        return None, (ResponseCode.PARAM_EMPTY,
                      f"{ResponseMessage.PARAM_EMPTY}: mdi_service 参数不能为空")
    if not isinstance(mdi_service, dict):
        return None, (ResponseCode.PARAM_TYPE_ERROR,
                      f"{ResponseMessage.PARAM_TYPE_ERROR}: mdi_service 必须是对象类型")

    ggxx_service = inputs.get("ggxx_service")
    if not ggxx_service:
        return None, (ResponseCode.PARAM_EMPTY,
                      f"{ResponseMessage.PARAM_EMPTY}: ggxx_service 参数不能为空")
    if not isinstance(ggxx_service, dict):
        return None, (ResponseCode.PARAM_TYPE_ERROR,
                      f"{ResponseMessage.PARAM_TYPE_ERROR}: ggxx_service 必须是对象类型")

    call_esf_url = inputs.get("call_esf_url", "")
    if not call_esf_url:
        return None, (ResponseCode.PARAM_EMPTY,
                      f"{ResponseMessage.PARAM_EMPTY}: call_esf_url 参数不能为空")
    if not isinstance(call_esf_url, str):
        return None, (ResponseCode.PARAM_TYPE_ERROR,
                      f"{ResponseMessage.PARAM_TYPE_ERROR}: call_esf_url 必须是字符串类型")

    max_retry = inputs.get("max_retry", 3)
    if isinstance(max_retry, bool) or not isinstance(max_retry, int):
        return None, (ResponseCode.PARAM_TYPE_ERROR,
                      f"{ResponseMessage.PARAM_TYPE_ERROR}: max_retry 必须是整数类型")
    if not 1 <= max_retry <= 5:
        return None, (ResponseCode.PARAM_FORMAT_ERROR,
                      f"{ResponseMessage.PARAM_FORMAT_ERROR}: max_retry 取值范围必须在 1-5 之间")

    enable_fallback = inputs.get("enable_fallback", True)
    if not isinstance(enable_fallback, bool):
        return None, (ResponseCode.PARAM_TYPE_ERROR,
                      f"{ResponseMessage.PARAM_TYPE_ERROR}: enable_fallback 必须是布尔类型")

    entities_mapping_raw = inputs.get("entities_mapping", "")
    if entities_mapping_raw and not isinstance(entities_mapping_raw, str):
        return None, (ResponseCode.PARAM_TYPE_ERROR,
                      f"{ResponseMessage.PARAM_TYPE_ERROR}: entities_mapping 必须是字符串类型")
    try:
        entities_mapping = json.loads(entities_mapping_raw) if entities_mapping_raw else {}
    except json.JSONDecodeError as e:
        return None, (ResponseCode.JSON_PARSE_ERROR,
                      f"{ResponseMessage.JSON_PARSE_ERROR}: entities_mapping 解析失败 ({e})")

    return {
        "api_requests": api_requests,
        "entities_mapping": entities_mapping,
        "emp_id": emp_id,
        "mdi_service": mdi_service,
        "ggxx_service": ggxx_service,
        "call_esf_url": call_esf_url,
        "max_retry": max_retry,
        "enable_fallback": enable_fallback,
    }, None


# ---------------------------------------------------------------------------
# 算子入口
# ---------------------------------------------------------------------------
def run(inputs: dict[str, Any]) -> dict:
    """
    index_query_caller 算子入口。算子保证不向外抛异常，所有错误以标准响应返回。

    输入参数：
    - api_requests: list, 必填, API 请求列表（来自参数标准化算子）
    - entities_mapping: str, 可选, 实体参数字典 JSON 字符串
    - emp_id: str, 必填, 员工 ID
    - mdi_service: dict, 必填, MDI ESF 服务配置
    - ggxx_service: dict, 必填, 安鲸 ESF 服务配置
    - call_esf_url: str, 必填, ESF 边车地址
    - max_retry: int, 可选, 最大重试次数（默认 3）
    - enable_fallback: bool, 可选, 是否启用日期降级（默认 True）

    输出：
    - {code, msg, data: {query_result: [...]}}
    """
    logger.info("index_query_caller 算子开始执行")
    resp = ResMsg(data=_default_data())

    params, err = _validate(inputs)
    if err is not None:
        code, msg = err
        logger.error(f"参数校验失败: {msg}")
        resp.update(code=code, msg=msg)
        return resp.data

    try:
        logger.info(f"参数校验通过，开始处理 {len(params['api_requests'])} 个请求")
        result = call_index_queries(
            api_requests=params["api_requests"],
            entities=params["entities_mapping"],
            emp_id=params["emp_id"],
            mdi_service=params["mdi_service"],
            ggxx_service=params["ggxx_service"],
            call_esf_url=params["call_esf_url"],
            max_retry=params["max_retry"],
            enable_fallback=params["enable_fallback"],
        )

        query_result = result.get("query_result", [])
        error_messages = result.get("error_messages", [])
        logger.info(f"调用完成，返回 {len(query_result)} 个场景结果")

        if error_messages:
            resp.update(
                code=ResponseCode.BUSINESS_FAIL,
                msg=f"{ResponseMessage.BUSINESS_FAIL}: {'; '.join(error_messages)}",
                data={"query_result": query_result},
            )
        else:
            resp.update(
                code=ResponseCode.SUCCESS,
                msg=ResponseMessage.SUCCESS,
                data={"query_result": query_result},
            )
        return resp.data

    except IndexQueryError as e:
        logger.error(f"指标查询业务异常: {e}", exc_info=True)
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=f"{ResponseMessage.BUSINESS_FAIL}: {e}",
        )
        return resp.data
    except Exception as e:
        logger.error(f"系统未知异常: {e}", exc_info=True)
        resp.update(
            code=ResponseCode.UNKNOWN_ERROR,
            msg=f"{ResponseMessage.UNKNOWN_ERROR}: {e}",
        )
        return resp.data


if __name__ == "__main__":
    test_inputs = {
        "api_requests": [
            {
                "function": "get_index_cwfxkq",
                "request_type": "mdi",
                "api_params": "{\"mdiId\": \"COCAZ00010013BA1001M\", \"selectWD\": \"idx_name,idx_cd,idy_name,idy_cd,cust_scale_name,idx_dt\", \"selectDL\": \"000\", \"whereParam\": {\"idx_cd\":[\"COCAZ00010013BA1001M_001\"],\"idy_cd\":[\"HY001\"],\"cust_scale_name\":[\"小型\"],\"idx_dt\":[\"2023-12-31\"]}, \"orderBy\": \"\", \"limit\": \"\"}",
                "scene": "cwfx",
            },
            {
                "function": "get_index",
                "request_type": "ggxx",
                "api_params": "{\"indexId\": \"NCMA_001\", \"selectFields\": \"idx_name,idx_cd,branch_name,branch_cd,idx_dt\", \"queryConditions\": {\"idx_cd\": \"NCMA_001\", \"branch_cd\": \"BR001\", \"idx_dt\": \"2023-12-31\"}, \"orderBy\": \"\", \"limit\": 100}",
                "scene": "ncma",
            },
        ],
        "entities_mapping": "{\"kpi\": {\"COCAZ00010013BA1001M_001\": \"流动资产周转率客群均值\", \"NCMA_001\": \"某管会指标\"}}",
        "emp_id": "12056243",
        "mdi_service": {
            "api_url": "http://esb.spdbbiz.com:7603/services/S120021484",
            "source_sys_id": "03650004",
            "consumer_id": "05600004",
            "rule_name": "get_mdi_index",
            "token": "mdi_token_xxxx",
        },
        "ggxx_service": {
            "api_url": "http://esb.spdbbiz.com:7603/services/S120021485",
            "source_sys_id": "03650005",
            "consumer_id": "05600005",
            "rule_name": "{}",
            "token": "{}",
        },
        "call_esf_url": "http://localhost:8080",
        "max_retry": 3,
        "enable_fallback": True,
    }

    print("指标查询调用算子测试结果：")
    print(json.dumps(run(test_inputs), ensure_ascii=False, indent=2))
