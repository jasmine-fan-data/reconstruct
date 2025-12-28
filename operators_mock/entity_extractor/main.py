# -*- coding: utf-8 -*-

import json
from .log import logger
from .core import extract_entities
from .response import ResponseCode, ResponseMessage


def run(inputs):
    """
    实体抽取算子入口函数

    输入参数：
    - messages: array, 必填, 多轮对话消息历史
    - rewritten_query: string, 可选, 重写后的问题
    - expanded_queries: array, 可选, 问题扩展后的输入
    - llm_service: json, 必填, LLM服务连接信息

    输出参数：
    - entities: json, 提取的实体信息
    """
    try:
        # 参数提取
        messages = inputs.get("messages", [])
        rewritten_query = inputs.get("rewritten_query", "")
        expanded_queries = inputs.get("expanded_queries", [])
        llm_service = inputs.get("llm_service") or {}

        # 参数校验
        if not messages:
            logger.error("参数校验失败：messages 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：messages 不能为空",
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

        # 优先使用rewritten_query，否则使用messages中最后一条用户消息
        if rewritten_query:
            query = rewritten_query
        elif expanded_queries and len(expanded_queries) > 0:
            # 如果有扩展查询，使用第一个扩展查询作为输入
            query = expanded_queries[0].get("query", "") if isinstance(expanded_queries[0], dict) else expanded_queries[
                0]
        else:
            # 从messages中提取最后一条用户消息
            user_messages = [msg for msg in messages if msg.get("role") == "user"]
            if user_messages:
                query = user_messages[-1].get("content", "")
            else:
                query = ""

        if not query:
            logger.error("参数校验失败：无法获取有效的查询内容")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：无法获取有效的查询内容",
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
    demo_input = {
        "messages": [
            {
                "role": "user",
                "content": "2023年通用设备制造业小型和中型企业在长三角地区的流动资产周转率客群均值怎么样？单位为万元"
            },
            {
                "role": "assistant",
                "content": "我可以帮您查询这个数据，请稍等"
            },
            {
                "role": "user",
                "content": "帮我看一下去年的数据"
            }
        ],
        "rewritten_query": "2023年通用设备制造业小型和中型企业在长三角地区的流动资产周转率客群均值怎么样？单位为万元",
        "expanded_queries": [],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B"
        }
    }

    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))