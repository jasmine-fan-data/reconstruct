# -*- coding: utf-8 -*-

import json
from log import logger
from core import extract_function_params
from response import ResponseCode, ResponseMessage


def run(inputs):
    """
    函数调用算子入口函数
    
    输入参数：
    - query: string, 必填, 改写后的问题
    - entities: json, 必填, 实体抽取结果
    - mapped_indices: array, 必填, 指标映射结果
    - scene: string, 必填, 场景标识 (cwfx/cwfxkq/tj_ty/ncma/jg)
    - emp_id: string, 必填, 员工ID
    - llm_service: json, 必填, LLM服务连接信息
    - messages: array, 可选, 历史对话记录
    - time_context: json, 可选, 时间上下文
    
    输出参数：
    - function_params: array, 提取的函数参数列表
    """
    try:
        # 参数提取
        query = inputs.get("query", "")
        entities = inputs.get("entities") or {}
        mapped_indices = inputs.get("mapped_indices") or []
        scene = inputs.get("scene", "")
        emp_id = inputs.get("emp_id", "")
        llm_service = inputs.get("llm_service") or {}
        messages = inputs.get("messages") or []
        time_context = inputs.get("time_context") or {}
        
        # 参数校验
        if not query:
            logger.error("参数校验失败：query 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：query 不能为空",
                "data": {
                    "function_params": []
                }
            }
        
        if not scene:
            logger.error("参数校验失败：scene 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：scene 不能为空",
                "data": {
                    "function_params": []
                }
            }
        
        # 验证 scene 是否合法
        valid_scenes = ["cwfx", "cwfxkq", "tj_ty", "ncma", "jg"]
        if scene not in valid_scenes:
            logger.error(f"参数校验失败：scene 必须是 {valid_scenes} 之一，当前值: {scene}")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": f"参数校验失败：scene 必须是 {valid_scenes} 之一",
                "data": {
                    "function_params": []
                }
            }
        
        if not llm_service:
            logger.error("参数校验失败：llm_service 不能为空")
            return {
                "code": ResponseCode.PARAM_FAIL,
                "msg": "参数校验失败：llm_service 不能为空",
                "data": {
                    "function_params": []
                }
            }
        
        if not mapped_indices:
            logger.warning("mapped_indices 为空，无法提取函数参数")
            return {
                "code": ResponseCode.SUCCESS,
                "msg": "mapped_indices 为空，无法提取函数参数",
                "data": {
                    "function_params": []
                }
            }
        
        # 打印输入日志
        logger.info(f"function_call_operator 输入参数 ===> query: {query}, scene: {scene}, "
                   f"mapped_indices: {len(mapped_indices)} 条, emp_id: {emp_id}")
        
        # 执行函数参数提取
        function_params = extract_function_params(
            llm_service=llm_service,
            query=query,
            entities=entities,
            mapped_indices=mapped_indices,
            scene=scene,
            time_context=time_context
        )
        
        # 返回成功结果
        logger.info(f"function_call_operator 提取到 {len(function_params)} 个函数调用")
        
        return {
            "code": ResponseCode.SUCCESS,
            "msg": ResponseMessage.SUCCESS,
            "data": {
                "function_params": function_params
            }
        }
        
    except Exception as e:
        logger.exception("function_call_operator 执行异常")
        
        return {
            "code": ResponseCode.BUSINESS_FAIL,
            "msg": f"业务处理失败: {str(e)}",
            "data": {
                "function_params": []
            }
        }


if __name__ == '__main__':
    # 测试用例 - 财务分析场景
    demo_input = {
        "query": "2023年零售业的营业利润和营业收入怎么样？",
        "entities": {
            "kpi_names": ["营业利润", "营业收入"],
            "time_range": {
                "start_date": "2023-01-01",
                "end_date": "2023-12-31"
            },
            "organization": [],
            "industry": ["零售业"],
            "customer_group": [],
            "region": [],
            "graph_type": "柱状图",
            "other_conditions": {}
        },
        "mapped_indices": [
            {
                "kpi_name": "营业利润行业均值",
                "kpi_id": "COCAZ00010013BA1001M_001",
                "scene": "cwfx_index",
                "scene_name": "上市公司标准值口径",
                "metadata": {
                    "knowledge_content": "营业利润行业均值",
                    "knowledge_id": "COCAZ00010013BA1001M_001",
                    "label_1_id": "cwfx_index",
                    "backup_field1": "万元"
                }
            },
            {
                "kpi_name": "营业收入行业均值",
                "kpi_id": "COCAZ00010013BA1001M_002",
                "scene": "cwfx_index",
                "scene_name": "上市公司标准值口径",
                "metadata": {
                    "knowledge_content": "营业收入行业均值",
                    "knowledge_id": "COCAZ00010013BA1001M_002",
                    "label_1_id": "cwfx_index",
                    "backup_field1": "万元"
                }
            }
        ],
        "scene": "cwfx",
        "emp_id": "12056243",
        "llm_service": {
            "base_url": "https://api.siliconflow.cn/v1",
            "api_key": "sk-piejpyvjrgkgqvfyggniqrfvdgicejhubzqxqhfezopbdyxm",
            "model_name": "Qwen/Qwen3-32B"
        },
        "messages": [],
        "time_context": {
            "today": "2025-12-22",
            "yesterday": "2025-12-21",
            "last_month_end": "2025-11-30",
            "last_2month_end": "2025-10-31",
            "last_quarter_end": "2025-09-30",
            "last_2quarter_end": "2025-06-30",
            "last_year_end": "2024-12-31",
            "last_2year_end": "2023-12-31"
        }
    }
    
    result = run(demo_input)
    print(json.dumps(result, ensure_ascii=False, indent=2))

