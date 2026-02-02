# -*- coding: utf-8 -*-

import json
import uuid
from log import logger
from core import generate_answer_with_tables
from response import ResponseCode, ResponseMessage


def run(inputs):
    """
    结果格式化算子入口函数
    
    输入参数：
    - messages: array, 必填, 用户对话历史
    - query_result: array, 必填, index_query_caller算子的输出结果（标准格式）
    - llm_service: object, 必填, LLM服务配置
    - rewritten_query: string, 可选, 重写后的问题
    - expanded_queries: array, 可选, 扩展后的问题列表
    
    输出参数：
    - 返回OpenAI格式的响应，包含LLM生成的回答和表格内容
    """
    try:
        # 参数提取
        messages = inputs.get("messages", [])
        query_result = inputs.get("query_result", [])
        llm_service = inputs.get("llm_service", {})
        rewritten_query = inputs.get("rewritten_query", "")
        expanded_queries = inputs.get("expanded_queries", [])
        
        # 参数校验
        if not messages:
            logger.error("参数校验失败：messages 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：messages 不能为空",
                "data": {}
            }
        
        if not isinstance(messages, list):
            logger.error("参数校验失败：messages 必须是数组类型")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：messages 必须是数组类型",
                "data": {}
            }
        
        # if not query_result:
        #     logger.error("参数校验失败：query_result 不能为空")
        #     return {
        #         "code": ResponseCode.PARAM_FAIL,
        #         "msg": "参数校验失败：query_result 不能为空",
        #         "data": {}
        #     }
        
        if not isinstance(query_result, list):
            logger.error("参数校验失败：query_result 必须是数组类型")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：query_result 必须是数组类型",
                "data": {}
            }
        
        if not llm_service:
            logger.error("参数校验失败：llm_service 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：llm_service 不能为空",
                "data": {}
            }
        
        # 打印输入日志
        logger.info(f"result_formatter 输入参数 ===> 对话轮数: {len(messages)}, 数据场景数: {len(query_result)}")
        if rewritten_query:
            logger.info(f"重写后的问题: {rewritten_query}")
        
        # 执行结果格式化和LLM回答生成
        result = generate_answer_with_tables(messages, query_result, llm_service)
        
        # 返回成功结果（直接返回OpenAI格式，外层不再包装）
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": result
        }
        
    except Exception as e:
        logger.exception("result_formatter 执行异常")
        
        # 异常时返回一个默认的OpenAI格式响应
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": f"业务处理失败: {str(e)}",
            "data": {
                "id": f"chatcmpl-{uuid.uuid4()}",
                "object": "chat.completion",
                "model": "unknown",
                "choices": [{
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": f"抱歉，处理过程中出现异常: {str(e)}",
                        "reference": []
                    },
                    "finish_reason": "stop"
                }],
                "usage": {
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "total_tokens": 0
                }
            }
        }


if __name__ == '__main__':
    # 测试用例1：单个场景（内部经营指标 - ncma_index）
    demo_input_1 = {
        "messages": [
            {
                "role": "user",
                "content": "2023年上海分行和北京分行的营业收入和营业利润是多少？"
            }
        ],
        "rewritten_query": "2023年上海分行和北京分行的营业收入和营业利润是多少？",
        "expanded_queries": [],
        # "query_result": [
        #     {
        #         "request_type": "mdi",
        #         "scene": "ncma_index",
        #         "data": "[{\"kpi_id\":\"营业收入\",\"org_name\":\"上海分行\",\"org_id\":\"310001\",\"area_name\":\"华东\",\"kpi_value\":1000000.0,\"statis_dt\":\"2023-12-31\",\"rank\":1},{\"kpi_id\":\"营业利润\",\"org_name\":\"上海分行\",\"org_id\":\"310001\",\"area_name\":\"华东\",\"kpi_value\":250000.0,\"statis_dt\":\"2023-12-31\",\"rank\":1},{\"kpi_id\":\"营业收入\",\"org_name\":\"北京分行\",\"org_id\":\"100001\",\"area_name\":\"华北\",\"kpi_value\":850000.0,\"statis_dt\":\"2023-12-31\",\"rank\":2}]"
        #     }
        # ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        }
    }
    
    print("=" * 80)
    print("测试用例1：单个场景（内部经营指标）")
    print("=" * 80)
    result1 = run(demo_input_1)
    print(json.dumps(result1, ensure_ascii=False, indent=2))
    
    # 测试用例2：多个场景（cwfx_index 和 jg_index）
    demo_input_2 = {
        "messages": [
            {
                "role": "user",
                "content": "帮我看一下2023年零售业和制造业的资产收益率，以及浦发银行的监管指标"
            }
        ],
        "query_result": [
            {
                "request_type": "mdi",
                "scene": "cwfx_index",
                "data": "[{\"idx_name\":\"资产收益率\",\"idx_cd\":\"CWFX001\",\"idy_name\":\"零售业\",\"idy_cd\":\"HY001\",\"COCAZ00010013BA1001M\":12.5,\"idx_dt\":\"2023-12-31\",\"RANK\":1},{\"idx_name\":\"净资产收益率\",\"idx_cd\":\"CWFX002\",\"idy_name\":\"制造业\",\"idy_cd\":\"HY002\",\"COCAZ00010013BA1001M\":15.8,\"idx_dt\":\"2023-12-31\",\"RANK\":2}]"
            },
            {
                "request_type": "mdi",
                "scene": "jg_index",
                "data": "[{\"BRANCH\":\"浦发银行\",\"DATE_DT\":\"2023-12-31\",\"kpi_id\":\"资本充足率\",\"kpi_value\":0.00158},{\"BRANCH\":\"浦发银行\",\"DATE_DT\":\"2023-12-31\",\"kpi_id\":\"流动性覆盖率\",\"kpi_value\":0.01205}]"
            }
        ],
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1/chat/completions",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-14B",
        }
    }
    
    print("\n" + "=" * 80)
    print("测试用例2：多个场景")
    print("=" * 80)
    result2 = run(demo_input_2)
    print(json.dumps(result2, ensure_ascii=False, indent=2))
    
    # 测试用例3：错误处理（参数为空）
    demo_input_3 = {
        "messages": [],
        "query_result": []
    }
    
    print("\n" + "=" * 80)
    print("测试用例3：错误处理（参数为空）")
    print("=" * 80)
    result3 = run(demo_input_3)
    print(json.dumps(result3, ensure_ascii=False, indent=2))
