# -*- coding: utf-8 -*-
from __future__ import annotations

import json
from typing import Any
from log import logger
from response import ResMsg, ResponseCode
from core import normalize_and_build_requests


# ---------------------------------------------------------------------------
# 默认数据 / 参数校验
# ---------------------------------------------------------------------------
def _default_data() -> dict[str, Any]:
    """返回默认的空输出数据结构"""
    return {"api_requests": [], "entities_mapping": ""}


def _validate(inputs: dict) -> tuple[dict | None, str | None]:
    """
    校验入口参数，返回 (归一化参数字典, None) 或 (None, 错误信息)。
    """
    function_params = inputs.get("function_params") or []
    if not function_params:
        return None, "function_params 不能为空"

    mapped_indices = inputs.get("mapped_indices") or []
    if not mapped_indices:
        return None, "mapped_indices 不能为空"

    emp_id = inputs.get("emp_id", "")
    if not emp_id:
        return None, "emp_id 不能为空"

    # 可选参数
    vector_store = inputs.get("vector_store") or {}
    index_config = inputs.get("index_config") or []
    embedding_service = inputs.get("embedding_service") or {}

    # 从 mapped_indices 构建 kpi_name -> mapped_data 映射字典
    kpi_name_to_id_map: dict[str, dict] = {}
    for item in mapped_indices:
        kpi_name = item.get("kpi_name", "")
        if kpi_name:
            kpi_name_to_id_map[kpi_name] = item

    return {
        "function_params": function_params,
        "mapped_indices": mapped_indices,
        "emp_id": emp_id,
        "kpi_name_to_id_map": kpi_name_to_id_map,
        "vector_store": vector_store,
        "index_config": index_config,
        "embedding_service": embedding_service,
    }, None


# ---------------------------------------------------------------------------
# 算子入口
# ---------------------------------------------------------------------------
def run(inputs: dict) -> dict:
    """
    参数标准化算子入口函数（Mock版本）

    输入参数：
    - function_params: array, 必填, 函数参数列表（每个函数对象包含scene属性）
    - mapped_indices: array, 必填, 指标映射结果（包含kpi_name到kpi_id的映射）
    - emp_id: string, 必填, 员工ID
    - vector_store: json, 可选, 向量检索库连接信息
    - index_config: json, 必填, 向量库索引配置
    - embedding_service: json, 可选, Embedding服务连接信息

    输出参数：
    - api_requests: array, API请求参数列表
    - entities_mapping: string, 分类的ID-名称映射关系（JSON字符串）
    """
    resp = ResMsg(data=_default_data())

    # --- 参数校验 ---
    params, err = _validate(inputs)
    if err is not None:
        logger.error(f"参数校验失败：{err}")
        resp.update(code=ResponseCode.PARAM_FAIL, msg=f"参数校验失败：{err}")
        return resp.data

    function_params: list = params["function_params"]
    kpi_name_to_id_map: dict = params["kpi_name_to_id_map"]
    emp_id: str = params["emp_id"]

    try:
        logger.info(
            f"开始处理参数标准化，emp_id={emp_id} ===> "
            f"function_params: {len(function_params)} 个, "
            f"mapped_indices: {len(params['mapped_indices'])} 个, emp_id: {emp_id}"
        )

        # --- 核心处理：标准化参数并构建 API 请求 ---
        api_requests, entities = normalize_and_build_requests(
            function_params=function_params,
            kpi_name_to_id_map=kpi_name_to_id_map,
        )

        logger.info(
            f"Mock数据生成完成 ===> API请求: {len(api_requests)} 个, "
            f"实体映射: kpi={len(entities.get('kpi', {}))}, "
            f"industry={len(entities.get('industry', {}))}, "
            f"customer_group={len(entities.get('customer_group', {}))}"
        )

        resp.update(data={
            "api_requests": api_requests,
            "entities_mapping": json.dumps(entities, ensure_ascii=False),
        })
        return resp.data

    except Exception as e:
        logger.exception("parameter_normalizer Mock执行异常")
        resp.update(code=ResponseCode.BUSINESS_FAIL, msg=f"业务处理失败: {str(e)}")
        return resp.data


if __name__ == '__main__':
    # 测试用例：财务分析客群场景（cwfxkq）
    demo_input = {
        "function_params": [
            {
                "function": "get_index_cwfxkq",
                "arguments": "{\"kpi_name\": [\"流动资产周转率客群均值\"], \"hy_name\": [\"通用设备制造业\"], \"cust_scale_name\": [\"中型\", \"小型\"], \"statis_dt\": \"20231231\", \"index_value_n\": \"\", \"orderBy\": \"\", \"limit\": \"\", \"meter\": \"无\"}",
                "scene": "cwfxkq_index"
            }
        ],
        "mapped_indices": [
            {
                "kpi_name": "流动资产周转率客群均值",
                "kpi_id": "gd3c1762d0",
                "scene": "cwfxkq_index",
                "scene_name": "行内客户标准值口径",
                "score": 0.98,
                "metadata": {
                    "statis_dt": "20250711",
                    "knowledge_type": "INDEX",
                    "doc_id": "CWFXKQ_INDEX_METADATA",
                    "doc_name": "财务分析客群指标元数据",
                    "is_valid": "1",
                    "label_1_name": "财务分析客群指标查询",
                    "label_1_id": "cwfxkq_index",
                    "label_2_name": "客群指标",
                    "label_2_id": "KQZB",
                    "label_3_name": "None",
                    "label_3_id": "None",
                    "label_4_name": "None",
                    "label_4_id": "None",
                    "knowledge_id": "gd3c1762d0",
                    "knowledge_content": "流动资产周转率客群均值",
                    "knowledge_sup": "流动资产周转率客群均值",
                    "knowledge_scope": "None",
                    "search_method": "MDI",
                    "data_source": "财报分析",
                    "dep_name": "总行数管",
                    "backup_field1": "元",
                    "backup_field2": "None",
                    "backup_field3": "None",
                    "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围",
                    "backup_field5": "None"
                }
            }
        ],
        "emp_id": "12056243",
        "vector_store": {
            "TRS_DATABASE_HOSTS": "http://10.11.133.1:8088;http://10.11.133.2:8088",
            "TRS_DATABASE_DB": "index_qa_db",
            "TRS_DATABASE_LICENSE": "xxxx"
        },
        "index_config": [
            {
                "index_name": "entity_mapping",
                "top_k": 5
            }
        ],
        "embedding_service": {
            "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
            "SourceSysId": "05600004",
            "ConsumerId": "10890001",
            "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
            "ServiceAction": "AIIfcCptyGtwStmSvc",
            "ApiName": "bge-m3-fengxian-new"
        }
    }

    print("=" * 80)
    print("测试用例：财务分析客群场景（cwfxkq）")
    print("=" * 80)
    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))

    if result["code"] == ResponseCode.SUCCESS:
        data = result["data"]
        print(f"\n[验证] api_requests 数量: {len(data.get('api_requests', []))}")
        if data.get("api_requests"):
            print(f"\n第一个API请求示例:")
            print(json.dumps(data["api_requests"][0], ensure_ascii=False, indent=2))
