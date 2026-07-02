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

    # 从 mapped_indices 构建 scene -> mapped_data 映射字典
    scene_to_id_map: dict[str, list] = {}
    for item in mapped_indices:
        scene = item.get("scene", "")
        if scene:
            scene_to_id_map.setdefault(scene, []).append(item)

    return {
        "function_params": function_params,
        "mapped_indices": mapped_indices,
        "emp_id": emp_id,
        "scene_to_id_map": scene_to_id_map,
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
    scene_to_id_map: dict = params["scene_to_id_map"]
    emp_id: str = params["emp_id"]
    vector_store: dict = params["vector_store"]
    embedding_service: dict = params["embedding_service"]
    index_config: list = params["index_config"]
    mapped_indices: list = params['mapped_indices']

    try:
        logger.info(
            f"开始处理参数标准化，emp_id={emp_id} ===> "
            f"function_params: {len(function_params)} 个, "
            f"mapped_indices: {len(mapped_indices)} 个, emp_id: {emp_id}"
        )

        # --- 核心处理：标准化参数并构建 API 请求 ---
        api_requests, entities = normalize_and_build_requests(
            function_params=function_params,
            mapped_indices=mapped_indices,
            scene_to_id_map=scene_to_id_map,
            emp_id=emp_id,
            vector_store=vector_store,
            embedding_service=embedding_service,
            index_config=index_config,
        )

        logger.info(
            f"数据生成完成 ===> API请求: {len(api_requests)} 个, "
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
        logger.exception("parameter_normalizer 执行异常")
        resp.update(code=ResponseCode.BUSINESS_FAIL, msg=f"业务处理失败: {str(e)}")
        return resp.data


if __name__ == '__main__':
    # 测试用例：财务分析客群场景（cwfxkq）
    test_input = {
        "function_params": [
            {
                "function": "get_index",
                "arguments": "{\"org_name\": [\"上海分行\", \"杭州分行\", \"南京分行\", \"深圳分行\", \"广州分行\", \"北京分行\", \"郑州分行\", \"总行信用卡中心\", \"天津分行\", \"宁波分行\"], \"statis_dt\": \"20231231\", \"kpi_name\": [\"AUM\"], \"meter\": \"无\"}",
                "scene": "ncma_index"
            }
        ],
        "mapped_indices": [
            {
                "kpi_name": "AUM",
                "kpi_id": "AUM",
                "scene": "ncma_index",
                "scene_name": "内部经营指标口径",
                "score": 0.9999994039535522,
                "metadata": {
                    "statis_dt": "20241031",
                    "knowledge_type": "INDEX",
                    "doc_id": "NCMA_INDEX_METADATA",
                    "doc_name": "管会指标元数据",
                    "is_valid": "1",
                    "label_1_name": "管会指标查询",
                    "label_1_id": "ncma_index",
                    "label_2_name": "财务管理",
                    "label_2_id": "CWGL",
                    "label_3_name": "资产负债类",
                    "label_3_id": "SCALE",
                    "label_4_name": "None",
                    "label_4_id": "None",
                    "knowledge_id": "AUM",
                    "knowledge_content": "AUM",
                    "knowledge_sup": "零售资产管理规模;个人资产管理规模",
                    "knowledge_scope": "AUM",
                    "search_method": "管会接口",
                    "data_source": "管理会计",
                    "dep_name": "总行资负",
                    "backup_field1": "元",
                    "backup_field2": "None",
                    "backup_field3": "None",
                    "backup_field4": "2022年12月31日至今各月末及近7日数据范围",
                    "backup_field5": "None"
                }
            },
            {
                "kpi_name": "个人联合",
                "kpi_id": "IRPT181130204",
                "scene": "rtbn_index",
                "scene_name": "rtbn_index",
                "score": 0.7241078615188599,
                "metadata": {
                    "statis_dt": "20260105",
                    "knowledge_type": "INDEX",
                    "doc_id": "RTBN_INDEX_METADATA",
                    "doc_name": "总账经营指标元数据",
                    "is_valid": "1",
                    "label_1_name": "总账经营指标查询",
                    "label_1_id": "rtbn_index",
                    "label_2_name": "经营晨报",
                    "label_2_id": "MMN",
                    "label_3_name": "规模",
                    "label_3_id": "Scale",
                    "label_4_name": "None",
                    "label_4_id": "None",
                    "knowledge_id": "IRPT181130204",
                    "knowledge_content": "个人联合",
                    "knowledge_sup": "None",
                    "knowledge_scope": "账面口径，个人联合",
                    "search_method": "ESF接口",
                    "data_source": "会计核算及总账系统",
                    "dep_name": "总行资负",
                    "backup_field1": "元",
                    "backup_field2": "None",
                    "backup_field3": "None",
                    "backup_field4": "近两年年末及近7天数据",
                    "backup_field5": "None"
                }
            },
            {
                "kpi_name": "线上联合消费贷款",
                "kpi_id": "RTLOZ00010085BA1001M",
                "scene": "jg_index",
                "scene_name": "监管指标口径",
                "score": 0.7168623805046082,
                "metadata": {
                    "statis_dt": "20250630",
                    "knowledge_type": "INDEX",
                    "doc_id": "JG_INDEX_METADATA",
                    "doc_name": "监管指标_元数据",
                    "is_valid": "1",
                    "label_1_name": "监管指标查询",
                    "label_1_id": "jg_index",
                    "label_2_name": "None",
                    "label_2_id": "None",
                    "label_3_name": "None",
                    "label_3_id": "None",
                    "label_4_name": "None",
                    "label_4_id": "None",
                    "knowledge_id": "RTLOZ00010085BA1001M",
                    "knowledge_content": "线上联合消费贷款",
                    "knowledge_sup": "None",
                    "knowledge_scope": "指金融机构经由线上渠道获取合作机构（服务合作方）推送的个人客户信息，并与其他具备贷款发放资格的主体（资金合作方）按同一贷款协议、以约定比例，向同一借款人发放的个人消费贷款。",
                    "search_method": "MDI",
                    "data_source": "监管数据",
                    "dep_name": "总行数管",
                    "backup_field1": "万元",
                    "backup_field2": "None",
                    "backup_field3": "None",
                    "backup_field4": "2024年04月30日至T-4月末数据范围",
                    "backup_field5": "None"
                }
            },
            {
                "kpi_name": "线上联合消费贷款",
                "kpi_id": "RTLOZ00010085BA1001M",
                "scene": "jg_index",
                "scene_name": "监管指标口径",
                "score": 0.7168285846710205,
                "metadata": {
                    "statis_dt": "20250630",
                    "knowledge_type": "INDEX",
                    "doc_id": "JG_INDEX_METADATA",
                    "doc_name": "监管指标_元数据",
                    "is_valid": "1",
                    "label_1_name": "监管指标查询",
                    "label_1_id": "jg_index",
                    "label_2_name": "None",
                    "label_2_id": "None",
                    "label_3_name": "None",
                    "label_3_id": "None",
                    "label_4_name": "None",
                    "label_4_id": "None",
                    "knowledge_id": "RTLOZ00010085BA1001M",
                    "knowledge_content": "线上联合消费贷款",
                    "knowledge_sup": "None",
                    "knowledge_scope": "指金融机构经由线上渠道获取合作机构（服务合作方）推送的个人客户信息，并与其他具备贷款发放资格的主体（资金合作方）按同一贷款协议、以约定比例，向同一借款人发放的个人消费贷款。",
                    "search_method": "MDI",
                    "data_source": "监管数据",
                    "dep_name": "总行数管",
                    "backup_field1": "万元",
                    "backup_field2": "None",
                    "backup_field3": "None",
                    "backup_field4": "2024年04月30日至T-4月末数据范围",
                    "backup_field5": "None"
                }
            }
        ],
        "emp_id": "12056243",
        "vector_store": {
            "TRS_DATABASE_HOSTS": "http://21.64.192.161:5555;http://21.64.192.114:5555;http://21.64.192.80:5555;http://21.64.192.60:5555;http://21.64.192.27:5555;http://21.64.192.52:5555",
            "TRS_DATABASE_DB": "idx",
            "TRS_DATABASE_LICENSE": "Tq43M5w5iW+QmcQzrO6XydI5c2zuJ7PRLRCHtKK5LBcmFGBG3fey9H7VRHnYkTEjF08x1omcHtweQNhLnL8P7qVk3ZBK3HZsy4YzL8OCm0NVoYXlO/N57mbOtK7/Jlsh"
        },
        "index_config": [
            {
                "index_name": "llm_3a40ff357a024b7e9896e1a5c51cafbd",
                "top_k": 1
            }
        ],
        "embedding_service": {
            "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
            "SourceSysId": "05600004",
            "ConsumerId": "10890001",
            "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
            "ServiceAction": "urn:/AIIfcCptyGtwStmSvc",
            "ApiName": "bge-m3-fengxian-new"
        }
    }

    test_input_rbtn = {
                           "function_params": [
                             {
                               "function": "get_operation_morning",
                               "arguments": "{\"kpi_dimension\": [\"指标值\"], \"kpi_name\": [\"个人联合\"], \"org_name\": [\"上海分行\"], \"statis_dt\": \"20260305\", \"meter\": \"无\"}",
                               "scene": "rtbn_index"
                             }
                           ],
                           "mapped_indices": [
                             {
                               "kpi_name": "AUM",
                               "kpi_id": "AUM",
                               "scene": "ncma_index",
                               "scene_name": "内部经营指标口径",
                               "score": 0.7241078615188599,
                               "metadata": {
                                 "statis_dt": "20241031",
                                 "knowledge_type": "INDEX",
                                 "doc_id": "NCMA_INDEX_METADATA",
                                 "doc_name": "管会指标元数据",
                                 "is_valid": "1",
                                 "label_1_name": "管会指标查询",
                                 "label_1_id": "ncma_index",
                                 "label_2_name": "财务管理",
                                 "label_2_id": "CWGL",
                                 "label_3_name": "资产负债类",
                                 "label_3_id": "SCALE",
                                 "label_4_name": "None",
                                 "label_4_id": "None",
                                 "knowledge_id": "AUM",
                                 "knowledge_content": "AUM",
                                 "knowledge_sup": "零售资产管理规模;个人资产管理规模",
                                 "knowledge_scope": "AUM",
                                 "search_method": "管会接口",
                                 "data_source": "管理会计",
                                 "dep_name": "总行资负",
                                 "backup_field1": "元",
                                 "backup_field2": "None",
                                 "backup_field3": "None",
                                 "backup_field4": "2022年12月31日至今各月末及近7日数据范围",
                                 "backup_field5": "None"
                               }
                             },
                             {
                               "kpi_name": "个人联合",
                               "kpi_id": "IRPT181130204",
                               "scene": "rtbn_index",
                               "scene_name": "rtbn_index",
                               "score": 0.9999994039535522,
                               "metadata": {
                                 "statis_dt": "20260105",
                                 "knowledge_type": "INDEX",
                                 "doc_id": "RTBN_INDEX_METADATA",
                                 "doc_name": "总账经营指标元数据",
                                 "is_valid": "1",
                                 "label_1_name": "总账经营指标查询",
                                 "label_1_id": "rtbn_index",
                                 "label_2_name": "经营晨报",
                                 "label_2_id": "MMN",
                                 "label_3_name": "规模",
                                 "label_3_id": "Scale",
                                 "label_4_name": "None",
                                 "label_4_id": "None",
                                 "knowledge_id": "IRPT181130204",
                                 "knowledge_content": "个人联合",
                                 "knowledge_sup": "None",
                                 "knowledge_scope": "账面口径，个人联合",
                                 "search_method": "ESF接口",
                                 "data_source": "会计核算及总账系统",
                                 "dep_name": "总行资负",
                                 "backup_field1": "元",
                                 "backup_field2": "None",
                                 "backup_field3": "None",
                                 "backup_field4": "近两年年末及近7天数据",
                                 "backup_field5": "None"
                               }
                             },
                             {
                               "kpi_name": "线上联合消费贷款",
                               "kpi_id": "RTLOZ00010085BA1001M",
                               "scene": "jg_index",
                               "scene_name": "监管指标口径",
                               "score": 0.7168623805046082,
                               "metadata": {
                                 "statis_dt": "20250630",
                                 "knowledge_type": "INDEX",
                                 "doc_id": "JG_INDEX_METADATA",
                                 "doc_name": "监管指标_元数据",
                                 "is_valid": "1",
                                 "label_1_name": "监管指标查询",
                                 "label_1_id": "jg_index",
                                 "label_2_name": "None",
                                 "label_2_id": "None",
                                 "label_3_name": "None",
                                 "label_3_id": "None",
                                 "label_4_name": "None",
                                 "label_4_id": "None",
                                 "knowledge_id": "RTLOZ00010085BA1001M",
                                 "knowledge_content": "线上联合消费贷款",
                                 "knowledge_sup": "None",
                                 "knowledge_scope": "指金融机构经由线上渠道获取合作机构（服务合作方）推送的个人客户信息，并与其他具备贷款发放资格的主体（资金合作方）按同一贷款协议、以约定比例，向同一借款人发放的个人消费贷款。",
                                 "search_method": "MDI",
                                 "data_source": "监管数据",
                                 "dep_name": "总行数管",
                                 "backup_field1": "万元",
                                 "backup_field2": "None",
                                 "backup_field3": "None",
                                 "backup_field4": "2024年04月30日至T-4月末数据范围",
                                 "backup_field5": "None"
                               }
                             },
                             {
                               "kpi_name": "线上联合消费贷款",
                               "kpi_id": "RTLOZ00010085BA1001M",
                               "scene": "jg_index",
                               "scene_name": "监管指标口径",
                               "score": 0.7168285846710205,
                               "metadata": {
                                 "statis_dt": "20250630",
                                 "knowledge_type": "INDEX",
                                 "doc_id": "JG_INDEX_METADATA",
                                 "doc_name": "监管指标_元数据",
                                 "is_valid": "1",
                                 "label_1_name": "监管指标查询",
                                 "label_1_id": "jg_index",
                                 "label_2_name": "None",
                                 "label_2_id": "None",
                                 "label_3_name": "None",
                                 "label_3_id": "None",
                                 "label_4_name": "None",
                                 "label_4_id": "None",
                                 "knowledge_id": "RTLOZ00010085BA1001M",
                                 "knowledge_content": "线上联合消费贷款",
                                 "knowledge_sup": "None",
                                 "knowledge_scope": "指金融机构经由线上渠道获取合作机构（服务合作方）推送的个人客户信息，并与其他具备贷款发放资格的主体（资金合作方）按同一贷款协议、以约定比例，向同一借款人发放的个人消费贷款。",
                                 "search_method": "MDI",
                                 "data_source": "监管数据",
                                 "dep_name": "总行数管",
                                 "backup_field1": "万元",
                                 "backup_field2": "None",
                                 "backup_field3": "None",
                                 "backup_field4": "2024年04月30日至T-4月末数据范围",
                                 "backup_field5": "None"
                               }
                             }
                           ],
                           "emp_id": "12056243",
                           "vector_store": {
                             "TRS_DATABASE_HOSTS": "http://21.64.192.161:5555;http://21.64.192.114:5555;http://21.64.192.80:5555;http://21.64.192.60:5555;http://21.64.192.27:5555;http://21.64.192.52:5555",
                             "TRS_DATABASE_DB": "idx",
                             "TRS_DATABASE_LICENSE": "Tq43M5w5iW+QmcQzrO6XydI5c2zuJ7PRLRCHtKK5LBcmFGBG3fey9H7VRHnYkTEjF08x1omcHtweQNhLnL8P7qVk3ZBK3HZsy4YzL8OCm0NVoYXlO/N57mbOtK7/Jlsh"
                           },
                           "index_config": [
                             {
                               "index_name": "llm_3a40ff357a024b7e9896e1a5c51cafbd",
                               "top_k": 1
                             }
                           ],
                           "embedding_service": {
                             "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
                             "SourceSysId": "05600004",
                             "ConsumerId": "10890001",
                             "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
                             "ServiceAction": "urn:/AIIfcCptyGtwStmSvc",
                             "ApiName": "bge-m3-fengxian-new"
                           }
                         }



    print("=" * 80)
    print("测试用例：管理会计指标场景")
    print("=" * 80)
    result = run(test_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))

    if result["code"] == ResponseCode.SUCCESS:
        data = result["data"]
        print(f"\n[验证] api_requests 数量: {len(data.get('api_requests', []))}")
        if data.get("api_requests"):
            print(f"\n第一个API请求示例:")
            print(json.dumps(data["api_requests"][0], ensure_ascii=False, indent=2))
