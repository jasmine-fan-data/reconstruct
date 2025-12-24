# -*- coding: utf-8 -*-

"""
index_query_caller 算子入口
"""

import json
from typing import Dict, Any
from .log import logger
from .core import call_index_queries


def run(inputs: Dict[str, Any]):
    """
    index_query_caller 算子入口，输入输出需与 operator.yml 保持一致。
    
    Args:
        inputs: 输入参数字典
    
    Returns:
        dict: 包含 raw_data 的字典
    """
    logger.info("=" * 50)
    logger.info("index_query_caller 算子开始执行")
    logger.info("=" * 50)
    
    # 从输入中提取参数（与 operator.yml 中 param_id 对应）
    api_requests = inputs.get("api_requests", [])
    emp_id = inputs.get("emp_id", "")
    mdi_service = inputs.get("mdi_service", {})
    ggxx_service = inputs.get("ggxx_service", {})
    call_esf_url = inputs.get("call_esf_url", "")
    max_retry = inputs.get("max_retry", 3)
    enable_fallback = inputs.get("enable_fallback", True)
    
    # 参数校验
    if not api_requests:
        logger.error("api_requests 参数为空")
        raise ValueError("api_requests 参数不能为空")
    
    if not isinstance(api_requests, list):
        logger.error("api_requests 必须是列表类型")
        raise TypeError("api_requests 必须是列表类型")
    
    if not emp_id:
        logger.error("emp_id 参数为空")
        raise ValueError("emp_id 参数不能为空")
    
    # 调用接口
    result = call_index_queries(
        api_requests=api_requests,
        emp_id=emp_id,
        mdi_service=mdi_service,
        ggxx_service=ggxx_service,
        call_esf_url=call_esf_url,
        max_retry=max_retry,
        enable_fallback=enable_fallback
    )
    
    logger.info(f"调用完成，返回 {len(result.get('raw_data', []))} 个结果")
    logger.info("=" * 50)
    
    return result


if __name__ == "__main__":
    # 测试用例
    test_inputs = {
        "api_requests": [
        {
            "request_type": "mdi",
            "api_params": {
                "mdiId": "COCAZ00010013BA1001M",
                "selectWD": "idx_name,idx_cd,idy_name,idy_cd,cust_scale_name,idx_dt",
                "selectDL": "000",
                "whereParam": "{\"idx_cd\":[\"COCAZ00010013BA1001M_001\"],\"idy_cd\":[\"HY001\"],\"cust_scale_name\":[\"小型\"],\"idx_dt\":[\"2023-12-31\"]}",
                "orderBy": "",
                "limit": ""
            },
            "function_info": {
                "function": "get_index_cwfx",
                "arguments": {
                    "kpi_name": "流动资产周转率客群均值",
                    "kpi_id": "COCAZ00010013BA1001M_001",
                    "statis_dt": "20231231",
                    "hy_name": "通用设备制造业",
                    "meter_type": "元"
                }
            },
            "scene": "cwfx"
        },
        {
            "request_type": "ggxx",
            "api_params": {
                "indexId": "NCMA_001",
                "selectFields": "idx_name,idx_cd,branch_name,branch_cd,idx_dt",
                "queryConditions": {
                    "idx_cd": "NCMA_001",
                    "branch_cd": "BR001",
                    "idx_dt": "2023-12-31"
                },
                "orderBy": "",
                "limit": 100
            },
            "function_info": {
                "function": "get_index_ncma",
                "arguments": {
                    "kpi_name": "某管会指标",
                    "kpi_id": "NCMA_001",
                    "statis_dt": "20231231",
                    "branch_name": "深圳分行"
                }
            },
            "scene": "ncma"
        }
        ],
        "emp_id": "12056243",
        "mdi_service": {
            "api_url": "http://esb.spdbbiz.com:7603/services/S120021484",
            "source_sys_id": "03650004",
            "consumer_id": "05600004",
            "rule_name": "get_mdi_index",
            "token": "mdi_token_xxxx"
        },
        "ggxx_service": {
            "api_url": "http://esb.spdbbiz.com:7603/services/S120021485",
            "source_sys_id": "03650005",
            "consumer_id": "05600005",
            "rule_name": "get_ggxx_index",
            "token": "ggxx_token_yyyy"
        },
        "call_esf_url": "http://localhost:8080",
        "max_retry": 3,
        "enable_fallback": True
    }
    
    try:
        print("指标查询调用算子测试结果：")
        result = run(test_inputs)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except Exception as e:
        print(f"测试失败: {str(e)}")

