# -*- coding: utf-8 -*-

"""
index_query_caller 算子入口
"""

import json
from typing import Dict, Any
from log import logger
from core import call_index_queries
from response import ResMsg, ResponseCode, ResponseMessage

def run(inputs: Dict[str, Any]):
    """
    index_query_caller 算子入口，输入输出需与 operator.yml 保持一致。
    
    Args:
        inputs: 输入参数字典
    
    Returns:
        dict: 包含标准化后的 query_result 的字典
    """
    logger.info("=" * 50)
    logger.info("index_query_caller 算子开始执行")
    logger.info("=" * 50)
    
    resp = ResMsg()

    # 从输入中提取参数（与 operator.yml 中 param_id 对应）
    api_requests = inputs.get("api_requests", [])
    entities_mapping_str = inputs.get("entities_mapping", "")
    emp_id = inputs.get("emp_id", "")
    mdi_service = inputs.get("mdi_service", {})
    ggxx_service = inputs.get("ggxx_service", {})
    call_esf_url = inputs.get("call_esf_url", "")
    max_retry = inputs.get("max_retry", 3)
    enable_fallback = inputs.get("enable_fallback", True)
    
    # 参数校验
    if not api_requests:
        resp.update(
            code=ResponseCode.PARAM_EMPTY,
            msg=f"{ResponseMessage.PARAM_EMPTY}: api_request",
            data={}
        )
        return resp.data
    
    if not isinstance(api_requests, list):
        resp.update(
            code=ResponseCode.PARAM_FORMAT_ERROR,
            msg=f"{ResponseMessage.PARAM_FORMAT_ERROR}: api_requests 应该为列表",
            data={}
        )
        return resp.data
    
    if not emp_id:
        resp.update(
            code=ResponseCode.PARAM_EMPTY,
            msg=f"{ResponseMessage.PARAM_EMPTY}: emp_id",
            data={}
        )
        return resp.data

    if not mdi_service:
        resp.update(
            code=ResponseCode.PARAM_EMPTY,
            msg=f"{ResponseMessage.PARAM_EMPTY}: mdi_service",
            data={}
        )
        return resp.data

    if not entities_mapping_str:
        resp.update(
            code=ResponseCode.PARAM_EMPTY,
            msg=f"{ResponseMessage.PARAM_EMPTY}: entities_mapping",
            data={}
        )
        return resp.data


    try:
        entities_mapping = json.loads(entities_mapping_str)
    except Exception as e:
        resp.update(
            code=ResponseCode.JSON_PARSE_ERROR,
            msg=f"{ResponseMessage.JSON_PARSE_ERROR}: entities_mapping",
            data={}
        )
        return resp.data
    
    # 调用接口并处理结果
    try:
        results = call_index_queries(
            api_requests=api_requests,
            entities=entities_mapping,
            emp_id=emp_id,
            mdi_service=mdi_service,
            ggxx_service=ggxx_service,
            call_esf_url=call_esf_url,
            max_retry=max_retry,
            enable_fallback=enable_fallback
        )
    except Exception as e:
        logger.error(f"指标接口调用失败：{str(e)}")
        resp.update(
            code=ResponseCode.BUSINESS_FAIL,
            msg=f"{ResponseMessage.BUSINESS_FAIL}: str{e}",
            data={}
        )
        
        return resp.data
    
    logger.info(f"调用完成")
    logger.info("=" * 50)
    
    return {
        "code": 200, 
        "msg": "success",
        "data": {"query_result": results}
    }


