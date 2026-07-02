
import json
from collections import defaultdict
from typing import Dict, List, Any
from log import logger, trace_log
from error_tracker import add_error

from src.cwfx_index.cwfx_normalizer import batch_cwfx_normalize
from src.cwfxkq_index.cwfxkq_normalizer import batch_cwfxkq_normalize
from src.jg_index.jg_normalizer import batch_jg_normalize
from src.tj_ty_index.tj_ty_normalizer import batch_tj_ty_normalize
from src.ncma_index.ncma_normalizer import batch_ncma_normalize
from src.rtbn_index.rtbn_normalizer import batch_rtbn_normalize


# 场景normalizer注册表
NORMALIZER_REGISTRY = {
    "cwfx_index": batch_cwfx_normalize,
    "cwfxkq_index": batch_cwfxkq_normalize,
    "jg_index": batch_jg_normalize,
    "tj_ty_index": batch_tj_ty_normalize,
    "ncma_index": batch_ncma_normalize,
    "rtbn_index": batch_rtbn_normalize,
}

# 场景到request_type的映射表
SCENE_REQUEST_TYPE_MAP = {
    "cwfx_index": "mdi",
    "cwfxkq_index": "mdi",
    "jg_index": "mdi",
    "tj_ty_index": "mdi",
    "ncma_index": "ggxx",
    "rtbn_index": "ggxx",
}

# entities_mapping字段配置：id字段 -> (name字段, 输出键名)
ENTITY_FIELD_CONFIG = {
    "kpi_id": ("kpi_name", "kpi"),
    "hy_id": ("hy_name", "hy"),
    "org_id": ("org_name", "org"),
    "branch_id": ("branch_name", "branch"),
    "cust_scale": ("cust_scale_name", "cust_scale"),
    "area_id": ("area_name", "area"),
    "province_id": ("province_name", "province"),
}


