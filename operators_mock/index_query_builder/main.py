# -*- coding: utf-8 -*-

"""
index_query_builder 算子入口
"""

import json
from typing import Dict, Any
from .log import logger
from .core import build_index_query
from .response import ResponseCode, ResponseMessage


def run(inputs: Dict[str, Any]):
    """
    index_query_builder 算子入口，输入输出需与 operator.yml 保持一致。
    
    Args:
        inputs: 输入参数字典
    
    Returns:
        dict: 包含 code, msg, data 的响应
    """
    try:
        logger.info("=" * 50)
        logger.info("index_query_builder 算子开始执行")
        logger.info("=" * 50)
        
        # 从输入中提取参数（与 operator.yml 中 param_id 对应）
        normalized_params = inputs.get("normalized_params", [])
        
        # 参数校验
        if not normalized_params:
            logger.error("normalized_params 参数为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": ResponseMessage.PARAM_FAIL,
                "data": {}
            }
        
        if not isinstance(normalized_params, list):
            logger.error("normalized_params 必须是列表类型")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": ResponseMessage.PARAM_FAIL,
                "data": {}
            }
        
        # 构建查询参数
        result = build_index_query(normalized_params)
        
        logger.info(f"构建成功，生成 {len(result.get('api_requests', []))} 个API请求")
        logger.info("=" * 50)
        
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": {
                "api_requests": result.get("api_requests", [])
            }
        }
    
    except Exception as e:
        logger.exception("index_query_builder run() 内发生业务异常")
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": ResponseMessage.BUSINESS_FAIL,
            "data": {}
        }


if __name__ == "__main__":
    # 测试用例
    test_inputs = {
        "normalized_params": [
            {
                "function": "get_index_cwfx",
                "arguments": {
                    "kpi_name": "流动资产周转率客群均值",
                    "kpi_id": "COCAZ00010013BA1001M_001",
                    "statis_dt": "20231231",
                    "hy_name": "通用设备制造业",
                    "hy_id": "HY001",
                    "cust_scale_name": "小型",
                    "meter_type": "元"
                },
                "scene": "cwfx"
            },
            {
                "function": "get_index_ncma",
                "arguments": {
                    "kpi_name": "某管会指标",
                    "kpi_id": "NCMA_001",
                    "statis_dt": "20231231",
                    "branch_name": "深圳分行",
                    "branch_id": "BR001"
                },
                "scene": "ncma"
            }
        ]
    }
    
    print("指标查询构建算子测试结果：")
    result = run(test_inputs)
    print(json.dumps(result, ensure_ascii=False, indent=2))

