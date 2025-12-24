# -*- coding: utf-8 -*-

import json
from typing import Dict, Any
from .log import logger
from .core import normalize_parameters
from .response import ResponseCode, ResponseMessage


def run(inputs: Dict[str, Any]):
    """
    参数标准化算子入口函数
    
    输入参数：
    - function_params: array, 必填, 函数参数列表（每个函数对象包含scene属性）
    - mapped_indices: array, 必填, 指标映射结果（包含kpi_name到kpi_id的映射）
    - emp_id: string, 必填, 员工ID
    - vector_store: json, 可选, 向量检索库连接信息
    - embedding_service: json, 可选, Embedding服务连接信息
    
    输出参数：
    - normalized_params: array, 标准化后的参数列表（每个元素包含scene属性）
    """
    try:
        # 参数提取
        function_params = inputs.get("function_params") or []
        mapped_indices = inputs.get("mapped_indices") or []
        emp_id = inputs.get("emp_id", "")
        vector_store = inputs.get("vector_store")
        embedding_service = inputs.get("embedding_service")
        
        # 参数校验
        if not function_params:
            logger.error("参数校验失败：function_params 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：function_params 不能为空",
                "data": {
                    "normalized_params": []
                }
            }
        
        if not mapped_indices:
            logger.error("参数校验失败：mapped_indices 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：mapped_indices 不能为空",
                "data": {
                    "normalized_params": []
                }
            }
        
        if not emp_id:
            logger.error("参数校验失败：emp_id 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：emp_id 不能为空",
                "data": {
                    "normalized_params": []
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
                        "normalized_params": []
                    }
                }
            scene = func_param["scene"]
            if scene not in ["cwfx", "cwfxkq", "tj_ty", "ncma", "jg"]:
                logger.error(f"参数校验失败：function_params[{idx}] 的 scene 值无效: {scene}")
                return {
                    "code": ResponseCode.PARAM_FAIL,
                    "msg": f"参数校验失败：scene 值无效，必须是 cwfx/cwfxkq/tj_ty/ncma/jg 之一",
                    "data": {
                        "normalized_params": []
                    }
                }
        
        # 打印输入日志
        logger.info(f"parameter_normalizer 输入参数 ===> "
                   f"function_params: {len(function_params)} 个, "
                   f"mapped_indices: {len(mapped_indices)} 个, emp_id: {emp_id}")
        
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
        
        # 对每个函数参数进行标准化处理
        normalized_params = []
        for func_param in function_params:
            scene = func_param["scene"]
            normalized_param = normalize_parameters(
                function_params=[func_param],
                scene=scene,
                emp_id=emp_id,
                kpi_name_to_id_map=kpi_name_to_id_map,
                vector_store=vector_store,
                embedding_service=embedding_service
            )
            
            # 将标准化结果添加到列表（保持scene属性）
            if normalized_param:
                for norm_p in normalized_param:
                    norm_p["scene"] = scene
                    normalized_params.append(norm_p)
        
        # 返回成功结果
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": {
                "normalized_params": normalized_params
            }
        }
        
    except Exception as e:
        logger.exception("parameter_normalizer 执行异常")
        
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": f"业务处理失败: {str(e)}",
            "data": {
                "normalized_params": []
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
        "emp_id": "12056243"
    }
    
    print("=" * 80)
    print("测试用例1：财务分析场景（cwfx）")
    print("=" * 80)
    result1 = run(demo_input_cwfx)
    print(json.dumps(result1, ensure_ascii=False, indent=2))
    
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
        "emp_id": "12056243"
    }
    
    print("\n" + "=" * 80)
    print("测试用例2：财务客群场景（cwfxkq）")
    print("=" * 80)
    result2 = run(demo_input_cwfxkq)
    print(json.dumps(result2, ensure_ascii=False, indent=2))
    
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
        "emp_id": "12056243"
    }
    
    print("\n" + "=" * 80)
    print("测试用例3：多场景混合（cwfx + tj_ty）")
    print("=" * 80)
    result3 = run(demo_input_multi)
    print(json.dumps(result3, ensure_ascii=False, indent=2))