@trace_log
def _input_formatter(input_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    入参格式化：将外部入参转换为各场景normalizer所需的标准格式

    入参结构:
    {
        "function_params": [...],
        "mapped_indices": [...],
        "emp_id": "xxx",
        "vector_store": {...},
        "index_config": [...],
        "embedding_service": {...}
    }

    出参结构:
    {
        "scene_inputs": {
            "cwfxkq_index": [{"emp_id": ..., "function_args": ..., ...}, ...],
            ...
        },
        "service_config": {
            "vector_store": {...},
            "index_config": [...],
            "embedding_service": {...}
        }
    }
    """
    emp_id = input_data.get("emp_id")
    function_params = input_data.get("function_params", [])
    mapped_indices = input_data.get("mapped_indices", [])

    # 提取服务配置
    service_config = {
        "vector_store": input_data.get("vector_store", {}),
        "index_config": input_data.get("index_config", []),
        "embedding_service": input_data.get("embedding_service", {})
    }

    # 按scene分组mapped_indices
    scene_to_indices = defaultdict(list)
    for item in mapped_indices:
        scene = item.get("scene")
        if scene:
            scene_to_indices[scene].append(item)

    # 按scene分组构建normalizer入参
    scene_inputs: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

    for fp in function_params:
        scene = fp.get("scene")
        arguments_str = fp.get("arguments", "{}")

        try:
            function_args_dict = json.loads(arguments_str)
        except json.JSONDecodeError as e:
            add_error(e)
            logger.warning(f"arguments不是合法JSON: {arguments_str}")
            continue

        # 构建query_index_dict和query_index_meter_dict
        query_index_dict = {}
        query_index_meter_dict = {}

        for idx in scene_to_indices.get(scene, []):
            kpi_name = idx.get("kpi_name")
            kpi_id = idx.get("kpi_id")
            meter = idx.get("metadata", {}).get("backup_field1", "")

            if kpi_name and kpi_id:
                query_index_dict[kpi_name] = kpi_id
                query_index_meter_dict[kpi_id] = meter

        # 组装normalizer入参
        sub_item = {
            "emp_id": emp_id,
            "function": fp.get("function"),  # 保留function字段用于路由
            "function_args": [function_args_dict],
            "query_index_dict": query_index_dict,
            "chat_label": scene,
            "query_index_meter_dict": query_index_meter_dict,
            "vector_store": service_config["vector_store"],
            "embedding_service": service_config["embedding_service"],
            "index_config": service_config["index_config"]
        }

        scene_inputs[scene].append(sub_item)

    return {
        "scene_inputs": dict(scene_inputs),
        "service_config": service_config
    }


@trace_log
def _output_formatter(function_params: List[Dict], normalizer_results: Dict[str, List],
                      scene_inputs: Dict[str, List], mapped_indices: List[Dict]) -> Dict[str, Any]:
    """
    输出格式化：将normalizer输出转换为标准出参格式

    入参结构:
    normalizer_results = {
        "cwfxkq_index": [
            {
                "input": query_excutable_item,
                "stage_1_result": {..., "function_args_list_new_all": [...]},
                "stage_2_result": [...]
            }
        ]
    }

    出参结构:
    {
        "api_requests": [
            {
                "function": "get_index_cwfxkq",
                "request_type": "mdi",
                "api_params": {...},
                "scene": "cwfxkq_index"
            }
        ],
        "entities_mapping": "{\"kpi\": {...}, \"hy\": {...}, ...}"
    }
    """
    api_requests = []

    # 遍历每个场景的每个结果
    for scene, scene_results in normalizer_results.items():
        request_type = SCENE_REQUEST_TYPE_MAP.get(scene, "mdi")

        for result_item in scene_results:
            # 从input获取function名称
            input_item = result_item.get("input", {})
            function_name = input_item.get("function", "")

            # 从stage_2_result获取api_params
            stage_2 = result_item.get("stage_2_result", [])
            api_params = stage_2[0] if stage_2 and isinstance(stage_2[0], dict) else {}

            api_requests.append({
                "function": function_name,
                "request_type": request_type,
                "api_params": json.dumps(api_params, ensure_ascii=False),
                "scene": scene
            })

    # 构建entities_mapping
    entities_mapping = _build_entities_mapping(normalizer_results, mapped_indices)

    return {
        "api_requests": api_requests,
        "entities_mapping": entities_mapping
    }

@trace_log
def _build_entities_mapping(normalizer_results: Dict[str, List], mapped_indices: List[Dict]) -> str:
    """
    构建entities_mapping
    从function_args_list_new_all中提取id-name映射关系
    kpi类型特殊处理：值为[name, meter]列表
    """
    # 构建kpi_id -> meter映射
    kpi_meter_map = {}
    for idx in mapped_indices:
        kpi_id = idx.get("kpi_id")
        meter = idx.get("metadata", {}).get("backup_field1", "")
        date_range = idx.get("metadata", {}).get("backup_field4", "")
        
        kpi_name = idx.get("kpi_name")
        kpi_meter_map[kpi_id] = {
                "kpi_name": kpi_name,
                "kpi_meter": meter,
                "date_range": date_range
            }



    # 初始化所有实体类型
    entities = {output_key: {} for _, (_, output_key) in ENTITY_FIELD_CONFIG.items()}

    # 遍历所有场景的所有结果
    for scene, scene_results in normalizer_results.items():
        for result_item in scene_results:
            stage_1 = result_item.get("stage_1_result", {})
            args_all_list = stage_1.get("function_args_list_new_all", [])

            for args_all in args_all_list:
                if not isinstance(args_all, dict):
                    continue
                # 根据配置提取id-name映射
                for id_field, (name_field, output_key) in ENTITY_FIELD_CONFIG.items():
                    id_val = args_all.get(id_field, "")
                    name_val = args_all.get(name_field, "")
                    if id_val and name_val:
                        # 处理逗号分隔的多值情况
                        id_list = id_val.split(",") if isinstance(id_val, str) else [id_val]
                        name_list = name_val.split(",") if isinstance(name_val, str) else [name_val]
                        for i, id_item in enumerate(id_list):
                            if i < len(name_list) and id_item:
                                if output_key != "kpi":
                                    entities[output_key][id_item] = name_list[i]
    entities["kpi"] = kpi_meter_map
    return json.dumps(entities, ensure_ascii=False)


@trace_log
def normalizer_router(input_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    normalizer路由器：根据scene路由到对应的normalizer处理

    入参: 外部原始入参
    出参:
    {
        "api_requests": [...],
        "entities_mapping": "{...}"
    }
    """
    # 格式化入参
    formatted = _input_formatter(input_data)
    logger.info(f"将外部入参转换为各场景normalizer所需的标准格式:\n{formatted}")
    scene_inputs = formatted["scene_inputs"]
    service_config = formatted["service_config"]
    function_params = input_data.get("function_params", [])

    results = {}

    # 遍历每个scene，调用对应的normalizer
    for scene, items in scene_inputs.items():
        normalizer_func = NORMALIZER_REGISTRY.get(scene)
        logger.info(f"场景normalizer注册表对应的值：{normalizer_func}")
        if normalizer_func is None:
            logger.warning(f"未找到场景 {scene} 对应的normalizer")
            results[scene] = []
            continue

        try:
            logger.info(f"调用 {scene} normalizer, 入参数量: {len(items)}")
            scene_result = normalizer_func(items)
            results[scene] = scene_result
            logger.info(f"{scene} normalizer处理完成")
        except Exception as e:
            add_error(e)
            logger.error(f"{scene} normalizer处理异常: {e}")
            results[scene] = []

    return _output_formatter(function_params, results, scene_inputs, input_data.get("mapped_indices", []))


# if __name__ == "__main__":
#     # 测试用例
#     test_input = {
#           "function_params": [
#             {
#               "function": "get_index_cwfx",
#               "arguments": "{\"hy_name\": [\"互联网零售\"], \"statis_dt\": \"20251231\", \"kpi_name\": [\"营业收入行业均值（上市公司）\"], \"idx_val\": \"\", \"orderBy\": \"\", \"limit\": \"\", \"meter\": \"无\"}",
#               "scene": "cwfx_index"
#             },
#             {
#               "function": "get_index_cwfxkq",
#               "arguments": "{\"parameters\": {\"kpi_name\": [\"营业收入行业均值（行内客户）\"], \"hy_name\": [\"互联网零售行业\"], \"cust_scale_name\": [], \"statis_dt\": \"20251231\", \"index_value_n\": \"\", \"orderBy\": \"\", \"limit\": \"\", \"meter\": \"无\"}}",
#               "scene": "cwfxkq_index"
#             }
#           ],
#           "mapped_indices": [
#             {
#               "kpi_name": "营业收入行业均值（上市公司）",
#               "kpi_id": "d0200218",
#               "scene": "cwfx_index",
#               "scene_name": "上市公司标准值口径",
#               "score": 0.9488603472709656,
#               "metadata": {
#                 "statis_dt": "20241224",
#                 "knowledge_type": "INDEX",
#                 "doc_id": "CWFX_INDEX_METADATA",
#                 "doc_name": "财务分析指标元数据",
#                 "is_valid": "1",
#                 "label_1_name": "财务分析指标查询",
#                 "label_1_id": "cwfx_index",
#                 "label_2_name": "行业均值",
#                 "label_2_id": "HYJZ",
#                 "label_3_name": "None",
#                 "label_3_id": "None",
#                 "label_4_name": "None",
#                 "label_4_id": "None",
#                 "knowledge_id": "d0200218",
#                 "knowledge_content": "营业收入行业均值（上市公司）",
#                 "knowledge_sup": "营业收入行业均值",
#                 "knowledge_scope": "None",
#                 "search_method": "MDI",
#                 "data_source": "财报分析",
#                 "dep_name": "总行数管",
#                 "backup_field1": "元",
#                 "backup_field2": "None",
#                 "backup_field3": "None",
#                 "backup_field4": "2019年12月31日至2024年12月31日各年末数据范围",
#                 "backup_field5": "None"
#               }
#             },
#             {
#               "kpi_name": "营业收入行业均值（行内客户）",
#               "kpi_id": "gd0200218",
#               "scene": "cwfxkq_index",
#               "scene_name": "行内客户标准值口径",
#               "score": 0.9410812854766846,
#               "metadata": {
#                 "statis_dt": "20250711",
#                 "knowledge_type": "INDEX",
#                 "doc_id": "CWFXKQ_INDEX_METADATA",
#                 "doc_name": "财务分析客群指标元数据",
#                 "is_valid": "1",
#                 "label_1_name": "财务分析客群指标查询",
#                 "label_1_id": "cwfxkq_index",
#                 "label_2_name": "客群行业均值",
#                 "label_2_id": "KQHYJZ",
#                 "label_3_name": "None",
#                 "label_3_id": "None",
#                 "label_4_name": "None",
#                 "label_4_id": "None",
#                 "knowledge_id": "gd0200218",
#                 "knowledge_content": "营业收入行业均值（行内客户）",
#                 "knowledge_sup": "营业收入行业均值",
#                 "knowledge_scope": "None",
#                 "search_method": "MDI",
#                 "data_source": "财报分析",
#                 "dep_name": "总行数管",
#                 "backup_field1": "元",
#                 "backup_field2": "None",
#                 "backup_field3": "None",
#                 "backup_field4": "2021年12月31日至2024年12月31日各年末数据范围",
#                 "backup_field5": "None"
#               }
#             },
#             {
#               "kpi_name": "营业利润行业均值（上市公司）",
#               "kpi_id": "d0204318",
#               "scene": "cwfx_index",
#               "scene_name": "上市公司标准值口径",
#               "score": 0.9262715578079224,
#               "metadata": {
#                 "statis_dt": "20241224",
#                 "knowledge_type": "INDEX",
#                 "doc_id": "CWFX_INDEX_METADATA",
#                 "doc_name": "财务分析指标元数据",
#                 "is_valid": "1",
#                 "label_1_name": "财务分析指标查询",
#                 "label_1_id": "cwfx_index",
#                 "label_2_name": "行业均值",
#                 "label_2_id": "HYJZ",
#                 "label_3_name": "None",
#                 "label_3_id": "None",
#                 "label_4_name": "None",
#                 "label_4_id": "None",
#                 "knowledge_id": "d0204318",
#                 "knowledge_content": "营业利润行业均值（上市公司）",
#                 "knowledge_sup": "营业利润行业均值",
#                 "knowledge_scope": "None",
#                 "search_method": "MDI",
#                 "data_source": "财报分析",
#                 "dep_name": "总行数管",
#                 "backup_field1": "元",
#                 "backup_field2": "None",
#                 "backup_field3": "None",
#                 "backup_field4": "2019年12月31日至2024年12月31日各年末数据范围",
#                 "backup_field5": "None"
#               }
#             }
#           ],
#           "emp_id": "12056243",
#           "vector_store": {
#             "TRS_DATABASE_HOSTS": "http://21.64.192.161:5555",
#             "TRS_DATABASE_DB": "idx",
#             "TRS_DATABASE_LICENSE": "nysyo+OHfp5HPzEqFnIIyPoq78bg2kmoGPigJlXHIpExzj50iSyjVv44ZCpnB3bLPntcHXo0C3QOEQKN9Ihc9/jHPYspDelSGW08XWeEwBhZi1IJcGRNFhjyfq1m03HnchUddj6hkMT2QBh/YPnJjQ=="
#           },
#           "index_config": [
#             {
#               "index_name": "llm_3a40ff357a024b7e9896e1a5c51cafbd",
#               "top_k": 5
#             }
#           ],
#           "embedding_service": {
#             "ModelSDKUrl": "http://21.64.210.175/api/esf/gateway",
#             "SourceSysId": "05600004",
#             "ConsumerId": "10890001",
#             "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
#             "ServiceAction": "urn:/AIIfcCptyGtwStmSvc",
#             "ApiName": "bge-m3-fengxian-new"
#           }
#         }

#     # 测试入参格式化
#     formatted = _input_formatter(test_input)

#     # 测试输出格式化（模拟normalizer结果）
#     mock_normalizer_results = {
#         "cwfxkq_index": [
#             {
#                 "stage_1_result": {
#                     "function_args_list_new": [{"kpi_id": "gd3c1762d0", "kpi_name": "流动资产周转率客群均值"}],
#                     "index_dict_new": {"流动资产周转率客群均值": "gd3c1762d0"},
#                     "index_meter_dict_new": {"gd3c1762d0": "元"}
#                 },
#                 "stage_2_result": [
#                     {
#                         "mdiId": "COCAZ00010856BA1001D",
#                         "selectWD": "index_name,index_id,indus_type_name,cust_scale_name,index_dt",
#                         "selectDL": "000",
#                         "whereParam": "pt_dt='2025-07-31' and index_dt in ('2023-12-31')",
#                         "orderBy": "",
#                         "limit": "",
#                         "serialNo": "20250111123456789012"
#                     }
#                 ]
#             }
#         ]
#     }
#     print("\n=== 格式化后的输出 ===")
#     output = _output_formatter(test_input["function_params"], mock_normalizer_results, formatted["scene_inputs"], test_input["mapped_indices"])
#     print(output)