if __name__ == "__main__":

    GGXX_TOKEN_INFO = {
        "TOKEN_GET_TOP_BRANCH": "56bb5a19-e256-4288-92bc-ae329ece2b47",
        "TOKEN_GET_INDEX": "9291e9b4-450c-4973-926b-4d0075dae2af",
        "TOKEN_GET_SUM_INDEX": "75486d25-aa20-4117-a754-ca5c836691a4",
        "TOKEN_GET_BRANCH": "eb3d0cdd-dea4-46d6-8cec-22366b112a8c",
        "TOKEN_GET_INDEX_TY": "7a5dd865-6d04-4419-b0b8-d4f47f995afb",
        "TOKEN_GET_BRANCH_RANK": "069dfe1c-94ea-4a60-81d3-0c00c4308453",
        "TOKEN_GET_INDEX_CWFX": "38657E11-B1E4-11EF-9AC5-00505690E45A",
        "TOKEN_GET_RATE_INCREASE_RANK": "4931b462-6ac2-4529-8ee8-0c25e18b70e4"
    }

    GGXX_RULE_NAME = {
        "RULE_NAME_GET_TOP_BRANCH": "NCMAService2025057",
        "RULE_NAME_GET_INDEX": "NCMAService2025052",
        "RULE_NAME_GET_SUM_INDEX": "NCMAService2025055",
        "RULE_NAME_GET_BRANCH": "NCMAService2025053",
        "RULE_NAME_GET_INDEX_TY": "NCMAService2025050",
        "RULE_NAME_GET_BRANCH_RANK": "NCMAService2025056",
        "RULE_NAME_GET_INDEX_CWFX": "MService2012300002",
        "RULE_NAME_GET_RATE_INCREASE_RANK": "NCMAService2025058"
    }

    # UAT使用ELB IP
    call_esf_url_aiqa = "http://21.64.210.175/api/esf/gateway"
    # call_esf_url_aiqa = "http://aiqa.spdb.com/api/esf/gateway"
    call_esf_url_compass = "http://21.64.99.46:7373//llm_api/sys/root/mservice/callesf"
    call_esf_url_mock = "http://21.73.15.25:9091/llm_api/sys/root/mservice/callesf"

    # 测试用例
    # 多场景，含GGXX接口测试
    test_inputs = {
          "api_requests": [
            {
              "function": "get_index_jg",
              "request_type": "mdi",
              "api_params": "{\"mdiId\": \"INALM00010126BA1001M,FMIBD00010006BA1001M\", \"selectWD\": \"DATA_DT, ORG_NM\", \"selectDL\": \"000,000\", \"whereParam\": \"DATA_DT IN (date'2024-11-30', date'2024-08-31') AND ORG_NM IN ('浦发境内')\", \"orderBy\": \"\",\"limit\": \"\", \"serialNo\": \"2026040716190997987\"}",
              "scene": "jg_index"
            },
            {
              "function": "get_index",
              "request_type": "ggxx",
              "api_params": "{\"org_id\": \"01000000\", \"statis_dt\": \"20251231\", \"kpi_id\": \"IRPT12101_51\", \"emp_id\": \"12050308\"}",
              "scene": "ncma_index"
            }
        ],
        "entities_mapping": "{\"kpi\": {\"INALM00010126BA1001M\": {\"kpi_name\": \"营业收入\", \"kpi_meter\": \"万元\"}, \"FMIBD00010006BA1001M\": {\"kpi_name\": \"营业利润\", \"kpi_meter\": \"万元\"}, \"IRPT12101_51\": {\"kpi_name\": \"营业收入\", \"kpi_meter\": \"元\"}, \"IRPT1610F0201\": {\"kpi_name\": \"营业收入\", \"kpi_meter\": \"元\"}, \"IRPT18101\": {\"kpi_name\": \"营业收入\", \"kpi_meter\": \"元\"}}, \"hy\": {}, \"org\": {\"01000000\": \"上海分行\"}, \"branch\": {\"上海浦东发展银行股份有限公司上海分行\": \"上海分行\"}, \"cust_scale\": {}, \"area\": {}, \"province\": {}}",
        "emp_id": "12056243",
        "mdi_service": {
            "call_esf_url": call_esf_url_mock,
            "api_url": "http://esb.spdbbiz.com:7603/services/S120021484",
            "source_sys_id": "03650004",
            "consumer_id": "05600004",
            "rule_name": "MService2012300002",
            "token": "38657E11-B1E4-11EF-9AC5-00505690E45A"
        },
        "ggxx_service": {
            "call_esf_url": call_esf_url_aiqa, 
            "api_url": "http://esb.spdbbiz.com:7603/services/S120022382",
            "source_sys_id": "04250001",
            "consumer_id": "10890001",
            "rule_name": json.dumps(GGXX_RULE_NAME, ensure_ascii=False),
            "token": json.dumps(GGXX_TOKEN_INFO, ensure_ascii=False)
        },
        "max_retry": 3,
        "enable_fallback": True
    }

    # MDI MOCK接口测试
    test_inputs_mock = {
        "api_requests": [
            # {
            #   "function": "get_index_cwfxkq",
            #   "request_type": "mdi",
            #   "api_params": "{\"mdiId\": \"COCAZ00010856BA1001D\", \"selectWD\": \"index_name,index_id,indus_type_name,cust_scale_name,index_dt\", \"selectDL\": \"000\", \"whereParam\": \"index_dt in ('2024-12-31') and indus_type in ('C2012') and index_id in ('gd0205518') \", \"orderBy\": \"\", \"limit\": \"\", \"serialNo\": \"2026011619231500810068\"}",
            #   "scene": "cwfxkq_index"
            # },
            {
              "function": "get_index_cwfx",
              "request_type": "mdi",
              "api_params": "{\"mdiId\": \"COCAZ00010013BA1001M\", \"selectWD\": \"idx_name,idx_cd,idy_name,idx_dt\", \"selectDL\": \"000\", \"whereParam\": \"pt_dt = '2025-07-30' and idx_dt in ('2024-06-30') and idy_cd in ('C2012') and idx_cd in ('d0205518')\", \"orderBy\": \"\", \"limit\": \"\", \"serialNo\": \"2026011619231500810068\"}",
              "scene": "cwfx_index"
            },
            # {
            #     "function": "get_index_tj_ty",
            #     "request_type": "mdi",
            #     "api_params": "{\"mdiId\": \"CODEP00010016BA1001M\", \"selectWD\": \"DATE_DT, ORG, AREA, PROVINCE, BRANCH\", \"selectDL\": \"000,\", \"whereParam\": \"DATE_DT IN (date'2014-12-31') AND ORG IN ('光大银行') AND AREA IN ('长三角地区')\", \"orderBy\": \"\", \"limit\": \"\", \"serialNo\": \"2026012017454145704419\"}",
            #     "scene": "tj_ty_index"
            # }
        ],
        "entities_mapping": "{\"CODEP00010064BA1001M\": {\"kpi_name\": \"全行同业各行单位存款余额（亿元）\", \"kpi_meter\": \"亿元\"}, \"COCAZ00010013BA1001M\": {\"kpi_name\": \"营业利润\", \"kpi_meter\": \"亿元\"}, \"kpi\": {\"gd0205518\": {\"kpi_name\": \"净利润行业均值（行内客户）\", \"kpi_meter\": \"元\"}}, \"hy\": {\"C2012\": \"木片加工\"}, \"org\": {}, \"branch\": {}, \"cust_scale\": {}, \"area\": {}, \"province\": {}}",
        "emp_id": "12050308",
        "mdi_service": {
            "call_esf_url": call_esf_url_mock,
            "api_url": "http://esb.spdbbiz.com:7603/services/S120021484",
            "source_sys_id": "03650004",
            "consumer_id": "05600004",
            "rule_name": "MService2012300002",
            "token": "38657E11-B1E4-11EF-9AC5-00505690E45A"
        },
        "max_retry": 1,
        "enable_fallback": False
    }

    # 新增场景测试
    test_inputs_rtbn = {
          "api_requests": [
            {
              "function": "get_operation_morning",
              "request_type": "ggxx",
              "api_params": "{\"kpi_dimension\": \"kpi_value,kpi_diff_d,kpi_diff_m,kpi_diff_y\",\"kpi_id\": \"IRPT1811302\",\"org_id\": \"9800\", \"statis_dt\": \"2026-02-05 00:00:00\",\"type\": \"morning\",\"user_id\": \"12057046\"}",
              "scene": "rtbn_index"
            }
          ],
          "entities_mapping": "{\"kpi\": {\"IRPT1811302\": {\"kpi_name\": \"个人贷款\", \"kpi_meter\": \"元\"}}, \"hy\": {}, \"org\": {\"9800\": \"上海分行\"}, \"branch\": {}, \"cust_scale\": {}, \"area\": {}, \"province\": {}}",
          "emp_id": "12057046",
          "mdi_service": {
            "call_esf_url": call_esf_url_mock,
            "api_url": "http://esb.spdbbiz.com:7603/services/S120021484",
            "source_sys_id": "03650004",
            "consumer_id": "05600004",
            "rule_name": "MService2012300002",
            "token": "38657E11-B1E4-11EF-9AC5-00505690E45A"
          },
          "ggxx_service": {
            "call_esf_url": call_esf_url_aiqa,
            "api_url": "http://esb.spdbbiz.com:7603/services/S120022382",
            "source_sys_id": "04250001",
            "consumer_id": "10890001",
            "rule_name": json.dumps(GGXX_RULE_NAME, ensure_ascii=False),
            "token": json.dumps(GGXX_TOKEN_INFO, ensure_ascii=False)
          },
          "max_retry": 3,
          "enable_fallback": True
        }

    try:
        print("指标查询调用算子测试结果：")
        result = run(test_inputs)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except Exception as e:
        print(f"测试失败: {str(e)}")

