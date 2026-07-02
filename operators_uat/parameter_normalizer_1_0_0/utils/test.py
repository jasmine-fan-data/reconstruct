input = {
    "function_params": [
        {
            "function": "get_index_cwfxkq",
            "arguments": "{\"kpi_name\": [\"流动资产周转率客群均值\"], \"hy_name\": [\"通用设备制造业\"], \"cust_scale_name\": [\"中型\", \"小型\"], \"statis_dt\": \"20231231\", \"index_value_n\": \"\", \"orderBy\": \"\", \"limit\": \"\", \"meter\": \"无\"}",
            "scene": "cwfxkq_index"
        },
        {
            "function": "get_index_cwfxkq",
            "arguments": "{\"kpi_name\": [\"流动资产周转率客群均值\"], \"hy_name\": [\"通用设备制造业\"], \"cust_scale_name\": [\"中型\", \"小型\"], \"statis_dt\": \"20231231\", \"index_value_n\": \"\", \"orderBy\": \"\", \"limit\": \"\", \"meter\": \"无\"}",
            "scene": "cwfxkq_index"
        },
        {
            "function": "get_index_aabba",
            "arguments": "{\"kpi_name\": [\"流动资产周转率客群均值\"], \"hy_name\": [\"通用设备制造业\"], \"cust_scale_name\": [\"中型\", \"小型\"], \"statis_dt\": \"20231231\", \"index_value_n\": \"\", \"orderBy\": \"\", \"limit\": \"\", \"meter\": \"无\"}",
            "scene": "aabba_index"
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
        },
        {
            "kpi_name": "流动资产周转率客群最小值",
            "kpi_id": "gd3c1762d0901",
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
        },
        {
            "kpi_name": "流动资产周转率客群最大值",
            "kpi_id": "gd3c1762dniw0",
            "scene": "aabba_index",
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
        "SourceSysId": "05600004",
        "ConsumerId": "10890001",
        "ServiceAdr": "http://esb.spdbbiz.com:7603/services/S120021484",
        "ServiceAction": "AIIfcCptyGtwStmSvc",
        "ApiName": "bge-m3-fengxian-new"
    }
}

output ={
    "api_requests": [
      {
        "function": "get_index_cwfxkq",
        "request_type": "mdi",
        "api_params": {
          "mdiId": "COCAZ00010013BA1001M",
          "selectWD": "idx_name,idx_cd,idy_name,idy_cd,cust_scale_name,idx_dt",
          "selectDL": "000",
          "whereParam": "{\"idx_cd\": [\"gd3c1762d0\"], \"idx_dt\": [\"2023-12-31\"], \"idy_cd\": [\"HY001\"], \"cust_scale_name\": [\"中型\"]}",
          "orderBy": "",
          "limit": ""
        },
        "scene": "cwfxkq"
      }
    ],
    "entities_mapping": "{\"kpi\": {\"gd3c1762d0\": \"流动资产周转率客群均值\"}, \"industry\": {\"HY001\": \"通用设备制造业\"}, \"organization\": {}, \"customer_group\": {\"KQ001\": \"中型\"}, \"bank\": {}, \"department\": {}}"
  }


import json
from collections import defaultdict
from typing import Dict, List, Any


def build_scene_outputs(input_data: Dict[str, Any]) -> Dict[str, List[Dict[str, Any]]]:
    """
    根据输入数据生成按 scene 分组的输出结构
    """
    emp_id = input_data.get("emp_id")
    function_params = input_data.get("function_params", [])
    mapped_indices = input_data.get("mapped_indices", [])

    # 1. 先把 mapped_indices 按 scene 分组，方便后续快速取
    scene_to_indices = defaultdict(list)
    for item in mapped_indices:
        scene = item.get("scene")
        if scene:
            scene_to_indices[scene].append(item)

    # 2. 最终输出结构：scene -> list[dict]
    output: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

    # 3. 遍历 function_params，按 scene 生成子项
    for fp in function_params:
        scene = fp.get("scene")
        arguments_str = fp.get("arguments", "{}")

        # arguments 是 JSON string，需要转 dict
        try:
            function_args_dict = json.loads(arguments_str)
        except json.JSONDecodeError:
            raise ValueError(f"arguments 不是合法 JSON: {arguments_str}")

        # 4. 构建 query_index_dict & query_index_meter_dict
        query_index_dict = {}
        query_index_meter_dict = {}

        for idx in scene_to_indices.get(scene, []):
            kpi_name = idx.get("kpi_name")
            kpi_id = idx.get("kpi_id")
            meter = idx.get("metadata", {}).get("backup_field1")

            if kpi_name and kpi_id:
                query_index_dict[kpi_name] = kpi_id
                query_index_meter_dict[kpi_id] = meter

        # 5. 组装子项
        sub_item = {
            "emp_id": emp_id,
            "function_args": [function_args_dict],
            "query_index_dict": query_index_dict,
            "chat_label": scene,
            "query_index_meter_dict": query_index_meter_dict
        }

        output[scene].append(sub_item)

    return dict(output)


# =========================
# 最基本测试用例
# =========================
if __name__ == "__main__":
    # test_input = {
    #     "function_params": [
    #         {
    #             "function": "get_index_cwfxkq",
    #             "arguments": "{\"kpi_name\": [\"流动资产周转率客群均值\"], \"hy_name\": [\"通用设备制造业\"], \"cust_scale_name\": [\"中型\", \"小型\"], \"statis_dt\": \"20231231\", \"index_value_n\": \"\", \"orderBy\": \"\", \"limit\": \"\", \"meter\": \"无\"}",
    #             "scene": "cwfxkq_index"
    #         }
    #     ],
    #     "mapped_indices": [
    #         {
    #             "kpi_name": "流动资产周转率客群均值",
    #             "kpi_id": "gd3c1762d0",
    #             "scene": "cwfxkq_index",
    #             "scene_name": "行内客户标准值口径",
    #             "score": 0.98,
    #             "metadata": {
    #                 "backup_field1": "元"
    #             }
    #         }
    #     ],
    #     "emp_id": "12056243"
    # }
    test_input = input
    result = build_scene_outputs(test_input)

    from pprint import pprint
    pprint(result)
