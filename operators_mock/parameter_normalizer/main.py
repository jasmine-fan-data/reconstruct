# -*- coding: utf-8 -*-

import json
from typing import Dict, Any
from .log import logger
from .core import normalize_parameters_with_entities, build_api_request
from .response import ResponseCode, ResponseMessage


def run(inputs: Dict[str, Any]):
    """
    参数标准化算子入口函数
    
    输入参数：
    - function_params: array, 必填, 函数参数列表（每个函数对象包含scene属性）
    - mapped_indices: array, 必填, 指标映射结果（包含kpi_name到kpi_id的映射）
    - emp_id: string, 必填, 员工ID
    - vector_store: json, 可选, 向量检索库连接信息
    - index_config: json, 必填, 向量库索引（含名称和配置）
    - embedding_service: json, 可选, Embedding服务连接信息
    
    输出参数：
    - api_requests: array, API请求参数列表（包含function, request_type, api_params, scene）
    - entities: object, 分类的ID-名称映射关系（按实体类型组织）
    """
    try:
        # 参数提取
        function_params = inputs.get("function_params") or []
        mapped_indices = inputs.get("mapped_indices") or []
        emp_id = inputs.get("emp_id", "")
        vector_store = inputs.get("vector_store")
        index_config = inputs.get("index_config") or []
        embedding_service = inputs.get("embedding_service")
        
        # 参数校验
        if not function_params:
            logger.error("参数校验失败：function_params 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：function_params 不能为空",
                "data": {
                    "api_requests": [],
                    "entities": {}
                }
            }
        
        if not mapped_indices:
            logger.error("参数校验失败：mapped_indices 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：mapped_indices 不能为空",
                "data": {
                    "api_requests": [],
                    "entities": {}
                }
            }
        
        if not emp_id:
            logger.error("参数校验失败：emp_id 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：emp_id 不能为空",
                "data": {
                    "api_requests": [],
                    "entities": {}
                }
            }
        
        if not index_config:
            logger.error("参数校验失败：index_config 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：index_config 不能为空",
                "data": {
                    "api_requests": [],
                    "entities": {}
                }
            }
        
        # 验证每个函数对象是否包含scene属性
        for idx, func_param in enumerate(function_params):
            if not func_param.get("scene"):
                logger.error(f"参数校验失败：function_params[{idx}] 缺少 scene 属性")
                return {
                    "code": ResponseCode.PARAM_FAIL,
                    "msg": f"参数校验失败：function_params[{idx}] 缺少 scene 属性",
                    "data": {
                        "api_requests": [],
                        "entities": {}
                    }
                }
            scene = func_param["scene"]
            if scene not in ["cwfx", "cwfxkq", "tj_ty", "ncma", "jg"]:
                logger.error(f"参数校验失败：function_params[{idx}] 的 scene 值无效: {scene}")
                return {
                    "code": ResponseCode.PARAM_FAIL,
                    "msg": f"参数校验失败：scene 值无效，必须是 cwfx/cwfxkq/tj_ty/ncma/jg 之一",
                    "data": {
                        "api_requests": [],
                        "entities": {}
                    }
                }
        
        # 打印输入日志
        logger.info(f"parameter_normalizer 输入参数 ===> "
                   f"function_params: {len(function_params)} 个, "
                   f"mapped_indices: {len(mapped_indices)} 个, "
                   f"index_config: {len(index_config)} 个, emp_id: {emp_id}")
        
        # 构建指标名称到ID的映射字典，用于快速查找
        kpi_name_to_id_map = {}
        for mapped_index in mapped_indices:
            kpi_name = mapped_index.get("kpi_name", "")
            kpi_id = mapped_index.get("kpi_id", "")
            if kpi_name and kpi_id:
                kpi_name_to_id_map[kpi_name] = {
                    "kpi_id": kpi_id,
                    "metadata": mapped_index.get("metadata", {})
                }
        
        logger.info(f"构建指标映射字典 ===> 共 {len(kpi_name_to_id_map)} 个指标")
        
        # 初始化 entities 收集器
        entities = {
            "kpi": {},
            "industry": {},
            "organization": {},
            "customer_group": {},
            "bank": {},
            "department": {}
        }
        
        # 对每个函数参数进行标准化处理（同时收集entities）
        normalized_params = []
        api_requests = []
        
        for func_param in function_params:
            scene = func_param["scene"]
            
            # 标准化参数并收集实体映射
            normalized_param = normalize_parameters_with_entities(
                function_params=[func_param],
                scene=scene,
                emp_id=emp_id,
                kpi_name_to_id_map=kpi_name_to_id_map,
                entities=entities,
                vector_store=vector_store,
                index_config=index_config,
                embedding_service=embedding_service
            )
            
            # 将标准化结果添加到列表（保持scene属性）
            if normalized_param:
                for norm_p in normalized_param:
                    norm_p["scene"] = scene
                    normalized_params.append(norm_p)
                    
                    # 构建API请求
                    try:
                        api_request = build_api_request(norm_p, scene)
                        api_requests.append(api_request)
                        logger.info(f"构建API请求成功: scene={scene}, request_type={api_request['request_type']}")
                    except Exception as e:
                        logger.error(f"构建API请求失败: scene={scene}, 错误: {e}")
        
        logger.info(f"参数标准化完成 ===> API请求: {len(api_requests)} 个, "
                   f"实体映射: kpi={len(entities['kpi'])}, "
                   f"industry={len(entities['industry'])}, "
                   f"organization={len(entities['organization'])}, "
                   f"customer_group={len(entities['customer_group'])}, "
                   f"bank={len(entities['bank'])}, "
                   f"department={len(entities['department'])}")
        
        # 返回成功结果
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": {
                "api_requests": api_requests,
                "entities": entities
            }
        }
        
    except Exception as e:
        logger.exception("parameter_normalizer 执行异常")
        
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
    demo_input_cwfx = {
        "function_params": [
            {
                "function": "get_index_cwfx",
                "arguments": {
                    "kpi_name": "营业利润,营业收入",
                    "statis_dt": "20231231,20230931",
                    "hy_name": "零售业",
                    "idx_val": "",
                    "orderBy": "",
                    "limit": "",
                    "meter": ""
                },
                "scene": "cwfx"
            }
        ],
        "mapped_indices": [
            {
                "kpi_name": "营业利润行业均值",
                "kpi_id": "COCAZ00010013BA1001M_001",
                "scene": "cwfx_index",
                "metadata": {"backup_field1": "万元"}
            },
            {
                "kpi_name": "营业收入行业均值",
                "kpi_id": "COCAZ00010013BA1001M_002",
                "scene": "cwfx_index",
                "metadata": {"backup_field1": "万元"}
            }
        ],
        "emp_id": "12056243",
        "index_config": [
            {
                "index_name": "index1",
                "top_k": 5
            },
            {
                "index_name": "index2",
                "top_k": 10
            }
        ]
    }
    
    print("=" * 80)
    print("测试用例1：财务分析场景（cwfx）")
    print("=" * 80)
    result1 = run(demo_input_cwfx)
    print(json.dumps(result1, ensure_ascii=False, indent=2))
    
    # 验证输出字段
    if result1["code"] == ResponseCode.SUCCESS:
        data = result1["data"]
        print(f"\n[验证] api_requests 数量: {len(data.get('api_requests', []))}")
        print(f"[验证] entities 类型数: {len(data.get('entities', {}))}")
        
        # 打印 entities 详情
        entities = data.get('entities', {})
        for entity_type, mappings in entities.items():
            if mappings:
                print(f"  - {entity_type}: {len(mappings)} 个映射")
        
        # 打印第一个 api_request 示例
        if data.get('api_requests'):
            print(f"\n第一个API请求示例:")
            print(json.dumps(data['api_requests'][0], ensure_ascii=False, indent=2))
    
    # 测试用例2：财务客群场景
    demo_input_cwfxkq = {
        "function_params": [
            {
                "function": "get_index_cwfxkq",
                "arguments": {
                    "kpi_name": "资产收益率",
                    "statis_dt": "20231231",
                    "cust_scale_name": "大型企业",
                    "hy_name": "制造业"
                },
                "scene": "cwfxkq"
            }
        ],
        "mapped_indices": [
            {
                "kpi_name": "资产收益率客群均值",
                "kpi_id": "COCAZ00010013BA1001M_003",
                "scene": "cwfxkq_index",
                "metadata": {"backup_field1": "%"}
            }
        ],
        "emp_id": "12056243",
        "index_config": [
            {
                "index_name": "index1",
                "top_k": 5
            }
        ]
    }
    
    print("\n" + "=" * 80)
    print("测试用例2：财务客群场景（cwfxkq）")
    print("=" * 80)
    result2 = run(demo_input_cwfxkq)
    print(json.dumps(result2, ensure_ascii=False, indent=2))
    
    # 验证输出字段
    if result2["code"] == ResponseCode.SUCCESS:
        data = result2["data"]
        print(f"\n[验证] api_requests 数量: {len(data.get('api_requests', []))}")
        print(f"[验证] entities 类型数: {len(data.get('entities', {}))}")
    
    # 测试用例3：多场景混合（财务分析 + 同业）
    demo_input_multi = {
        "function_params": [
            {
                "function": "get_index_cwfx",
                "arguments": {
                    "kpi_name": "营业利润",
                    "statis_dt": "20231231",
                    "hy_name": "零售业"
                },
                "scene": "cwfx"
            },
            {
                "function": "get_index_tj_ty",
                "arguments": {
                    "kpi_name": "存贷款规模",
                    "statis_dt": "20231231",
                    "bank_name": "工商银行,建设银行"
                },
                "scene": "tj_ty"
            }
        ],
        "mapped_indices": [
            {
                "kpi_name": "营业利润行业均值",
                "kpi_id": "COCAZ00010013BA1001M_001",
                "scene": "cwfx_index",
                "metadata": {"backup_field1": "万元"}
            },
            {
                "kpi_name": "存贷款规模",
                "kpi_id": "TJ_TY_001",
                "scene": "tj_ty_index",
                "metadata": {"backup_field1": "亿元"}
            }
        ],
        "emp_id": "12056243",
        "index_config": [
            {
                "index_name": "index1",
                "top_k": 5
            },
            {
                "index_name": "index2",
                "top_k": 10
            }
        ]
    }
    
    print("\n" + "=" * 80)
    print("测试用例3：多场景混合（cwfx + tj_ty）")
    print("=" * 80)
    result3 = run(demo_input_multi)
    print(json.dumps(result3, ensure_ascii=False, indent=2))
    
    # 验证输出字段
    if result3["code"] == ResponseCode.SUCCESS:
        data = result3["data"]
        print(f"\n[验证] api_requests 数量: {len(data.get('api_requests', []))}")
        print(f"[验证] entities 类型数: {len(data.get('entities', {}))}")
        
        # 打印 entities 详情
        entities = data.get('entities', {})
        for entity_type, mappings in entities.items():
            if mappings:
                print(f"  - {entity_type}: {len(mappings)} 个映射")
                for entity_id, entity_name in list(mappings.items())[:3]:
                    print(f"    {entity_id}: {entity_name}")
        
        # 打印所有 api_request 的 request_type 和 scene
        if data.get('api_requests'):
            print(f"\nAPI请求列表:")
            for idx, api_req in enumerate(data['api_requests']):
                print(f"  [{idx+1}] request_type={api_req.get('request_type')}, scene={api_req.get('scene')}")

