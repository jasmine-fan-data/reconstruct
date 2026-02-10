# -*- coding: utf-8 -*-

import json
from typing import Dict, Any
from log import logger
from response import ResponseCode, ResponseMessage


def run(inputs: Dict[str, Any]):
    """
    参数标准化算子入口函数（Mock版本 - 简化实现）
    
    输入参数：
    - function_params: array, 必填, 函数参数列表（每个函数对象包含scene属性）
    - mapped_indices: array, 必填, 指标映射结果（包含kpi_name到kpi_id的映射）
    - emp_id: string, 必填, 员工ID
    - vector_store: json, 可选, 向量检索库连接信息
    - index_config: json, 必填, 向量库索引（含名称和配置）
    - embedding_service: json, 可选, Embedding服务连接信息
    
    输出参数：
    - api_requests: array, API请求参数列表（每项含 function, request_type, api_params, scene；api_params 为 JSON 字符串）
    - entities_mapping: string, 分类的ID-名称映射关系（按实体类型组织）
    """
    try:
        # 参数提取
        function_params = inputs.get("function_params") or []
        mapped_indices = inputs.get("mapped_indices") or []
        emp_id = inputs.get("emp_id", "")
        
        # 参数校验
        if not function_params:
            logger.error("参数校验失败：function_params 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：function_params 不能为空",
                "data": {
                    "api_requests": [],
                    "entities_mapping": ""
                }
            }
        
        if not mapped_indices:
            logger.error("参数校验失败：mapped_indices 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：mapped_indices 不能为空",
                "data": {
                    "api_requests": [],
                    "entities_mapping": ""
                }
            }
        
        if not emp_id:
            logger.error("参数校验失败：emp_id 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：emp_id 不能为空",
                "data": {
                    "api_requests": [],
                    "entities_mapping": ""
                }
            }
        
        logger.info(f"parameter_normalizer Mock输入 ===> "
                   f"function_params: {len(function_params)} 个, "
                   f"mapped_indices: {len(mapped_indices)} 个, emp_id: {emp_id}")
        
        # Mock实现：从输入中提取关键参数，构建固定格式的输出
        api_requests = []
        entities = {
            "kpi": {},
            "industry": {},
            "organization": {},
            "customer_group": {},
            "bank": {},
            "department": {}
        }
        
        # 遍历每个函数参数，构建对应的API请求和实体映射
        for func_param in function_params:
            scene = func_param.get("scene", "")
            function_name = func_param.get("function", "")
            arguments = func_param.get("arguments", "")
            parameters = json.loads(arguments)

            # 从输入参数中提取关键字段
            kpi_names = parameters.get("kpi_name", [])
            if isinstance(kpi_names, str):
                kpi_names = [kpi_names]
            
            hy_names = parameters.get("hy_name", [])
            if isinstance(hy_names, str):
                hy_names = [hy_names]
            
            cust_scale_names = parameters.get("cust_scale_name", [])
            if isinstance(cust_scale_names, str):
                cust_scale_names = [cust_scale_names]
            
            statis_dt = parameters.get("statis_dt", "20231231")
            
            # 从mapped_indices中获取指标ID（如果有）
            kpi_id_list = []
            for kpi_name in kpi_names:
                for mapped_index in mapped_indices:
                    if mapped_index.get("kpi_name") == kpi_name:
                        kpi_id_list.append(mapped_index.get("kpi_id", "COCAZ00010013BA1001M_001"))
                        # 收集指标实体映射
                        entities["kpi"][mapped_index.get("kpi_id", "COCAZ00010013BA1001M_001")] = kpi_name
                        break
            
            # 如果没有找到映射，使用默认值
            if not kpi_id_list and kpi_names:
                kpi_id_list = ["COCAZ00010013BA1001M_001"]
                entities["kpi"]["COCAZ00010013BA1001M_001"] = kpi_names[0] if kpi_names else "流动资产周转率客群均值"
            
            # 收集行业实体映射（使用固定ID）
            if hy_names:
                entities["industry"]["HY001"] = hy_names[0]
            
            # 收集客群实体映射（使用固定ID）
            if cust_scale_names:
                entities["customer_group"]["KQ001"] = cust_scale_names[0]
            
            # 格式化日期（去掉分隔符）
            formatted_date = statis_dt.replace("-", "").replace("/", "")
            
            # 构建whereParam JSON字符串
            where_param = {
                "idx_cd": kpi_id_list,
                "idx_dt": [f"{formatted_date[:4]}-{formatted_date[4:6]}-{formatted_date[6:8]}"]
            }
            
            if hy_names:
                where_param["idy_cd"] = ["HY001"]
            
            if cust_scale_names:
                where_param["cust_scale_name"] = [cust_scale_names[0]]
            
            # 构建API请求（固定格式的Mock数据）；api_params 以 JSON 字符串形式输出
            api_params_obj = {
                "mdiId": "COCAZ00010013BA1001M",
                "selectWD": "idx_name,idx_cd,idy_name,idy_cd,cust_scale_name,idx_dt",
                "selectDL": "000",
                "whereParam": json.dumps(where_param, ensure_ascii=False),
                "orderBy": "",
                "limit": ""
            }
            api_request = {
                "function": function_name,
                "request_type": "mdi",
                "api_params": json.dumps(api_params_obj, ensure_ascii=False),
                "scene": scene.replace("_index", "")  # cwfx_index -> cwfx
            }
            
            api_requests.append(api_request)
            logger.info(f"构建Mock API请求: scene={scene}, function={function_name}")
        
        logger.info(f"Mock数据生成完成 ===> API请求: {len(api_requests)} 个, "
                   f"实体映射: kpi={len(entities['kpi'])}, "
                   f"industry={len(entities['industry'])}, "
                   f"customer_group={len(entities['customer_group'])}")
        
        # 返回成功结果
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": {
                "api_requests": api_requests,
                "entities_mapping": json.dumps(entities, ensure_ascii=False)
            }
        }
        
    except Exception as e:
        logger.exception("parameter_normalizer Mock执行异常")
        
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": f"业务处理失败: {str(e)}",
            "data": {
                "api_requests": [],
                "entities": {}
            }
        }


if __name__ == '__main__':
    # 测试用例1：财务分析场景
    demo_input_cwfx ={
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
    print("测试用例1：财务分析客群场景（cwfx）")
    print("=" * 80)
    result1 = run(demo_input_cwfx)
    print(json.dumps(result1, ensure_ascii=False, indent=2))
    
    # 验证输出字段
    if result1["code"] == ResponseCode.SUCCESS:
        data = result1["data"]
        print(f"\n[验证] api_requests 数量: {len(data.get('api_requests', []))}")
        print(f"[验证] entities_mapping 类型数: {len(data.get('entities_mapping', {}))}")
        
        # 打印 entities 详情
        entities = data.get('entities', {})
        for entity_type, mappings in entities.items():
            if mappings:
                print(f"  - {entity_type}: {len(mappings)} 个映射")
        
        # 打印第一个 api_request 示例
        if data.get('api_requests'):
            print(f"\n第一个API请求示例:")
            print(json.dumps(data['api_requests'][0], ensure_ascii=False, indent=2))
            # gittest
   