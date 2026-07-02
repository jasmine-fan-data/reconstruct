# -*- coding: utf-8 -*-

import json
from typing import Dict, Any
from log import logger
from response import ResponseCode, ResponseMessage
from core import normalizer_router
from error_tracker import add_error, get_errors_str, clear_errors


def output_check(result: Dict[str, Any]) -> bool:
    """
    校验输出是否合规
    - entities_mapping 不能是空dict字符串
    - kpi 不能为空dict，kpi_name 不能为空字符串
    - api_requests 的 function/request_type/api_params/scene 不能为空
    """
    # 校验 entities_mapping
    entities_str = result.get("entities_mapping", "")
    apis = result.get("api_requests", [])
    if not apis:
        return False
    if not entities_str or entities_str == "{}":
        return False

    try:
        entities = json.loads(entities_str)
    except json.JSONDecodeError:
        return False

    kpi = entities.get("kpi", {})
    if not kpi:
        return False
    for kpi_id, kpi_info in kpi.items():
        if not kpi_info.get("kpi_name"):
            return False

    # 校验 api_requests
    api_requests = result.get("api_requests", [])
    for req in api_requests:
        if not req.get("function") or not req.get("request_type") or not req.get("api_params") or not req.get("scene"):
            return False

    return True


def run(inputs: Dict[str, Any]) -> Dict[str, Any]:
    """
    参数标准化算子入口函数

    输入参数：
    - function_params: array, 必填, 函数参数列表
    - mapped_indices: array, 必填, 指标映射结果
    - emp_id: string, 必填, 员工ID
    - vector_store: json, 可选, 向量检索库连接信息
    - index_config: json, 可选, 向量库索引配置
    - embedding_service: json, 可选, Embedding服务连接信息

    输出参数：
    - api_requests: array, API请求参数列表
    - entities_mapping: string, 实体ID-名称映射
    """
    clear_errors()
    try:
        # 参数校验
        function_params = inputs.get("function_params")
        mapped_indices = inputs.get("mapped_indices")
        emp_id = inputs.get("emp_id")

        if not function_params:
            logger.error("参数校验失败：function_params 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：function_params 不能为空",
                "data": {"api_requests": [], "entities_mapping": ""}
            }

        if not mapped_indices:
            logger.error("参数校验失败：mapped_indices 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：mapped_indices 不能为空",
                "data": {"api_requests": [], "entities_mapping": ""}
            }

        if not emp_id:
            logger.error("参数校验失败：emp_id 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：emp_id 不能为空",
                "data": {"api_requests": [], "entities_mapping": ""}
            }

        # 调用核心路由处理
        logger.info(f"开始处理参数标准化, emp_id={emp_id}, function_params数量={len(function_params)}")
        result = normalizer_router(inputs)
        logger.info("参数标准化处理完成")

        # 输出校验
        if not output_check(result):
            errors_str = get_errors_str()
            logger.error(f"输出校验失败: {errors_str}")
            return {
                "code": ResponseCode.BUSINESS_FAIL,
                "msg": f"输出校验失败: {errors_str}" if errors_str else "输出校验失败",
                "data": {"api_requests": [], "entities_mapping": ""}
            }

        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": result
        }

    except Exception as e:
        add_error(e)
        errors_str = get_errors_str()
        logger.exception("参数标准化执行异常")
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": f"业务处理失败: {errors_str}" if errors_str else f"业务处理失败: {str(e)}",
            "data": {"api_requests": [], "entities_mapping": ""}
        }


if __name__ == '__main__':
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


    result = run(test_input)
    with open("test3.json","w",encoding="utf-8") as file:
        json.dump(result, file, ensure_ascii=False, indent=2)

    # result = run(test_input_rbtn)
    # with open("test3.json","w",encoding="utf-8") as file:
        # json.dump(result, file, ensure_ascii=False, indent=2)
