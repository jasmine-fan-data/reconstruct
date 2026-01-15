# -*- coding: utf-8 -*-

"""
index_query_caller 算子入口
"""

import json
import traceback
from typing import Dict, Any
from log import logger
from core import call_index_queries, IndexQueryError
from response import ResponseCode, ResponseMessage, ResMsg


def run(inputs: Dict[str, Any]):
    """
    index_query_caller 算子入口，输入输出需与 operator.yml 保持一致。
    算子保证不向外部抛出任何错误，所有错误都会被捕获并以标准格式返回。
    
    Args:
        inputs: 输入参数字典
    
    Returns:
        dict: 标准响应格式 {code: int, msg: str, data: dict}
              - code: 状态码，200表示成功，其他表示失败
              - msg: 状态消息，描述成功或失败原因
              - data: 业务数据，包含 query_result 列表
    """
    logger.info("=" * 50)
    logger.info("index_query_caller 算子开始执行")
    logger.info("=" * 50)
    
    resp = ResMsg()
    
    try:
        # ========== 参数提取 ==========
        api_requests = inputs.get("api_requests", [])
        entities_mapping_str = inputs.get("entities_mapping", "")
        emp_id = inputs.get("emp_id", "")
        mdi_service = inputs.get("mdi_service", {})
        ggxx_service = inputs.get("ggxx_service", {})
        call_esf_url = inputs.get("call_esf_url", "")
        max_retry = inputs.get("max_retry", 3)
        enable_fallback = inputs.get("enable_fallback", True)
        
        # ========== 参数校验 ==========
        # 校验 api_requests
        if not api_requests:
            logger.error("api_requests 参数为空")
            resp.update(
                code=ResponseCode.PARAM_EMPTY,
                msg=f"{ResponseMessage.PARAM_EMPTY}: api_requests 参数不能为空",
                data={"query_result": []}
            )
            return resp.data
        
        if not isinstance(api_requests, list):
            logger.error(f"api_requests 必须是列表类型，实际类型: {type(api_requests)}")
            resp.update(
                code=ResponseCode.PARAM_TYPE_ERROR,
                msg=f"{ResponseMessage.PARAM_TYPE_ERROR}: api_requests 必须是列表类型",
                data={"query_result": []}
            )
            return resp.data
        
        # 校验 emp_id
        if not emp_id:
            logger.error("emp_id 参数为空")
            resp.update(
                code=ResponseCode.PARAM_EMPTY,
                msg=f"{ResponseMessage.PARAM_EMPTY}: emp_id 参数不能为空",
                data={"query_result": []}
            )
            return resp.data
        
        # 解析 entities_mapping
        try:
            entities_mapping = json.loads(entities_mapping_str) if entities_mapping_str else {}
        except json.JSONDecodeError as e:
            logger.error(f"entities_mapping JSON解析失败: {e}")
            resp.update(
                code=ResponseCode.JSON_PARSE_ERROR,
                msg=f"{ResponseMessage.JSON_PARSE_ERROR}: entities_mapping 解析失败",
                data={"query_result": []}
            )
            return resp.data
        
        # ========== 调用核心逻辑 ==========
        logger.info(f"参数校验通过，开始处理 {len(api_requests)} 个请求")
        
        result = call_index_queries(
            api_requests=api_requests,
            entities=entities_mapping,
            emp_id=emp_id,
            mdi_service=mdi_service,
            ggxx_service=ggxx_service,
            call_esf_url=call_esf_url,
            max_retry=max_retry,
            enable_fallback=enable_fallback
        )
        
        # ========== 处理返回结果 ==========
        query_result = result.get("query_result", [])
        error_messages = result.get("error_messages", [])
        
        logger.info(f"调用完成，返回 {len(query_result)} 个场景结果")
        logger.info("=" * 50)
        
        # 构造返回数据
        response_data = {"query_result": query_result}
        
        # 如果有错误消息，表示部分请求失败
        if error_messages:
            resp.update(
                code=ResponseCode.BUSINESS_FAIL,
                msg=f"{ResponseMessage.BUSINESS_FAIL}: {'; '.join(error_messages)}",
                data=response_data
            )
        else:
            # 全部成功
            resp.update(
                code=ResponseCode.SUCCESS,
                msg=ResponseMessage.SUCCESS,
                data=response_data
            )
        
        return resp.data
    
    except IndexQueryError as e:
        # 业务异常（配置错误、初始化失败等）
        logger.error(f"指标查询业务异常: {e}", exc_info=True)
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=f"{ResponseMessage.BUSINESS_FAIL}: {str(e)}",
            data={"query_result": []}
        )
        return resp.data
    
    except json.JSONDecodeError as e:
        # JSON 解析错误（兜底捕获）
        logger.error(f"JSON解析失败: {e}", exc_info=True)
        resp.update(
            code=ResponseCode.JSON_PARSE_ERROR,
            msg=f"{ResponseMessage.JSON_PARSE_ERROR}: {str(e)}",
            data={"query_result": []}
        )
        return resp.data
    
    except TypeError as e:
        # 类型错误
        logger.error(f"参数类型错误: {e}", exc_info=True)
        resp.update(
            code=ResponseCode.PARAM_TYPE_ERROR,
            msg=f"{ResponseMessage.PARAM_TYPE_ERROR}: {str(e)}",
            data={"query_result": []}
        )
        return resp.data
    
    except ValueError as e:
        # 值错误（通常是参数格式问题）
        logger.error(f"参数格式错误: {e}", exc_info=True)
        resp.update(
            code=ResponseCode.PARAM_FORMAT_ERROR,
            msg=f"{ResponseMessage.PARAM_FORMAT_ERROR}: {str(e)}",
            data={"query_result": []}
        )
        return resp.data
    
    except Exception as e:
        # 未知异常（兜底保护）
        logger.error(f"系统未知异常: {e}", exc_info=True)
        logger.error(f"异常堆栈: {traceback.format_exc()}")
        resp.update(
            code=ResponseCode.UNKNOWN_ERROR,
            msg=f"{ResponseMessage.UNKNOWN_ERROR}: {str(e)}",
            data={"query_result": []}
        )
        return resp.data


