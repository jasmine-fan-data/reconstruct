# -*- coding: utf-8 -*-

import json
from .log import logger
from .core import extract_entities
from .response import ResponseCode, ResponseMessage


def run(inputs):
    """
    实体抽取算子入口函数
    
    输入参数：
    - query: string, 必填, 改写后的问题
    - messages: array, 可选, 多轮对话历史
    - llm_service: json, 必填, LLM服务连接信息
    
    输出参数：
    - entities: json, 提取的实体信息
    """
    try:
        # 参数提取
        query = inputs.get("query", "")
        messages = inputs.get("messages") or []
        llm_service = inputs.get("llm_service") or {}
        
        # 参数校验
        if not query:
            logger.error("参数校验失败：query 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：query 不能为空",
                "data": {
                    "entities": {
                        "kpi_name": [],
                        "statis_dt": [],
                        "hy_name": [],
                        "cust_scale_name": [],
                        "org_name": [],
                        "meter": "元",
                        "province_name": [],
                        "area_name": [],
                        "branch_name": []
                    }
                }
            }
        
        if not llm_service:
            logger.error("参数校验失败：llm_service 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：llm_service 不能为空",
                "data": {
                    "entities": {
                        "kpi_name": [],
                        "statis_dt": [],
                        "hy_name": [],
                        "cust_scale_name": [],
                        "org_name": [],
                        "meter": "元",
                        "province_name": [],
                        "area_name": [],
                        "branch_name": []
                    }
                }
            }
        
        # 打印输入日志
        logger.info(f"entity_extractor 输入参数 ===> query: {query}, messages: {len(messages)} 条")
        
        # 执行实体抽取
        entities = extract_entities(
            llm_service=llm_service,
            query=query,
            messages=messages
        )
        
        # 返回成功结果
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": {
                "entities": entities
            }
        }
        
    except Exception as e:
        logger.exception("entity_extractor 执行异常")
        
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": f"业务处理失败: {str(e)}",
            "data": {
                "entities": {
                    "kpi_name": [],
                    "statis_dt": [],
                    "hy_name": [],
                    "cust_scale_name": [],
                    "org_name": [],
                    "meter": "元",
                    "province_name": [],
                    "area_name": [],
                    "branch_name": []
                }
            }
        }


if __name__ == '__main__':
    # 测试用例
    demo_input = {
        "query": "2023年通用设备制造业小型和中型企业在长三角地区的流动资产周转率客群均值和存货周转率客群均值怎么样？单位为万元",
        "messages": [
            {
                "role": "user",
                "content": "帮我看一下去年的数据"
            }
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-32B"
        }
    }
    
    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))