if __name__ == "__main__":
    # 测试用例
    test_inputs = {
        "api_requests": [
        {
            "function": "get_index_cwfxkq",
            "request_type": "mdi",
            "api_params": "{\"mdiId\": \"COCAZ00010013BA1001M\", \"selectWD\": \"idx_name,idx_cd,idy_name,idy_cd,cust_scale_name,idx_dt\", \"selectDL\": \"000\", \"whereParam\": {\"idx_cd\":[\"COCAZ00010013BA1001M_001\"],\"idy_cd\":[\"HY001\"],\"cust_scale_name\":[\"小型\"],\"idx_dt\":[\"2023-12-31\"]}, \"orderBy\": \"\", \"limit\": \"\"}",
            "scene": "cwfx"
        },
        {
            "function": "get_index_cwfxkq",
            "request_type": "ggxx",
            "api_params": "{\"indexId\": \"NCMA_001\", \"selectFields\": \"idx_name,idx_cd,branch_name,branch_cd,idx_dt\", \"queryConditions\": {\"idx_cd\": \"NCMA_001\", \"branch_cd\": \"BR001\", \"idx_dt\": \"2023-12-31\"}, \"orderBy\": \"\", \"limit\": 100}",
            "scene": "ncma"
        }
        ],
        "entities_mapping": "{\"entities_mapping\": {\"index_dict\": {\"流动资产周转率客群均值\": \"COCAZ00010013BA1001M_001\", \"某管会指标\": \"NCMA_001\"}}}",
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
            "rule_name": "{}",
            "token": "{}"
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

